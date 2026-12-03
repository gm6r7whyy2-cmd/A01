import asyncio
import json
import os
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

from hermes_personal_agent import desktop_accounts, hud_evidence, inbox, setup_bot, workflows
from hermes_personal_agent.knowledge import Knowledge


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(workflows, 'STATE', tmp_path)
    monkeypatch.setitem(workflows.CONFIG, 'timezone', 'Asia/Tashkent')
    monkeypatch.setattr(setup_bot, 'STATE', tmp_path)
    monkeypatch.setattr(setup_bot, 'STATE_FILE', tmp_path/'telegram-bot.json')
    return tmp_path


async def test_registered_group_message_is_processed_once(home, monkeypatch):
    state = {'chat_id':10, 'bot_id':20, 'username':'sample_bot'}
    group = {'id':-100123, 'type':'supergroup', 'title':'Dars'}
    monkeypatch.setattr(setup_bot,'call',AsyncMock())
    owner_task = AsyncMock()
    async def incoming(sender, text, number):
        await setup_bot.handle_message(None,'fixture',state,{'chat':group,'from':{'id':sender},
            'date':int(time.time())+1,'message_id':number,'text':text},owner_task)
    await incoming(99,'/guruh@sample_bot',1)
    assert not state.get('group_titles')
    await incoming(10,'/guruh@sample_bot',2)
    assert workflows.command(['groups'])['groups']=={'-100123':'Dars'}
    arguments = {'account':'bot:20','chat':-100123,'instruction':'Summarize each message','destination':'owner'}
    identity = workflows.create_linked_rule(arguments)['id']
    assert workflows.create_linked_rule(arguments)['id'] == identity
    await incoming(99,'A group message',3)
    await incoming(99,'A group message',3)
    owner_task.assert_not_awaited()
    store = workflows.Workflows()
    rule, = store.rules()
    assert [r['evidence'] for r in store.evidence(rule,'3')] == ['A group message']
    monkeypatch.setattr(workflows,'isolated',AsyncMock(return_value='Qisqa mazmun'))
    delivered = asyncio.Event()
    send = AsyncMock(side_effect=lambda *args:delivered.set())
    worker = asyncio.create_task(workflows.worker(store,'bot:20',send,lambda:False))
    try:
        await asyncio.wait_for(delivered.wait(),3)
    finally:
        worker.cancel()
        await asyncio.gather(worker,return_exceptions=True)
    send.assert_awaited_once_with(None,'Qisqa mazmun')
    assert store.recent()[0]['status']=='done'
    assert not workflows.Workflows().due(rule,datetime.now(timezone.utc))
    assert store.stop(identity)
    await incoming(99,'Later',4)
    assert not store.evidence(rule,'4')


async def test_two_local_receipt_slots_and_structured_sheet_rows(home,monkeypatch):
    store = workflows.Workflows()
    start = datetime(2026,12,1,19,tzinfo=timezone.utc)
    store.create('user:10',-100123,'Expenses',['17:00','07:00'],'receipts','sheets:abc:Monthly',now=start)
    rule, = store.rules()
    slots = store.due(rule,start+timedelta(hours=18))
    assert slots == ['2026-12-02T07:00:00+05:00','2026-12-02T17:00:00+05:00']
    for message,hour,text in [(1,5,'First'),(1,5,'Duplicate'),(2,8,'Second'),(3,12,'⚠ Bad photo'),(4,11,'Last')]:
        store.capture([rule],message,start+timedelta(hours=hour),text,digest='same-photo' if message==1 else None)
    store.capture([rule],5,start+timedelta(hours=10),'First again',digest='same-photo')
    responses = [dict(receipt=True,amount='11.10',currency='USD'),dict(receipt=True,amount='0.20',currency='USD'),
                 dict(receipt=True,amount='15000',currency='UZS')]
    ai = AsyncMock(side_effect=[json.dumps(r) for r in responses])
    monkeypatch.setattr(workflows,'isolated',ai)
    first = await workflows.report(store,rule,store.evidence(rule,slots[0]))
    second = await workflows.report(store,rule,store.evidence(rule,slots[1]))
    assert first.totals == {'USD':'11.10'}
    assert second.totals == {'USD':'11.30','UZS':'15000'} and second.review == [3]
    assert ai.await_count == 3
    append = AsyncMock()
    monkeypatch.setattr(desktop_accounts,'append_sheet',append)
    await workflows.deliver(rule,slots[1],second,AsyncMock())
    book, tab, rows = append.await_args.args
    assert (book,tab)==('abc','Monthly')
    assert [row[3:] for row in rows]==[['USD',11.3,'3'],['UZS',15000,'3']]


def test_restart_retries_only_before_delivery(home):
    store = workflows.Workflows()
    store.create('bot:23',-42,'Summarize')
    rule, = store.rules()
    assert not store.rules('user:23',-42)
    for number in (1,2):
        store.capture([rule],number,datetime.now(timezone.utc),'input')
        assert store.claim(rule,str(number))
        assert not store.claim(rule,str(number))
    store.finish(rule,'2','delivering','Result')
    workflows.Workflows().recover('bot:23')
    assert store.due(rule,datetime.now(timezone.utc))==['1']
    assert store.recent()[0]['status']=='interrupted'


def test_selected_folder_updates_shared_vault(tmp_path,monkeypatch):
    profile=tmp_path/'profile'
    profile.mkdir()
    monkeypatch.setattr(inbox,'APP_HOME',profile)
    vault=Knowledge(data_root=profile/'data')
    root=tmp_path/'Team notes'
    root.mkdir()
    source=root/'Uchrashuv.md'
    stamp=time.time()-50
    def write(value,offset):
        source.write_text(value,encoding='utf-8')
        os.utime(source,(stamp+offset,stamp+offset))
    write('Atlas starts Monday.',0)
    assert inbox.edit_folder(root)==[str(root)]
    assert len(inbox.scan(vault))==1
    assert not inbox.scan(vault)
    write('Atlas starts Friday.',1)
    inbox.scan(vault)
    reopened=Knowledge(data_root=profile/'data')
    assert 'Friday' in reopened.context('Atlas')
    assert not reopened.search('Monday')['results']
    assert inbox.edit_folder(root,remove=True)==[]
    write('Atlas starts Saturday.',2)
    assert not inbox.scan(vault)
    assert not reopened.search('Saturday')['results']


def test_only_current_owner_assertion_replaces_old_claim(tmp_path):
    kb=Knowledge(data_root=tmp_path)
    def fact(text,value,trust,date):
        source=kb.add_text('Plan',text,trust=trust,created_at=date)['source_id']
        return kb.add_fact('Atlas','deadline',value,source,text,.99,replace=True)
    old=fact('Atlas ends Monday.','Monday','owner','2026-11-01')
    assert fact('Atlas ends Thursday.','Thursday','document','2026-11-02')['status']=='conflict'
    assert fact('Atlas ends Friday.','Friday','owner','2026-11-03')['status']=='active'
    active,=kb.facts('Atlas')
    assert active['value']=='Friday' and old['id'] in active['supersedes']
    assert fact('Old estimate Sunday.','Sunday','owner','2026-10-01')['status']=='conflict'


def test_public_camera_does_not_analyze_gallery_photos(monkeypatch):
    fallback=Mock(return_value=[{'captured':False,'image_url':'https://example.org/gallery.jpg'}])
    monkeypatch.setattr(hud_evidence,'cameras',lambda:{'Fixture':(fallback,())})
    monkeypatch.setattr(hud_evidence,'vision_provider',lambda:('gemini','fixture'))
    analyze=Mock()
    monkeypatch.setattr(hud_evidence,'analyze',analyze)
    with pytest.raises(ValueError,match='kadr'):
        hud_evidence.camera_answer('Fixture','Qor bormi?')
    analyze.assert_not_called()


async def test_sheets_requires_all_rows_acknowledged(monkeypatch):
    session = MagicMock()
    client = MagicMock()
    session.return_value.__aenter__.return_value = client
    response = client.post.return_value.__aenter__.return_value
    monkeypatch.setattr(desktop_accounts.aiohttp,'ClientSession',session)
    monkeypatch.setattr(desktop_accounts,'google_key',AsyncMock(return_value='fixture-key'))
    response.status = 200
    response.json = AsyncMock(return_value={'updates':{'updatedRows':1}})
    rows = [['a', 'slot', '-54', 'UZS', 12000, '']]
    await desktop_accounts.append_sheet('book_1', "May's expenses", rows)
    call = client.post.call_args
    assert call.args[0].endswith("/book_1/values/%27May%27%27s%20expenses%27%21A%3AF:append")
    assert call.kwargs['json'] == {'values':rows} and call.kwargs['params']['valueInputOption']=='RAW'
    response.json.return_value = {'updates':{'updatedRows':0}}
    with pytest.raises(ValueError,match='tasdiqlamadi'):
        await desktop_accounts.append_sheet('book_1', "May's expenses", rows)


async def test_webhook_carries_receipt_and_rejects_redirect(monkeypatch):
    session = MagicMock()
    client = MagicMock()
    session.return_value.__aenter__.return_value = client
    response = client.post.return_value.__aenter__.return_value
    monkeypatch.setattr(workflows.aiohttp,'ClientSession',session)
    rule = dict(id='rule-1',chat=-54,destination='https://example.org/expenses')
    result = workflows.Report('12000 UZS',{'UZS':'12000'},[18])
    response.status = 201
    await workflows.deliver(rule,'slot',result,AsyncMock())
    kwargs = client.post.call_args.kwargs
    assert kwargs['headers']['Idempotency-Key']=='rule-1/slot' and not kwargs['allow_redirects']
    assert kwargs['json']['totals']=={'UZS':'12000'} and kwargs['json']['review']==[18]
    response.status = 307
    with pytest.raises(ValueError,match='307'):
        await workflows.deliver(rule,'slot',result,AsyncMock())
