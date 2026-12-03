"""Exercise the PWA and one-time pairing without real accounts or a public relay."""
import asyncio
import os
import tempfile
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

from aiohttp import web
from playwright.async_api import async_playwright


async def verify(engine, name, viewport):
    from personal_agent.mobile_link import app_for

    ticket = 'synthetic-test-ticket'
    runner = web.AppRunner(app_for('synthetic-test-session', {ticket: time.monotonic() + 60}))
    await runner.setup()
    browser = await engine.launch()
    context = await browser.new_context(viewport=viewport, device_scale_factor=2)
    try:
        site = web.TCPSite(runner, '127.0.0.1', 0)
        await site.start()
        origin = f'http://127.0.0.1:{runner.addresses[0][1]}'
        page = await context.new_page()
        assert (await context.request.post(origin + '/phone/status', data={})).status == 401
        response = await context.request.get(origin + '/phone.webmanifest')
        assert response.ok and 'manifest+json' in response.headers['content-type']
        manifest = await response.json()
        assert manifest['start_url'] == '/pair' and manifest['display'] == 'standalone'
        for item in manifest['icons']:
            icon = await context.request.get(origin + item['src'])
            assert icon.ok and icon.headers['content-type'] == 'image/png'
        await page.goto(origin + '/pair')
        await page.get_by_role('heading', name='Telefonni ulang').wait_for()
        await page.get_by_role('button', name='Bosh ekranga qo‘shish').click()
        await page.locator('#install-guide').wait_for()
        await page.goto(origin + '/pair#' + ticket)
        await page.get_by_text('Kompyuterga ulandi').wait_for()
        assert await page.get_by_label('Suhbat muhiti').locator('option:checked').text_content() == 'A01'
        assert page.url == origin + '/pair'
        assert (await context.request.post(origin + '/phone/link', data={'ticket': ticket})).status == 401
        await page.get_by_label('Xabaringiz').fill('Bugungi rejani tuzish uchun nimadan boshlayman?')
        await page.get_by_role('button', name='Yuborish').click()
        await page.get_by_text('Bugungi uchta muhim ishni yozib oling.').wait_for()
        await page.get_by_role('button', name='Xotira').click()
        await page.get_by_label('Qidiruv so‘zi').fill('uchrashuv')
        await page.get_by_role('button', name='Suhbat').click()
        assert await page.get_by_label('Xabaringiz').input_value() == 'Bugungi rejani tuzish uchun nimadan boshlayman?'
        assert await page.locator('body').evaluate('(body) => body.scrollWidth <= innerWidth')
        await page.wait_for_function('navigator.serviceWorker.controller !== null')
        keys = await page.evaluate("""async () => {
          const cache = await caches.open('a01-phone-v1');
          return (await cache.keys()).map(entry => new URL(entry.url).pathname);
        }""")
        assert '/pair' in keys and not any(key.startswith('/phone/') for key in keys)
        out = os.environ.get('AGENTOS_PHONE_SCREENSHOT')
        if out and name == 'chromium':
            await page.screenshot(path=Path(out), full_page=True)
        await context.set_offline(True)
        await page.reload()
        await page.get_by_role('heading', name='A01').wait_for()
        await page.get_by_text('Kompyuterga ulanib bo‘lmadi', exact=False).wait_for()
        print(name + ': pairing, install UI, layout, reply, offline shell and private cache boundary OK')
    finally:
        await context.close()
        await browser.close()
        await runner.cleanup()


async def main():
    with tempfile.TemporaryDirectory() as directory:
        os.environ['HPA_HOME'] = directory
        with patch('personal_agent.projects.all_projects', return_value=[]), patch(
            'personal_agent.hermes_tasks.run_task',
            new=AsyncMock(return_value={'ok': True, 'text': 'Bugungi uchta muhim ishni yozib oling.'}),
        ):
            async with async_playwright() as playwright:
                await verify(playwright.chromium, 'chromium', {'width':390, 'height':800})
                if os.environ.get('AGENTOS_TEST_WEBKIT') == '1':
                    await verify(playwright.webkit, 'webkit', {'width':320, 'height':690})


if __name__ == '__main__':
    asyncio.run(main())
