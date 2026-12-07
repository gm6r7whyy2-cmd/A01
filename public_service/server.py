"""Transient Instagram Login broker for A01. Run one worker behind HTTPS."""
import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, web

SCOPES = ','.join(('instagram_business_basic', 'instagram_business_manage_comments',
                   'instagram_business_content_publish', 'instagram_business_manage_insights'))
COOKIE = '__Host-a01-login'
GRAPH = 'https://graph.facebook.com/v27.0'
GRAPH_NODE = re.compile(r'[0-9]{1,32}(?:/(?:media|media_publish|comments|replies|insights))?')
GRAPH_PARAMETERS = {
    'GET': {'fields', 'limit', 'after', 'metric', 'period', 'metric_type'},
    'POST': {'caption', 'image_url', 'video_url', 'media_type', 'is_carousel_item', 'children', 'alt_text',
             'share_to_feed', 'creation_id', 'message', 'hide', 'comment_enabled'},
    'DELETE': set(),
}
GRAPH_FIELDS = {'id', 'username', 'followers_count', 'follows_count', 'media_count', 'caption', 'media_type',
                'media_product_type', 'timestamp', 'like_count', 'comments_count', 'permalink', 'text', 'from',
                'hidden', 'status_code'}
THREAD_ID = re.compile(r'[A-Za-z0-9_=-]{1,500}')


async def meta_request(http, secret, token, method, path, *, values=None, json_data=None):
    values = values or {}
    proof = {'appsecret_proof': app_proof(secret, token)}
    async with http.request(method, f'{GRAPH}/{path}', headers={'Authorization': 'Bearer ' + token},
                            data=values if method == 'POST' and json_data is None else None, json=json_data,
                            params=proof | (values if method == 'GET' else {}),
                            allow_redirects=False) as response:
        return response.status, await response.json(content_type=None)


def graph_page(payload, items):
    paging = payload.get('paging') or {}
    return {'items': items,
            'next': (paging.get('cursors') or {}).get('after') if paging.get('next') else None}


def participants(payload, account):
    people = (payload.get('participants') or {}).get('data') or []
    if len(people) != 2 or not any(str(person.get('id')) == account for person in people):
        return None
    return next(person for person in people if str(person.get('id')) != account)


def dm_error(status, payload):
    error = payload.get('error') or {}
    code = error.get('code')
    reason = None
    if error.get('error_subcode') in (2018278, 2534022):
        reason = 'instagram_messages_window'
    elif code in (10, 100, 200, 294) or status == 403:
        reason = 'instagram_messages_access'
    return {'error': {'code': code, 'reason': reason}}


class AccountSelectionError(ValueError):
    pass


def proof(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')


def app_proof(secret, token):
    return hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest()


async def exchange(code, client_id, secret, redirect):
    async with ClientSession(timeout=ClientTimeout(total=20)) as http:
        async with http.post('https://api.instagram.com/oauth/access_token', data={
                'client_id': client_id, 'client_secret': secret, 'redirect_uri': redirect,
                'grant_type': 'authorization_code', 'code': code}, allow_redirects=False) as response:
            response.raise_for_status()
            payload = await response.json(content_type=None)
            short = (payload['data'][0] if 'data' in payload else payload)['access_token']
        async with http.get('https://graph.instagram.com/access_token', params={
                'grant_type': 'ig_exchange_token', 'client_secret': secret, 'access_token': short},
                allow_redirects=False) as response:
            response.raise_for_status()
            token = await response.json(content_type=None)
            return {'access_token': token['access_token'], 'expires_in': int(token['expires_in'])}


async def unified_exchange(code, client_id, secret, redirect):
    async with ClientSession(timeout=ClientTimeout(total=20)) as http:
        async with http.get(GRAPH + '/oauth/access_token', params={
                'client_id': client_id, 'client_secret': secret, 'code': code, 'redirect_uri': redirect},
                allow_redirects=False) as response:
            response.raise_for_status()
            token = (await response.json())['access_token']
        headers = {'Authorization': 'Bearer ' + token}
        signature = app_proof(secret, token)
        async with http.get(GRAPH + '/me', params={'fields': 'client_business_id', 'appsecret_proof': signature},
                            headers=headers, allow_redirects=False) as response:
            response.raise_for_status()
            business = (await response.json())['client_business_id']
        async with http.get(GRAPH + '/me/assigned_instagram_accounts',
                            params={'fields': 'id,username', 'limit': '2', 'appsecret_proof': signature},
                            headers=headers, allow_redirects=False) as response:
            response.raise_for_status()
            accounts = (await response.json())['data']
        if len(accounts) != 1:
            raise AccountSelectionError('Meta oynasida A01 uchun bitta professional Instagram hisobini tanlang.')
        return token, str(business), str(accounts[0]['id'])


def connection_db():
    path = Path(os.environ.get('A01_STATE_DIR', '/var/lib/a01')) / 'instagram.sqlite3'
    path.touch(mode=0o600, exist_ok=True)
    return sqlite3.connect(path)


def session_key(value):
    return hashlib.sha256(value.encode()).hexdigest()


def create_app():
    app = web.Application(client_max_size=24576)
    sessions = {}
    origin = os.getenv('A01_PUBLIC_ORIGIN', '').rstrip('/')
    client_id = os.getenv('INSTAGRAM_APP_ID', '')
    secret = os.getenv('INSTAGRAM_APP_SECRET', '')
    unified_id = os.getenv('META_APP_ID', '')
    unified_secret = os.getenv('META_APP_SECRET', '')
    config_id = os.getenv('META_INSTAGRAM_CONFIG_ID', '')
    parsed = urlsplit(origin)
    secure_origin = parsed.scheme == 'https' and parsed.hostname and not parsed.path and (
        not parsed.username and not parsed.query and not parsed.fragment)
    configured = bool(secure_origin and client_id.isdigit() and secret)
    unified = bool(secure_origin and unified_id.isdigit() and unified_secret and config_id.isdigit())
    if unified:
        with closing(connection_db()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS instagram_session (id TEXT PRIMARY KEY, token TEXT NOT NULL, '
                       'business TEXT NOT NULL, account TEXT NOT NULL, config_id TEXT NOT NULL)')
    redirect = origin + '/instagram/callback'
    headers = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff'}

    async def health(request):
        return web.json_response({'ok': True, 'instagram_login': configured, 'unified_login': unified}, headers=headers)

    async def start(request):
        use_unified = request.query.get('provider') == 'unified'
        if not (unified if use_unified else configured):
            raise web.HTTPServiceUnavailable(text='Instagram Login hali faollashtirilmagan.')
        now = time.monotonic()
        for key in list(sessions):
            if sessions[key]['expires'] <= now:
                del sessions[key]
        if len(sessions) >= 1024:
            raise web.HTTPTooManyRequests()
        port = request.query.get('port', '')
        challenge = request.query.get('challenge', '')
        if not re.fullmatch(r'[0-9]{4,5}', port) or not 1024 <= int(port) <= 65535 or not re.fullmatch(r'[\w-]{43}', challenge, re.ASCII):
            raise web.HTTPBadRequest()
        state = secrets.token_urlsafe(32)
        sessions[state] = dict(port=port, challenge=challenge, expires=now + 300, unified=use_unified)
        if use_unified:
            url = 'https://www.facebook.com/dialog/oauth?' + urlencode(dict(
                client_id=unified_id, config_id=config_id, redirect_uri=redirect, response_type='code',
                display='popup', override_default_response_type='true', prompt='login', state=state))
        else:
            login_options = {'force_authentication': '1'} if request.query.get('switch_account') == '1' else {}
            url = 'https://www.instagram.com/oauth/authorize?' + urlencode(dict(
                client_id=client_id, redirect_uri=redirect, response_type='code',
                scope=SCOPES, state=state, enable_fb_login='0', **login_options))
        result = web.HTTPFound(url, headers=headers)
        result.set_cookie(COOKIE, state, max_age=300, secure=True, httponly=True, samesite='Lax', path='/')
        raise result

    async def callback(request):
        state = request.query.get('state', '')
        row = sessions.get(state)
        if not row or row['expires'] <= time.monotonic() or not secrets.compare_digest(request.cookies.get(COOKIE, ''), state):
            raise web.HTTPBadRequest(text='Kirish muddati tugagan. A01 orqali qayta boshlang.')
        del sessions[state]
        ticket = secrets.token_urlsafe(32)
        if code := request.query.get('code'):
            sessions[ticket] = dict(row, code=code, expires=time.monotonic() + 60)
        query = {'ticket': ticket} if code else {'cancelled': '1'}
        target = 'http://127.0.0.1:' + row['port'] + '/finish?' + urlencode(dict(query, challenge=row['challenge']))
        result = web.HTTPFound(target, headers=headers)
        result.del_cookie(COOKIE, path='/', secure=True, httponly=True)
        raise result

    async def redeem(request):
        try:
            data = await request.json()
            ticket, verifier = data['ticket'], data['verifier']
            if not isinstance(ticket, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', verifier):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise web.HTTPBadRequest() from None
        row = sessions.get(ticket)
        if (not row or 'code' not in row or row['expires'] <= time.monotonic()
                or not secrets.compare_digest(proof(verifier), row['challenge'])):
            raise web.HTTPForbidden()
        del sessions[ticket]
        try:
            if row['unified']:
                try:
                    token, business, account = await unified_exchange(row['code'], unified_id, unified_secret, redirect)
                except AccountSelectionError as exc:
                    return web.json_response({'error': str(exc)}, status=422, headers=headers)
                sid = secrets.token_urlsafe(32)
                with closing(connection_db()) as db, db:
                    db.execute('INSERT INTO instagram_session VALUES (?, ?, ?, ?, ?)',
                               (session_key(sid), token, business, account, config_id))
                token = {'login': 'unified', 'session': sid, 'account': account}
            else:
                token = await exchange(row['code'], client_id, secret, redirect)
        except (ClientError, TimeoutError, KeyError, IndexError, TypeError, ValueError, sqlite3.Error):
            raise web.HTTPBadGateway(text='Meta ulanishni tasdiqlamadi. Qayta urinib ko‘ring.') from None
        return web.json_response(token, headers=headers)

    def get_session(request):
        key = request.headers.get('Authorization', '').removeprefix('Bearer ')
        if not unified or not re.fullmatch(r'[A-Za-z0-9_-]{43}', key):
            return None
        with closing(connection_db()) as db:
            row = db.execute('SELECT token, account, business FROM instagram_session WHERE id=? AND config_id=?',
                             (session_key(key), config_id)).fetchone()
        return (key, row) if row else None

    async def forget(request):
        session = get_session(request)
        if session:
            key, (_, account, business) = session
            with closing(connection_db()) as db, db:
                db.execute('DELETE FROM instagram_session WHERE id=?', (session_key(key),))
                owner = (account, business, config_id)
                if not db.execute('SELECT 1 FROM instagram_session WHERE account=? AND business=? AND config_id=?',
                                  owner).fetchone():
                    db.execute('DELETE FROM instagram_publish WHERE account=? AND business=? AND config=?', owner)
        return web.json_response({'ok': True}, headers=headers)

    async def graph(request):
        session = get_session(request)
        if not session:
            return web.json_response({'error': {'code': 190}}, status=401, headers=headers)
        _, (token, account, _) = session
        try:
            call = await request.json()
            method, path, params = call['method'], call['path'], call['values']
            if (method not in GRAPH_PARAMETERS or not GRAPH_NODE.fullmatch(path)
                    or not isinstance(params, dict) or params.keys() - GRAPH_PARAMETERS[method]
                    or not all(isinstance(value, (str, int)) for value in params.values())
                    or ('fields' in params and set(str(params['fields']).split(',')) - GRAPH_FIELDS)):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise web.HTTPBadRequest() from None
        async with ClientSession(timeout=ClientTimeout(total=18)) as http:
            graph_headers = {'Authorization': 'Bearer ' + token}
            try:
                # For media, containers and comments Meta enforces the granted asset permissions.
                if path.endswith(('/media', '/media_publish')) and path.split('/')[0] != account:
                    raise web.HTTPForbidden()
                proof = {'appsecret_proof': app_proof(unified_secret, token)}
                async with http.request(method, f'{GRAPH}/{path}', headers=graph_headers,
                                        data=params if method == 'POST' else None,
                                        params=proof | (params if method == 'GET' else {}),
                                        allow_redirects=False) as response:
                    payload = await response.json(content_type=None)
                    # Some Graph paging URLs embed the provider token.
                    if isinstance(payload, dict) and isinstance(payload.get('paging'), dict):
                        paging = payload['paging']
                        payload['paging'] = {'cursors': paging.get('cursors', {}), 'next': bool(paging.get('next'))}
                    if isinstance(payload, dict) and payload.get('error'):
                        payload = {'error': {'code': payload['error'].get('code')}}
                        if payload['error']['code'] == 190:
                            with closing(connection_db()) as db, db:
                                db.execute('DELETE FROM instagram_session WHERE id=?', (session_key(session[0]),))
                    return web.json_response(payload, status=response.status, headers=headers)
            except (ClientError, TimeoutError, ValueError):
                raise web.HTTPBadGateway() from None

    async def dm(request):
        session = get_session(request)
        if not session:
            return web.json_response({'error': {'code': 190}}, status=401, headers=headers)
        _, (token, account, _) = session
        try:
            call = await request.json()
            operation = call['operation']
            cursor = call.get('cursor')
            limit = call.get('limit', 10)
            if type(limit) is not int or not 1 <= limit <= 30 or (cursor is not None and (
                    not isinstance(cursor, str) or len(cursor) > 2048)):
                raise ValueError
            if operation not in ('inbox', 'messages', 'reply'):
                raise ValueError
            thread = call.get('thread', '')
            if operation != 'inbox' and not THREAD_ID.fullmatch(thread):
                raise ValueError
            text = call.get('text', '')
            if operation == 'reply' and (not isinstance(text, str) or not 1 <= len(text.strip()) <= 1000):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise web.HTTPBadRequest() from None

        def respond(payload, status=200):
            return web.json_response(payload, status=status, headers=headers)

        async with ClientSession(timeout=ClientTimeout(total=15)) as http:
            async def meta(method, path, **kwargs):
                return await meta_request(http, unified_secret, token, method, path, **kwargs)

            try:
                paging = {'limit': limit, **({'after': cursor} if cursor else {})}
                if operation == 'inbox':
                    status, payload = await meta('GET', f'{account}/conversations',
                        values={'platform': 'instagram', 'fields': 'id,updated_time,participants', **paging})
                    if status >= 300 or payload.get('error'):
                        return respond(dm_error(status, payload), status)
                    items = []
                    for row in payload.get('data', []):
                        if other := participants(row, account):
                            items.append({'id': row['id'], 'updated_at': row.get('updated_time'),
                                          'recipient_id': str(other['id']), 'username': other.get('username') or ''})
                    return respond(graph_page(payload, items))
                status, payload = await meta('GET', thread, values={'fields': 'id,participants'})
                if status >= 300 or payload.get('error'):
                    return respond(dm_error(status, payload), status)
                other = participants(payload, account)
                if not other:
                    raise web.HTTPForbidden()
                if operation == 'messages':
                    status, payload = await meta('GET', f'{thread}/messages',
                        values={'fields': 'id,created_time,from,to,message', **paging})
                    if status >= 300 or payload.get('error'):
                        return respond(dm_error(status, payload), status)
                    items = [{'id': row['id'], 'sent_at': row.get('created_time'), 'text': row.get('message') or '',
                              'from': (row.get('from') or {}).get('username'),
                              'outgoing': str((row.get('from') or {}).get('id')) == account}
                             for row in payload.get('data', [])]
                    return respond(graph_page(payload, items))
                if str(other['id']) != call.get('recipient'):
                    raise web.HTTPForbidden()
                status, payload = await meta('POST', f'{account}/messages',
                    json_data={'recipient': {'id': str(other['id'])}, 'message': {'text': text.strip()}})
                if status >= 300 or payload.get('error'):
                    return respond(dm_error(status, payload), status)
                if not payload.get('message_id'):
                    raise web.HTTPBadGateway()
                return respond({'message_id': payload['message_id']})
            except (ClientError, TimeoutError, ValueError, KeyError):
                raise web.HTTPBadGateway() from None

    app.add_routes([web.get('/health', health), web.get('/instagram/start', start),
                    web.get('/instagram/callback', callback), web.post('/instagram/redeem', redeem),
                    web.post('/instagram/graph', graph), web.post('/instagram/dm', dm),
                    web.post('/instagram/disconnect', forget)])
    if unified:
        if __package__:
            from .instagram_schedule import add_scheduling
        else:
            from instagram_schedule import add_scheduling

        async def scheduled_request(http, token, method, path, **kwargs):
            return await meta_request(http, unified_secret, token, method, path, **kwargs)

        add_scheduling(app, connection_db, get_session, scheduled_request, config_id, headers)
    if __package__:
        from .desktop_distribution import mount as mount_distribution
    else:
        from desktop_distribution import mount as mount_distribution
    mount_distribution(app)
    return app


if __name__ == '__main__':
    web.run_app(create_app(), host='0.0.0.0', port=8080, access_log=None)
