"""Restricted JSON operator protocol, shared by the Windows panel and SSH host."""
import base64
import json
import sqlite3
import time
import uuid
from datetime import datetime
from pathlib import Path

from filelock import FileLock, Timeout

from .voice_common import APP_HOME, CONFIG, STATE, control

SETTING_KEYS = ('voice_provider', 'voice', 'openai_live_voice', 'hermes_model', 'max_call_minutes',
                'openai_live_max_minutes', 'semantic_enabled', 'learning_enabled', 'owner_style', 'language')


def controller(action='status', data=None, timeout=2):
    import urllib.request
    token = (STATE / 'control-token').read_text(encoding='utf-8').strip()
    request = urllib.request.Request(f"http://127.0.0.1:{CONFIG['control_port']}/{action}",
        headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
        data=json.dumps(data).encode() if data is not None else None,
        method='GET' if action == 'status' else 'POST')
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def runtime():
    try:
        state = controller()
        state['running'] = True
        state['phase'] = 'running' if state.get('ready') else 'starting'
    except (OSError, ValueError):
        locked = False
        try:
            with FileLock(str(STATE / 'runtime.lock'), timeout=0):
                pass
        except Timeout:
            locked = True
        state = {'ready': False, 'running': locked, 'phase': 'starting' if locked else 'stopped', 'call': 'idle'}
    if not state.get('ready'):
        from .services import telegram_startup_issue
        issue = telegram_startup_issue(STATE)
        if issue:
            state['setup_issue'] = issue
    schedule = scheduler_snapshot()
    state['running_jobs'] = sum(job.get('status') == 'running' for job in schedule.get('jobs', []))
    state['owner_seen_id'] = schedule.get('owner_seen_id', 0)
    state['owner_id'] = CONFIG.get('owner_id')
    state['agent_id'] = CONFIG.get('agent_id')
    return state


def scheduler_snapshot():
    path = STATE / 'scheduler.sqlite3'
    if not path.exists():
        return {'jobs': [], 'missions': [], 'paused': False}
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2) as db:
        row = db.execute('SELECT payload FROM runtime_state WHERE id=1').fetchone()
    return json.loads(row[0]) if row else {'jobs': [], 'missions': [], 'paused': False}


def validate_settings(data):
    if any(key not in SETTING_KEYS or key == 'voice_provider' for key in data):
        raise ValueError('Bu sozlamani o‘zgartirish mumkin emas')
    for key, value in data.items():
        if key in ('semantic_enabled', 'learning_enabled') and not isinstance(value, bool):
            raise ValueError('Noto‘g‘ri yoqish/o‘chirish qiymati')
        if key in ('max_call_minutes', 'openai_live_max_minutes') and (type(value) is not int or not 1 <= value <= 60):
            raise ValueError('Qo‘ng‘iroq muddati 1–60 daqiqa bo‘lsin')
        if key in ('voice', 'openai_live_voice', 'hermes_model', 'owner_style', 'language') and (
                not isinstance(value, str) or (key != 'owner_style' and not value.strip()) or len(value) > 2000):
            raise ValueError('Matn qiymatini tekshiring')
    return dict(data)


def update_settings(data):
    from .voice_common import save_config
    save_config(validate_settings(data))
    return {'ok': True}


def dispatch(action, args=None):
    args = args or {}
    if action.startswith('agent-catalog-'):
        from . import agent_catalog
        handler = {'agent-catalog-search':agent_catalog.search, 'agent-catalog-install':agent_catalog.install,
                   'agent-catalog-auth':agent_catalog.reauthenticate,'agent-catalog-toggle':agent_catalog.set_plugin}
        if action == 'agent-catalog-installed':
            return agent_catalog.installed_plugins()
        if action in handler:
            return handler[action](args)
    if action == 'subagent-roster':
        from .agent_workbench import roster
        return roster(args.get('id'))
    if action in ('agent-workbench', 'agent-save', 'agent-mcp', 'agent-skill', 'agent-delegate'):
        from . import agent_workbench
        if action == 'agent-workbench':
            return agent_workbench.workbench()
        if action == 'agent-delegate':
            return agent_workbench.delegate(args, voice=args.get('voice') is True)
        handler = {'agent-save':agent_workbench.save_agent, 'agent-mcp':agent_workbench.add_plugin,
                   'agent-skill':agent_workbench.add_skill}[action]
        return handler(args)
    if action == 'memory-constellation':
        from .hindsight_memory import graph
        return graph(STATE, args)
    if action == 'hud-street':
        from .hud_street import street_view
        try:
            return street_view()
        except OSError:
            raise ValueError('Ko‘cha xaritasini yuklab bo‘lmadi. Internetni tekshiring.') from None
    if action in ('hud-status', 'hud-location', 'hud-topics'):
        from .hud_signals import Signals
        signals = Signals()
        if action == 'hud-location':
            if args.get('read') is True:
                return {'location': signals.get('location')}
            return {'location': signals.place(args)}
        if action == 'hud-topics':
            return {'topics': signals.topics(args.get('topics', ''))}
        return signals.snapshot(args.get('refresh') is True, args.get('graph') is True)
    if action == 'desktop-job':
        from .dashboard import change_job
        if args.get('op') == 'cancel' and str(args.get('id', '')).startswith('desktop-'):
            from .desktop_tasks import DesktopTasks
            return {'ok': True, 'job': DesktopTasks().cancel(args['id'])}
        if (args.get('standalone_local') and args.get('now') and args.get('kind') == 'task'
                and args.get('repeat') == 'once' and not runtime().get('running')):
            from .desktop_tasks import DesktopTasks
            return {'ok': True, 'job': DesktopTasks().submit(args['text'])}
        return change_job(args)
    if action == 'desktop-job-execute':
        from .desktop_tasks import DesktopTasks
        DesktopTasks().execute(args['id'])
        return {'ok': True}
    if action == 'live-ticket':
        from .desktop_live import server_ticket
        return server_ticket()
    if action in ('live-reminder', 'live-work', 'live-work-now'):
        from .dashboard import change_job
        if action == 'live-work-now':
            from datetime import timedelta, timezone
            at = (datetime.now(timezone.utc) + timedelta(seconds=8)).isoformat()
            return dispatch('desktop-job', {'op': 'schedule', 'kind': 'task', 'at': at,
                                             'text': args['text'], 'repeat': 'once', 'now': True,
                                             'standalone_local': args.get('standalone_local')})
        return change_job({'op': 'schedule', 'kind': 'task' if action == 'live-work' else 'message', 'local_at': args['local_at'],
                           'text': args['text'], 'repeat': args.get('repeat', 'once')})
    if action == 'runtime':
        return runtime()
    if action == 'prepare-activation':
        from .agent_store import Store
        marker = args.get('owner_seen_id', 0)
        if type(marker) is not int or marker < 0:
            raise ValueError('Noto‘g‘ri suhbat belgisi')
        if args.get('owner_id') != CONFIG.get('owner_id') or args.get('agent_id') != CONFIG.get('agent_id'):
            raise ValueError('Muhitlar turli Telegram akkauntlariga bog‘langan')
        with FileLock(str(STATE / 'runtime.lock'), timeout=0):
            store = Store(STATE / 'scheduler.sqlite3')
            store.data['owner_seen_id'] = max(marker, store.data.get('owner_seen_id', 0))
            store.save()
        return {'ok': True}
    if action == 'snapshot':
        from .knowledge import Knowledge, scrub
        kb = Knowledge()
        schedule = scheduler_snapshot()
        sources = kb.sources()
        log = STATE / 'service.log'
        lines = []
        if log.exists():
            # Dashboard polling must not reread an unbounded service log during a call.
            with log.open('rb') as stream:
                stream.seek(0, 2)
                start = max(0, stream.tell() - 128 * 1024)
                stream.seek(start)
                tail = stream.read().decode('utf-8', errors='replace').splitlines()
                lines = (tail[1:] if start else tail)[-80:]
        from .desktop_tasks import DesktopTasks
        local_tasks = DesktopTasks().rows() if (STATE/'desktop-tasks.sqlite3').is_file() else []
        from .office import job_files, result_text
        jobs = [*schedule['jobs'], *local_tasks]
        for job in jobs:
            job['files'] = job_files(job)
            if job.get('result') and job['files']:
                job['result'] = result_text(job['result'], job['files'])
        from .inbox import folders
        from .workflows import Workflows
        workflows = Workflows() if (STATE/'telegram-workflows.sqlite3').exists() else None
        from .projects import all_projects
        from .hindsight_memory import status as hindsight_status
        from .voice_common import CONFIG_PATH, DEFAULTS
        current_config = ({**DEFAULTS, **json.loads(CONFIG_PATH.read_text(encoding='utf-8'))}
                          if CONFIG_PATH.is_file() else CONFIG)
        return {'projects':all_projects(),'hindsight':hindsight_status(STATE),'rules':workflows.rules() if workflows else [],'rule_runs':workflows.recent(8) if workflows else [],
                'folders':folders(),'runtime': runtime(), 'jobs': jobs, 'missions': schedule['missions'],
                'paused': schedule.get('paused', False), 'memory': kb.stats(), 'sources': sources,
                'settings': {key: current_config.get(key) for key in SETTING_KEYS},
                'owner': CONFIG['owner_username'], 'agent': CONFIG['agent_username'],
                'timezone': CONFIG['timezone'], 'logs': [scrub(line) for line in lines],
                'updated_at': datetime.now().astimezone().isoformat()}
    if action == 'settings-save':
        settings = dict(args)
        provider = settings.pop('voice_provider', None)
        if provider is not None and provider not in ('gemini', 'openai'):
            raise ValueError('Noma’lum ovoz provayderi')
        validate_settings(settings)
        if provider == 'openai':
            from .live_sessions import openai_key
            openai_key(CONFIG)
        if runtime().get('running'):
            return controller('agent', {'op': 'settings-update', 'settings': args}, timeout=10)
        else:
            if provider is not None:
                settings['voice_provider'] = provider
            from .voice_common import save_config
            save_config(settings)
        return {'ok': True}
    if action == 'memory-tick':
        import asyncio
        from .hermes_tasks import memory_tick
        asyncio.run(memory_tick())
        return {'ok':True}
    if action == 'hud-observations':
        from .observations import observations
        return observations()
    if action == 'hud-refresh-news':
        from .hud_signals import Signals
        return Signals().refresh_if_due()
    if action == 'hud-news':
        from .hud_evidence import read_news
        return read_news(str(args.get('query','')))
    if action == 'workflow-groups':
        from .workflows import command
        result = command(['groups'])
        if result.get('user'):
            try:
                result['user_groups'] = [r for r in controller('agent',{'op':'chats','limit':1000},timeout=20)['chats'] if r['group']]
            except OSError:
                result['user_groups'] = []
        return result
    if action == 'workflow-stop':
        from .workflows import Workflows
        return {'ok':Workflows().stop(args['id'])}
    if action == 'workflow-add':
        from .workflows import create_linked_rule
        return create_linked_rule(args)
    if action.startswith('world-widgets-'):
        from .world_widgets import dispatch as widget_action

        return widget_action(action.removeprefix('world-widgets-'), args)
    if action in ('project-save','project-work','project-list'):
        from .projects import all_projects, save_project, work
        if action == 'project-list':
            return {'projects':all_projects()}
        if action == 'project-save':
            return save_project(args)
        import asyncio
        return asyncio.run(work(args['id'],args['text']))
    if action == 'hud-chat':
        import asyncio
        from .hermes_tasks import run_task
        from .media_knowledge import check_name
        text = str(args.get('text', '')).strip()[:8000]
        if not args.get('attachment'):
            return asyncio.run(run_task(text, session_key='desktop-chat', reasoning='medium'))
        path = Path(args['attachment']).expanduser().resolve(strict=True)
        check_name(path.name)
        if not path.is_file() or path.stat().st_size > CONFIG['max_document_mb'] * 1024 * 1024:
            raise ValueError('Fayl topilmadi yoki hajmi limitdan katta.')
        return asyncio.run(run_task(text or 'Biriktirilgan fayl mazmunini tushuntir.',
                                    session_key='desktop-chat', reasoning='medium', attachments=(path,)))
    if action in ('memory-folder-add','memory-folder-remove'):
        from .inbox import edit_folder
        return {'folders':edit_folder(args['path'],action=='memory-folder-remove')}
    if action == 'memory-search':
        from .knowledge import Knowledge
        return Knowledge().search(str(args.get('query', '')), 30, use_semantic=False)
    if action == 'memory-source':
        from .knowledge import Knowledge
        row = Knowledge().source(str(args['id']))
        offset = max(0, int(args.get('offset', 0)))
        text = row['content']
        row.update(content=text[offset:offset + 20000], total_chars=len(text), next_offset=offset + 20000 if offset + 20000 < len(text) else None)
        return row
    if action == 'memory-facts':
        from .knowledge import Knowledge
        return {'facts': Knowledge().facts(str(args.get('query', '')), 100)}
    if action == 'memory-wiki-pages':
        from .knowledge import Knowledge
        return {'pages': Knowledge().wiki_pages()}
    if action == 'memory-wiki-page':
        from .knowledge import Knowledge
        return Knowledge().wiki_page(str(args.get('name', '')))
    if action == 'memory-text':
        from .knowledge import Knowledge
        title, text = str(args.get('title', '')).strip(), str(args.get('text', '')).strip()
        if not title or not text:
            raise ValueError('Sarlavha va ma’lumotni kiriting')
        return {'ok': True, **Knowledge().add_text(title, text, kind='note', trust='owner',
                                                uri='desktop:' + uuid.uuid4().hex)}
    if action == 'memory-upload':
        import asyncio
        import hashlib
        from .media_knowledge import check_name, import_path
        original = check_name(str(args.get('name', '')))
        content = base64.b64decode(args['data'], validate=True)
        if len(content) > CONFIG['max_document_mb'] * 1024 * 1024:
            raise ValueError('Fayl hajmi limitdan oshdi')
        directory = STATE / 'desktop-imports' / uuid.uuid4().hex
        directory.mkdir(parents=True)
        path = directory / original
        path.write_bytes(content)
        try:
            identity = 'desktop-file:' + hashlib.sha256(content).hexdigest() + ':' + original
            return {'ok': True, **asyncio.run(import_path(path, uri=identity))}
        finally:
            path.unlink(missing_ok=True)
            directory.rmdir()
    if action == 'memory-forget':
        from .knowledge import Knowledge
        return Knowledge().forget(str(args['id']))
    if action == 'memory-resolve':
        from .knowledge import Knowledge
        return Knowledge().resolve(str(args['id']))
    if action == 'agent':
        allowed = {'schedule', 'cancel', 'unwatch', 'watch', 'pause', 'resume', 'voice-provider', 'settings-update'}
        if args.get('op') not in allowed:
            raise ValueError('Noma’lum boshqaruv amali')
        return controller('agent', args, timeout=15)
    if action in ('call', 'hangup'):
        if action == 'call' and args.get('chat'):
            return controller('agent', {'op': 'call', 'chat': args['chat'], 'purpose': args.get('purpose', '')}, timeout=15)
        return controller(action, timeout=15)
    raise ValueError('Noma’lum boshqaruv amali')


def main():
    import sys
    try:
        data = json.loads(sys.stdin.read())
        result = dispatch(data['action'], data.get('args'))
    except Exception as exc:
        from .knowledge import scrub
        result = {'ok': False, 'error': scrub(str(exc))[:400], 'error_type': type(exc).__name__}
    print(json.dumps(result, ensure_ascii=False))
