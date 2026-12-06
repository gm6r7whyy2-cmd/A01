import asyncio
import base64
import io
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from personal_agent import desktop_setup, hermes_tasks, openrouter_audio, voice_notes
from personal_agent.desktop_router_live import RouterConversation, UtteranceBuffer


@pytest.mark.asyncio
@pytest.mark.parametrize('provider, subscription, current, selected', [
    ('openai-codex', 'openai-codex', 'gpt-6.1-terra', 'gpt-6-sol'),
    ('anthropic', 'anthropic-subscription', 'claude-sonnet-4-6', 'claude-opus-4-6'),
])
async def test_subscription_default_requires_a_successful_probe(monkeypatch, provider, subscription, current, selected):
    monkeypatch.setattr(desktop_setup, 'CONFIG', {
        'hermes_provider': provider, 'hermes_model': current, 'ai_connected': True, 'ai_verified': True,
    })
    probe = AsyncMock(side_effect=[{'ok': False}, {'ok': True, 'text': 'Salom!'}])
    monkeypatch.setattr(hermes_tasks, 'run_task', probe)
    setup = object.__new__(desktop_setup.DesktopSetup)
    setup.ai_credential = None
    setup.prepare_claude = AsyncMock()
    change_model = AsyncMock()
    setup.wizard = SimpleNamespace(auth={}, change_model=change_model)

    with pytest.raises(ValueError, match='AI javob bermadi'):
        await setup.save_ai_model(subscription, selected)
    change_model.assert_not_awaited()

    await setup.save_ai_model(subscription, selected)
    assert probe.call_args.kwargs['model'] == selected
    assert probe.call_args.kwargs['learn'] is False
    assert probe.call_args.kwargs['timeout'] > 60
    assert probe.call_args.kwargs['reasoning'] == 'none'
    change_model.assert_awaited_once_with(selected, verified=True)


@pytest.mark.asyncio
@pytest.mark.parametrize('result, message', [
    ({'error_code': 'timeout'}, 'Claude javobini kutish vaqti tugadi'),
    ({'error': '400 Third-party apps now draw from extra usage'}, 'Claude qo‘shimcha foydalanish krediti'),
    ({'error': '429 rate_limit_error'}, 'Claude foydalanish limiti'),
    ({'error': 'not_found_error: model'}, 'Bu model hisobingizda mavjud emas'),
    ({'error': '401 authentication_error: fixture-secret'}, 'hisob sessiyasini qabul qilmadi'),
    ({'text': 'Execution outcome is unknown.'}, 'Hermes ulanishga tayyor bo‘lmadi'),
])
async def test_claude_probe_reports_the_failure_without_marking_account_verified(monkeypatch, result, message):
    monkeypatch.setattr(desktop_setup, 'CONFIG', {'hermes_provider': 'anthropic', 'ai_connected': True})
    probe = AsyncMock(return_value={'ok': False, **result})
    monkeypatch.setattr(hermes_tasks, 'run_task', probe)
    writes = []
    monkeypatch.setattr(desktop_setup, 'save_config', writes.append)
    setup = object.__new__(desktop_setup.DesktopSetup)
    setup.ai_credential = ('anthropic', True)
    setup.prepare_claude = AsyncMock()
    setup.wizard = SimpleNamespace(auth={'phase': 'connected', 'provider': 'anthropic'})
    setup.check_ai_credentials = AsyncMock()

    with pytest.raises(ValueError, match=message) as failure:
        await setup.test_ai()
    assert 'fixture-secret' not in str(failure.value)
    assert not any(update['ai_verified'] for update in writes)
    assert setup.wizard.auth['phase'] == 'connected'
    setup.prepare_claude.assert_awaited_once()

    probe.return_value = {'ok': True, 'text': ' Salom! '}
    assert await setup.test_ai() == {'text': 'Salom!'}
    assert writes[-1] == {'ai_verified': True}


@pytest.mark.asyncio
@pytest.mark.parametrize('prepared', [False, True])
async def test_claude_dependency_is_prepared_before_model_request(tmp_path, monkeypatch, prepared):
    receipt = b'{"outcome":"ok","feature_list":["anthropic"]}' if prepared else b'no receipt'
    status = SimpleNamespace(returncode=0, communicate=AsyncMock(return_value=(receipt, b'')))
    install = SimpleNamespace(returncode=0, wait=AsyncMock(return_value=0))
    launch = AsyncMock(side_effect=[status, install])
    monkeypatch.setattr(desktop_setup.asyncio, 'create_subprocess_exec', launch)
    monkeypatch.setattr(desktop_setup, 'INSTALL_LOG', tmp_path/'install.log')
    monkeypatch.setenv('ANTHROPIC_API_KEY', 'fixture-key')
    setup = object.__new__(desktop_setup.DesktopSetup)

    await setup.prepare_claude()

    assert launch.await_args_list[0].args[1:] == ('pm', 'status')
    assert launch.await_count == (1 if prepared else 2)
    if not prepared:
        call = launch.await_args_list[1]
        assert call.args[1:] == ('pm', 'install', '--extra', 'anthropic')
        assert 'ANTHROPIC_API_KEY' not in call.kwargs['env']


@pytest.mark.asyncio
async def test_chat_uses_openrouter_for_both_audio_directions(tmp_path, monkeypatch):
    fixture_key = 'sk-or-test-fixture'
    monkeypatch.setattr(voice_notes, 'speech_key', lambda provider: fixture_key if provider == 'openrouter' else None)
    monkeypatch.setattr(voice_notes, 'speech_settings', lambda: {
        'chat_speech_provider': 'openrouter', 'router_stt_model': 'test/stt',
        'router_tts_model': 'test/tts', 'router_tts_voice': 'test-voice', 'router_tts_format': 'mp3',
    })
    request = AsyncMock(side_effect=[{'text': ' Salom! '}, (b'voice audio', 'audio/mpeg')])
    monkeypatch.setattr(openrouter_audio, 'request', request)
    audio = voice_notes.wav_bytes(b'\x00\x00' * 1600, 16000)
    path = tmp_path / 'voice.wav'
    path.write_bytes(audio)

    assert await voice_notes.transcribe(path) == 'Salom!'
    assert await voice_notes.speech_audio('Salom!') == (b'voice audio', 'audio/mpeg')
    stt, tts = request.await_args_list
    assert stt.args == ('/audio/transcriptions',)
    assert stt.kwargs['key'] == tts.kwargs['key'] == fixture_key
    assert stt.kwargs['payload']['model'] == 'test/stt'
    assert base64.b64decode(stt.kwargs['payload']['input_audio']['data']) == audio
    assert tts.args == ('/audio/speech',)
    assert tts.kwargs['payload'] == {
        'model': 'test/tts', 'input': 'Salom!', 'voice': 'test-voice', 'response_format': 'mp3',
    }


@pytest.mark.asyncio
async def test_openrouter_live_turn_passes_configured_models_and_plays_pcm(monkeypatch):
    stt = AsyncMock(return_value='Salom')
    chat = AsyncMock(return_value={'choices': [{'message': {'role': 'assistant', 'content': 'Yaxshimisiz?'}}]})
    monkeypatch.setattr(openrouter_audio, 'transcribe', stt)
    monkeypatch.setattr(openrouter_audio, 'request', chat)
    from personal_agent import desktop_router_live
    speech = AsyncMock(return_value=(b'speech', 'audio/pcm;rate=24000'))
    monkeypatch.setattr(desktop_router_live, 'speech_audio', speech)
    monkeypatch.setattr(desktop_router_live, 'convert_audio', AsyncMock(return_value=b'\0\0' * 4))
    logs, playback = [], []
    audio = SimpleNamespace(output=lambda block, *, final: playback.append((block, final)))
    live = SimpleNamespace(log=lambda kind, text: logs.append((kind, text)))
    config = SimpleNamespace(system_instruction='Reply in Uzbek', tools=[])
    settings = {'router_stt_model': 'test/stt', 'router_tts_model': 'test/tts'}
    session = RouterConversation(live, config, 'fixture-key', 'test/chat', settings, audio)
    await asyncio.wait_for(session.turn(b'\0\0' * 8000), 1)

    wav, extension, model = stt.call_args.args
    assert (extension, model) == ('wav', 'test/stt')
    with wave.open(io.BytesIO(wav), 'rb') as recording:
        assert recording.getframerate() == 16000 and recording.getnframes() == 8000
    assert chat.call_args.kwargs['payload']['model'] == 'test/chat'
    speech.assert_awaited_once_with('Yaxshimisiz?', router=True, config=settings, key='fixture-key')
    assert logs == [('user', 'Salom'), ('assistant', 'Yaxshimisiz?')]
    assert playback == [(b'\0\0' * 4, True)]


def test_live_utterance_waits_for_silence_and_rejects_noise_spikes():
    audio = UtteranceBuffer()
    silence, speech = b'\0\0' * 640, (1800).to_bytes(2, 'little') * 640
    for block in [speech] + [silence] * 19:
        assert audio.push(block) is None
    for block in [speech] * 8 + [silence] * 17:
        assert audio.push(block) is None
    assert audio.push(silence).endswith(silence * 18)
