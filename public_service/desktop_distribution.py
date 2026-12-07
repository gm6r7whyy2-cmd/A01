"""Publisher campaigns and opt-in desktop installation counts."""
import hashlib
import hmac
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from aiohttp import web

PLATFORMS = ('windows', 'macos', 'linux')
VERSION = re.compile(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}')
KEY = re.compile(r'[a-f0-9]{64}')
ROOT = Path(__file__).resolve().parent
NO_CACHE = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff'}


def version(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError
    return tuple(map(int, value.split('.')))


def campaign(data):
    kind, title, text = data['kind'], data['title'].strip(), data['text'].strip()
    platform, minimum, maximum = data.get('platform', ''), data.get('min_version', ''), data.get('max_version', '')
    start, end = (datetime.fromisoformat(data[key]) for key in ('starts_at', 'ends_at'))
    link = data.get('url', '').strip()
    if link:
        address = urlsplit(link)
        if (len(link) > 2048 or any(c.isspace() or c == '\\' for c in link) or address.scheme != 'https'
                or not address.hostname or address.username is not None or address.password is not None):
            raise ValueError
    if (kind not in ('message', 'ad') or not 1 <= len(title) <= 90 or not 1 <= len(text) <= 280
            or platform not in ('', *PLATFORMS) or end.utcoffset() is None or start.utcoffset() is None
            or not 0 < (end - start).total_seconds() <= 180 * 86400):
        raise ValueError
    if minimum:
        version(minimum)
    if maximum:
        version(maximum)
    if minimum and maximum and version(minimum) > version(maximum):
        raise ValueError
    return (kind, title, text, link, platform, minimum, maximum, int(start.timestamp()), int(end.timestamp()),
            int(data.get('enabled', True) is True))


def mount(app):
    secret = os.getenv('A01_ADMIN_TOKEN', '')
    origin = os.getenv('A01_PUBLIC_ORIGIN', '')
    enabled = len(secret) >= 32 and urlsplit(origin).scheme == 'https'
    buckets = {}

    def connect():
        path = Path(os.getenv('A01_STATE_DIR', '/var/lib/a01')) / 'desktop.sqlite3'
        path.touch(mode=0o600, exist_ok=True)
        db = sqlite3.connect(path)
        db.row_factory = sqlite3.Row
        return db

    if enabled:
        with closing(connect()) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS campaigns (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL,
                url TEXT NOT NULL, platform TEXT NOT NULL, min_version TEXT NOT NULL, max_version TEXT NOT NULL,
                starts_at INTEGER NOT NULL, ends_at INTEGER NOT NULL, enabled INTEGER NOT NULL
            )''')
            db.execute('''CREATE TABLE IF NOT EXISTS installations (
                id TEXT PRIMARY KEY, platform TEXT NOT NULL, version TEXT NOT NULL,
                first_seen INTEGER NOT NULL, last_seen INTEGER NOT NULL
            )''')
            db.execute('CREATE INDEX IF NOT EXISTS installations_last_seen ON installations(last_seen)')

    def json_response(data, status=200):
        return web.json_response(data, status=status, headers=NO_CACHE)

    def authenticate(request):
        if not enabled:
            raise web.HTTPNotFound()
        token = request.headers.get('Authorization', '').removeprefix('Bearer ')
        if len(token) > 256 or not hmac.compare_digest(secret.encode(), token.encode()):
            raise web.HTTPUnauthorized()

    async def admin_file(request):
        if not enabled:
            raise web.HTTPNotFound()
        path = ROOT / ('desktop_admin.js' if request.path.endswith('.js') else 'desktop_admin.html')
        return web.FileResponse(path, headers=NO_CACHE | {
            'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'unsafe-inline'; "
                                       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
            'X-Frame-Options': 'DENY',
        })

    async def active(request):
        if not enabled:
            raise web.HTTPServiceUnavailable()
        platform = request.query.get('platform', '')
        try:
            current = version(request.query.get('version'))
            if platform not in PLATFORMS:
                raise ValueError
        except ValueError:
            raise web.HTTPBadRequest() from None
        now = int(time.time())
        with closing(connect()) as db:
            rows = db.execute('SELECT * FROM campaigns WHERE enabled=1 AND starts_at<=? AND ends_at>? '
                              'AND platform IN (?, ?) ORDER BY starts_at DESC LIMIT 120',
                              (now, now, platform, ''))
            ruled = (row for row in rows if
                     (not row['min_version'] or version(row['min_version']) <= current) and
                     (not row['max_version'] or version(row['max_version']) >= current))
            items = [{key: row[key] for key in ('id', 'kind', 'title', 'text', 'url', 'ends_at')} for row in ruled]
        for item in items:
            item['ends'] = item.pop('ends_at')
        return json_response({'items': items[:12]})

    async def installation(request):
        if not enabled:
            raise web.HTTPServiceUnavailable()
        now = int(time.time())
        minute = now // 60
        if buckets.get(None) != minute:
            buckets.clear()
            buckets[None] = minute
        peer = request.remote or ''
        if peer in ('127.0.0.1', '::1'):
            peer = request.headers.get('X-Real-IP', peer)[:80]
        calls = buckets.get(peer, 0)
        if calls >= 30 or len(buckets) >= 20000:
            raise web.HTTPTooManyRequests()
        buckets[peer] = calls + 1
        try:
            data = await request.json()
            key = data['key']
            if not isinstance(key, str) or not KEY.fullmatch(key):
                raise ValueError
            digest = hashlib.sha256(key.encode()).hexdigest()
            delete = data.get('withdraw') is True
            if not delete:
                platform = data['platform']
                client_version = data['version']
                if platform not in PLATFORMS:
                    raise ValueError
                version(client_version)
        except (AttributeError, TypeError, ValueError, KeyError):
            raise web.HTTPBadRequest() from None
        with closing(connect()) as db, db:
            if delete:
                db.execute('DELETE FROM installations WHERE id=?', (digest,))
            else:
                db.execute('''INSERT INTO installations VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET last_seen=excluded.last_seen, platform=excluded.platform,
                    version=excluded.version''', (digest, platform, client_version, now, now))
        return json_response({'ok': True})

    async def manage(request):
        authenticate(request)
        if request.method == 'GET':
            with closing(connect()) as db:
                rows = db.execute('SELECT * FROM campaigns ORDER BY starts_at DESC LIMIT 250').fetchall()
            items = [dict(row) for row in rows]
            for item in items:
                for key in ('starts_at', 'ends_at'):
                    item[key] = datetime.fromtimestamp(item[key], timezone.utc).isoformat()
            return json_response({'items': items})
        try:
            data = await request.json()
            key = data.get('id')
            if key and not re.fullmatch(r'[a-f0-9]{32}', key):
                raise ValueError
            with closing(connect()) as db, db:
                if key and not db.execute('SELECT 1 FROM campaigns WHERE id=?', (key,)).fetchone():
                    raise web.HTTPNotFound()
                if data.get('operation') == 'remove':
                    db.execute('DELETE FROM campaigns WHERE id=?', (key,))
                    return json_response({'id': key})
                key = key or uuid4().hex
                db.execute('INSERT OR REPLACE INTO campaigns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                           (key, *campaign(data)))
            return json_response({'id': key})
        except (KeyError, TypeError, ValueError, AttributeError):
            return json_response({'error': 'Matn, HTTPS manzil, vaqt va versiya chegaralarini tekshiring.'}, status=422)

    async def analytics(request):
        authenticate(request)
        now = int(time.time())
        with closing(connect()) as db, db:
            db.execute('DELETE FROM installations WHERE last_seen<?', (now - 120 * 86400,))
            totals = db.execute('''SELECT count(*) AS retained, count(CASE WHEN last_seen>=? THEN 1 END) AS active_day,
                count(CASE WHEN last_seen>=? THEN 1 END) AS active_month FROM installations''',
                (now - 86400, now - 30 * 86400)).fetchone()
            breakdown = db.execute('SELECT platform,version,count(*) AS total FROM installations WHERE last_seen>=? '
                                   'GROUP BY platform,version ORDER BY total DESC LIMIT 40',
                                   (now - 30 * 86400,)).fetchall()
        return json_response({'totals': dict(totals), 'versions': [dict(row) for row in breakdown]})

    app.add_routes([web.get('/admin', admin_file), web.get('/admin/desktop_admin.js', admin_file),
                    web.get('/desktop/campaigns', active), web.post('/desktop/installation', installation),
                    web.get('/admin/api/campaigns', manage), web.post('/admin/api/campaigns', manage),
                    web.get('/admin/api/analytics', analytics)])
