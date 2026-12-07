import asyncio
from io import BytesIO
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock

import pytest
from google import genai
from google.genai.errors import ClientError

from personal_agent import desktop_setup as setup


def test_hermes_bootstrap_inherits_tools_and_excludes_credentials(monkeypatch, tmp_path):
    monkeypatch.setattr(setup, 'HERMES_HOME', tmp_path / 'hermes-profile')
    monkeypatch.setenv('UV_CACHE_DIR', str(tmp_path / 'uv-cache'))
    for key in ('OPENAI_API_KEY', 'GEMINI_API_KEY', 'CODEX_HOME', 'ANTHROPIC_API_KEY',
                'GITHUB_TOKEN', 'HERMES_RUNTIME_DIR', 'PYTHONPATH'):
        monkeypatch.setenv(key, 'fixture-value')
    env = setup.bootstrap_environment()
    assert env['HERMES_HOME'] == str(tmp_path / 'hermes-profile')
    assert env['UV_CACHE_DIR'] == str(tmp_path / 'uv-cache')
    assert set(env.values()).isdisjoint({'fixture-value'})


@pytest.mark.asyncio
async def test_hermes_progress_uses_completed_stages_and_retries(monkeypatch):
    desktop = object.__new__(setup.DesktopSetup)
    desktop.install_task = None
    desktop.install_stages_done = set()
    desktop.hermes_ready = False
    desktop.wizard = setup.SetupWizard()
    reached = asyncio.Event()
    resume = asyncio.Event()

    async def prepare():
        if not resume.is_set():
            desktop.mark_install('repository', completed=True)
            reached.set()
            await resume.wait()
            raise ValueError('Sinov xatosi')

        desktop.mark_install('verify')

    async def credentials():
        pass

    monkeypatch.setattr(desktop, '_prepare_hermes', prepare)
    monkeypatch.setattr(desktop, 'check_ai_credentials', credentials)
    task = desktop.start_hermes()
    await asyncio.wait_for(reached.wait(), 1)
    assert desktop.start_hermes() is task
    assert desktop.install_progress['phase'] == 'running'
    assert desktop.install_progress['completed'] == 1
    assert not desktop.hermes_ready
    resume.set()
    with pytest.raises(ValueError, match='Sinov xatosi'):
        await task
    assert desktop.install_progress['phase'] == 'error'
    assert desktop.install_progress['completed'] == 1
    await desktop.prepare_hermes()
    assert desktop.hermes_ready
    assert desktop.install_progress['completed'] == len(setup.HERMES_STAGES)


async def test_windows_setup_provisions_its_own_runtime_before_probing(monkeypatch, tmp_path):
    home = tmp_path / 'app-home'
    dedicated = home / 'bin/hermes.exe'
    dedicated.parent.mkdir(parents=True)
    external = tmp_path / 'other-profile.exe'
    external.touch()
    monkeypatch.setattr(setup.sys, 'platform', 'win32')
    monkeypatch.setattr(setup, 'HERMES_HOME', home)
    monkeypatch.setattr(setup, 'INSTALL_LOG', tmp_path / 'install.log')
    monkeypatch.setattr(setup, 'find_hermes', lambda: external)
    monkeypatch.setattr(setup, 'hermes_candidates', lambda: (external,))
    monkeypatch.setattr(setup, 'save_config', Mock())
    monkeypatch.delenv('HERMES_BIN', raising=False)
    desktop = object.__new__(setup.DesktopSetup)
    desktop.install_stages_done = set()
    desktop.install_progress = {}

    async def install(process, log):
        dedicated.touch()

    desktop.read_installer = install
    process = Mock(returncode=0, wait=AsyncMock(return_value=0))
    launch = AsyncMock(return_value=process)
    monkeypatch.setattr(setup.asyncio, 'create_subprocess_exec', launch)
    await desktop._prepare_hermes()

    bootstrap, probe = launch.await_args_list
    assert bootstrap.args[0] == 'powershell.exe'
    assert 'HERMES_DISABLE_LAZY_INSTALLS' not in bootstrap.kwargs['env']
    assert probe.args == (str(dedicated), 'config', 'set', 'auth.adopt_external_logins', 'false')
    assert probe.kwargs['env']['HERMES_DISABLE_LAZY_INSTALLS'] == '1'
    assert setup.save_config.call_args.args[0]['hermes_bin'] == str(dedicated)


@pytest.mark.parametrize('key', ['sk-ant-api03-fixture-key', 'sk-ant-usr-fixture-key'])
async def test_rejected_api_key_does_not_replace_working_account(monkeypatch, key):
    desktop = object.__new__(setup.DesktopSetup)
    desktop.wizard = setup.SetupWizard()
    desktop.wizard.ensure_stopped = AsyncMock()
    desktop.wizard.configure = AsyncMock()
    desktop.ai_check = {}
    desktop.test_ai = AsyncMock(side_effect=ValueError('Model sinovi rad etildi.'))
    saved_secret = Mock()
    saved_config = Mock()
    monkeypatch.setattr(setup, 'save_secret', saved_secret)
    monkeypatch.setattr(setup, 'save_config', saved_config)
    with pytest.raises(ValueError, match='sinovi rad etildi'):
        await desktop.choose_ai('anthropic', 'claude-sonnet-4-6', key)
    desktop.test_ai.assert_awaited_once_with(model='claude-sonnet-4-6', api=('anthropic', key))
    assert ('model.provider', 'anthropic') not in [call.args for call in desktop.wizard.configure.call_args_list]
    saved_secret.assert_not_called()
    saved_config.assert_not_called()


@pytest.mark.asyncio
async def test_install_log_parses_only_confirmed_stage_markers():
    desktop = object.__new__(setup.DesktopSetup)
    desktop.install_progress = {'phase':'idle'}
    desktop.install_stages_done = set()
    stdout = asyncio.StreamReader()
    raw = (b'A01_SETUP start installer\r\nA01_SETUP done installer\nA01_SETUP start repository\n'
           b'A01_TRANSFER 8388608\nA01_SETUP done unknown\n')
    stdout.feed_data(raw)
    stdout.feed_eof()
    process = Mock(stdout=stdout)

    async def wait():
        return 1

    process.wait = wait
    log = BytesIO()
    assert await desktop.read_installer(process, log) == 1
    assert log.getvalue() == raw
    assert desktop.install_progress['stage'] == 'repository'
    assert desktop.install_progress['completed'] == 1
    assert desktop.install_progress['transferred'] == 8388608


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
    assert seen == [setup.GEMINI_LIVE_DEFAULT]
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
