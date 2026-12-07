"""Durable, account-scoped Instagram publishing on the HTTPS broker."""
import asyncio
import hashlib
import ipaddress
import json
import logging
import re
import sqlite3
import time
from contextlib import closing, suppress
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from aiohttp import ClientError, ClientSession, ClientTimeout, web

LOG = logging.getLogger(__name__)
KINDS = {'photo': 'photo', 'reel': 'video', 'story-photo': 'photo', 'story-video': 'video'}
ACTIVE = ('queued', 'preparing', 'publishing')
NODE = re.compile(r'[0-9]{1,32}')


def public_media(url):
    if not isinstance(url, str) or len(url) > 4000 or any(c.isspace() or c == '\\' for c in url):
        raise ValueError
    parsed = urlsplit(url)
    host = (parsed.hostname or '').casefold().rstrip('.')
    if (parsed.scheme != 'https' or '.' not in host or '%' in host or parsed.fragment or parsed.username is not None
            or parsed.password is not None or parsed.port not in (None, 443)
            or host.endswith(('.localhost', '.local', '.internal'))):
        raise ValueError
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return url
    if not address.is_global:
        raise ValueError
    return url


def content(call):
    at, kind, media, text = (call[key] for key in ('at', 'kind', 'media', 'caption'))
    if (type(at) is not int or not isinstance(text, str) or len(text.strip()) > 2200
            or not isinstance(media, list)
            or (kind == 'carousel' and not 2 <= len(media) <= 10)
            or (kind != 'carousel' and (kind not in KINDS or len(media) != 1))):
        raise ValueError
    items = [{'kind': item['kind'], 'url': public_media(item['url'])} for item in media]
    if any(item['kind'] not in ('photo', 'video') for item in items):
        raise ValueError
    if kind in KINDS and items[0]['kind'] != KINDS[kind]:
        raise ValueError
    return at, kind, {'media': items, 'caption': text.strip()}


def summary(row):
    return {'id': row['id'], 'at': datetime.fromtimestamp(row['at'], timezone.utc).isoformat(),
            'kind': row['kind'], 'status': row['status'], 'post_id': row['post_id'], 'error': row['error']}


class ProviderError(Exception):
    def __init__(self, status, code):
        self.retryable = status >= 500 or status == 429 or code in (4, 17, 32, 613)
        self.code = code


def add_scheduling(app, connection_db, get_session, request_meta, config_id, headers):
    def connect():
        db = connection_db()
        db.row_factory = sqlite3.Row
        return db

    with closing(connect()) as db, db:
        db.execute('''CREATE TABLE IF NOT EXISTS instagram_publish (
            id TEXT PRIMARY KEY, business TEXT NOT NULL, account TEXT NOT NULL, config TEXT NOT NULL,
            digest TEXT NOT NULL, at INTEGER NOT NULL, kind TEXT NOT NULL, content TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued', next_check INTEGER NOT NULL, container TEXT,
            post_id TEXT, error TEXT, finished_at INTEGER,
            UNIQUE (business, account, config, digest)
        )''')
        db.execute('CREATE INDEX IF NOT EXISTS instagram_publish_due ON instagram_publish(status, next_check)')

    def update(job, **values):
        fields = dict(values)
        with closing(connect()) as db, db:
            return db.execute(
                'UPDATE instagram_publish SET ' + ', '.join(field + '=?' for field in fields)
                + ' WHERE id=? AND status=?', (*fields.values(), job['id'], job['status'])).rowcount == 1

    def finish(job, status, error=None, post_id=None):
        update(job, status=status, error=error, post_id=post_id, content='{}', finished_at=int(time.time()))

    async def schedule(request):
        auth = get_session(request)
        if not auth:
            return web.json_response({'error': {'code': 190}}, status=401, headers=headers)
        _, (_, account, business) = auth
        owner = (business, account, config_id)
        try:
            call = await request.json()
            operation = call['operation']
            with closing(connect()) as db, db:
                where = ' WHERE business=? AND account=? AND config=?'
                if operation == 'list':
                    rows = db.execute('SELECT * FROM instagram_publish' + where
                                      + " ORDER BY (status IN ('queued','preparing','publishing')) DESC, at DESC LIMIT 60", owner)
                    return web.json_response({'items': [summary(row) for row in rows]}, headers=headers)
                if operation == 'cancel':
                    result = db.execute("UPDATE instagram_publish SET status='cancelled', content='{}', finished_at=?"
                                        + where + " AND id=? AND status IN ('queued','preparing')",
                                        (int(time.time()), *owner, call['id']))
                    if not result.rowcount:
                        return web.json_response({'error': {'reason': 'schedule_conflict'}}, status=409, headers=headers)
                    item = db.execute('SELECT * FROM instagram_publish WHERE id=?', (call['id'],)).fetchone()
                    return web.json_response(summary(item), headers=headers)
                if operation != 'create':
                    raise ValueError
                now = int(time.time())
                immediate = call.get('at') == 'now'
                if immediate:
                    nonce = call.get('request_id', '')
                    if not isinstance(nonce, str) or not re.fullmatch(r'[a-f0-9]{32}', nonce):
                        raise ValueError
                    call['at'] = now
                at, kind, body = content(call)
                details = json.dumps(body, ensure_ascii=False, sort_keys=True)
                digest = hashlib.sha256(json.dumps([nonce if immediate else at, kind, details]).encode()).hexdigest()
                db.execute('BEGIN IMMEDIATE')
                row = db.execute('SELECT * FROM instagram_publish' + where + ' AND digest=?',
                                 (*owner, digest)).fetchone()
                if row:
                    return web.json_response(summary(row), headers=headers)
                pending = db.execute('SELECT count(*) FROM instagram_publish' + where
                                     + " AND status IN ('queued','preparing','publishing')", owner).fetchone()[0]
                if pending >= 100:
                    return web.json_response({'error': {'code': 4}}, status=429, headers=headers)
                if not now <= at <= now + 30 * 86400:
                    return web.json_response({'error': {'reason': 'schedule_time'}}, status=422, headers=headers)
                job = uuid4().hex
                db.execute('INSERT INTO instagram_publish (id,business,account,config,digest,at,kind,content,next_check) '
                           'VALUES (?,?,?,?,?,?,?,?,?)', (job, *owner, digest, at, kind, details,
                                                          max(now, at - 180)))
                row = db.execute('SELECT * FROM instagram_publish WHERE id=?', (job,)).fetchone()
                return web.json_response(summary(row), headers=headers)
        except (KeyError, TypeError, ValueError):
            raise web.HTTPBadRequest() from None

    async def process(http, job, token):
        async def api(method, path, **values):
            status, payload = await request_meta(http, token, method, path, values=values)
            if status >= 300 or payload.get('error'):
                raise ProviderError(status, (payload.get('error') or {}).get('code'))
            return payload

        def new_container(result):
            value = str(result.get('id') or '')
            if not NODE.fullmatch(value):
                raise ValueError
            return value

        now = int(time.time())
        if job['status'] == 'publishing':
            if not token:
                finish(job, 'uncertain', 'connection')
                return
            result = await api('GET', job['container'], fields='status_code')
            if result.get('status_code') == 'PUBLISHED':
                finish(job, 'published')
            elif now > job['next_check'] + 120:
                finish(job, 'uncertain', 'check_instagram')
            return
        if not token:
            finish(job, 'failed', 'connection')
            return
        if now > job['at'] + 3600:
            finish(job, 'failed', 'time_elapsed')
            return
        account, kind = job['account'], job['kind']
        state = json.loads(job['content'])
        parts = state['media']
        if not job['container']:
            if kind == 'carousel':
                children = state.setdefault('children', [])
                if len(children) < len(parts):
                    item = parts[len(children)]
                    video = item['kind'] == 'video'
                    values = {'video_url': item['url'], 'media_type': 'VIDEO'} if video else {'image_url': item['url']}
                    children.append(new_container(await api('POST', f'{account}/media', is_carousel_item='true', **values)))
                    update(job, status='preparing', content=json.dumps(state), next_check=now)
                    return
                index = state.get('verified', 0)
                if index < len(children):
                    phase = (await api('GET', children[index], fields='status_code')).get('status_code')
                    if phase in ('ERROR', 'EXPIRED'):
                        finish(job, 'failed', 'media')
                        return
                    if phase == 'FINISHED':
                        state['verified'] = index + 1
                    update(job, status='preparing', content=json.dumps(state),
                           next_check=now if phase == 'FINISHED' else now + 15)
                    return
                values = {'media_type': 'CAROUSEL', 'children': ','.join(children), 'caption': state['caption']}
            else:
                url_field = 'image_url' if parts[0]['kind'] == 'photo' else 'video_url'
                values = {url_field: parts[0]['url']}
                if kind.startswith('story-'):
                    values['media_type'] = 'STORIES'
                else:
                    values['caption'] = state['caption']
                    if kind == 'reel':
                        values['media_type'] = 'REELS'
            container = new_container(await api('POST', f'{account}/media', **values))
            update(job, status='preparing', container=container, next_check=min(job['at'], now + 10))
            return
        phase = (await api('GET', job['container'], fields='status_code')).get('status_code')
        if phase in ('ERROR', 'EXPIRED'):
            finish(job, 'failed', 'media')
            return
        if phase != 'FINISHED' or now < job['at']:
            update(job, next_check=(max(now, job['at']) if phase == 'FINISHED' else now + 15))
            return
        if not update(job, status='publishing', next_check=now + 20):
            return
        publishing = {**dict(job), 'status': 'publishing'}
        try:
            result = await api('POST', f'{account}/media_publish', creation_id=job['container'])
            finish(publishing, 'published', post_id=new_container(result))
        except ProviderError as error:
            if not error.retryable:
                finish(publishing, 'failed', 'connection' if error.code == 190 else 'meta_rejected')
        except (ClientError, TimeoutError, ValueError):
            pass  # The provider might have published. The worker reconciles container status.

    async def worker():
        async with ClientSession(timeout=ClientTimeout(total=15)) as http:
            while True:
                now = int(time.time())
                try:
                    with closing(connect()) as db, db:
                        db.execute('DELETE FROM instagram_publish WHERE finished_at<?', (now - 30 * 86400,))
                        jobs = db.execute('''SELECT * FROM instagram_publish
                            WHERE config=? AND status IN ('queued','preparing','publishing') AND next_check<=?
                            ORDER BY next_check LIMIT 12''', (config_id, now)).fetchall()
                    for job in jobs:
                        with closing(connect()) as db:
                            grant = db.execute('''SELECT token FROM instagram_session
                                WHERE business=? AND account=? AND config_id=? ORDER BY rowid DESC LIMIT 1''',
                                (job['business'], job['account'], config_id)).fetchone()
                        try:
                            await process(http, job, grant['token'] if grant else None)
                        except (ClientError, TimeoutError, ProviderError, ValueError) as error:
                            if job['status'] == 'publishing':
                                if now > job['next_check'] + 120:
                                    finish(job, 'uncertain', 'check_instagram')
                            elif isinstance(error, ProviderError) and not error.retryable:
                                finish(job, 'failed', 'connection' if error.code == 190 else 'meta_rejected')
                            elif now > job['at'] + 3600:
                                finish(job, 'failed', 'time_elapsed')
                            else:
                                update(job, next_check=now + 30)
                except Exception:
                    LOG.exception('Instagram publishing worker error')
                await asyncio.sleep(5)

    async def lifecycle(_app):
        task = asyncio.create_task(worker())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    app.router.add_post('/instagram/schedule', schedule)
    app.cleanup_ctx.append(lifecycle)
