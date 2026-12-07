"""Transient Instagram Login broker for A01. Run one worker behind HTTPS."""
import base64
import hashlib
import os
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, web

SCOPES = ','.join(('instagram_business_basic', 'instagram_business_manage_comments',
                   'instagram_business_content_publish', 'instagram_business_manage_insights'))
COOKIE = '__Host-a01-login'


def proof(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')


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


def create_app():
    app = web.Application(client_max_size=4096)
    sessions = {}
    origin = os.getenv('A01_PUBLIC_ORIGIN', '').rstrip('/')
    client_id = os.getenv('INSTAGRAM_APP_ID', '')
    secret = os.getenv('INSTAGRAM_APP_SECRET', '')
    parsed = urlsplit(origin)
    configured = bool(parsed.scheme == 'https' and parsed.hostname and not parsed.path and
                      not parsed.username and not parsed.query and not parsed.fragment and client_id.isdigit() and secret)
    redirect = origin + '/instagram/callback'
    headers = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff'}

    async def health(request):
        return web.json_response({'ok': True, 'instagram_login': configured}, headers=headers)

    async def start(request):
        if not configured:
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
        sessions[state] = dict(port=port, challenge=challenge, expires=now + 300)
        login_options = {'force_authentication': '1'} if request.query.get('switch_account') == '1' else {}
        query = urlencode(dict(client_id=client_id, redirect_uri=redirect, response_type='code',
                               scope=SCOPES, state=state, enable_fb_login='0', **login_options))
        result = web.HTTPFound('https://www.instagram.com/oauth/authorize?' + query, headers=headers)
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
            token = await exchange(row['code'], client_id, secret, redirect)
        except (ClientError, TimeoutError, KeyError, IndexError, TypeError, ValueError):
            raise web.HTTPBadGateway(text='Meta ulanishni tasdiqlamadi. Qayta urinib ko‘ring.') from None
        return web.json_response(token, headers=headers)

    app.add_routes([web.get('/health', health), web.get('/instagram/start', start),
                    web.get('/instagram/callback', callback), web.post('/instagram/redeem', redeem)])
    return app


if __name__ == '__main__':
    web.run_app(create_app(), host='0.0.0.0', port=8080, access_log=None)
