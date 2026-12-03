import asyncio
import json
import time

import pytest

from hermes_personal_agent import telegram_bot_messages as archive
from hermes_personal_agent import telegram_task_tools as telegram


def grant(tmp_path, monkeypatch, agent='a'*32, preferred='bot'):
    monkeypatch.setattr(telegram,'STATE',tmp_path)
    monkeypatch.setattr(archive,'STATE',tmp_path)
    key = 'b'*32
    telegram.scope_file(key).write_text(json.dumps({'agent':agent,'preferred':preferred,'expires':time.time()+90}))
    return key


def test_bot_history_filters_by_scope_chat_and_keyword(tmp_path, monkeypatch):
    scope = grant(tmp_path,monkeypatch)
    monkeypatch.setattr(telegram,'bot_record',lambda agent: {'bot_id':17,'token':'fixture','username':'atlas_bot'})
    messages = archive.BotMessages()
    chat = {'id':-100123,'title':'Xaridlar','type':'supergroup'}
    msg = {'message_id':4,'date':1700000000,'chat':chat,'from':{'id':25,'first_name':'Murod'},'text':'Етказиш кечикди'}
    messages.capture(17,[{'message':msg}])
    messages.capture(17,[{'edited_message':{**msg,'text':'ЕТКАЗИШ яна кечикди'}}])
    messages.capture(99,[{'message':{**msg,'message_id':5}}])
    result = asyncio.run(telegram.run(scope,'search',{'chat':'Xaridlar','query':'етказиш','via':'bot'}))
    assert result['coverage']=='received_updates'
    assert len(result['messages'])==1
    assert result['messages'][0]['sender_name']=='Murod'
    assert result['messages'][0]['link']=='https://t.me/c/123/4'
    assert result['messages'][0]['id']==4


def test_agent_writes_keep_the_selected_identity_and_do_not_retry(tmp_path, monkeypatch):
    scope = grant(tmp_path,monkeypatch)
    calls = []

    def account(agent):
        assert agent=='a'*32
        return {'kind':'subagent-user'}

    def bot(agent):
        assert agent=='a'*32
        return {'kind':'subagent-bot'}

    async def send(record, operation, data):
        calls.append((record['kind'], operation, data['chat']))
        return {'message_id':48}

    monkeypatch.setattr(telegram,'bot_record',bot)
    monkeypatch.setattr(telegram,'user_record',account)
    monkeypatch.setattr(telegram,'bot_actions',send)
    monkeypatch.setattr(telegram,'user_actions',send)
    params = {'chat':1001,'text':'Sinov'}
    assert asyncio.run(telegram.run(scope,'send',params))['message_id']==48
    assert asyncio.run(telegram.run(scope,'send',{**params,'via':'bot'}))['repeated_request']
    assert asyncio.run(telegram.run(scope,'send',{**params,'via':'account'}))['message_id']==48
    assert calls==[('subagent-bot','send',1001),('subagent-user','send',1001)]
    telegram.scope_file(scope).unlink()
    with pytest.raises(ValueError,match='muddati'):
        asyncio.run(telegram.run(scope,'send',params))


def test_ambiguous_recipient_requires_an_id():
    with pytest.raises(ValueError,match='Bir xil nomli'):
        telegram.selection([{'id':10,'title':'Atlas'},{'id':20,'title':'Atlas'}],'Atlas')
    assert telegram.selection([{'id':10,'title':'Atlas'},{'id':10,'title':'me'}],'10')==10


def test_hermes_subagent_gets_only_its_scoped_telegram_commands(tmp_path, monkeypatch):
    import re
    from hermes_personal_agent import hermes_tasks

    monkeypatch.setattr(telegram,'STATE',tmp_path)
    monkeypatch.setattr(hermes_tasks,'session_record',lambda *args: None)
    monkeypatch.setattr(hermes_tasks,'find_hermes',lambda: 'fake-executable')
    seen = {}

    class Process:
        returncode = 0

        async def communicate(self, prompt):
            prompt = prompt.decode()
            key = re.search(r'telegram-task ([a-f0-9]{32}) OPERATION',prompt).group(1)
            seen.update(json.loads(telegram.scope_file(key).read_text(encoding='utf-8')))
            seen['key'] = key
            assert 'Xaridlar' in prompt
            return b'{"type":"result","text":"Tayyor"}\n', b''

    async def fake_start(*args,**kwargs):
        return Process()

    monkeypatch.setattr(hermes_tasks.asyncio,'create_subprocess_exec',fake_start)
    result=asyncio.run(hermes_tasks.run_task('Xaridlar guruhida xabarni qidir',
        session_key='tool-integration-test',delegation={'id':'a'*32,'name':'Atlas','role':'Tahlilchi'},
        telegram_transport='bot'))
    assert result['ok']
    assert seen['agent']=='a'*32 and seen['preferred']=='bot'
    assert not telegram.scope_file(seen['key']).exists()
