"""Check the complete desktop wizard and the direct HTML fallback with simulated accounts."""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT/'src/hermes_personal_agent/desktop/index.html').as_uri()
SCREEN = ROOT/'.state/desktop-check/onboarding.png'


def check(browser):
    page = browser.new_page(viewport={'width':1280,'height':850})
    page.goto(URL)
    page.get_by_text('Yordamchi desktop ilovada ishlaydi').wait_for()
    assert not page.locator('.loading-surface').is_visible()

    state = {'desktop_completed':False,'auth':{},'provider':'openai-codex','ai_model':'gpt-6.1-terra',
             'permissions':{},'platform':'win32','hermes_installed':True,'voice_provider':'gemini',
             'gemini_model':'gemini-3.8-live','openai_model':'gpt-realtime-2.1','google':{},
             'google_services':[],'deploy':{},'router_model':'openrouter/auto'}
    events = []
    voice_attempts = 0
    def invoke(action, data):
        nonlocal voice_attempts
        events.append(action)
        result = {}
        if action == 'setup-status':
            result = state
        elif action == 'setup-permission':
            state['permissions'][data['name']] = True
            result = state
        elif action == 'setup-ai-connect':
            assert data['provider'] == 'openai-codex'
            state['auth'] = {'phase':'waiting','provider':'openai-codex','code':'HEL0-TEST','urls':[]}
        elif action == 'setup-ai-test':
            state['ai_verified'] = True
            result = {'text':'Salom!'}
        elif action == 'setup-voice':
            assert data['provider']=='gemini'
            assert data['model']=='gemini-3.8-live'
            assert data['key']=='AQ.fixture.test'
            voice_attempts += 1
            if voice_attempts == 1:
                return {'ok':False,'error':'Sinov ulanish xatosi'}
            state['voice_ready'] = True
        elif action == 'setup-bot':
            assert data['key']=='fixture-only'
            result = {'link':'https://t.me/example_bot?start=fixture'}
        elif action == 'setup-bot-pair':
            state['bot'] = 'example_bot'
            result = {'paired':True}
        elif action == 'setup-telegram-owner':
            assert data['username'] == 'me'
            state.update(telegram_connected=True, telegram_phase='idle')
        elif action == 'setup-finish':
            assert data['start_bot'] and state['permissions']['microphone']
            assert data['start_telegram']
            state['desktop_completed'] = True
        elif action == 'runtime-start':
            assert data['environment'] == 'local'
            state.update(telegram_running=True, telegram_ready=True)
        elif action == 'live-status':
            result = {'phase':'idle','mode':'voice','events':[]}
        elif action == 'poll':
            return {'ok':True,'environments':{},'operation':None}
        return {'ok':True,'result':result}

    page.expose_function('fixtureBridge', invoke)
    page.add_init_script('window.pywebview={api:{invoke:(a,b)=>window.fixtureBridge(a,b)}}')
    page.reload()
    dialog = page.locator('#desktop-setup')
    page.wait_for_function("document.body.dataset.setupReady === 'true'")
    assert not dialog.is_visible() and page.locator('#agent-studio').is_visible()
    page.get_by_role('button',name='Hisoblarni ulash').click()
    dialog.wait_for()
    SCREEN.parent.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=SCREEN)
    next_step = page.locator('#setup-next')
    page.get_by_role('checkbox',name='Mikrofon',exact=True).check()
    page.get_by_text('Ruxsat tekshirildi.').wait_for()
    next_step.click()
    assert next_step.is_disabled()
    page.get_by_role('button',name='Hisobni ulash').click()
    page.get_by_text('HEL0-TEST').wait_for()
    page.get_by_role('button',name='AI javobini sinash').click()
    next_step.click()
    page.get_by_role('heading',name='OpenRouter').wait_for()
    next_step.click()
    assert next_step.is_disabled()
    key = dialog.get_by_label('Jonli ovoz API kaliti',exact=True)
    key.fill('AQ.fixture.test')
    page.get_by_role('button',name='Jonli ulanishni tekshirish').click()
    page.get_by_text('Sinov ulanish xatosi').wait_for()
    assert key.input_value() == 'AQ.fixture.test'
    assert next_step.is_disabled()
    page.get_by_role('button',name='Jonli ulanishni tekshirish').click()
    page.get_by_text('Jonli ulanish tasdiqlandi.').wait_for()
    assert key.input_value() == ''
    next_step.click()
    assert next_step.is_disabled()
    page.get_by_label('Bot tokeni',exact=True).fill('fixture-only')
    page.get_by_role('button',name='Bot tokenini tekshirish').click()
    page.get_by_role('button',name='Bog‘lanishni tekshirish').click()
    state['telegram_phase'] = 'owner'
    page.get_by_text('Bot hisobingizga bog‘landi.').wait_for()
    next_step.click()
    dialog.get_by_role('button',name='Shu akkauntdan foydalanish').click()
    dialog.get_by_text('Akkaunt ulandi.',exact=False).wait_for()
    next_step.click()
    next_step.click()
    assert dialog.get_by_role('checkbox',name='Telegram akkaunt xizmatini shu kompyuterda ishga tushirish').is_checked()
    next_step.click()
    dialog.wait_for(state='hidden')
    assert 'setup-finish' in events
    page.reload()
    page.wait_for_function("document.body.dataset.setupReady === 'true'")
    assert not dialog.is_visible()
    page.evaluate("window.dispatchEvent(new Event('setup-telegram-account'))")
    dialog.get_by_role('button',name='Telegram xizmatini ishga tushirish').click()
    dialog.wait_for(state='hidden')
    assert 'runtime-start' in events
    page.evaluate("window.dispatchEvent(new Event('setup-telegram-account'))")
    dialog.get_by_text('Telegram xizmati ishlayapti.').wait_for()


if __name__ == '__main__':
    with sync_playwright() as runtime:
        for engine, options in [(runtime.chromium, {'channel':'msedge'}), (runtime.webkit,{})]:
            browser = engine.launch(**options)
            try:
                check(browser)
                print(f'{engine.name}: direct HTML, mandatory steps, optional skips and reopening passed')
            finally:
                browser.close()
