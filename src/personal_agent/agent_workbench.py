"""Owner-configured Hermes integrations and delegated work."""

import json
import os
import re
import uuid
from io import StringIO
from pathlib import Path
from urllib.parse import urlsplit

from filelock import FileLock

from .setup_wizard import private_json
from .voice_common import APP_HOME, HERMES_HOME
from .wiki_store import atomic


def required(data, field, limit):
    value = str(data.get(field, '')).strip()
    if not 1 <= len(value) <= limit:
        raise ValueError(f'{field} maydoni 1–{limit} belgi oralig‘ida bo‘lsin.')
    return value


def slug(data):
    name = required(data, 'name', 64)
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}', name):
        raise ValueError('Nomda lotin harflari, raqam, chiziqcha yoki pastki chiziq ishlating.')
    return name


def agents():
    path = APP_HOME / 'subagents.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else []


def save_agent(data):
    name = required(data, 'name', 64)
    context = required(data, 'context', 12000)
    raw_folder = str(data.get('folder') or '').strip()
    folder = Path(raw_folder).expanduser() if raw_folder else None
    if folder and (not folder.is_absolute() or not folder.is_dir()):
        raise ValueError('Kompyuterda mavjud kontekst papkasini tanlang.')
    title = str(data.get('role') or '').strip()[:100]
    with FileLock(str(APP_HOME / 'subagents.lock'), timeout=8):
        rows = agents()
        row = next((item for item in rows if item['id'] == data.get('id')), None)
        if data.get('id') and row is None:
            raise ValueError('Subagent topilmadi.')
        if row is None:
            row = {'id': uuid.uuid4().hex}
            rows.append(row)
        row.update(name=name, context=context, role=title, folder=str(folder.resolve()) if folder else "")
        private_json(APP_HOME / 'subagents.json', rows)
        return row


def find_agent(identifier):
    agent = next((row for row in agents() if row['id'] == identifier), None)
    if agent is None:
        raise ValueError('Subagent topilmadi.')
    return agent


def delegate(data, *, channel='desktop', source=None, voice=False):
    from .desktop_tasks import DesktopTasks

    agent = find_agent(data.get('id'))
    return {'job': DesktopTasks().submit(required(data, 'text', 4000), agent=agent,
                                         channel=channel, source=source, voice=voice)}


def roster(selected=None):
    from .desktop_tasks import DesktopTasks

    profiles = agents()
    return {'agents': profiles, 'jobs': DesktopTasks().rows(subagents=True,selected=selected)}


def hermes_config():
    from ruamel.yaml import YAML

    path = HERMES_HOME / 'config.yaml'
    yaml = YAML()
    yaml.preserve_quotes = True
    config = yaml.load(path.read_text(encoding='utf-8-sig')) if path.is_file() else None
    if config is not None and not isinstance(config, dict):
        raise ValueError('Hermes config.yaml faylini tekshiring.')
    return path, yaml, {} if config is None else config


def workbench():
    _, _, config = hermes_config()
    servers = config.get('mcp_servers') or {}
    skills = HERMES_HOME / 'skills'
    return {
        'agents': agents(),
        'plugins': [dict(name=name, enabled=entry.get('enabled', True),
                         transport='HTTPS' if entry.get('url') else 'stdio', oauth=entry.get('auth')=='oauth')
                    for name, entry in servers.items() if isinstance(entry, dict)],
        'skills': sorted({item.parent.name for item in skills.rglob('SKILL.md')}),
    }


def save_mcp_token(name, value):
    from dotenv import set_key

    if not isinstance(value,str) or not 8<=len(value)<=500 or any(c.isspace() for c in value):
        raise ValueError('Connector tokenini tekshiring.')
    variable = 'AGENTOS_MCP_' + name.upper().replace('-','_')
    path = HERMES_HOME / '.env'
    HERMES_HOME.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path)+'.lock', timeout=10):
        set_key(str(path), variable, value)
        if os.name != 'nt':
            path.chmod(0o600)
    return variable


def add_plugin(data):
    name = slug(data)
    if data.get('transport') == 'stdio':
        executable = required(data, 'command', 1024)
        if executable.startswith('-') or any(c in executable for c in ('\r', '\n', '\x00')):
            raise ValueError('MCP bajariladigan dastur nomini kiriting.')
        arguments = json.loads(data.get('arguments') or '[]')
        if not isinstance(arguments, list) or len(arguments) > 24 or not all(
            isinstance(value, str) and len(value) <= 2048 and '\x00' not in value for value in arguments
        ):
            raise ValueError('MCP argumentlarini JSON ro‘yxati shaklida kiriting.')
        entry = {'command':executable, 'args':arguments}
    else:
        url = required(data, 'url', 2048)
        address = urlsplit(url)
        if address.scheme != 'https' or not address.hostname or address.username or address.password or address.fragment:
            raise ValueError('MCP server uchun HTTPS manzilini kiriting.')
        entry = {'url':url}
        if data.get('auth')=='oauth':
            entry['auth']='oauth'
    HERMES_HOME.mkdir(parents=True, exist_ok=True)
    with FileLock(str(HERMES_HOME / 'config.yaml.lock'), timeout=8):
        path, yaml, config = hermes_config()
        if config.get('mcp_servers') is None:
            config['mcp_servers'] = {}
        servers = config['mcp_servers']
        if not isinstance(servers, dict):
            raise ValueError('Hermes konfiguratsiyasidagi mcp_servers bo‘limini tekshiring.')
        if name in servers:
            raise ValueError('Bu nom bilan MCP server mavjud.')
        if data.get('auth')=='token':
            if 'url' not in entry:
                raise ValueError('Token autentifikatsiyasi HTTPS connectoriga tegishli.')
            variable = save_mcp_token(name,data.get('token'))
            entry['headers'] = {'Authorization':'Bearer ${' + variable + '}'}
        servers[name] = entry
        output = StringIO()
        yaml.dump(config, output)
        atomic(path, output.getvalue())
    return workbench()


def add_skill(data):
    name = slug(data).lower()
    description = required(data, 'description', 240)
    body = required(data, 'body', 16000)
    home = (HERMES_HOME / 'skills').resolve()
    folder = home / 'agentos' / name
    if not folder.resolve().is_relative_to(home):
        raise ValueError('Skill papkasi Hermes profilidan tashqarida.')
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'SKILL.md').open('x', encoding='utf-8') as file:
        file.write(f'---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n\n{body}\n')
    return workbench()
