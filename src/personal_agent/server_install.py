"""Prepare a private Linux instance over the owner's verified SSH connection."""
import io
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from contextlib import closing
from pathlib import Path, PurePosixPath
from uuid import uuid4

from filelock import FileLock

from . import __version__
from .desktop_config import DEFAULT_WRAPPER, validate
from .voice_common import APP_HOME, CONFIG, STATE, configured_secret
from .windows_identity import background_process_options

FILES = {'config.json', '.env', 'projects.json', 'data/telegram.json', 'data/telegram.session', 'data/telegram-bot.json',
         'data/scheduler.sqlite3', 'data/desktop-tasks.sqlite3', 'data/knowledge.sqlite3',
         'data/telegram-workflows.sqlite3', 'data/instagram-account.json', 'data/world-widgets.json'}
SECRETS = ('GEMINI_API_KEY', 'OPENAI_API_KEY', 'OPENROUTER_API_KEY', 'ANTHROPIC_API_KEY',
           'TELEGRAM_BOT_TOKEN', 'INSTAGRAM_ACCESS_TOKEN')
SETTINGS = ('owner_name', 'owner_id', 'owner_username', 'agent_id', 'agent_username', 'timezone', 'language',
            'owner_style', 'personal_context', 'introduction', 'model', 'voice_provider', 'voice',
            'openai_live_model', 'openai_live_voice', 'hermes_provider', 'hermes_model',
            'anthropic_api_enabled', 'learning_enabled', 'semantic_enabled', 'max_call_minutes')
LIMIT = 150 * 1024 * 1024
PROJECT_ID = re.compile(r'[a-f0-9]{32}')
PROJECT_EXCLUDES = {'.git', '.ssh', '.venv', '.idea', 'node_modules', '__pycache__'}
PROJECT_SECRET = re.compile(r'(?:^\.env(?:\.|$)|credentials|secrets|\.p[ef]m$|\.p12$|\.key$|\.session$)', re.I)


def ssh(alias, command, *, payload=None, timeout=15):
    validate(alias, DEFAULT_WRAPPER)
    try:
        result = subprocess.run(['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                                 '-o', 'ConnectTimeout=7', alias, command], input=payload, capture_output=True,
                                timeout=timeout, **background_process_options())
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('Serverga SSH orqali ulanib bo‘lmadi yoki javob muddati tugadi.') from None
    if result.returncode:
        message = result.stderr.decode('utf-8', errors='replace')
        if 'Host key verification failed' in message or 'REMOTE HOST IDENTIFICATION' in message:
            raise ValueError('SSH server kaliti tasdiqlanmagan yoki o‘zgargan. Server panelidagi fingerprint’ni tekshiring.')
        if 'Permission denied' in message:
            raise ValueError('SSH kaliti rad etildi. Serverdagi SSH foydalanuvchisi va kalitini tekshiring.')
        if 'A01_LINGER_REQUIRED' in message:
            raise ValueError('Serverda shu SSH foydalanuvchisi uchun loginctl enable-linger yoqilishi kerak.')
        if 'A01_PROFILE_EXISTS' in message:
            raise ValueError('Serverda A01 profili bor. Unga Serverni ulash orqali kiring.')
        if 'A01_PREREQUISITES' in message:
            raise ValueError('Serverda Linux, bash, Python 3, curl va systemd bilan oddiy SSH foydalanuvchisi kerak.')
        raise ValueError('Server amali bajarilmadi. Serverda internet, disk va A01 o‘rnatish jurnalini tekshiring.')
    return result.stdout


def check(alias, wrapper):
    validate(alias, wrapper)
    request = json.dumps({'action': 'runtime', 'args': {}}).encode()
    result = json.loads(ssh(alias, wrapper + ' desktop-rpc', payload=request, timeout=30))
    if not isinstance(result, dict) or 'ready' not in result:
        raise ValueError('Serverdagi A01 versiyasi boshqaruv protokoliga javob bermadi.')
    return result


def bundle(entries):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w:gz') as archive:
        for name, value in entries.items():
            info = tarfile.TarInfo(name)
            info.mode = 0o600
            info.size = len(value)
            archive.addfile(info, io.BytesIO(value))
    return output.getvalue()


def install_software(alias):
    root = Path(__file__).resolve().parents[2]
    paths = [root / name for name in ('pyproject.toml', 'uv.lock', 'README.md', 'scripts/native-server-prepare.sh',
                                     'scripts/native-backup.py')]
    paths += [p for p in (root / 'src').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    entries = {path.relative_to(root).as_posix(): path.read_bytes() for path in paths if not path.is_symlink()}
    name = 'release-' + __version__ + '-' + uuid4().hex[:10]
    command = '''
set -eu
if [ "$(id -u)" = 0 ] || [ "$(uname -s)" != Linux ] || ! command -v bash >/dev/null ||
   ! command -v python3 >/dev/null || ! command -v curl >/dev/null || ! systemctl --user show-environment >/dev/null; then
  echo A01_PREREQUISITES >&2; exit 1
fi
if [ "$(loginctl show-user "$(id -u)" -p Linger --value)" != yes ]; then
  loginctl enable-linger "$(id -un)" >/dev/null 2>&1 ||
    { echo A01_LINGER_REQUIRED >&2; exit 1; }
fi
umask 077
root="$HOME/hermes-personal"
if [ -e "$root/instance/config.json" ] || [ -e "$root/instance/.env" ]; then
  echo A01_PROFILE_EXISTS >&2; exit 1
fi
mkdir -p "$root"
destination="$root"/''' + shlex.quote(name) + '''
mkdir "$destination"
tar xzf - -C "$destination"
HPA_PROJECT_HOME="$root" bash "$destination/scripts/native-server-prepare.sh" >"$root/install.log" 2>&1
'''
    ssh(alias, 'sh -c ' + shlex.quote(command), payload=bundle(entries), timeout=900)


def snapshot(path):
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / 'data.sqlite3'
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as source, \
                closing(sqlite3.connect(copy)) as target:
            source.backup(target)
        if copy.stat().st_size > LIMIT:
            raise ValueError('Serverga nusxalanadigan ma’lumot hajmi 150 MB dan oshdi.')
        return copy.read_bytes()


def project_entries():
    from .projects import all_projects

    projects = []
    for row in all_projects():
        identity = row['id']
        if not PROJECT_ID.fullmatch(identity):
            continue
        root = Path(row['path']).resolve()
        if not root.is_dir():
            continue
        projects.append({key: row.get(key, '') for key in ('id', 'name', 'context', 'instructions')})
        for directory, folders, files in os.walk(root):
            current = Path(directory)
            folders[:] = [folder for folder in folders
                          if folder not in PROJECT_EXCLUDES and not (current / folder).is_symlink()]
            for file in files:
                path = current / file
                if not path.is_symlink() and path.is_file() and not PROJECT_SECRET.search(file):
                    yield 'project-files/' + identity + '/' + path.relative_to(root).as_posix(), path
    yield 'projects.json', json.dumps(projects, ensure_ascii=False).encode()


def payload(copy_projects=False):
    secrets = {key: value for key in SECRETS if (value := configured_secret(key))}
    values = {key: CONFIG[key] for key in SETTINGS if key in CONFIG}
    values.update(setup_completed=True, ai_connected=CONFIG.get('ai_connected', False))
    entries = {'config.json': json.dumps(values).encode(),
               '.env': ''.join(key + '=' + json.dumps(value) + '\n' for key, value in secrets.items()).encode()}
    size = sum(len(value) for value in entries.values())
    with FileLock(str(STATE / 'vault.lock'), timeout=25):
        paths = [APP_HOME / name for name in FILES - entries.keys() - {'projects.json'}]
        paths.extend(STATE.joinpath('vault').rglob('*'))
        for path in paths:
            if not path.is_file() or path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
                continue
            if path.name.startswith('.'):
                continue
            size += path.stat().st_size
            if size > LIMIT:
                raise ValueError('Serverga nusxalanadigan ma’lumot hajmi 150 MB dan oshdi.')
            key = path.relative_to(APP_HOME).as_posix()
            entries[key] = snapshot(path) if path.suffix in ('.sqlite3', '.session') else path.read_bytes()
    if copy_projects:
        for name, value in project_entries():
            size += value.stat().st_size if isinstance(value, Path) else len(value)
            if size > LIMIT:
                raise ValueError('Profillar va loyiha fayllari 150 MB dan oshdi. Loyiha fayllarisiz qayta urining.')
            entries[name] = value.read_bytes() if isinstance(value, Path) else value
    return bundle(entries)


def restore(stream):
    with FileLock(str(APP_HOME / 'server-import.lock'), timeout=0):
        if (APP_HOME / 'config.json').exists() or (APP_HOME / '.env').exists():
            raise ValueError('Serverda A01 profili allaqachon bor.')
        with tempfile.TemporaryDirectory(dir=APP_HOME) as temporary, tarfile.open(fileobj=stream, mode='r|gz') as archive:
            stage = Path(temporary)
            total = 0
            seen = set()
            for entry in archive:
                name = PurePosixPath(entry.name)
                project = (len(name.parts) > 2 and name.parts[0] == 'project-files'
                           and PROJECT_ID.fullmatch(name.parts[1]))
                allowed = entry.name in FILES or project or (name.parts[:2] == ('data', 'vault') and len(name.parts) >= 3)
                if (not allowed or name.is_absolute() or '..' in name.parts or '\\' in entry.name
                        or ':' in entry.name or not entry.isfile() or entry.name in seen):
                    raise ValueError('Server nusxasida yaroqsiz fayl mavjud.')
                seen.add(entry.name)
                total += entry.size
                if total > LIMIT:
                    raise ValueError('Server nusxasi 150 MB dan oshdi.')
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with archive.extractfile(entry) as source, target.open('xb') as destination:
                    shutil.copyfileobj(source, destination)
                target.chmod(0o600)
            if not {'config.json', '.env'} <= seen:
                raise ValueError('Server nusxasida profil qismi yetishmaydi.')
            if 'projects.json' in seen:
                rows = json.loads((stage / 'projects.json').read_text(encoding='utf-8'))
                root = APP_HOME.parent / 'projects'
                if root.is_symlink():
                    raise ValueError('Serverdagi loyiha yo‘li yaroqsiz.')
                for row in rows:
                    identity = row['id']
                    if not PROJECT_ID.fullmatch(identity):
                        raise ValueError('Loyiha identifikatori yaroqsiz.')
                    row['path'] = str(root / identity)
                    (stage / 'project-files' / identity).mkdir(parents=True, exist_ok=True)
                (stage / 'projects.json').write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
                root.mkdir(exist_ok=True, mode=0o700)
                for row in rows:
                    source = stage / 'project-files' / row['id']
                    if Path(row['path']).exists():
                        raise ValueError('Serverda shu loyiha papkasi bor.')
                    os.replace(source, row['path'])
            files = [name for name in seen if not name.startswith('project-files/') and name not in ('config.json', '.env')]
            for name in sorted(files) + ['.env', 'config.json']:
                source = stage / name
                target = APP_HOME / name
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                if any(parent.is_symlink() for parent in (target, *target.parents)):
                    raise ValueError('Serverdagi profil yo‘li yaroqsiz.')
                os.replace(source, target)
    return {'ok': True}


def start_bot(alias):
    if not (STATE / 'telegram-bot.json').is_file() or not configured_secret('TELEGRAM_BOT_TOKEN'):
        return False
    ssh(alias, 'systemctl --user enable --now hermes-personal-bot.service && '
        'systemctl --user is-active --quiet hermes-personal-bot.service', timeout=40)
    return True
