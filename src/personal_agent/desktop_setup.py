"""Native setup routes. Only the desktop webview can invoke these handlers."""
import asyncio
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

from .desktop_accounts import google_connect, google_read, google_record, instagram, request
from .setup_wizard import SetupWizard, save_secret
from .voice_common import APP_HOME, CONFIG, HERMES_HOME, find_hermes, hermes_candidates, save_config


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


class DesktopSetup:
    def __init__(self, window):
        self.window = window
        self.wizard = SetupWizard()
        self.pending_bot = None
        self.google = {}
        self.google_task = None
        self.deploy = {}
        self.bot_process = None
        self.install_task = None
        self.install_lock = asyncio.Lock()
        self.hermes_ready = False
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()

    def invoke(self, action, data):
        call = asyncio.run_coroutine_threadsafe(self.handle(action, data), self.loop)
        return call.result(1500 if action == 'ai-install' else 70)

    def close(self):
        future = asyncio.run_coroutine_threadsafe(self.cleanup(), self.loop)
        try:
            future.result(5)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)

    async def cleanup(self):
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
        telegram_runtime = runtime() if setup['telegram_connected'] else {}
        voice_provider = CONFIG.get('desktop_voice_provider', 'gemini')
        voice_key = bool(os.environ.get('OPENAI_API_KEY' if voice_provider == 'openai' else 'GEMINI_API_KEY'))
        return setup | {
            'desktop_completed':bool(CONFIG.get('desktop_setup_completed') and setup['ai_verified'] and setup['hermes_installed']),
            'hermes_ready':self.hermes_ready and setup['hermes_installed'],
            'ai_auth_mode': 'api' if CONFIG.get('anthropic_api_enabled') else 'oauth',
            'telegram_running':bool(telegram_runtime.get('running')),
            'telegram_ready':bool(telegram_runtime.get('ready')),
            'permissions':CONFIG.get('desktop_permissions', {}), 'platform':sys.platform,
            'ai_model':CONFIG['hermes_model'], 'router':bool(os.environ.get('OPENROUTER_API_KEY')),
            'router_model':CONFIG.get('desktop_router_model', 'openrouter/auto'),
            'voice_provider':voice_provider, 'voice_key_present':voice_key,
            'openai_model':CONFIG.get('desktop_openai_model', 'gpt-realtime-2.1'), 'gemini_model':CONFIG['model'],
            'voice_ready':bool(CONFIG.get('desktop_voice_verified') and voice_key),
            'telegram_voice_ready':bool(os.environ.get('GEMINI_API_KEY')),
            'bot':record().get('username', ''), 'bot_running':running, 'bot_vps':CONFIG.get('desktop_bot_on_vps'),
            'instagram':bool(os.environ.get('INSTAGRAM_ACCESS_TOKEN')),
            'google_services':google_record().get('services', []), 'google':self.google,
            'deploy':self.deploy}

    async def prepare_hermes(self):
        async with self.install_lock:
            if self.hermes_ready and find_hermes().is_file():
                return
            self.install_task = asyncio.current_task()
            self.hermes_ready = False
            try:
                await self._prepare_hermes()
                self.hermes_ready = True
            finally:
                self.install_task = None

    async def _prepare_hermes(self):
        from .setup_wizard import stop_process

        async def probe():
            for candidate in hermes_candidates():
                if not candidate.is_file():
                    continue
                try:
                    process = await asyncio.create_subprocess_exec(str(candidate), 'auth', 'add', '--help',
                        env=env, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                        creationflags=flags)
                    try:
                        if await asyncio.wait_for(process.wait(), 35) == 0:
                            return candidate
                    finally:
                        await stop_process(process)
                except (OSError, TimeoutError):
                    continue
            return None

        env = dict(os.environ, HERMES_HOME=str(HERMES_HOME), PYTHONUTF8='1')
        env.pop('PYTHONPATH', None)
        flags = 0x08000000 if sys.platform == 'win32' else 0
        candidate = await probe()
        if candidate is not None:
            if candidate != find_hermes():
                save_config({'hermes_bin':str(candidate)})
            return
        if os.environ.get('HERMES_BIN'):
            raise ValueError('Tanlangan Hermes ishga tushmadi. HERMES_BIN sozlamasini tekshiring.')
        root = Path(__file__).resolve().parents[2]
        if sys.platform == 'win32':
            args = ['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(root/'scripts/ensure-hermes.ps1')]
        elif sys.platform == 'darwin':
            args = ['/bin/bash', str(root/'scripts/ensure-hermes.sh')]
        else:
            raise ValueError('Hermes CLI’ni ushbu operatsion tizimga o‘rnating.')
        try:
            with (APP_HOME/'hermes-install.log').open('wb') as log:
                process = await asyncio.create_subprocess_exec(*args, env=env, stdout=log,
                    stderr=asyncio.subprocess.STDOUT, creationflags=flags)
                try:
                    await asyncio.wait_for(process.wait(), 1200)
                finally:
                    await stop_process(process)
            candidate = await probe() if not process.returncode else None
        except (OSError, TimeoutError):
            candidate = None
        if candidate is None:
            message = 'Hermes o‘rnatilmadi. Internet va bo‘sh disk joyini tekshiring.'
            if sys.platform == 'darwin':
                message += ' Mac Git yoki Command Line Tools o‘rnatishni so‘rasa, yakunlab qayta urining.'
            raise ValueError(message + ' Texnik jurnal: hermes-install.log.')
        save_config({'hermes_bin':str(candidate), 'ai_verified':False})

    async def choose_ai(self, provider, model, key='', consent=False):
        if not re.fullmatch(r'[a-zA-Z0-9_.:/-]{1,120}', model):
            raise ValueError('Model nomini tekshiring.')
        await self.wizard.ensure_stopped()
        if provider in {'openai-codex', 'anthropic-subscription'}:
            return await self.wizard.start_auth('anthropic' if provider == 'anthropic-subscription' else provider,
                                                model, consent)
        if provider not in {'openrouter','anthropic'}:
            raise ValueError('AI provayderini tanlang.')
        if self.wizard.auth.get('phase') == 'waiting':
            raise ValueError('Avval joriy ChatGPT loginini tugating yoki bekor qiling.')
        if key or not os.environ.get('OPENROUTER_API_KEY' if provider == 'openrouter' else 'ANTHROPIC_API_KEY'):
            if provider == 'openrouter':
                await self.router(key, model)
            else:
                save_secret('ANTHROPIC_API_KEY', key)
        for setting, value in [('auth.adopt_external_logins','false'), ('model.provider',provider),
                               ('model.default',model), ('fallback_providers','[]')]:
            await self.wizard.configure(setting, value)
        save_config({'hermes_provider':provider,'hermes_model':model,'ai_connected':True,'ai_verified':False,
                     'anthropic_api_enabled':provider=='anthropic'})
        return await self.test_ai()

    async def test_ai(self):
        from .hermes_tasks import run_task
        if not CONFIG.get('ai_connected'):
            raise ValueError('Avval AI hisobini ulang.')
        if CONFIG.get('hermes_provider') == 'anthropic' and CONFIG.get('anthropic_api_enabled') and not os.environ.get('ANTHROPIC_API_KEY'):
            raise ValueError('Claude Console API kalitini kiriting.')
        result = await asyncio.wait_for(run_task('Respond with one short Uzbek greeting. Use no tools.',
            learn=False), 55)
        if not result.get('ok'):
            raise ValueError('AI javob bermadi. Model nomi, kalit yoki obunadagi foydalanish huquqini tekshiring.')
        save_config({'ai_verified':True})
        return {'text':result.get('text', '')[:500]}

    async def router(self, key, model):
        if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,120}', model):
            raise ValueError('OpenRouter model nomini tekshiring.')
        candidate = key or os.environ.get('OPENROUTER_API_KEY', '')
        if not re.fullmatch(r'sk-or-[A-Za-z0-9_-]{20,150}', candidate):
            raise ValueError('OpenRouter API kalitini tekshiring.')
        await request('https://openrouter.ai/api/v1/key', key=candidate, service='OpenRouter')
        if key:
            save_secret('OPENROUTER_API_KEY', key)
        save_config({'desktop_router_model': model})
        return {'verified':True}

    async def voice(self, provider, key, model):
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
        if provider == 'openai':
            from .desktop_realtime import connect
            async with connect(candidate, model, session_config('voice', CONFIG['openai_live_voice']), CONFIG['openai_live_voice']):
                pass
        else:
            from google import genai
            try:
                with genai.Client(api_key=candidate, http_options={'api_version':'v1beta'}) as client:
                    try:
                        async with asyncio.timeout(18):
                            async with client.aio.live.connect(model=model, config=session_config('voice', CONFIG['voice'])):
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
            settings.update(desktop_openai_model=model,openai_live_model=model,telegram_openai_transport='realtime')
        else:
            settings['model'] = model
        save_config(settings)
        return {'verified':True}

    def permission(self, name):
        if name == 'microphone':
            import sounddevice
            with sounddevice.RawInputStream(channels=1, dtype='int16'):
                pass
        elif name == 'screen':
            if sys.platform == 'darwin':
                from Quartz import CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess
                if not CGPreflightScreenCaptureAccess() and not CGRequestScreenCaptureAccess():
                    raise ValueError('System Settings’da Screen Recording ruxsatini bering. Ilovani qayta ochish kerak bo‘lishi mumkin.')
            from .desktop_controls import capture
            capture()
        elif name == 'control':
            if sys.platform == 'darwin':
                from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
                if not AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt:True}):
                    raise ValueError('System Settings’da Accessibility ruxsatini bering.')
            from pynput.keyboard import Controller
            Controller()
        else:
            raise ValueError('Noma’lum ruxsat.')
        permissions = dict(CONFIG.get('desktop_permissions', {}))
        permissions[name] = True
        save_config({'desktop_permissions':permissions})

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
        if self.google_task and not self.google_task.done():
            raise ValueError('Google kirish oynasi allaqachon ochiq.')
        files = await asyncio.to_thread(self.window().create_file_dialog, webview.FileDialog.OPEN)
        if not files:
            return {}
        self.google = {'phase':'waiting'}
        async def connect_google():
            try:
                services_connected = await google_connect(files[0], services, lambda _: None)
                self.google = {'phase':'done', 'services':services_connected}
            except (ValueError, TimeoutError) as error:
                self.google = {'phase':'error','message':str(error) or 'Google login vaqti tugadi.'}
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
        if action == 'permission':
            try: await asyncio.to_thread(self.permission, data['name'])
            except ValueError: raise
            except Exception: raise ValueError('Qurilma yoki tizim ruxsati tekshirilmadi. Tizim sozlamalarini oching.') from None
            return self.status()
        if action == 'permission-off':
            permissions = dict(CONFIG.get('desktop_permissions', {}))
            permissions[data['name']] = False
            save_config({'desktop_permissions':permissions})
            return self.status()
        if action in {'permission-settings', 'microphone-settings'}:
            if sys.platform == 'win32':
                os.startfile('ms-settings:privacy-microphone')
            elif sys.platform == 'darwin':
                await asyncio.to_thread(subprocess.run, ['/usr/bin/open', '-a', 'System Settings'], check=True)
            return {}
        if action == 'open-link':
            url = data['url']
            parsed = urlsplit(url)
            hosts = {'auth.openai.com','openrouter.ai','t.me','platform.openai.com','aistudio.google.com',
                     'platform.claude.com','console.anthropic.com','my.telegram.org','developers.facebook.com','console.cloud.google.com'}
            if parsed.scheme != 'https' or parsed.netloc not in hosts:
                raise ValueError('Havola ruxsat etilmagan.')
            await asyncio.to_thread(webbrowser.open, url)
            return {}
        if action == 'ai-install': await self.prepare_hermes(); return self.status()
        if action == 'ai-connect':
            await self.prepare_hermes()
            return await self.choose_ai(data['provider'], data['model'], key, data.get('consent'))
        if action == 'ai-auth-code': return await self.wizard.auth_input(data['code'])
        if action == 'ai-test': return await self.test_ai()
        if action == 'ai-cancel': return await self.wizard.cancel_auth()
        if action == 'router': return await self.router(key, data.get('model') or 'openrouter/auto')
        if action == 'voice': return await self.voice(data['provider'], key, data['model'])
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
        if action == 'telegram-verify': return await self.wizard.telegram_verify(data)
        if action == 'telegram-owner': return await self.wizard.telegram_owner(data['username'])
        if action == 'telegram-cancel': await self.wizard.disconnect_telegram(); return {}
        if action == 'instagram': return await instagram(key)
        if action == 'google': return await self.google_start(data['services'])
        if action == 'google-read': return await google_read(data['name'])
        if action == 'vps-probe':
            from .desktop_deploy import ssh_probe
            return {'fingerprint':await asyncio.to_thread(ssh_probe, data)}
        if action == 'vps-deploy': return await self.deploy_start(data)
        if action == 'finish':
            from .setup_bot import record
            from .onboarding import install_skill
            if not CONFIG.get('ai_verified'):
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
