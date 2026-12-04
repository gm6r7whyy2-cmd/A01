"""Desktop account connectors, separated from live audio and shell access."""
import asyncio
import base64
import hashlib
import json
import os
import secrets
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import aiohttp
from aiohttp import web

from .setup_wizard import private_json, save_secret
from .voice_common import STATE

GOOGLE_SCOPES = {
    'sheets': 'https://www.googleapis.com/auth/spreadsheets',
    'gmail': 'https://www.googleapis.com/auth/gmail.readonly',
    'calendar': 'https://www.googleapis.com/auth/calendar.events.readonly',
}
GOOGLE_TOKEN = 'https://oauth2.googleapis.com/token'


async def request(url, *, key=None, data=None, params=None, service):
    headers = {'Authorization': 'Bearer ' + key} if key else {}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=18)) as session:
            async with session.request('POST' if data else 'GET', url, headers=headers, data=data,
                                       params=params, allow_redirects=False) as response:
                if response.status != 200:
                    raise ValueError(f'{service} so‘rovni rad etdi. Hisob ruxsati va kalitini tekshiring.')
                return await response.json()
    except (aiohttp.ClientError, TimeoutError):
        raise ValueError(f'{service} bilan aloqa o‘rnatilmadi.') from None


async def instagram(key=None):
    candidate = key or os.environ.get('INSTAGRAM_ACCESS_TOKEN')
    if not candidate:
        raise ValueError('Professional Instagram tokenini kiriting.')
    data = await request('https://graph.instagram.com/v25.0/me', key=candidate,
        params={'fields': 'user_id,username,followers_count,follows_count,media_count'}, service='Instagram')
    media = await request('https://graph.instagram.com/v25.0/me/media', key=candidate,
        params={'fields':'media_type,timestamp,like_count,comments_count,permalink','limit':5}, service='Instagram')
    data['recent_posts'] = media.get('data', [])
    if key:
        save_secret('INSTAGRAM_ACCESS_TOKEN', key)
    return data


def google_record():
    path = STATE / 'google-desktop.json'
    try:
        profile = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(profile, dict) and isinstance(profile.get('services'), list):
            return profile
    except (OSError, ValueError):
        pass
    return {}


async def google_connect(path, services, opened):
    if not services or any(name not in GOOGLE_SCOPES for name in services):
        raise ValueError('Ulanadigan Google xizmatini tanlang.')
    try:
        file = Path(path)
        if file.stat().st_size > 20000:
            raise ValueError
        client = json.loads(file.read_text(encoding='utf-8-sig'))['installed']
        client_id, client_secret = client['client_id'], client['client_secret']
        if not isinstance(client_id, str) or not client_id.endswith('.apps.googleusercontent.com') or not isinstance(client_secret, str) or not client_secret:
            raise ValueError
    except (ValueError, KeyError, TypeError, OSError):
        raise ValueError('Google Cloud’dan yuklangan Desktop app OAuth JSON faylini tanlang.') from None

    verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    completion = asyncio.get_running_loop().create_future()
    redirect_path = '/yordamchi/google'

    async def callback(incoming):
        if not secrets.compare_digest(incoming.query.get('state', ''), state):
            raise web.HTTPBadRequest(text='Invalid state')
        if not completion.done():
            completion.set_result(incoming.query.get('code'))
        return web.Response(text='A01 dasturiga qaytishingiz mumkin.', headers={'Cache-Control': 'no-store'})

    app = web.Application()
    app.router.add_get(redirect_path, callback)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        site = web.TCPSite(runner, '127.0.0.1', 0)
        await site.start()
        port = runner.addresses[0][1]
        redirect = f'http://127.0.0.1:{port}{redirect_path}'
        url = 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
            'client_id': client_id, 'redirect_uri': redirect, 'response_type': 'code',
            'scope': ' '.join(GOOGLE_SCOPES[service] for service in services), 'state': state,
            'code_challenge': challenge, 'code_challenge_method': 'S256', 'access_type': 'offline', 'prompt': 'consent'})
        opened(url)
        await asyncio.to_thread(webbrowser.open, url)
        code = await asyncio.wait_for(completion, 300)
        if not code:
            raise ValueError('Google ruxsati berilmadi.')
        token = await request(GOOGLE_TOKEN, data={'client_id': client_id, 'client_secret': client_secret,
            'code': code, 'redirect_uri': redirect, 'code_verifier': verifier,
            'grant_type':'authorization_code'}, service='Google')
        granted = [name for name in services if GOOGLE_SCOPES[name] in token.get('scope', '').split()]
        if not granted or not token.get('refresh_token'):
            raise ValueError('Google tanlangan xizmatga doimiy o‘qish ruxsatini bermadi.')
        private_json(STATE/'google-desktop.json', {'client_id':client_id, 'client_secret':client_secret,
            'refresh_token':token['refresh_token'], 'services':granted})
        return granted
    finally:
        await runner.cleanup()


async def google_key(service):
    profile = google_record()
    if service not in profile.get('services', []):
        raise ValueError('Avval Google hisobidan shu xizmatga ruxsat bering.')
    token = await request(GOOGLE_TOKEN, data={name:profile[name] for name in (
        'client_id', 'client_secret', 'refresh_token')} | {'grant_type':'refresh_token'}, service='Google')
    return token['access_token']


async def append_sheet(book, tab, rows):
    import re
    from urllib.parse import quote
    if not re.fullmatch(r'[A-Za-z0-9_-]+',book) or not tab.strip():
        raise ValueError('Google Sheets jadval va varaq nomini kiriting.')
    key = await google_key('sheets')
    cells = quote("'" + tab.replace("'","''") + "'!A:F", safe='')
    url = f'https://sheets.googleapis.com/v4/spreadsheets/{book}/values/{cells}:append'
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as client:
        async with client.post(url,params={'valueInputOption':'RAW','insertDataOption':'INSERT_ROWS'},
                headers={'Authorization':'Bearer '+key},json={'values':rows},allow_redirects=False) as response:
            if response.status != 200 or (await response.json()).get('updates',{}).get('updatedRows') != len(rows):
                raise ValueError('Google Sheets yozuvni tasdiqlamadi.')


async def google_read(service):
    if service not in ('gmail','calendar'):
        raise ValueError('O‘qish xizmati tanlanmagan.')
    key = await google_key(service)
    if service == 'calendar':
        data = await request('https://www.googleapis.com/calendar/v3/calendars/primary/events', key=key,
            params={'timeMin':datetime.now(timezone.utc).isoformat(), 'maxResults':5, 'singleEvents':'true',
                    'orderBy':'startTime'}, service='Google Calendar')
        return [{'title':e.get('summary', 'Nomsiz tadbir'), 'date':e.get('start', {}).get('dateTime', e.get('start', {}).get('date'))}
                for e in data.get('items', [])]
    base = 'https://gmail.googleapis.com/gmail/v1/users/me/messages'
    data = await request(base, key=key, params={'maxResults':5, 'labelIds':'INBOX'}, service='Gmail')
    messages = await asyncio.gather(*(request(f"{base}/{item['id']}", key=key, service='Gmail',
        params=[('format','metadata'),('metadataHeaders','From'),('metadataHeaders','Subject'),('metadataHeaders','Date')])
        for item in data.get('messages', [])))
    return [{h['name'].lower():h['value'] for h in item.get('payload', {}).get('headers', [])}
            for item in messages]
