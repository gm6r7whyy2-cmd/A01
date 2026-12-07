"""Native setup routes. Only the desktop webview can invoke these handlers."""
import asyncio
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

from .desktop_accounts import google_connect, google_read, google_record, request
from .desktop_controls import capture, require_desktop_permission
from . import openrouter_audio
from .setup_wizard import AUTH_HOSTS, HermesConfigurationError, SetupWizard, save_secret
from .voice_common import (APP_HOME, CONFIG, GEMINI_LIVE_DEFAULT, HERMES_HOME, configured_secret, find_hermes,
                           gemini_live_model, hermes_candidates, hermes_environment, save_config)


CLAUDE_MODELS = ['claude-sonnet-4-6', 'claude-sonnet-5', 'claude-opus-5-5', 'claude-opus-5',
                 'claude-opus-4-8', 'claude-opus-4-7', 'claude-opus-4-6', 'claude-haiku-4-5-20251001']
AI_MODELS = {
    'openai-codex': ['gpt-6.1-terra', 'gpt-6-sol', 'gpt-6-luna',
                     'gpt-5.6-sol', 'gpt-5.6-terra', 'gpt-5.6-luna', 'gpt-5.5', 'gpt-5.4-mini', 'gpt-5.4'],
    'anthropic-subscription': CLAUDE_MODELS,
    'anthropic': CLAUDE_MODELS,
}
# A cold Hermes gateway can take up to a minute before the model request starts.
AI_TEST_TIMEOUT = 120
CLAUDE_PREPARE_TIMEOUT = 240
GEMINI_VOICES = ('Achernar Achird Algenib Algieba Alnilam Aoede Autonoe Callirrhoe Charon Despina '
                 'Enceladus Erinome Fenrir Gacrux Iapetus Kore Laomedeia Leda Orus Puck Pulcherrima '
                 'Rasalgethi Sadachbia Sadaltager Schedar Sulafat Umbriel Vindemiatrix Zephyr Zubenelgenubi').split()
OPENAI_VOICES = 'alloy ash ballad coral echo marin cedar sage shimmer verse'.split()
OPENAI_STT = ['gpt-4o-mini-transcribe', 'gpt-4o-transcribe', 'whisper-1']
VOICE_MODELS = {
    'gemini': [GEMINI_LIVE_DEFAULT, 'gemini-3.8-live-extended-thinking'],
    'openai': ['gpt-realtime-2.1', 'gpt-realtime-2.1-mini', 'gpt-realtime', 'gpt-realtime-mini'],
}
CHAT_STT = ['gemini-3.8-flash', 'gemini-3.5-flash-lite', 'gemini-2.5-flash']
CHAT_TTS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts']

HERMES_STAGES = {
    'installer': 'O‘rnatish dasturini yuklash',
    'prerequisites': 'Tizim talablarini tekshirish',
    'repository': 'Hermes manbasini yuklash',
    'venv': 'Python muhitini tayyorlash',
    'python-deps': 'Hermes kutubxonalarini o‘rnatish',
    'config': 'Mahalliy profilni tayyorlash',
    'publish': 'Hermes buyrug‘ini tayyorlash',
    'complete': 'O‘rnatishni yakunlash',
    'verify': 'Hermes ishga tushishini tekshirish',
}
INSTALL_LOG = APP_HOME / 'hermes-install.log'
STAGE_MARKER = re.compile(rb'A01_SETUP (start|done) ([a-z-]+)')
TRANSFER_MARKER = re.compile(rb'A01_TRANSFER ([0-9]{1,12})')

BOOTSTRAP_ENV = {
    'ALLUSERSPROFILE', 'APPDATA', 'COMSPEC', 'HOME', 'HOMEDRIVE', 'HOMEPATH', 'LOCALAPPDATA', 'PATH', 'PATHEXT',
    'PROGRAMDATA', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMW6432', 'SYSTEMDRIVE',
    'SYSTEMROOT', 'TEMP', 'TMP', 'TMPDIR', 'USER', 'USERDOMAIN', 'USERNAME', 'USERPROFILE', 'WINDIR', 'LANG', 'LC_ALL',
    'PROCESSOR_ARCHITECTURE', 'PROCESSOR_ARCHITEW6432', 'NUMBER_OF_PROCESSORS',
    'UV_CACHE_DIR', 'UV_PYTHON_INSTALL_DIR', 'UV_TOOL_DIR',
    'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY', 'SSL_CERT_FILE', 'REQUESTS_CA_BUNDLE',
}


def bootstrap_environment():
    # Public dependency downloads need filesystem, tool and network settings.
    # App API keys and provider credentials are unnecessary in this subprocess.
    env = {key: value for key, value in os.environ.items() if key.upper() in BOOTSTRAP_ENV}
    env.update(HERMES_HOME=str(HERMES_HOME), PYTHONUTF8='1', GIT_TERMINAL_PROMPT='0')
    return env


async def open_browser(url):
    parsed = urlsplit(url)
    hosts = AUTH_HOSTS | {'openrouter.ai','t.me','platform.openai.com','aistudio.google.com',
                          'my.telegram.org','developers.facebook.com','help.instagram.com','www.instagram.com','instagram.com','console.cloud.google.com','accounts.google.com'}
    if parsed.scheme != 'https' or parsed.netloc not in hosts:
        raise ValueError('Havola ruxsat etilmagan.')
    if not await asyncio.to_thread(webbrowser.open, url):
        raise ValueError('Standart brauzer ochilmadi. Kompyuter sozlamalaridan standart brauzerni tekshiring.')


def gemini_connection_error(error):
    response = getattr(error, 'response', None)
    code = getattr(response, 'status_code', None) or getattr(error, 'code', None)
    details = str(getattr(error, 'details', '')).upper()
    status = getattr(error, 'status', None)
    if code == 429 or status == 'RESOURCE_EXHAUSTED' or 'RESOURCE_EXHAUSTED' in details:
        return 'Gemini limiti tugagan. Google AI Studio’dagi Usage bo‘limini tekshiring.'
    if code == 401 or status == 'UNAUTHENTICATED' or any(reason in details for reason in (
        'API_KEY_INVALID', 'API KEY NOT VALID', 'ACCESS_TOKEN_TYPE_UNSUPPORTED'
    )):
        return 'Google API kalitini qabul qilmadi. Google AI Studio’dagi loyihangizdan Gemini kalitini qayta nusxalang.'
    if code == 403 or status == 'PERMISSION_DENIED':
        return 'Google Gemini Live’ga ruxsat bermadi. AI Studio’dagi loyiha va Gemini API ruxsatini tekshiring.'
    if code == 404 or 'NOT FOUND' in details or 'NOT SUPPORTED FOR BIDIGENERATECONTENT' in details:
        return 'Tanlangan Gemini Live modeli loyihangizda ochilmadi. Model sozlamasini tekshiring.'
    if isinstance(error, (TimeoutError, OSError)):
        return 'Gemini Live bilan aloqa uzildi. Internetni tekshirib, qayta urinib ko‘ring.'
    return 'Gemini Live seansi ochilmadi. Google AI Studio’dagi loyiha va tanlangan modelni tekshiring.'


def ai_test_error(result, provider, subscription):
    detail = (result.get('error') or result.get('text') or '').lower()
    if result.get('error_code') == 'timeout':
        service = 'Claude' if provider == 'anthropic' else 'AI xizmati'
        return f'{service} javobini kutish vaqti tugadi. Internetni tekshiring va birozdan keyin qayta sinang.'
    if any(term in detail for term in ('extra usage', 'usage credits', 'credit balance', 'insufficient credits',
                                       'out of credit', 'payment required', 'spend limit', 'billing', '402')):
        if subscription and provider == 'anthropic':
            return 'Claude qo‘shimcha foydalanish kreditini tekshirishni so‘radi. Claude foydalanish sozlamalarini oching.'
        return 'AI xizmatidagi balans yoki to‘lov holatini tekshiring.'
    if any(term in detail for term in ('429', 'rate limit', 'rate_limit', 'quota', 'usage limit')):
        if subscription and provider == 'anthropic':
            return 'Claude foydalanish limiti vaqtincha tugadi. Claude foydalanish sozlamalarini tekshiring.'
        return 'AI xizmatida limit yoki balans tugagan. Hisobdagi foydalanish holatini tekshiring.'
    if any(term in detail for term in ('model_not_found', 'model not found', 'unsupported model',
                                       'not_found_error', 'does not have access to model')):
        return 'Bu model hisobingizda mavjud emas. Ro‘yxatdan boshqa model tanlab sinang.'
    if any(term in detail for term in ('authentication_error', 'invalid api key', 'invalid_api_key',
                                       'invalid bearer token', 'oauth token', '401 unauthorized',
                                       'error code: 401', 'permission_error', 'error code: 403')):
        if subscription:
            return 'AI xizmati hisob sessiyasini qabul qilmadi. Hisobga qayta kirib sinang.'
        return 'AI xizmati so‘rovni rad etdi. API kaliti va modelga ruxsatni tekshiring.'
    if any(term in detail for term in ('gateway connection', 'gateway not ready', 'gateway starting',
                                       'gateway could not start', 'gateway protocol mismatch',
                                       'execution outcome is unknown')):
        return 'Hermes ulanishga tayyor bo‘lmadi. A01’ni qayta ochib sinang.'
    if any(term in detail for term in ('overloaded', '529', '503', 'service unavailable',
                                       'connection error', 'connection timed out', 'read timeout')):
        return 'AI xizmati bilan bog‘lanish vaqtincha uzildi. Birozdan keyin qayta sinang.'
    return 'AI javob bermadi. Model, API kaliti yoki obunadagi foydalanish huquqini tekshiring.'


class DesktopSetup:
    def __init__(self, window):
        from .instagram_studio import Studio

        self.window = window
        self.instagram = Studio(window)
        self.wizard = SetupWizard()
        self.pending_bot = None
        self.google = {}
        self.google_task = None
        self.deploy = {}
        self.bot_process = None
        self.install_task = None
        self.install_progress = {'phase': 'idle'}
        self.install_stages_done = set()
        self.ai_credential = None
        self.ai_check = {}
        self.ai_check_task = None
        self.hermes_ready = False
        self.ai_lock = asyncio.Lock()
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        asyncio.run_coroutine_threadsafe(self.instagram.begin(), self.loop)

    def invoke(self, action, data):
        call = asyncio.run_coroutine_threadsafe(self.handle(action, data), self.loop)
        try:
            ai_wait = CLAUDE_PREPARE_TIMEOUT + AI_TEST_TIMEOUT
            return call.result({'ai-install':1650, 'ai-connect':ai_wait + 240,
                                'ai-model':ai_wait + 90, 'ai-test':ai_wait + 55, 'google':300,
                                'instagram-login': 360, 'instagram-render': 490, 'instagram-prepare': 285,
                                'instagram-plan': 270}.get(action, 80))
        except TimeoutError:
            call.cancel()
            raise ValueError('Amal uchun ajratilgan vaqt tugadi. Qayta urinib ko‘ring.') from None

    def close(self):
        future = asyncio.run_coroutine_threadsafe(self.cleanup(), self.loop)
        try:
            future.result(5)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)

    async def cleanup(self):
        await self.instagram.close()
        if self.ai_check_task and not self.ai_check_task.done():
            self.ai_check_task.cancel()
            await asyncio.gather(self.ai_check_task, return_exceptions=True)
        if self.install_task and not self.install_task.done():
            self.install_task.cancel()
            await asyncio.gather(self.install_task, return_exceptions=True)
        if self.google_task and not self.google_task.done():
            self.google_task.cancel()
            await asyncio.gather(self.google_task, return_exceptions=True)
        await self.wizard.close()

    def status(self):
        from .desktop_rpc import runtime
        from .setup_bot import record
        from filelock import FileLock, Timeout
        try:
            with FileLock(str(APP_HOME/'data/telegram-bot.lock'), timeout=0):
                running = False
        except Timeout:
            running = True
        setup = self.wizard.status()
        runtime_state = self.runtime_status()
        telegram_runtime = runtime() if setup['telegram_connected'] else {}
        voice_provider = CONFIG.get('desktop_voice_provider', 'gemini')
        voice_var = {'openai':'OPENAI_API_KEY', 'openrouter':'OPENROUTER_API_KEY'}.get(voice_provider, 'GEMINI_API_KEY')
        voice_key = bool(os.environ.get(voice_var))
        chat_provider = CONFIG['chat_speech_provider']
        return setup | {
            'desktop_completed':bool(CONFIG.get('desktop_setup_completed') and runtime_state['ai_verified']
                                     and setup['hermes_installed']),
            **runtime_state,
            'ai_auth_mode': 'api' if CONFIG.get('anthropic_api_enabled') else 'oauth',
            'telegram_running':bool(telegram_runtime.get('running')),
            'telegram_ready':bool(telegram_runtime.get('ready')),
            'telegram_username':CONFIG.get('agent_username', ''),
            'telegram_autostart':CONFIG.get('desktop_start_telegram', True),
            'permissions':self.permission_status(), 'platform':sys.platform,
            'ai_model':CONFIG['hermes_model'], 'router':bool(os.environ.get('OPENROUTER_API_KEY')),
            'ai_models':AI_MODELS, 'ai_model_preferences':CONFIG.get('desktop_ai_models', {}),
            'router_model':CONFIG.get('desktop_router_model', 'openrouter/auto'),
            'voice_provider':voice_provider, 'voice_key_present':voice_key,
            'openai_model':CONFIG.get('desktop_openai_model', 'gpt-realtime-2.1'), 'gemini_model':gemini_live_model(CONFIG['model']),
            'voice_models':VOICE_MODELS, 'gemini_voices':GEMINI_VOICES, 'openai_voices':OPENAI_VOICES,
            'gemini_voice':CONFIG['voice'], 'openai_voice':CONFIG['openai_live_voice'],
            'openai_stt_models':OPENAI_STT, 'openai_stt':CONFIG.get('openai_live_stt', OPENAI_STT[0]),
            'chat_speech_provider':chat_provider, 'chat_stt':CONFIG['transcription_model'],
            'chat_tts':CONFIG['tts_model'], 'chat_tts_voice':CONFIG['chat_tts_voice'] or CONFIG['voice'],
            'chat_stt_models':CHAT_STT, 'chat_tts_models':CHAT_TTS,
            'router_stt':CONFIG['router_stt_model'], 'router_tts':CONFIG['router_tts_model'],
            'router_voice':CONFIG['router_tts_voice'], 'router_live_model':CONFIG['router_live_model'],
            'voice_ready':bool(CONFIG.get('desktop_voice_verified') and voice_key),
            'telegram_voice_ready':bool(os.environ.get('OPENROUTER_API_KEY' if chat_provider == 'openrouter' else 'GEMINI_API_KEY')),
            'bot':record().get('username', ''), 'bot_running':running, 'bot_vps':CONFIG.get('desktop_bot_on_vps'),
            'instagram':bool(configured_secret('INSTAGRAM_ACCESS_TOKEN')),
            'google_services':google_record().get('services', []), 'google':self.google,
            'deploy':self.deploy}

    def runtime_status(self):
        connected = bool(CONFIG.get('ai_connected') and self.credentials_available(CONFIG.get('hermes_provider')))
        return {'hermes_ready':self.hermes_ready and find_hermes().is_file(),
                'hermes_install':dict(self.install_progress), 'ai_connected':connected,
                'ai_verified':connected and bool(CONFIG.get('ai_verified')), 'ai_check':dict(self.ai_check)}

    def hermes_config_error(self, error):
        self.hermes_ready = False
        self.install_progress = dict(self.install_progress, phase='error', error=str(error),
                                     completed=0, log_available=INSTALL_LOG.is_file())

    def credentials_available(self, provider):
        if provider == 'openrouter':
            return bool(configured_secret('OPENROUTER_API_KEY'))
        if provider == 'anthropic' and CONFIG.get('anthropic_api_enabled'):
            return bool(configured_secret('ANTHROPIC_API_KEY'))
        auth = self.wizard.auth
        return (self.ai_credential != (provider, False)
                or auth.get('phase') == 'connected' and auth.get('provider') == provider)

    def mark_install(self, stage, completed=False):
        if completed:
            self.install_stages_done.add(stage)
        previous = self.install_progress
        self.install_progress = {
            'phase': 'running', 'stage': stage, 'message': HERMES_STAGES[stage],
            'completed': len(self.install_stages_done), 'total': len(HERMES_STAGES),
            'stage_started': previous['stage_started'] if stage == previous.get('stage') else time.time(),
        }

    def start_hermes(self):
        if self.install_task is None or self.install_task.done():
            self.install_task = asyncio.create_task(self._install_hermes())
            # The background route reports failures via status. Awaiting callers
            # can still receive the same exception from this task.
            self.install_task.add_done_callback(lambda task: task.exception() if not task.cancelled() else None)
        return self.install_task

    async def prepare_hermes(self):
        await asyncio.shield(self.start_hermes())

    async def _install_hermes(self):
        if self.hermes_ready and find_hermes().is_file():
            return
        self.hermes_ready = False
        self.install_stages_done.clear()
        self.install_progress = {'phase': 'idle'}
        self.mark_install('verify')
        try:
            await self._prepare_hermes()
            await self.check_ai_credentials()
        except Exception as error:
            message = str(error) if isinstance(error, ValueError) else 'Hermes ishga tushmadi. Qayta urinib ko‘ring.'
            self.install_progress = dict(self.install_progress, phase='error', error=message,
                                         log_available=INSTALL_LOG.is_file())
            raise ValueError(message) from error
        self.hermes_ready = True
        if self.wizard.auth.get('failure') == 'hermes-config':
            await self.wizard.cancel_auth()
        self.install_progress = dict(self.install_progress, phase='ready', message='Hermes tayyor',
                                     completed=len(HERMES_STAGES), log_available=INSTALL_LOG.is_file())

    async def check_ai_credentials(self):
        from .setup_wizard import stop_process

        provider = CONFIG.get('hermes_provider')
        if (not CONFIG.get('ai_connected') or provider not in ('openai-codex', 'anthropic')
                or provider == 'anthropic' and CONFIG.get('anthropic_api_enabled')):
            return
        try:
            process = await asyncio.create_subprocess_exec(
                str(find_hermes()), 'auth', 'status', provider, env=hermes_environment(),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                creationflags=0x08000000 if sys.platform == 'win32' else 0)
            try:
                output, _ = await asyncio.wait_for(process.communicate(), 12)
            finally:
                await stop_process(process)
        except (OSError, TimeoutError):
            return
        for line in output.decode('utf-8', errors='replace').splitlines():
            if line.startswith(f'{provider}: logged '):
                self.ai_credential = (provider, line == f'{provider}: logged in')
                return

    async def read_installer(self, process, log):
        while line := await process.stdout.readline():
            log.write(line)
            log.flush()
            match = STAGE_MARKER.fullmatch(line.strip())
            if match and (stage := match[2].decode()) in HERMES_STAGES:
                self.mark_install(stage, completed=match[1] == b'done')
            elif (transfer := TRANSFER_MARKER.fullmatch(line.strip())):
                self.install_progress = dict(self.install_progress, transferred=int(transfer[1]))
        return await process.wait()

    async def _prepare_hermes(self):
        from .setup_wizard import stop_process

        env = bootstrap_environment()
        windows = sys.platform == 'win32'
        flags = 0x08000000 if windows else 0
        dedicated = HERMES_HOME / 'bin' / ('hermes.exe' if windows else 'hermes')
        override = bool(os.environ.get('HERMES_BIN'))
        # A different Windows checkout has its own dependency store. Probing
        # it under A01's home would provision a second runtime before setup.
        candidates = [dedicated] if windows and not override else list(hermes_candidates())
        if not windows and not override and dedicated in candidates:
            candidates.remove(dedicated)
            candidates.insert(0, dedicated)
        probe_env = dict(env)
        if windows and not override:
            # The pinned installer provisions dependencies. This probe checks
            # that the committed runtime starts and can save a private setting.
            probe_env['HERMES_DISABLE_LAZY_INSTALLS'] = '1'

        async def probe(*, budget, per_candidate):
            installed = [candidate for candidate in candidates if candidate.is_file()]
            deadline = time.monotonic() + budget
            for index, candidate in enumerate(installed, 1):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self.install_progress = dict(self.install_progress, check=index, checks=len(installed))
                with INSTALL_LOG.open('ab') as log:
                    log.write(b'\nA01_SETUP verify Hermes config\n')
                    log.flush()
                    try:
                        process = await asyncio.create_subprocess_exec(
                            str(candidate), 'config', 'set', 'auth.adopt_external_logins', 'false',
                            env=probe_env, stdin=asyncio.subprocess.DEVNULL, stdout=log,
                            stderr=asyncio.subprocess.STDOUT, creationflags=flags)
                        try:
                            code = await asyncio.wait_for(process.wait(), min(remaining, per_candidate))
                            if code == 0:
                                return candidate
                            log.write(f'A01_SETUP verify exit {code}\n'.encode('ascii'))
                        finally:
                            await stop_process(process)
                    except TimeoutError:
                        log.write(b'A01_SETUP verify timeout\n')
                    except OSError:
                        log.write(b'A01_SETUP verify process could not start\n')
            return None

        candidate = await probe(budget=170, per_candidate=150)
        if candidate is not None:
            if candidate != find_hermes():
                save_config({'hermes_bin':str(candidate)})
            return
        if override:
            raise ValueError('Tanlangan Hermes ishga tushmadi. HERMES_BIN sozlamasini tekshiring.')
        root = Path(__file__).resolve().parents[2]
        if windows:
            args = ['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(root/'scripts/ensure-hermes.ps1')]
        elif sys.platform == 'darwin':
            args = ['/bin/bash', str(root/'scripts/ensure-hermes.sh')]
        else:
            raise ValueError('Hermes CLI’ni ushbu operatsion tizimga o‘rnating.')
        self.mark_install('installer')
        try:
            with INSTALL_LOG.open('wb') as log:
                process = await asyncio.create_subprocess_exec(*args, env=env, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT, creationflags=flags, limit=1024 * 1024)
                try:
                    await asyncio.wait_for(self.read_installer(process, log), 1200)
                finally:
                    await stop_process(process)
        except TimeoutError:
            raise ValueError('Hermes o‘rnatish vaqti tugadi. Qolgan bosqichni qayta urinib ko‘ring.') from None
        except OSError:
            raise ValueError('Hermes o‘rnatuvchisi ochilmadi. O‘rnatish jurnalini tekshiring.') from None
        if process.returncode:
            stage = self.install_progress.get('stage')
            if stage in ('installer', 'repository'):
                raise ValueError('Hermes fayllari yuklanmadi. Internet va GitHub ulanishini tekshirib, qayta urining.')
            if stage == 'prerequisites' and sys.platform == 'darwin':
                raise ValueError('Mac’dagi A01 Python vositalari topilmadi. A01’ni Applications papkasidan qayta oching.')
            raise ValueError('Hermes o‘rnatish bosqichi tugamadi. O‘rnatish jurnalini oching yoki qayta urinib ko‘ring.')
        self.mark_install('verify')
        candidate = await probe(budget=170, per_candidate=150)
        if candidate is None:
            raise ValueError('Hermes profilini tayyorlab bo‘lmadi. Papkaga yozish ruxsatini va o‘rnatish jurnalini tekshiring.')
        save_config({'hermes_bin':str(candidate), 'ai_verified':False})

    async def choose_ai(self, provider, model, key='', consent=False):
        if not re.fullmatch(r'[a-zA-Z0-9_.:/-]{1,120}', model):
            raise ValueError('Model nomini tekshiring.')
        if self.ai_check.get('phase') == 'running':
            raise ValueError('AI javobi tekshirilmoqda. Natijani kuting.')
        if provider in {'openai-codex', 'anthropic-subscription'}:
            result = await self.wizard.start_auth('anthropic' if provider == 'anthropic-subscription' else provider,
                model, consent, open_browser=open_browser, on_config_error=self.hermes_config_error)
            self.ai_check = {}
            self.ai_check_task = asyncio.create_task(self.verify_login(self.wizard.auth_task))
            return result
        if provider not in {'openrouter','anthropic'}:
            raise ValueError('AI provayderini tanlang.')
        await self.wizard.ensure_stopped()
        if self.wizard.auth.get('phase') == 'waiting':
            raise ValueError('Avval joriy kirishni tugating yoki bekor qiling.')
        self.ai_check = {}
        variable = 'OPENROUTER_API_KEY' if provider == 'openrouter' else 'ANTHROPIC_API_KEY'
        candidate = key or configured_secret(variable) or ''
        if provider == 'openrouter':
            await self.check_router_key(candidate)
        elif not re.fullmatch(r'sk-ant-(?:api|usr)[A-Za-z0-9_-]{10,480}', candidate):
            raise ValueError('Claude Console’dan olingan API kalitini kiriting.')
        for setting, value in [('auth.adopt_external_logins','false'), ('fallback_providers','[]')]:
            await self.wizard.configure(setting, value)
        result = await self.test_ai(model=model, api=(provider, candidate))
        for setting, value in [('model.provider',provider), ('model.default',model)]:
            await self.wizard.configure(setting, value)
        if key:
            save_secret(variable, key)
        models = dict(CONFIG.get('desktop_ai_models', {}), **{provider: model})
        settings = {'hermes_provider':provider,'hermes_model':model,'ai_connected':True,'ai_verified':True,
                    'anthropic_api_enabled':provider=='anthropic', 'desktop_ai_models':models}
        if provider == 'openrouter':
            settings['desktop_router_model'] = model
        save_config(settings)
        self.wizard.auth = {'phase':'idle','urls':[],'code':'','provider':''}
        return result

    async def verify_login(self, auth_task):
        await asyncio.shield(auth_task)
        async with self.ai_lock:
            if self.wizard.auth_task is not auth_task or self.wizard.auth.get('phase') != 'connected':
                return
            self.ai_credential = (self.wizard.auth['provider'], True)
            self.ai_check = {'phase':'running'}
            try:
                await self.test_ai()
                self.ai_check = {'phase':'done'}
            except ValueError as error:
                self.ai_check = {'phase':'error', 'message':str(error)}
            except Exception:
                self.ai_check = {'phase':'error', 'message':'AI javobi tekshirilmadi. Sinovni qayta boshlang.'}

    async def save_ai_model(self, provider, model):
        current = CONFIG['hermes_provider']
        if current == 'anthropic' and not CONFIG.get('anthropic_api_enabled'):
            current = 'anthropic-subscription'
        if current != provider or not CONFIG.get('ai_connected'):
            raise ValueError('Avval tanlangan AI hisobini ulang.')
        if not re.fullmatch(r'[a-zA-Z0-9_.:/-]{1,120}', model):
            raise ValueError('Ro‘yxatdan model tanlang.')
        if self.wizard.auth.get('phase') == 'waiting':
            raise ValueError('Avval hisobga kirishni tugating.')
        if model == CONFIG['hermes_model'] and CONFIG.get('ai_verified'):
            return {}
        result = await self.test_ai(model=model)
        await self.wizard.change_model(model, verified=True)
        return result

    async def prepare_claude(self):
        from .setup_wizard import stop_process

        executable = str(find_hermes())
        options = {'env': bootstrap_environment(), 'stdin': asyncio.subprocess.DEVNULL,
                   'creationflags': 0x08000000 if sys.platform == 'win32' else 0}
        try:
            status = await asyncio.create_subprocess_exec(executable, 'pm', 'status',
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, **options)
            try:
                stdout, _ = await asyncio.wait_for(status.communicate(), 20)
                if status.returncode == 0:
                    receipt = json.loads(stdout)
                    if (isinstance(receipt, dict) and receipt.get('outcome') == 'ok'
                            and 'anthropic' in (receipt.get('feature_list') or [])):
                        return
            finally:
                await stop_process(status)
        except (ValueError, OSError, TimeoutError):
            # Older installations may not yet have a package-manager receipt.
            pass
        try:
            with INSTALL_LOG.open('ab') as log:
                log.write(b'\nA01_SETUP prepare Claude (Anthropic SDK)\n')
                log.flush()
                install = await asyncio.create_subprocess_exec(executable, 'pm', 'install', '--extra', 'anthropic',
                    stdout=log, stderr=asyncio.subprocess.STDOUT, **options)
                try:
                    if await asyncio.wait_for(install.wait(), CLAUDE_PREPARE_TIMEOUT) == 0:
                        return
                finally:
                    await stop_process(install)
        except (OSError, TimeoutError):
            pass
        raise ValueError('Hermes Claude modulini tayyorlay olmadi. Internetni tekshirib, AI javobini qayta sinang.')

    async def test_ai(self, *, model=None, api=None):
        from .hermes_tasks import HERMES_MISSING, run_task
        provider = api[0] if api else CONFIG.get('hermes_provider')
        subscription = api is None and (provider == 'openai-codex'
                                         or provider == 'anthropic' and not CONFIG.get('anthropic_api_enabled'))
        if api is None and (not CONFIG.get('ai_connected') or not self.credentials_available(provider)):
            raise ValueError('Avval AI hisobini ulang.')
        if provider == 'anthropic':
            # Install outside the inference worker so a cold dependency download
            # and the runtime switch do not consume the response deadline.
            await self.prepare_claude()
        result = await run_task('Say Salom! and nothing else.',
            session_key='setup-test', learn=False, model=model, api=api, timeout=AI_TEST_TIMEOUT, reasoning='none')
        answer = (result.get('text') or '').strip()
        if not result.get('ok') or not answer:
            if result.get('error') == HERMES_MISSING:
                raise ValueError(HERMES_MISSING)
            if model is None and result.get('error_code') != 'timeout':
                await self.check_ai_credentials()
                save_config({'ai_verified':False})
                if self.ai_credential == (provider, False):
                    self.wizard.auth = {'phase':'idle','urls':[],'code':'','provider':''}
                if not self.credentials_available(provider):
                    raise ValueError('AI hisobining sessiyasi tugagan. Hisobga qayta kiring.')
            raise ValueError(ai_test_error(result, provider, subscription))
        if model is None:
            save_config({'ai_verified':True})
        return {'text':answer[:500]}

    async def router(self, key, model):
        if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,120}', model):
            raise ValueError('OpenRouter model nomini tekshiring.')
        candidate = key or configured_secret('OPENROUTER_API_KEY') or ''
        await self.check_router_key(candidate)
        if key:
            save_secret('OPENROUTER_API_KEY', key)
        save_config({'desktop_router_model': model})
        return {'verified':True}

    async def check_router_key(self, candidate):
        if not re.fullmatch(r'sk-or-[A-Za-z0-9_-]{20,150}', candidate):
            raise ValueError('OpenRouter API kalitini tekshiring.')
        await request('https://openrouter.ai/api/v1/key', key=candidate, service='OpenRouter')

    async def save_router_speech(self, data, key):
        catalogs, chat = await asyncio.gather(openrouter_audio.speech_catalog(), openrouter_audio.catalog('chat'))
        stt = data.get('stt')
        tts = next((row for row in catalogs['tts'] if row['id'] == data.get('tts')), None)
        voice, live_model = data.get('speaker'), data.get('live_model')
        if stt not in {row['id'] for row in catalogs['stt']} or not tts or voice not in tts['voices']:
            raise ValueError('OpenRouter ro‘yxatidan STT, TTS va ovozni tanlang.')
        if live_model not in {row['id'] for row in chat}:
            raise ValueError('OpenRouter ro‘yxatidan jonli suhbat modelini tanlang.')
        await self.router(key, CONFIG.get('desktop_router_model', 'openrouter/auto'))
        save_config({'router_stt_model':stt, 'router_tts_model':tts['id'], 'router_tts_voice':voice,
                     'router_tts_format':tts['format'], 'router_live_model':live_model})
        return {'verified':True}

    async def save_chat_speech(self, data, key):
        if data.get('provider') == 'openrouter':
            openrouter_audio.api_key()
            save_config({'chat_speech_provider':'openrouter'})
        elif data.get('provider') == 'gemini':
            stt, tts, speaker = (data.get(name) for name in ('stt', 'tts', 'speaker'))
            for value, options, current in (
                (stt, CHAT_STT, CONFIG['transcription_model']), (tts, CHAT_TTS, CONFIG['tts_model']),
                (speaker, GEMINI_VOICES, CONFIG['chat_tts_voice'] or CONFIG['voice']),
            ):
                if value != current and value not in options:
                    raise ValueError('Ro‘yxatdan STT, TTS va ovozni tanlang.')
            if key or not os.environ.get('GEMINI_API_KEY'):
                from google import genai

                def verify():
                    with genai.Client(api_key=key, http_options={'timeout': 10000}) as client:
                        client.models.get(model=stt)
                        client.models.get(model=tts)

                if not re.fullmatch(r'[A-Za-z0-9_.-]{10,500}', key) or key.startswith('sk-'):
                    raise ValueError('Google AI Studio API kalitini kiriting.')
                try:
                    await asyncio.wait_for(asyncio.to_thread(verify), 25)
                except Exception:
                    raise ValueError('Gemini kaliti yoki chat ovozi modellari tekshirilmadi.') from None
                save_secret('GEMINI_API_KEY', key)
            save_config({'chat_speech_provider':'gemini', 'transcription_model':stt,
                         'tts_model':tts, 'chat_tts_voice':speaker})
        else:
            raise ValueError('Chat ovozi xizmatini tanlang.')
        return {'verified':True}

    async def voice(self, provider, key, model, speaker=None, stt=None):
        if provider == 'openrouter':
            await openrouter_audio.request('/key', key=openrouter_audio.api_key())
            save_config({'desktop_voice_provider':provider, 'desktop_voice_verified':True})
            return {'verified':True}
        if provider not in ('gemini','openai') or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,100}', model):
            raise ValueError('Jonli ovoz provayderi va modelini tanlang.')
        variable = 'OPENAI_API_KEY' if provider == 'openai' else 'GEMINI_API_KEY'
        candidate = key or os.environ.get(variable, '')
        if candidate.startswith(('sk-or-', 'sk-ant-')):
            source = 'Google AI Studio' if provider == 'gemini' else 'OpenAI Platform'
            raise ValueError(f'Tanlangan jonli ovoz uchun {source} API kalitini kiriting.')
        if provider == 'gemini' and candidate.startswith('sk-'):
            raise ValueError('Gemini Live uchun Google AI Studio kalitini kiriting. OpenAI kaliti uchun OpenAI Realtime’ni tanlang.')
        if provider == 'openai' and candidate.startswith(('AQ.', 'AIza')):
            raise ValueError('Bu Google AI Studio kaliti. Ro‘yxatdan Gemini Live’ni tanlang.')
        if not re.fullmatch(r'[A-Za-z0-9_.-]{10,500}', candidate):
            source = 'Google AI Studio' if provider == 'gemini' else 'OpenAI Platform'
            raise ValueError(f'{source} sahifasidan API kalitini to‘liq nusxalab kiriting.')
        from .desktop_live import session_config
        current_voice = CONFIG['openai_live_voice'] if provider == 'openai' else CONFIG['voice']
        speaker = speaker or current_voice
        if speaker != current_voice and speaker not in (OPENAI_VOICES if provider == 'openai' else GEMINI_VOICES):
            raise ValueError('Ro‘yxatdan ovozni tanlang.')
        if provider == 'openai':
            from .desktop_realtime import connect
            stt = stt or CONFIG.get('openai_live_stt', OPENAI_STT[0])
            if stt not in OPENAI_STT:
                raise ValueError('Ro‘yxatdan OpenAI transkripsiya modelini tanlang.')
            async with connect(candidate, model, session_config('voice', speaker), speaker, stt=stt):
                pass
        else:
            from google import genai
            from .live_sessions import gemini_live_config

            model = gemini_live_model(model)
            try:
                with genai.Client(api_key=candidate, http_options={'api_version':'v1beta'}) as client:
                    try:
                        async with asyncio.timeout(18):
                            config = gemini_live_config(session_config('voice', speaker), model)
                            async with client.aio.live.connect(model=model, config=config):
                                pass
                    finally:
                        await client.aio.aclose()
            except Exception as error:
                raise ValueError(gemini_connection_error(error)) from None
        if key:
            save_secret(variable, key)
        settings = {'desktop_voice_provider':provider,'voice_provider':provider,'desktop_voice_verified':True,
                    'live_voice_enabled':True}
        if provider == 'openai':
            settings.update(desktop_openai_model=model, openai_live_model=model, openai_live_voice=speaker,
                            openai_live_stt=stt, telegram_openai_transport='realtime')
        else:
            settings.update(model=model, voice=speaker)
        save_config(settings)
        return {'verified':True}

    def permission_status(self):
        permissions = dict(CONFIG.get('desktop_permissions', {}))
        if sys.platform == 'darwin':
            for name in ('screen', 'control'):
                if permissions.get(name):
                    try:
                        require_desktop_permission(name)
                    except (ImportError, ValueError):
                        permissions[name] = False
        if not all(permissions.get(name) for name in ('screen', 'control')):
            permissions['telegram_control'] = False
        return permissions

    def permission(self, name):
        if name == 'microphone':
            import sounddevice
            with sounddevice.RawInputStream(channels=1, dtype='int16'):
                pass
        elif name == 'screen':
            require_desktop_permission(name, prompt=True)
            capture()
        elif name == 'control':
            require_desktop_permission(name, prompt=True)
            if sys.platform != 'darwin':
                from pynput import keyboard, mouse
                keyboard.Controller()
                mouse.Controller()
        elif name in ('wake', 'telegram_control'):
            permissions = self.permission_status()
            if name == 'wake' and not permissions.get('microphone'):
                raise ValueError('Avval mikrofonga ruxsat bering.')
            if name == 'telegram_control':
                if not permissions.get('screen'):
                    raise ValueError('Telegram orqali boshqarish uchun «Ekranni ko‘rish» ruxsatini yoqing.')
                if not permissions.get('control'):
                    raise ValueError('Telegram orqali boshqarish uchun «Kursor va klaviatura» ruxsatini yoqing.')
        else:
            raise ValueError('Noma’lum ruxsat.')
        permissions = dict(CONFIG.get('desktop_permissions', {}))
        permissions[name] = True
        save_config({'desktop_permissions':permissions})

    def open_permission_settings(self, action, name=None):
        if name is not None and name not in ('microphone', 'screen', 'control', 'sound'):
            raise ValueError('Tizim sozlamalari bo‘limi topilmadi.')
        if sys.platform == 'win32':
            pages = {'microphone': 'privacy-microphone', 'sound': 'sound'}
            if name in ('screen', 'control'):
                raise ValueError('Windows’da bu ruxsatni A01 oynasida yoqing.')
            os.startfile('ms-settings:' + pages[name or 'microphone'])
        elif sys.platform == 'darwin':
            panes = {'microphone': 'Privacy_Microphone', 'screen': 'Privacy_ScreenCapture',
                     'control': 'Privacy_Accessibility'}
            if name == 'sound':
                url = 'x-apple.systempreferences:com.apple.Sound-Settings.extension'
            else:
                if not name:
                    permissions = self.permission_status()
                    name = 'microphone' if action == 'microphone-settings' else next(
                        (permission for permission in panes if not permissions.get(permission)), None)
                url = 'x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension'
                if name:
                    url += '?' + panes[name]
            if subprocess.run(['/usr/bin/open', url], timeout=10).returncode:
                subprocess.run(['/usr/bin/open', '-a', 'System Settings'], check=True, timeout=10)

    async def bot_prepare(self, key):
        from .setup_bot import prepare
        details = await prepare(key)
        if not details.get('paired'):
            self.pending_bot = (key, details, time.monotonic() + 600)
            return {'username':details['username'], 'link':f"https://t.me/{details['username']}?start={details['code']}"}
        self.pending_bot = None
        return details

    async def bot_pair(self):
        from .setup_bot import pair
        if not self.pending_bot or time.monotonic() > self.pending_bot[2]:
            self.pending_bot = None
            raise ValueError('Telegram bog‘lash muddati tugadi. Tokenni qayta kiriting.')
        result = await pair(self.pending_bot[0], self.pending_bot[1])
        if result.get('paired'):
            self.pending_bot = None
        return result

    def bot_start(self):
        if CONFIG.get('desktop_bot_on_vps'):
            raise ValueError('Bu bot VPS’da ishlashi uchun sozlangan.')
        if self.bot_process and self.bot_process.poll() is None:
            return
        self.bot_process = subprocess.Popen([sys.executable,'-m','personal_agent.cli','telegram-bot'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=sys.platform != 'win32', creationflags=0x08000200 if sys.platform == 'win32' else 0)

    async def google_start(self, services):
        import webview
        from .desktop_accounts import GOOGLE_SCOPES
        if not services or any(name not in GOOGLE_SCOPES for name in services):
            raise ValueError('Ulanadigan Google xizmatini tanlang.')
        if self.google.get('phase') in {'selecting', 'waiting'}:
            raise ValueError('Google kirish oynasi allaqachon ochiq.')
        self.google = {'phase':'selecting'}
        try:
            files = await asyncio.to_thread(self.window().create_file_dialog, webview.FileDialog.OPEN,
                                            file_types=('Google OAuth JSON (*.json)',))
        finally:
            self.google = {}
        if not files:
            return {}
        self.google = {'phase':'waiting'}

        def opened(url):
            self.google['url'] = url

        async def connect_google():
            try:
                services_connected = await google_connect(files[0], services, opened)
                self.google = {'phase':'done', 'services':services_connected}
            except ValueError as error:
                self.google = {'phase':'error','message':str(error)}
            except TimeoutError:
                self.google = {'phase':'error','message':'Google tasdig‘i muddati tugadi. Qayta urinib ko‘ring.'}
            except Exception:
                self.google = {'phase':'error','message':'Google hisobi ulanmay qoldi. Internetni tekshirib, qayta urinib ko‘ring.'}
        self.google_task = asyncio.create_task(connect_google())
        return self.google

    async def deploy_start(self, args):
        from .desktop_deploy import deploy
        if self.deploy.get('phase') == 'working':
            raise ValueError('VPS o‘rnatilishi davom etmoqda.')
        def progress(message):
            self.deploy = {'phase':'working','message':message}
        progress('VPS bilan bog‘lanmoqda…')
        async def publish():
            try:
                result = await asyncio.to_thread(deploy, args, progress)
                self.deploy = {'phase':'done','message':f"Bot {result['host']} VPS’da ishga tushdi."}
            except ValueError as error:
                self.deploy = {'phase':'error','message':str(error)}
            except Exception:
                self.deploy = {'phase':'error','message':'VPS o‘rnatilishi tugamadi. Server holatini tekshiring.'}
        asyncio.create_task(publish())
        return self.deploy

    async def handle(self, action, data):
        key = data.get('key', '').strip()
        if action == 'status': return self.status()
        if action == 'runtime-status': return self.runtime_status()
        if action == 'permission':
            try: await asyncio.to_thread(self.permission, data['name'])
            except ValueError: raise
            except Exception: raise ValueError('Qurilma yoki tizim ruxsati tekshirilmadi. Tizim sozlamalarini oching.') from None
            return self.status()
        if action == 'permission-all':
            errors = []
            permissions = self.permission_status()
            for name in ('microphone', 'screen', 'control'):
                if permissions.get(name):
                    continue
                try:
                    await asyncio.to_thread(self.permission, name)
                except ValueError as exc:
                    errors.append(str(exc))
                except Exception:
                    labels = {'microphone': 'Mikrofon', 'screen': 'Ekran', 'control': 'Kursor va klaviatura'}
                    errors.append(labels[name] + ' ruxsati tekshirilmadi.')
            if errors:
                raise ValueError(' '.join(errors))
            return self.status()
        if action == 'permission-off':
            permissions = dict(CONFIG.get('desktop_permissions', {}))
            name = data['name']
            if name not in ('microphone', 'screen', 'control', 'wake', 'telegram_control'):
                raise ValueError('Noma’lum ruxsat.')
            permissions[name] = False
            if name == 'microphone':
                permissions['wake'] = False
            if name in ('screen', 'control'):
                permissions['telegram_control'] = False
            save_config({'desktop_permissions':permissions})
            return self.status()
        if action in {'permission-settings', 'microphone-settings'}:
            await asyncio.to_thread(self.open_permission_settings, action, data.get('name'))
            return {}
        if action == 'open-link':
            await open_browser(data['url'])
            return {}
        if action == 'ai-install': await self.prepare_hermes(); return self.status()
        if action == 'ai-prepare':
            self.start_hermes()
            return self.runtime_status()
        if action == 'install-log':
            if not INSTALL_LOG.is_file():
                raise ValueError('O‘rnatish jurnali hali yaratilmagan.')
            if sys.platform == 'win32':
                os.startfile(INSTALL_LOG)
            elif sys.platform == 'darwin':
                await asyncio.to_thread(subprocess.run, ['/usr/bin/open', '-t', str(INSTALL_LOG)], check=True)
            return {}
        if action == 'ai-connect':
            if not self.runtime_status()['hermes_ready']:
                raise ValueError('Hermes tayyorlanishini kuting yoki pastdagi «Qayta urinish» tugmasini bosing.')
            async with self.ai_lock:
                try:
                    return await self.choose_ai(data['provider'], data['model'], key, data.get('consent'))
                except HermesConfigurationError as error:
                    self.hermes_config_error(error)
                    raise
        if action == 'ai-model':
            async with self.ai_lock:
                try:
                    return await self.save_ai_model(data['provider'], data['model'])
                except HermesConfigurationError as error:
                    self.hermes_config_error(error)
                    raise
        if action == 'ai-auth-code': return await self.wizard.auth_input(data['code'])
        if action == 'ai-test':
            async with self.ai_lock:
                self.ai_check = {}
                return await self.test_ai()
        if action == 'ai-cancel': return await self.wizard.cancel_auth()
        if action == 'router': return await self.router(key, data.get('model') or 'openrouter/auto')
        if action == 'router-models': return await openrouter_audio.catalog('chat')
        if action == 'router-audio-models': return await openrouter_audio.speech_catalog()
        if action == 'router-speech': return await self.save_router_speech(data, key)
        if action == 'chat-speech': return await self.save_chat_speech(data, key)
        if action == 'voice':
            return await self.voice(data['provider'], key, data.get('model', ''), data.get('speaker'), data.get('stt'))
        if action == 'bot': return await self.bot_prepare(key)
        if action == 'bot-pair': return await self.bot_pair()
        if action == 'bot-start':
            self.bot_start()
            save_config({'desktop_start_bot':True})
            return {}
        if action == 'bot-restart':
            from .setup_bot import record, stop
            if CONFIG.get('desktop_bot_on_vps') or not record().get('chat_id'):
                raise ValueError('Avval Telegram botni shu kompyuterga ulang.')
            stop()
            self.bot_process = None
            self.bot_start()
            return {}
        if action == 'bot-stop':
            save_config({'desktop_start_bot':False})
            from .setup_bot import stop
            await asyncio.to_thread(stop)
            return {}
        if action == 'telegram-code': return await self.wizard.telegram_code(data)
        if action == 'telegram-repair': return await self.wizard.repair_telegram(data)
        if action == 'telegram-autostart':
            enabled = data.get('enabled')
            if type(enabled) is not bool:
                raise ValueError('Telegram uchun avtomatik ishga tushirishni tanlang.')
            save_config({'desktop_start_telegram':enabled})
            return {}
        if action == 'telegram-verify': return await self.wizard.telegram_verify(data)
        if action == 'telegram-owner': return await self.wizard.telegram_owner(data['username'])
        if action == 'telegram-cancel': await self.wizard.disconnect_telegram(); return {}
        if action.startswith('instagram-'):
            return await self.instagram.handle(action.removeprefix('instagram-'), data)
        if action == 'google': return await self.google_start(data['services'])
        if action == 'google-cancel':
            if self.google_task and not self.google_task.done():
                self.google_task.cancel()
                await asyncio.gather(self.google_task, return_exceptions=True)
            self.google = {}
            return {}
        if action == 'google-read': return await google_read(data['name'])
        if action == 'vps-probe':
            from .desktop_deploy import ssh_probe
            return {'fingerprint':await asyncio.to_thread(ssh_probe, data)}
        if action == 'vps-deploy': return await self.deploy_start(data)
        if action == 'finish':
            from .setup_bot import record
            from .onboarding import install_skill
            status = self.runtime_status()
            if not status['ai_verified'] or not status['hermes_ready']:
                raise ValueError('Avval AI hisobini ulang va javobini tekshiring.')
            if data.get('start_bot') and not record().get('chat_id'):
                raise ValueError('Avval Telegram botni ulang.')
            await self.wizard.disconnect_telegram()
            if data.get('start_telegram') is True and not self.wizard.status()['telegram_connected']:
                raise ValueError('Telegram akkauntini ulashni yakunlang.')
            await asyncio.to_thread(install_skill)
            from .hindsight_memory import configuration
            await asyncio.to_thread(configuration,APP_HOME/"data",True)
            if data.get('start_bot') is True:
                self.bot_start()
            save_config({'desktop_setup_completed':True,'setup_completed':True,'desktop_start_bot':bool(data.get('start_bot'))})
            return {}
        raise ValueError('Noma’lum sozlash amali.')
