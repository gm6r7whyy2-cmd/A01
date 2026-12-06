"""Verify the published A01 landing at desktop and phone sizes."""
import os
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


class SiteHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def verify(browser, url, width, height, device):
    page = browser.new_page(viewport={'width': width, 'height': height}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url, wait_until='networkidle')
    assert 'A01' in page.title()
    assert page.locator('h1').count() == 1
    assert page.get_by_role('heading', name='A01 qanday ishlaydi?', exact=True).is_visible()
    for image in page.locator('.hero-scene img').all():
        assert image.evaluate('(img) => img.complete && !!img.naturalWidth')
    assert not page.locator('.intro').evaluate("(intro) => intro.classList.contains('motion-active')")
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    assert page.locator('link[rel="icon"]').get_attribute('href') == './assets/mark.png'
    assert not page.locator('html').evaluate("(html) => html.classList.contains('scroll-ready')")
    news = page.get_by_role('region', name='A01 yangiliklari')
    assert news.get_by_text('Ovoz orqali kompyuterni boshqarish', exact=True).is_visible()
    assert news.get_by_text('Qarsak bilan jonli suhbat', exact=True).is_visible()
    assert news.get_by_text('Instagram studiyasi', exact=True).is_visible()
    assert news.get_by_text('Yangilangan sozlamalar', exact=True).is_visible()
    assert news.get_by_text('Telegram orqali ish stoli', exact=True).is_visible()
    release = news.get_by_role('link').get_attribute('href')
    owner_repo = 'https://github.com/xamidjonovk/A01'
    assert release.startswith(f'{owner_repo}/releases/tag/')
    tag = release.rsplit('/', 1)[-1]
    assert re.fullmatch(r'v\d+\.\d+\.\d+', tag)
    assert news.locator('.section-title p').inner_text().startswith(f'A01 {tag} Windows va macOS uchun.')
    dmg = f'{owner_repo}/releases/download/{tag}/A01-macOS.dmg'
    assert page.get_by_role('link', name='macOS Intel va Apple Silicon · DMG').get_attribute('href') == dmg
    first_download = page.locator('.hero .actions a').first
    windows = f'{owner_repo}/releases/download/{tag}/A01-Setup.exe'
    assert first_download.get_attribute('href') == windows
    assert page.locator('.nav-download').get_attribute('href') == windows
    assert page.get_by_role('link', name='Windows x64 · O‘rnatuvchi').get_attribute('href') == windows
    assert first_download.locator('.windows-mark').is_visible()
    download_bounds = first_download.bounding_box()
    assert download_bounds['y'] + download_bounds['height'] <= height
    assert page.get_by_role('link', name='macOS DMG', exact=True).get_attribute('href') == dmg

    out = os.getenv('A01_SITE_SCREENSHOTS')
    if out:
        directory = Path(out)
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=directory / f'{device}.png', full_page=True)

    page.get_by_role('tab', name='Xotira').click()
    assert page.get_by_role('tabpanel').get_by_role('heading', name='Javobni manbasi bilan oling.').is_visible()
    page.keyboard.press('ArrowRight')
    assert page.get_by_role('tab', name='Telegram').get_attribute('aria-selected') == 'true'
    page.keyboard.press('End')
    assert page.get_by_role('tabpanel').get_by_role('heading', name='Yangilikni manbasigacha kuzating.').is_visible()
    page.get_by_role('link', name='Barcha imkoniyatlar').click()
    expect(page).to_have_url(re.compile(r'#batafsil$'))
    topic_nav = page.get_by_role('navigation', name='Imkoniyatlar bo‘yicha')
    for link in topic_nav.get_by_role('link').all():
        target = link.get_attribute('href')
        assert target.startswith('#') and page.locator(target).count() == 1
    topic_nav.get_by_role('link', name='Dunyo va trendlar').click()
    expect(page).to_have_url(re.compile(r'#dunyo$'))
    world = page.locator('#dunyo')
    expect(world).to_have_js_property('open', True)
    expect(world.locator('summary')).to_be_in_viewport()
    world.locator('summary').press('Enter')
    expect(world).to_have_js_property('open', False)
    page.get_by_text('Ma’lumotlarim qayerda saqlanadi?').click()
    assert page.get_by_text('Profil, sessiyalar va bilimlar kompyuteringizdagi', exact=False).is_visible()
    assert page.get_by_role('link', name='Windows x64 · O‘rnatuvchi').get_attribute('href').endswith('A01-Setup.exe')
    assert not errors, errors
    page.close()


def verify_scroll(browser, url, width, height):
    page = browser.new_page(viewport={'width': width, 'height': height}, reduced_motion='no-preference')
    page.goto(url, wait_until='networkidle')
    expect(page.locator('html')).to_have_class('scroll-ready')
    expect(page.locator('.intro')).to_have_class('intro motion-active')
    assert page.locator('.hero-stage').evaluate("(el) => getComputedStyle(el).position") == 'sticky'
    initial_transform = page.locator('.scene-robot').evaluate("(el) => getComputedStyle(el).transform")
    out = os.getenv('A01_SITE_SCREENSHOTS')
    if out:
        page.screenshot(path=Path(out) / f'{width}-motion-start.png')
    page.evaluate("""() => {
        const intro = document.querySelector('.intro');
        const stage = intro.querySelector('.hero-stage');
        window.scrollTo({top: intro.offsetTop + (intro.offsetHeight - stage.offsetHeight) * .5, behavior: 'instant'});
    }""")
    page.wait_for_function("""() => {
        const value = Number(document.querySelector('.intro').style.getPropertyValue('--progress'));
        return value > .3 && value < .9;
    }""")
    assert page.locator('.scene-robot').evaluate("(el) => getComputedStyle(el).transform") != initial_transform
    assert page.locator('.scene-orbits').evaluate("(canvas) => canvas.width > 300")
    if out:
        page.screenshot(path=Path(out) / f'{width}-motion-scroll.png')
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    sections = [page.locator(selector) for selector in ('.showcase', '.phone-layout', '.downloads', '.faq')]
    shown = re.compile(r'\bshown\b')
    for section in sections:
        expect(section).not_to_have_class(shown)
    for section in sections:
        section.scroll_into_view_if_needed()
        expect(section).to_have_class(shown)
        expect(section).to_have_css('opacity', '1')
    page.close()


def verify_viewports(browser, url):
    for width, height, device in (
        (1440, 900, 'desktop'), (1024, 768, 'laptop'), (768, 1024, 'tablet'), (390, 844, 'mobile'),
    ):
        verify(browser, url, width, height, device)
    verify_scroll(browser, url, 1440, 900)
    verify_scroll(browser, url, 390, 844)
    verify(browser, url, 320, 680, 'small-phone')


def main():
    url = os.getenv('A01_SITE_URL')
    engine = os.getenv('A01_SITE_ENGINE', 'chromium')
    if engine not in ('chromium', 'webkit', 'firefox'):
        raise ValueError('A01_SITE_ENGINE must be chromium, webkit, or firefox')
    if url:
        if urlparse(url).scheme not in ('http', 'https'):
            raise ValueError('A01_SITE_URL must use HTTP or HTTPS')
        with sync_playwright() as pw, getattr(pw, engine).launch() as browser:
            verify_viewports(browser, url)
        return

    directory = Path(__file__).resolve().parents[1] / 'site'
    handler = partial(SiteHandler, directory=directory)
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                with getattr(pw, engine).launch() as browser:
                    url = f'http://127.0.0.1:{server.server_port}/'
                    verify_viewports(browser, url)
        finally:
            server.shutdown()
    print('A01 landing: desktop, mobile, downloads, keyboard, FAQ and scroll motion passed')


if __name__ == '__main__':
    main()
