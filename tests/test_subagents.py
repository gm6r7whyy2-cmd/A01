from time import monotonic

from hermes_personal_agent import agent_workbench, desktop_tasks, hermes_tasks
from hermes_personal_agent import subagent_telegram, subagent_voice, voice_notes


def test_subagent_folder_and_conversation_are_used_for_followup(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_workbench, 'APP_HOME', tmp_path)
    monkeypatch.setattr(desktop_tasks, 'STATE', tmp_path)
    workspace = tmp_path / 'context'
    workspace.mkdir()
    profile = agent_workbench.save_agent({'name':'Tahlilchi','role':'Yangiliklar','folder':str(workspace),
                                         'context':'Manbalar bilan ishlash'})
    received = []

    async def perform(text, **options):
        assert agent_workbench.roster()['jobs'][0]['status'] == 'running'
        received.append((text, options))
        return {'ok':True,'text':'Tayyor'}

    monkeypatch.setattr(hermes_tasks,'run_task',perform)
    for text, channel in [('Bir javob','desktop'),('Uni davom ettir','telegram-bot')]:
        job = agent_workbench.delegate({'text':text,'id':profile['id']},channel=channel)['job']
        assert desktop_tasks.DesktopTasks().execute(job['id'])['result'] == 'Tayyor'
    assert [request[1]['session_key'] for request in received] == ['subagent:' + profile['id']]*2
    assert received[-1][1]['project']['path'] == str(workspace)
    assert received[-1][1]['delegation']['role'] == 'Yangiliklar'
    assert [row['channel'] for row in agent_workbench.roster(profile['id'])['jobs']] == ['telegram-bot','desktop']


def test_bot_pairing_binds_only_private_chat_and_keeps_credentials_scoped(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_workbench, 'APP_HOME', tmp_path)
    monkeypatch.setattr(subagent_telegram, 'STATE', tmp_path)
    profile = agent_workbench.save_agent({'name':'Atlas','context':'Xarita'})
    bot = subagent_telegram.SubagentTelegram()
    messages = []

    async def telegram_call(client, token, method, **data):
        if method == 'getMe':
            return {'id':5,'username':'atlas_bot'}
        if method == 'getWebhookInfo':
            return {'url':''}
        return messages

    monkeypatch.setattr(subagent_telegram,'call',telegram_call)
    monkeypatch.setattr(bot,'start',lambda *args: None)
    data = {'id':profile['id'],'token':'test-only'}
    try:
        code = bot.submit('bot-prepare',data)['link'].split('?start=')[1]
        messages.append({'update_id':1,'message':{'text':'/start '+code,'chat':{'type':'group','id':3}}})
        assert bot.submit('bot-pair',data) == {'paired':False}
        messages[:] = [{'update_id':2,'message':{'text':'/start '+code,'chat':{'type':'private','id':12}}}]
        assert bot.submit('bot-pair',data)['paired']
        assert bot.submit('status',data) == {'bot':{'username':'atlas_bot','connected':True,'owner':None,'error':''}}
        assert bot.read(profile['id'],'bot')['chat_id'] == 12
        assert not (tmp_path/'telegram-bot.json').exists()
        bot.submit('disconnect',{**data,'kind':'bot'})
        assert not bot.submit('status',data)
    finally:
        bot.close()


def test_voice_message_transcribes_captured_wav(monkeypatch):
    from types import SimpleNamespace
    import wave

    async def transcribe(path):
        with wave.open(str(path),'rb') as file:
            assert file.getframerate() == 16000
            assert file.getnchannels() == 1
            assert file.readframes(1) == b'\x01\x00'
        return 'Hisobot tayyorla'

    monkeypatch.setattr(voice_notes,'transcribe',transcribe)
    recorder = subagent_voice.SubagentVoice()
    recorder.recording = ('agent', SimpleNamespace(close=lambda:None), 16000, b'\x01\x00', monotonic()-1)
    assert recorder.finish('agent') == {'text':'Hisobot tayyorla'}
    assert recorder.recording is None
