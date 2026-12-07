"""Receive the browser callback on this desktop and redeem a single-use ticket."""
import asyncio
import base64
import hashlib
import os
import secrets
import webbrowser
from urllib.parse import urlencode

import aiohttp
from aiohttp import web


def service_origin():
    return os.environ.get('A01_PUBLIC_ORIGIN', 'https://connect.a01.uz').rstrip('/')


async def login(*, switch_account=False):
    origin = service_origin()
    if not origin.startswith('https://'):
        raise ValueError('Instagram ulanishi uchun HTTPS manzil kerak.')
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    future = asyncio.get_running_loop().create_future()

    async def finish(request):
        if request.query.get('challenge') != challenge or future.done():
            raise web.HTTPBadRequest()
        future.set_result(request.query.get('ticket'))
        return web.Response(text='A01 oynasiga qayting. Hisob holati o‘sha yerda ko‘rinadi.',
                            headers={'Cache-Control':'no-store', 'Referrer-Policy':'no-referrer'})

    app = web.Application()
    app.router.add_get('/finish', finish)
    runner = web.AppRunner(app, access_log=None)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as client:
        try:
            async with client.get(origin + '/health', allow_redirects=False) as response:
                response.raise_for_status()
                availability = await response.json()
                if not (availability.get('unified_login') or availability.get('instagram_login')):
                    raise ValueError('A01’da Instagram orqali ulanish hali yoqilmagan.')
            await runner.setup()
            await web.TCPSite(runner, '127.0.0.1', 0).start()
            port = runner.addresses[0][1]
            query = {'port': port, 'challenge': challenge}
            if availability.get('unified_login'):
                query['provider'] = 'unified'
            if switch_account:
                query['switch_account'] = '1'
            url = origin + '/instagram/start?' + urlencode(query)
            if not await asyncio.to_thread(webbrowser.open, url):
                raise ValueError('Standart brauzerni ochib bo‘lmadi.')
            ticket = await asyncio.wait_for(future, 300)
            if not ticket:
                raise ValueError('Instagram ulanishi bekor qilindi.')
            async with client.post(origin + '/instagram/redeem', json={'ticket':ticket,'verifier':verifier},
                                   allow_redirects=False) as response:
                if response.status == 422:
                    raise ValueError('Meta oynasida A01 uchun bitta professional Instagram hisobini tanlang.')
                response.raise_for_status()
                return await response.json()
        except TimeoutError:
            raise ValueError('Ulanish vaqti tugadi. Tugmani qayta bosib, Instagram’da ruxsat bering.') from None
        except (aiohttp.ClientError, OSError):
            raise ValueError('Instagram bilan ulanish yakunlanmadi. Internetni tekshirib, qayta urinib ko‘ring.') from None
        finally:
            await runner.cleanup()
