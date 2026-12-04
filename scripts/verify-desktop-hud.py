"""Check PCM-driven portrait rendering in Edge and WebKit without accounts or a microphone."""
import base64
import io
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
from playwright.sync_api import expect, sync_playwright

from personal_agent.desktop_live import Audio

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / '.state/desktop-check'
UI = (ROOT/'src/personal_agent/desktop/index.html').as_uri()


def check(browser, name):
    phase = 'idle'
    voiced = False
    audio = Audio()
    audio.output_rate = 24000
    block = (9000 * np.sin(np.arange(480) * .1)).astype('<i2').tobytes()
    started = []
    interruptions = []
    location = None
    workbench = {'agents': [], 'plugins': [], 'skills': []}
    profile = {'projects': [], 'jobs': [], 'memory': {'sources': 0, 'facts': 0, 'conflicts': 0},
               'settings': {'voice_provider': 'gemini', 'voice':'Kore'},
               'runtime': {'call': 'idle'}, 'missions': [], 'sources': []}
    map_data = io.BytesIO()
    Image.new('RGB', (256, 256), '#23415c').save(map_data, format='PNG')
    camera_image = 'data:image/png;base64,' + base64.b64encode(map_data.getvalue()).decode('ascii')
    camera_player = 'https://g2.ipcamlive.com/player/player.php?alias=fixture&autoplay=1'

    def invoke(action, args):
        nonlocal phase, voiced, location
        if action == 'live-start':
            phase = 'live'
            started.append(args['headphones'])
            assert args['input_device'] == 3 and args['output_device'] == 5
        elif action == 'live-audio-devices':
            return {'ok': True, 'result': {'input': [{'id': 3, 'name': 'Sinov mikrofoni', 'host': 'Sinov'}],
                                          'output': [{'id': 5, 'name': 'Sinov karnayi', 'host': 'Sinov'}]}}
        elif action == 'live-stop':
            phase, voiced = 'idle', False
        elif action == 'live-cut-in':
            interruptions.append(True)
            voiced = False
        elif action == 'live-mouth':
            if voiced:
                audio.playback.extend(block)
            audio.play(bytearray(len(block)), 480, SimpleNamespace(currentTime=0, outputBufferDacTime=0), None)
            return {'ok': True, 'result': audio.mouth()}
        elif action == 'poll':
            return {'ok': True, 'environments': {'local': {'data': profile}}, 'operation': None}
        elif action in ('setup-status', 'setup-runtime-status'):
            return {'ok': True, 'result': {'desktop_completed': True, 'auth': {}, 'permissions': {'microphone': True},
                                          'hermes_ready': True, 'ai_verified': True, 'voice_key_present': True,
                                          'google_services': [], 'google': {}, 'deploy': {}}}
        elif action == 'hud-chat':
            return {'ok': True, 'result': {'text': 'A01 javobi'}}
        elif action == 'agent-workbench':
            return {'ok': True, 'result': workbench}
        elif action == 'agent-catalog-installed':
            return {'ok': True, 'result': {'rows': []}}
        elif action == 'agent-catalog-search':
            group = args['group']
            row = {'id': 'higgsfield' if group != 'skills' else 'video',
                   'name': 'Higgsfield', 'description': 'Test catalogue'}
            if group == 'plugins':
                row['connector'] = True
            return {'ok': True, 'result': {'rows': [row]}}
        elif action == 'agent-catalog-install':
            message = {'connectors': 'Connector sinovda ulandi', 'skills': 'Skill sinovda o‘rnatildi'}[args['group']]
            return {'ok': True, 'result': {'message': message}}
        elif action == 'subagent-roster':
            return {'ok':True,'result':{'agents':workbench['agents'],'jobs':[row for row in profile['jobs'] if row.get('agent')]}}
        elif action == 'project-choose':
            return {'ok':True,'result':{'path':'C:/Projects/atlas'}}
        elif action == 'subagent-voice-start':
            return {'ok':True,'result':{'seconds':90}}
        elif action == 'subagent-voice-finish':
            return {'ok':True,'result':{'text':'Ovoz bilan berilgan vazifa'}}
        elif action == 'subagent-telegram-status':
            return {'ok':True,'result':{}}
        elif action == 'subagent-telegram-bot-prepare':
            return {'ok':True,'result':{'username':'atlas_bot', 'link':'https://t.me/atlas_bot?start=fixture'}}
        elif action == 'agent-save':
            workbench['agents'].append({**args, 'id': 'assistant-1'})
            return {'ok': True, 'result': workbench['agents'][0]}
        elif action == 'agent-delegate' or action == 'desktop-job':
            row = {'id':'test-task-' + str(len(profile['jobs'])), 'kind':'task', 'repeat':'once',
                   'status':'scheduled', 'at':datetime.now(timezone.utc).isoformat(), 'text':args['text']}
            if action=='agent-delegate':
                row.update(agent=workbench['agents'][0], status='running', voice=args.get('voice',False))
            profile['jobs'].append(row)
            return {'ok':True,'result':{'job':row}}
        elif action == 'project-save':
            row = {**args,'id':'project-1','name':'Atlas loyihasi'}
            profile['projects'].append(row)
            return {'ok':True,'result':row}
        elif action == 'phone-pair':
            return {'ok':True,'result':{'qr':camera_image.split(',')[1],'code':'test','certificate':'dGVzdA=='}}
        elif action == 'memory-constellation':
            return {'ok':True,'result':{'phase':'ready','nodes':[
                {'data':{'id':'m1','label':'Atlas','text':'Xarita dizayni'}},
                {'data':{'id':'m2','label':'Efir','text':'Ochiq efirlar'}},
            ],'edges':[{'data':{'source':'m1','target':'m2','linkType':'semantic'}}]}}
        elif action == 'trend-radar':
            return {'ok':True,'result':{'regions':[],'links':[],'sections':[{
                'geo':'UZ','label':'O‘zbekiston','groups':[{'kind':'news','label':'Yangiliklar',
                    'sources':[{'label':'Sinov nashri','at':datetime.now(timezone.utc).isoformat()}],
                    'rows':[{'title':'Bugungi yangilik','url':'https://example.com','publisher':'Sinov',
                             'at':datetime.now(timezone.utc).isoformat()}]}]}]}}
        elif action == 'public-research':
            return {'ok':True,'result':{'image':None,'text':{'summary':'Iqtibosli natija',
                    'sources':[{'title':'Sinov manbasi','url':'https://example.com'}]}}}
        elif action == 'hud-status':
            return {'ok':True,'result':{'feeds':{}, 'topics':['AI'],
                'items':[{'id':'fixture-funding','title':'AI investitsiyasi','source':'Sinov manbasi',
                          'topic':'Iqtisod','detail':'Investitsiya tafsilotlari.','at':datetime.now(timezone.utc).isoformat(),
                          'kind':'news','political':True,'matches':['AI'],'lat':42,'lon':64,'place':'Mavzu joyi'}],
                'relations':[{'subject':'Orion','predicate':'yetkazadi','object':'Vega',
                              'title':'Shartnoma','evidence':'Orion Vega’ga uskuna yetkazadi.',
                              'source_id':'fixture'}] if args.get('graph') else []}}
        elif action == 'hud-observations':
            now = datetime.now(timezone.utc)
            cameras = [
                {'id': identifier, 'title': title, 'kind': 'camera', 'lat': 41.31, 'lon': 69.28,
                 'source': 'Sinov kamerasi', 'image_url': camera_image,
                 'at': now.isoformat()}
                for identifier, title in [('gate', 'Darvoza kamerasi'), ('yard', 'Hovli kamerasi')]
            ]
            cameras[1]['player_url'] = camera_player
            tech = {'id':'tech:fixture', 'kind':'broadcast', 'title':'Robototexnika yangiligi', 'topic':'Texnologiya',
                    'source':'Sinov nashri', 'place':'Berlin', 'lat':52.52, 'lon':13.39, 'recent':True,
                    'video_id':'M7lc1UVf-VE', 'at':(now - timedelta(hours=55)).isoformat()}
            stale = dict(tech, id='tech:old', at=(now - timedelta(hours=73)).isoformat())
            quake = {'id':'usgs:test', 'kind':'earthquake', 'title':'Sinov zilzilasi',
                     'source':'USGS', 'lat':-8.6, 'lon':120.5, 'at':now.isoformat()}
            return {'ok': True, 'result': {'items': [*cameras, tech, stale, quake]}}
        elif action == 'hud-location':
            if 'lat' in args:
                location = {'lat':float(args['lat']),'lon':float(args['lon']),'label':args['label']}
            return {'ok':True,'result':{'location':location}}
        elif action == 'hud-street':
            return {'ok':True,'result':{'image':base64.b64encode(map_data.getvalue()).decode('ascii')}}
        return {'ok': True, 'result': {'phase': phase, 'events': [], 'muted': False,
                'environment': 'local', 'mode': 'voice', 'speaking': voiced}}

    page = browser.new_page(viewport={'width': 1440, 'height': 900}, reduced_motion='no-preference')
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.route('https://www.youtube-nocookie.com/embed/**', lambda route: route.fulfill(body='Video test'))
    page.route(re.compile(r'^https://g2\.ipcamlive\.com/player/player\.php\?'),
               lambda route: route.fulfill(content_type='text/html', body='<body>Kamera testi</body>'))
    page.expose_function('invokeTest', invoke)
    page.add_init_script('window.pywebview={api:{invoke:(a,b)=>window.invokeTest(a,b)}}')
    page.goto(UI)
    page.locator('#voice-avatar').wait_for()
    page.wait_for_function("document.querySelector('#voice-avatar').getBoundingClientRect().width > 150")
    assert page.evaluate("""() => {
      const now = Date.parse('2026-12-01T19:00:05Z');
      return publishedToday('2026-12-02T00:00:00+05:00', now) &&
        !publishedToday('2026-12-01T18:59:59Z', now) &&
        !publishedToday('2026-12-01T20:00:00Z', now);
    }""")
    assert page.evaluate("""() => {
      const a={id:'a',source:'A',kind:'news',title:'C5+1 bayonoti',url:'https://kun.uz/a',
        lat:41,lon:69,at:'2026-12-01T01:00:00Z'};
      const b={...a,id:'b',source:'B',kind:'caption',url:'https://gazeta.uz/b',at:'2026-12-02T02:00:00Z'};
      const first=items=>hudStories.collect(items).filter(edge=>!edge.archive)[0];
      if(first([a,b])?.type!=='Mavzudosh')return false;
      b.reply_refs=[{url:a.url,evidence:'Bayonotga javoban'}];
      if(first([b,a])?.type!=='Javob')return false;
      b.at='2026-12-29T01:00:00Z';
      return !first([a,b]);
    }""")
    assert not page.locator('[data-atlas-mode="transit"],[data-atlas-mode="cockpit"]').count()
    image = "() => document.querySelector('#voice-avatar').toDataURL()"
    idle = page.evaluate(image)
    assert len(base64.b64decode(idle.split(',')[1])) > 5000
    stage = page.locator('#assistant-stage').bounding_box()
    chat = page.locator('.agent-conversation').bounding_box()
    assert chat['x'] > stage['x'] and chat['width'] < stage['width']
    assert not page.locator('#face-size, #face-center, #live-modes').count()
    page.get_by_role('button', name='Bugungi rejani tuzish').click()
    assert 'Bugungi ishlarim' in page.locator('#hud-chat-text').input_value()
    assert page.locator('#hud-chat-text').evaluate('(input) => input === document.activeElement')
    assert not page.locator('#agent-chat-history li').count()
    page.locator('#hud-chat-text').fill('')
    page.locator('#hud-chat-text').blur()
    page.screenshot(path=OUTPUT/f'agent-{name}.png')
    page.set_viewport_size({'width': 720, 'height': 720})
    assert page.evaluate("document.querySelector('.content-scroll').scrollWidth <= document.querySelector('.content-scroll').clientWidth")
    page.screenshot(path=OUTPUT/f'agent-{name}-720.png')
    page.set_viewport_size({'width': 520, 'height': 690})
    page.locator('#content-scroll').evaluate('(element) => { element.scrollTop = 0; }')
    assert page.locator('.agent-conversation').bounding_box()['y'] > page.locator('#assistant-stage').bounding_box()['y']
    assert page.evaluate("document.querySelector('.content-scroll').scrollWidth <= document.querySelector('.content-scroll').clientWidth")
    page.screenshot(path=OUTPUT/f'agent-{name}-520.png')
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.locator('#navigation [href="#live"]').click()
    page.locator('#hud-region').click()
    page.wait_for_function("document.querySelector('#atlas-zoom').textContent==='1200%'")
    page.locator('#hud-world').click()
    page.wait_for_function("document.querySelector('#atlas-zoom').textContent==='100%'")
    page.locator('#camera-shelf [data-camera=gate]').wait_for()
    assert page.locator('#hud-earth').bounding_box()['width'] > 940
    assert page.locator('#atlas-video-shelf').bounding_box()['y'] >= page.locator('.atlas-panel').bounding_box()['y'] + page.locator('.atlas-panel').bounding_box()['height']
    page.locator('[data-station-filter=tech]').click()
    assert page.locator('[data-station="tech:fixture"]').count() == 1
    assert page.locator('[data-station="tech:old"]').count() == 0
    page.locator('#hud-markers button[aria-label="Robototexnika yangiligi"] .map-card').click()
    expect(page.locator('#broadcast-embed iframe')).to_have_attribute('src', re.compile(r'/embed/M7lc1UVf-VE\?'))
    page.locator('#monitor-close').click()
    expect(page.locator('#broadcast-embed iframe')).to_have_count(0)
    page.locator('[data-layer=earthquake]').uncheck()
    expect(page.locator('#hud-markers [data-kind=earthquake]')).to_have_count(0)
    page.locator('[data-layer=earthquake]').check()
    expect(page.locator('#hud-markers [data-kind=earthquake]')).to_have_count(1)
    expect(page.locator('#hud-markers [data-kind=camera]')).to_have_count(2)
    page.locator('#hud-markers [data-kind=camera] .map-card:not([hidden])').first.click()
    page.wait_for_function("document.querySelector('#camera-image').naturalWidth > 0")
    assert page.locator('#media-dialog').bounding_box()['width'] > 700
    page.screenshot(path=OUTPUT/f'hud-camera-{name}.png')
    page.keyboard.press('Escape')
    page.locator('#media-dialog').wait_for(state='hidden')
    point=page.locator('#hud-markers button[aria-label="AI investitsiyasi"]')
    anchor=point.bounding_box()
    page.locator('#map-in').click()
    page.wait_for_function("""x => Math.abs(document.querySelector('#hud-markers button[aria-label="AI investitsiyasi"]').getBoundingClientRect().x-x)>8""",arg=anchor['x'])
    page.locator('#atlas-cameras').click()
    expect(page.locator('#atlas-camera-title')).to_be_focused()
    frames = page.locator('#camera-shelf .public-camera-picture')
    expect(frames).to_have_count(2)
    for frame in frames.all():
        dimensions = frame.bounding_box()
        assert abs(dimensions['width'] / dimensions['height'] - 16 / 9) < .02
    page.locator('#camera-shelf [data-camera=yard]').click()
    expect(page.locator('#camera-embed iframe')).to_have_attribute('src', camera_player)
    expect(page.frame_locator('#camera-embed iframe').locator('body')).to_have_text('Kamera testi')
    page.locator('#camera-choice').select_option('gate')
    expect(page.locator('#camera-embed iframe')).to_have_count(0)
    expect(page.locator('#camera-image')).to_be_visible()
    page.locator('#camera-choice').select_option('yard')
    expect(page.locator('#camera-embed iframe')).to_have_attribute('src', camera_player)
    assert page.locator('#media-title').text_content() == 'Hovli kamerasi'
    page.locator('#monitor-close').click()
    expect(page.locator('#camera-embed iframe')).to_have_count(0)
    page.locator('#atlas-broadcasts').click()
    assert page.locator('#broadcast-channel').is_visible()
    page.locator('#monitor-close').click()
    page.locator('#hud-home-camera-add').click()
    assert page.locator('#home-camera-form input[name=name]').evaluate('(input) => input === document.activeElement')
    page.locator('#agent-cameras-close').click()
    page.locator('#navigation [href="#live"]').click()
    page.locator('#hud-world').click()
    page.screenshot(path=OUTPUT/f'hud-{name}.png')
    page.locator('#navigation [href="#agent"]').click()
    page.locator('#live-audio-open').click()
    page.locator('#live-microphone').select_option('3')
    page.locator('#live-speaker').select_option('5')
    page.locator('#live-audio-dialog button[type=submit]').click()
    page.locator('#live-toggle').click()
    page.get_by_role('button', name='Gapni bo‘lish').wait_for()
    assert page.locator('#voice-avatar').is_visible()
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    idle = page.evaluate(image)
    page.wait_for_timeout(180)
    assert page.evaluate(image) == idle, 'Listening changed the portrait'
    voiced = True
    page.wait_for_function("rest => document.querySelector('#voice-avatar').toDataURL() !== rest", arg=idle)
    assert page.locator('#live-status').text_content() == 'A01 gapiryapti'
    page.get_by_role('button', name='Gapni bo‘lish').click()
    assert interruptions == [True]
    page.wait_for_function("document.querySelector('#live-status').textContent.includes('tinglayapti')")
    idle = page.evaluate(image)
    page.evaluate('window.voiceAvatar.setPose(0, 0)')
    assert page.evaluate(image) == idle, 'Interrupt did not reset the portrait pose'
    page.emulate_media(reduced_motion='reduce')
    page.wait_for_function("matchMedia('(prefers-reduced-motion: reduce)').matches")
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    idle = page.evaluate(image)
    voiced = True
    page.wait_for_function("document.querySelector('#live-status').textContent.includes('gapiryapti')")
    assert page.evaluate(image) == idle, 'Reduced motion animated the portrait'
    voiced = False
    page.emulate_media(reduced_motion='no-preference')
    page.locator('#live-toggle').click()
    page.locator('#agent-connections').click()
    page.get_by_role('checkbox', name='Quloqchin ishlatyapman').check()
    page.locator('#agent-connections-close').click()
    page.locator('#live-toggle').click()
    page.get_by_role('button', name='Gapni bo‘lish').wait_for()
    assert started == [False,True]
    page.locator('#live-toggle').click()
    page.locator('#navigation [href="#live"]').click()
    page.locator('#hud-markers button[aria-label="AI investitsiyasi"]').click()
    assert 'Investitsiya tafsilotlari.' in page.locator('#hud-detail').text_content()
    page.get_by_role('button', name='Mavzularim', exact=True).click()
    assert page.locator('#hud-list button').count() == 1
    page.get_by_role('button', name='Bilimlar xaritasi', exact=True).click()
    page.get_by_role('button', name='Orion', exact=True).click()
    page.locator('.hud-edge').first.click()
    assert 'Orion Vega’ga uskuna yetkazadi.' in page.locator('.hud-graph-detail').text_content()
    page.locator('#hud-locate').click()
    page.locator('#hud-place').fill('Shahar markazi')
    page.locator('#hud-location-form [name=lat]').fill('41.31')
    page.locator('#hud-location-form [name=lon]').fill('69.28')
    page.get_by_role('button', name='Joyni saqlash', exact=True).click()
    assert 'Shahar markazi' in page.locator('#hud-position').text_content()
    page.locator('#hud-street').click()
    page.locator('#hud-street-view img').wait_for()
    page.locator('#hud-world').click()
    assert page.locator('#hud-street-view').is_hidden()
    page.evaluate("document.querySelector('#content-scroll').scrollTop=0")
    page.locator('#navigation [href="#agent"]').click()
    page.locator('#live-float').click()
    page.set_viewport_size({'width': 445, 'height': 320})
    page.wait_for_function("document.body.classList.contains('floating') && document.querySelector('#voice-avatar').width < 300")
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=OUTPUT/f'hud-{name}-compact.png')
    page.locator('#live-float').click()
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.locator('#hud-chat-text').fill('Salom, A01')
    page.locator('#hud-chat-form button[type=submit]').click()
    page.locator('#agent-chat-history').get_by_text('A01 javobi').wait_for()
    page.locator('#agent-connections').click()
    page.locator('#agent-connection-dialog [data-os=telegram-bot]').click()
    page.locator('#desktop-setup [name=key]').wait_for()
    page.locator('#setup-close').click()
    page.locator('#agent-connection-dialog [data-os=telegram-account]').click()
    page.locator('#desktop-setup [name=api_id]').wait_for()
    page.locator('#setup-close').click()
    page.locator('#agent-connection-dialog [data-os=phone]').click()
    page.locator('[data-generate-qr]').click()
    page.locator('.phone-pair img').wait_for()
    page.locator('[data-close-workspace]').click()
    page.locator('#agent-connections-close').click()
    page.locator('[data-agent-panel=plugins]').click()
    page.locator('[data-catalog-search] [name=query]').fill('higgsfield')
    page.locator('[data-catalog-search] button').click()
    page.locator('[data-open-connector]').click()
    page.locator('[data-catalog-install=higgsfield]').click()
    page.get_by_text('Connector sinovda ulandi', exact=True).wait_for()
    page.locator('[data-close-workspace]').click()
    page.locator('[data-agent-panel=skills]').click()
    page.locator('[data-catalog-search] [name=query]').fill('higgsfield')
    page.locator('[data-catalog-search] button').click()
    page.locator('[data-catalog-install=video]').click()
    page.get_by_text('Skill sinovda o‘rnatildi', exact=True).wait_for()
    page.locator('[data-close-workspace]').click()
    page.locator('[data-agent-panel=subagents]').click()
    page.locator('[data-agent-tool=new]').click()
    page.locator('[data-workbench] [name=name]').fill('Yangilik tahlilchisi')
    page.locator('[data-workbench] [name=context]').fill('Manba ko‘rsating')
    page.locator('[data-workbench] [name=role]').fill('Tahlilchi')
    page.locator('[data-workbench] [data-subagent-folder]').click()
    assert page.locator('[data-workbench] [name=folder]').input_value() == 'C:/Projects/atlas'
    page.locator('[data-workbench] button[type=submit]').click()
    page.locator('[data-agent-tool=delegate]').click()
    page.locator('[data-workbench] [name=text]').fill('Dunyo yangiliklarini jamla')
    page.locator('[data-workbench] button[type=submit]').click()
    page.locator('.kanban-card').get_by_text('Dunyo yangiliklarini jamla').wait_for()
    page.locator('#navigation [href="#agent"]').click()
    card = page.locator('#subagent-cards button')
    card.get_by_text('Ishlamoqda', exact=False).wait_for()
    assert card.bounding_box()['y'] > page.locator('#assistant-stage').bounding_box()['y']
    card.click()
    page.locator('#subagent-messages').get_by_text('Dunyo yangiliklarini jamla').wait_for()
    page.locator('#subagent-text').fill('Chat orqali topshiriq')
    page.locator('#subagent-composer [type=submit]').click()
    page.locator('#subagent-messages').get_by_text('Chat orqali topshiriq').wait_for()
    page.locator('#subagent-mic').click()
    page.get_by_role('button',name='Tugatish va yuborish').click()
    page.locator('#subagent-messages').get_by_text('Ovoz bilan berilgan vazifa').wait_for()
    page.locator('[data-subagent-tab=profile]').click()
    assert page.locator('#subagent-profile [name=folder]').input_value() == 'C:/Projects/atlas'
    page.locator('[data-subagent-tab=telegram]').click()
    page.get_by_text('Telegram bot',exact=True).click()
    page.locator('[data-subagent-telegram=bot-prepare] input').fill('demo-only')
    page.locator('[data-subagent-telegram=bot-prepare] button').click()
    page.get_by_role('button',name='Telegram’da ochish').wait_for()
    page.locator('#subagent-close').click()
    page.screenshot(path=OUTPUT/f'subagents-{name}.png')
    page.locator('#navigation [href="#tasks"]').click()
    assert not page.locator('#task-form').count()
    page.locator('[data-act=new-task]').click()
    page.locator('#task-text').fill('Mustaqil vazifa')
    page.locator('#task-form button[type=submit]').click()
    page.locator('.kanban-card').get_by_text('Mustaqil vazifa').wait_for()
    page.screenshot(path=OUTPUT/f'kanban-{name}.png')
    page.locator('#navigation [href="#projects"]').click()
    assert not page.locator('#project-config').count()
    page.locator('[data-os=new]').click()
    page.locator('#project-config [name=path]').fill('C:/Projects/atlas')
    page.locator('#project-config button.primary').click()
    page.locator('[data-project=project-1]').wait_for()
    page.locator('#navigation [href="#memory"]').click()
    page.locator('#constellation-node').select_option('m1')
    assert 'Xarita dizayni' in page.locator('#constellation-detail').text_content()
    page.screenshot(path=OUTPUT/f'constellation-{name}.png')
    page.locator('#navigation [href="#live"]').click()
    page.locator('[data-atlas-mode=trends]').click()
    page.locator('.trend-bar').get_by_text('Yangiliklar', exact=False).wait_for()
    page.screenshot(path=OUTPUT/f'trend-radar-{name}.png')
    page.locator('[data-atlas-mode=search]').click()
    page.locator('#public-research-form [name=query]').fill('@example')
    page.locator('#public-research-form button').click()
    page.locator('#public-research-results').get_by_text('Sinov manbasi').wait_for()
    page.close()
    assert not errors, errors


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as runner:
        for engine, options in [(runner.chromium, {'channel': 'msedge'}), (runner.webkit, {})]:
            browser = engine.launch(headless=True, **options)
            try:
                check(browser, engine.name)
                print(f'{engine.name}: listening, playback, silence and compact HUD passed')
            finally:
                browser.close()
