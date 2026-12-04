"""One-shot local desktop tasks that can run before Telegram calls are configured."""
import asyncio
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from filelock import FileLock

from .database import connect
from .knowledge import scrub
from .voice_common import CONFIG, STATE


def now():
    return datetime.now(timezone.utc)


class DesktopTasks:
    def __init__(self):
        self.path = STATE / 'desktop-tasks.sqlite3'
        with connect(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY,state TEXT NOT NULL,deadline TEXT NOT NULL,payload TEXT NOT NULL)')

    def rows(self, *, subagents=False, selected=None):
        if not self.path.exists():
            return []
        with connect(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if subagents:
                rows = db.execute(
                    "SELECT * FROM tasks WHERE json_extract(payload,'$.agent.id') IS NOT NULL "
                    "AND (state IN ('scheduled','running') OR id IN "
                    "(SELECT id FROM tasks WHERE json_extract(payload,'$.agent.id')=? ORDER BY rowid DESC LIMIT 60)) "
                    "ORDER BY rowid DESC", (selected,)
                ).fetchall()
            else:
                rows = db.execute('SELECT * FROM tasks ORDER BY rowid DESC LIMIT 200').fetchall()
            jobs = []
            for row in rows:
                job = json.loads(row['payload'])
                if row['state'] in ('scheduled','running') and row['deadline'] <= now().isoformat():
                    job.update(status='interrupted', error='Mahalliy vazifa ishga tushmadi yoki muddatidan oldin uzildi.')
                    self._write(db, job, row['deadline'])
                jobs.append(job)
            return jobs

    def _write(self, db, job, deadline):
        db.execute('INSERT OR REPLACE INTO tasks VALUES (?,?,?,?)',
                   (job['id'], job['status'], deadline, json.dumps(job, ensure_ascii=False)))

    def submit(self, text, *, agent=None, channel="desktop", source=None, voice=False):
        text = scrub(str(text).strip())
        if not 1 <= len(text) <= 4000:
            raise ValueError('Vazifa matni 1–4000 belgi oralig‘ida bo‘lsin.')
        self.rows()
        job = {'id':'desktop-' + uuid.uuid4().hex[:12], 'text':text, 'kind':'task', 'repeat':'once',
               'at':now().isoformat(), 'status':'scheduled', 'standalone':True}
        if agent:
            job.update(agent=dict(agent), channel=channel, voice=voice)
        if source:
            job['id'] = 'desktop-' + hashlib.sha256(source.encode()).hexdigest()[:32]
        with connect(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if source:
                existing = db.execute('SELECT payload FROM tasks WHERE id=?', (job['id'],)).fetchone()
                if existing:
                    return json.loads(existing['payload'])
            pending = db.execute("SELECT count(*) FROM tasks WHERE state IN ('scheduled','running')").fetchone()[0]
            if pending and not agent:
                raise ValueError('Mahalliy vazifa bajarilmoqda. Natijasini Vazifalar bo‘limidan kuzating.')
            if pending >= 12:
                raise ValueError('Mahalliy vazifalar navbati to‘ldi.')
            seconds = 60 + pending * (int(CONFIG['hermes_timeout_seconds']) + 120)
            self._write(db, job, (now()+timedelta(seconds=seconds)).isoformat())
        return job

    def cancel(self, identifier):
        with connect(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT * FROM tasks WHERE id=? AND state='scheduled'",(identifier,)).fetchone()
            if not row:
                raise ValueError('Vazifa allaqachon boshlandi yoki tugadi.')
            job = json.loads(row['payload'])
            job['status']='cancelled'
            self._write(db, job, row['deadline'])
        return job

    def execute(self, identifier):
        with FileLock(str(self.path) + '.execute.lock'):
            return self._execute(identifier)

    def _execute(self, identifier):
        from .hermes_tasks import run_task, task_error
        from .office import result_text
        with connect(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute("SELECT * FROM tasks WHERE id=?", (identifier,)).fetchone()
            if not row:
                return None
            job = json.loads(row['payload'])
            if row['state'] != 'scheduled' or row['deadline'] <= now().isoformat():
                return job
            job['status']='running'
            deadline = (now()+timedelta(seconds=int(CONFIG['hermes_timeout_seconds'])+120)).isoformat()
            self._write(db, job, deadline)
        try:
            agent = job.get('agent')
            options = {'delegation': agent} if agent else {'auto_deliver': True}
            if job.get('channel') == 'telegram-bot':
                options['telegram_transport'] = 'bot'
            if agent and agent.get('folder'):
                from pathlib import Path
                if not Path(agent['folder']).is_dir():
                    raise ValueError('Subagentning kontekst papkasi topilmadi.')
                options['project'] = {'name': agent['name'], 'path': agent['folder'],
                                      'context': agent['context']}
            session_key = 'subagent:' + agent['id'] if agent else identifier
            result = asyncio.run(run_task(job['text'], session_key=session_key, **options))
            files = result.get('files', [])
            job.update(status='done' if result.get('ok') else 'failed',
                       result=scrub(result_text(result.get('text'), files))[:24000], files=files,
                       error=scrub(result.get('error') or '')[:800])
        except Exception as error:
            job.update(status='failed',error=task_error(error))
        with connect(self.path) as db:
            self._write(db, job, deadline)
        if job['status'] == 'done' and job['files'] and not agent:
            from .task_delivery import deliver_to_owner
            try:
                job['files'] = asyncio.run(deliver_to_owner(job['files'], account_fallback=True))
            except Exception:
                job['files'] = [dict(file, telegram='unconfirmed') for file in job['files']]
            with connect(self.path) as db:
                self._write(db, job, deadline)
        return job
