from contextlib import asynccontextmanager
from unittest.mock import Mock

import pytest
from google import genai
from google.genai.errors import ClientError

from hermes_personal_agent import desktop_setup as setup


@pytest.mark.asyncio
async def test_gemini_authorization_key_reaches_live_session_and_is_saved(monkeypatch):
    key = 'AQ.fixture.only'
    client = Mock()
    seen = []
    saved = Mock()
    config = Mock()

    @asynccontextmanager
    async def connect(*, model, config):
        seen.append(model)
        yield object()

    async def close():
        pass

    client.aio.live.connect = connect
    client.aio.aclose = close
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=False)
    constructor = Mock(return_value=client)
    monkeypatch.setattr(genai, 'Client', constructor)
    monkeypatch.setattr(setup, 'save_secret', saved)
    monkeypatch.setattr(setup, 'save_config', config)

    result = await setup.DesktopSetup.voice(None, 'gemini', key, 'gemini-3.8-live')

    assert result == {'verified':True}
    constructor.assert_called_once_with(api_key=key, http_options={'api_version':'v1beta'})
    assert seen == ['gemini-3.8-live']
    saved.assert_called_once_with('GEMINI_API_KEY', key)
    assert config.call_args.args[0]['desktop_voice_verified']


@pytest.mark.asyncio
async def test_wrong_provider_key_stays_local(monkeypatch):
    constructor = Mock()
    monkeypatch.setattr(genai, 'Client', constructor)
    with pytest.raises(ValueError, match='Google AI Studio'):
        await setup.DesktopSetup.voice(None, 'gemini', 'sk-proj-fixture', 'gemini-3.8-live')
    with pytest.raises(ValueError, match='Gemini Live'):
        await setup.DesktopSetup.voice(None, 'openai', 'AQ.fixture.only', 'gpt-realtime-2.1')
    constructor.assert_not_called()


def test_google_auth_error_reports_reason_without_echoing_provider_payload():
    error = ClientError(400, {'error':{'status':'INVALID_ARGUMENT',
        'message':'A provider response may repeat the credential',
        'details':[{'reason':'API_KEY_INVALID'}]}})
    message = setup.gemini_connection_error(error)
    assert 'Google API kalitini qabul qilmadi' in message
    assert 'provider response' not in message
