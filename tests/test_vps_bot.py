from unittest.mock import AsyncMock, Mock

import pytest
from ruamel.yaml import YAML

from personal_agent import setup_bot, voice_common, voice_control, voice_notes


def test_bot_gateway_config_preserves_other_settings(tmp_path):
    path = tmp_path/'config.yaml'
    path.write_text('# existing settings\nplatforms:\n  telegram:\n    enabled: true\n  discord:\n    enabled: true\n',
                    encoding='utf-8')
    setup_bot.disable_hermes_telegram_gateway(tmp_path)
    content = path.read_text(encoding='utf-8')
    config = YAML(typ='safe').load(content)
    assert config['platforms'] == {'telegram': {'enabled': False}, 'discord': {'enabled': True}}
    assert '# existing settings' in content
    setup_bot.disable_hermes_telegram_gateway(tmp_path)
    assert path.read_text(encoding='utf-8') == content


def test_vps_hermes_subprocess_uses_bot_settings_without_exporting_file_token(tmp_path, monkeypatch):
    monkeypatch.setattr(voice_common, 'APP_HOME', tmp_path)
    monkeypatch.setenv('A01_BOT_ONLY', '1')
    monkeypatch.setenv('TELEGRAM_BOT_TOKEN', 'fixture')
    assert voice_common.hermes_environment()['TELEGRAM_BOT_TOKEN'] == 'fixture'
    (tmp_path/'.env').write_text('TELEGRAM_BOT_TOKEN=fixture\n')
    assert 'TELEGRAM_BOT_TOKEN' not in voice_common.hermes_environment()
    assert voice_common.configured_secret('TELEGRAM_BOT_TOKEN') == 'fixture'


@pytest.mark.parametrize('command', [['call', '--chat', '@fixture'], ['schedule', '--kind', 'call', '--at', '2030-01-01']])
def test_vps_cli_explains_call_availability_without_opening_controller(monkeypatch, command):
    monkeypatch.setenv('A01_BOT_ONLY', '1')
    controller = Mock()
    monkeypatch.setattr(voice_control, 'control', controller)
    assert voice_control.main(command) == {'ok':False, 'error':voice_common.BOT_CALL_GUIDANCE}
    controller.assert_not_called()


@pytest.mark.parametrize('text', ['/call', 'Menga qo‘ng‘iroq qil', 'Call @fixture'])
async def test_vps_telegram_direct_call_reply_bypasses_agent(monkeypatch, text):
    monkeypatch.setenv('A01_BOT_ONLY', '1')
    send = AsyncMock()
    run_task = AsyncMock()
    monkeypatch.setattr(setup_bot, 'call', send)
    monkeypatch.setattr(setup_bot, 'owner_chat', lambda _: 7)
    await setup_bot.handle_message(None, 'fixture', {}, {
        'chat': {'type':'private', 'id':7}, 'from': {'id':7}, 'text':text,
    }, run_task)
    assert send.await_args.kwargs['text'] == voice_common.BOT_CALL_GUIDANCE
    run_task.assert_not_awaited()


@pytest.mark.parametrize('transcription, reply', [
    (RuntimeError('fixture'), 'Ovozli xabarni matnga aylantirib bo‘lmadi'),
    ('Menga qo‘ng‘iroq qil', voice_common.BOT_CALL_GUIDANCE),
])
async def test_vps_voice_request_returns_a_chat_reply(tmp_path, monkeypatch, transcription, reply):
    monkeypatch.setenv('A01_BOT_ONLY', '1')
    monkeypatch.setattr(setup_bot, 'STATE', tmp_path)
    monkeypatch.setattr(setup_bot, 'owner_chat', lambda _: 7)
    monkeypatch.setattr(setup_bot, 'download', AsyncMock())
    transcribe = (AsyncMock(side_effect=transcription) if isinstance(transcription, Exception)
                  else AsyncMock(return_value=transcription))
    monkeypatch.setattr(voice_notes, 'transcribe', transcribe)
    send = AsyncMock()
    run_task = AsyncMock()
    monkeypatch.setattr(setup_bot, 'call', send)
    await setup_bot.handle_message(None, 'fixture', {}, {
        'chat': {'type':'private', 'id':7}, 'from': {'id':7}, 'message_id':15, 'voice': {'file_id':'fixture'},
    }, run_task)
    send.assert_awaited_once()
    assert reply in send.await_args.kwargs['text']
    run_task.assert_not_awaited()
