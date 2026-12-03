import pytest

from hermes_personal_agent import desktop_tasks, hermes_tasks, hud_signals, media_knowledge, setup_bot, wiki_store


@pytest.fixture
def local(tmp_path, monkeypatch):
    for module in (desktop_tasks, hud_signals, setup_bot, wiki_store):
        monkeypatch.setattr(module, 'STATE', tmp_path)
    monkeypatch.setattr(setup_bot, 'STATE_FILE', tmp_path/'telegram-bot.json')
    return tmp_path


def test_hud_uses_current_vault_evidence_and_news_preferences(local):
    vault = wiki_store.WikiKnowledge()
    evidence = 'Orion supplies Vega.'
    item = vault.add_text('Company data', evidence)
    vault.relate('Orion', 'supplies', 'Vega', item['source_id'], evidence)
    hud = hud_signals.Signals()
    hud.topics('AI, rate decision')
    hud.place({'lat':41.31, 'lon':69.28})
    hud.add({'id':'a', 'kind':'news', 'at':hud_signals.timestamp(), 'title':'AI rate decision'},
            {'id':'b', 'kind':'news', 'at':hud_signals.timestamp(), 'title':'Said earlier'})
    result = hud.snapshot()
    assert result['location']['lon'] == 69.28
    assert result['items'][0]['matches'] == ['AI', 'rate decision']
    assert not result['items'][1]['matches']
    assert result['relations'][0]['evidence'] == evidence
    vault.forget(item['source_id'])
    assert hud.snapshot()['relations'] == []


def test_desktop_task_progress_is_durable_without_a_telegram_runtime(local, monkeypatch):
    async def task(text, session_key):
        assert session_key.startswith('desktop-')
        assert text == 'Draft an outline'
        assert desktop_tasks.DesktopTasks().rows()[0]['status'] == 'running'
        return {'ok':True,'text':'Outline completed'}
    monkeypatch.setattr(hermes_tasks, 'run_task', task)
    tasks = desktop_tasks.DesktopTasks()
    job = tasks.submit('Draft an outline')
    with pytest.raises(ValueError, match='bajarilmoqda'):
        tasks.submit('Wait')
    tasks.execute(job['id'])
    tasks.execute(job['id'])
    assert desktop_tasks.DesktopTasks().rows()[0]['result'] == 'Outline completed'


@pytest.mark.asyncio
async def test_bot_analyzes_opted_in_round_video_and_alerts_only_owner(local, monkeypatch):
    sent = []
    analyzed = []
    async def call(client, token, method, **data):
        sent.append((method, data))
    async def download(client, token, media, destination, **kwargs):
        destination.write_bytes(b'video content')
    async def describe(path):
        analyzed.append(path.name)
        return 'Hamkorlik bo‘yicha shoshilinch yangilik.'
    async def run_task(*args, **kwargs):
        pytest.fail('Group evidence must never become a task')
    monkeypatch.setattr(setup_bot, 'call', call)
    monkeypatch.setattr(setup_bot, 'download', download)
    monkeypatch.setattr(media_knowledge, 'describe', describe)
    state = {'chat_id':42,'username':'example'}
    base = {'chat':{'type':'supergroup','id':-100123,'title':'Work'},
            'date':1760000000,'message_id':8}
    async def feed(**kwargs):
        await setup_bot.handle_message(None, 'example', state, {**base, **kwargs}, run_task)
    await feed(**{'from':{'id':99},'text':'/kuzat hamkorlik'})
    await feed(**{'from':{'id':99},'video_note':{'file_id':'video'}})
    assert not analyzed and not sent
    await feed(**{'from':{'id':42},'text':'/kuzat@example hamkorlik'})
    await feed(**{'from':{'id':99},'video_note':{'file_id':'video'}})
    assert analyzed == ['Dumaloq video.mp4']
    assert [data['chat_id'] for _,data in sent] == [42,42]
    saved = hud_signals.Signals().snapshot()['items'][0]
    assert saved['topic'] == 'hamkorlik'
    assert saved['url'] == 'https://t.me/c/123/8'
    await feed(**{'from':{'id':42},'text':'/kuzat_off'})
    await feed(**{'from':{'id':99},'video_note':{'file_id':'video'}})
    assert len(analyzed) == 1


@pytest.mark.asyncio
async def test_media_description_and_original_are_in_the_same_vault(local, monkeypatch):
    async def describe(path):
        return 'Tasvirda chizma bor.'
    monkeypatch.setattr(media_knowledge, 'describe', describe)
    path = local/'drawing.png'
    path.write_bytes(b'test image data')
    result = await media_knowledge.import_path(path, uri='test:img', caption='Loyiha A')
    vault = wiki_store.WikiKnowledge()
    assert 'Loyiha A' in vault.source(result['source_id'])['content']
    assert (vault.path/'raw'/result['source_id']/'original'/path.name).read_bytes() == path.read_bytes()


def test_reply_requires_single_cited_story_in_same_sentence():
    from hermes_personal_agent.hud_stories import References
    parser = References('https://kun.uz/b')
    parser.feed('<p><a href="/a">Bayonotga</a> javoban senator nutq so‘zladi.</p>'
                '<p><a href="/c">Bayonot.</a> Keyin javob berdi.</p>'
                '<a href="https://youtu.be/12345678901">Tavsiya</a>')
    assert [ref['url'] for ref in parser.replies] == ['https://kun.uz/a']
    assert not parser.video


def test_display_translation_retains_original_and_uzbek_sources(monkeypatch):
    from hermes_personal_agent import hud_translation
    monkeypatch.setattr(hud_translation, 'translate', lambda text, lang: 'Tarjima ' + text)
    service = hud_translation.UzbekDisplay()
    try:
        rows = [{'title':'Hello','language':'en'},{'title':'Salom','language':'uz'}]
        service.snapshot({'items':rows})
        service.pool.submit(lambda: None).result(timeout=3)
        result=service.snapshot({'items':[{'title':'Hello','language':'en'},rows[1]]})
        assert result['items'][0]['original']=={'title':'Hello'}
        assert result['items'][0]['title']=='Tarjima Hello'
        assert result['items'][1]=={'title':'Salom','language':'uz'}
    finally:
        service.pool.shutdown()


def test_map_rejects_legacy_entertainment_and_keeps_political_items(local):
    hud = hud_signals.Signals()
    hud.add({'id':'old','kind':'news','at':hud_signals.timestamp(),'source':'Kun.uz','title':'Yangi serial'},
            {'id':'new','kind':'news','at':hud_signals.timestamp(),'source':'Kun.uz','title':'Senat qarori','political':True})
    assert [row['id'] for row in hud.snapshot(include_graph=False)['items']] == ['new']
    assert not hud_signals.political_story('kun','Prezident haqidagi serial','Yangi qism','Seriallar')
    assert hud_signals.political_story('kun','Senat navbatdagi qonunni qabul qildi','','')


def test_city_camera_requires_decoded_public_frame(monkeypatch):
    from hermes_personal_agent import observations
    monkeypatch.setattr(observations,'capture_stream',lambda item,url: None)
    with pytest.raises(ValueError):
        observations.tashkent_camera(observations.CITY_CAMERAS[0])


def test_tashkent_gtfs_matches_scheduled_destination_and_rejects_stale_positions():
    pb = pytest.importorskip('google.transit.gtfs_realtime_pb2')
    from hermes_personal_agent.tashkent_gps import read_vehicles

    feed = pb.FeedMessage()
    feed.header.gtfs_realtime_version = '2.0'
    now = 1_799_000_000
    feed.header.timestamp = now

    def add(identity, at, latitude=41.31, trip='depart'):
        entity = feed.entity.add(id=identity)
        entity.vehicle.vehicle.id = identity
        entity.vehicle.trip.trip_id = trip
        entity.vehicle.timestamp = at
        entity.vehicle.position.latitude = latitude
        entity.vehicle.position.longitude = 69.28

    add('fresh', now-20)
    add('old', now-900)
    add('elsewhere', now, latitude=50.08)
    add('tram', now, trip='tram')
    routes={'r':('1','','3'),'t':('3','','0')}
    trips={'depart':('r','Toshkent MUM'),'tram':('t','Markaz')}
    rows=read_vehicles(feed.SerializeToString(),routes,trips,now)
    assert [(row['id'],row['route'],row['destination']) for row in rows]==[('tashkent:fresh','1','Toshkent MUM')]


def test_tashkent_midnight_expires_previous_day_even_offline(local, monkeypatch):
    import json
    from datetime import datetime, timedelta, timezone
    from hermes_personal_agent import hud_evidence, trend_radar
    from hermes_personal_agent.database import connect

    midnight = datetime(2026, 12, 1, 19, tzinfo=timezone.utc)
    before = midnight - timedelta(seconds=1)
    now = midnight + timedelta(seconds=2)
    window = (midnight, now)
    monkeypatch.setattr(hud_signals, 'news_window', lambda: window)
    monkeypatch.setattr(trend_radar, 'news_window', lambda: window)
    hud = hud_signals.Signals()
    def item(key, stamp, kind='news'):
        return dict(id=key, kind=kind, at=stamp.isoformat(), title=key, source='Kun.uz',
                    detail='', language='uz', regional=True)
    with connect(hud.path) as db:
        for row in (item('old', before), item('future', now + timedelta(days=1)),
                    item('owner', before, 'telegram'), item('today', midnight)):
            db.execute('INSERT INTO signals VALUES (?,?,?,?)',
                       (row['id'], row['kind'], row['at'], json.dumps(row)))
    hud.set('feeds', {'at':before.isoformat(), 'unavailable':[]})
    def unavailable(key):
        raise OSError('offline')
    monkeypatch.setattr(hud_signals, 'read_feed', unavailable)
    hud.refresh_if_due()
    with connect(hud.path) as db:
        assert {row['id'] for row in db.execute('SELECT id FROM signals')} == {'today','owner'}
    assert hud.get('feeds')['unavailable']
    assert [r['title'] for r in hud_evidence.read_news()['articles']] == ['today']
    feed = trend_radar.Source('fixture','Fixture',lambda: [item('old',before),item('today',midnight)])
    radar = trend_radar.TrendRadar()
    monkeypatch.setattr(radar,'sources',lambda geo:[('news',feed)])
    rows = radar.snapshot('UZ')['sections'][0]['groups'][0]['rows']
    assert [r['title'] for r in rows] == ['today']


def test_president_publication_date_starts_at_tashkent_midnight():
    raw = b'<a href="/oz/lists/view/123">News</a></span><div><span class="date_text">02-12-2026</span>'
    story, = hud_signals.feed_signals('president', raw)
    assert story['at'] == '2026-12-01T19:00:00+00:00'
