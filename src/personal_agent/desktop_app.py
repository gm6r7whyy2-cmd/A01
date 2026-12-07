"""Native desktop control panel. Closing the window never stops the agent."""
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from filelock import FileLock, Timeout

from . import __version__
from .voice_common import APP_HOME, instance_environment
from .windows_identity import background_process_options


class DesktopApi:
    def __init__(self, local_home=None, remote_alias=None):
        self._home = Path(local_home or APP_HOME).resolve()
        from .desktop_updates import Updates
        self._updates = Updates(self._home)
        self._campaign = None
        self._phone = None
        self._subagent_telegram = None
        self._subagent_voice = None
        from .desktop_config import load, validate
        config=load(self._home)
        config=validate(remote_alias or config['ssh_alias'],config['remote_wrapper'])
        self._remote = config['ssh_alias']
        self._remote_wrapper = config['remote_wrapper']
        self._server_enabled = bool(remote_alias or (self._home / 'desktop.json').is_file())
        self._window = None
        from .hud_translation import UzbekDisplay
        self._uzbek_display = UzbekDisplay()
        self._cache = {}
        if not self._server_enabled:
            self._cache['server'] = {'data': None, 'configured': False,
                                     'error': 'VPS ulanishi sozlanmagan.'}
        self._refreshing = set()
        self._lock = threading.RLock()
        self._operation_lock = threading.Lock()
        self._observation_process = None
        self._closing = False
        self._operation = None
        self._files = {}
        self._setup = None
        self._trend_radar = None
        from .desktop_cameras import DesktopCameras
        from .desktop_live import DesktopLive
        self._cameras = DesktopCameras(self._home)
        self._live = DesktopLive(self._rpc, cameras=self._cameras)

    def _telegram_for_subagents(self):
        from .subagent_telegram import SubagentTelegram
        with self._lock:
            if self._subagent_telegram is None:
                self._subagent_telegram = SubagentTelegram()
            return self._subagent_telegram

    def _run(self, command, *, input=None, timeout=35, local=False):
        env = instance_environment(self._home)
        result = subprocess.run(command, input=input, capture_output=True, text=True, encoding='utf-8',
            errors='replace', timeout=timeout, env=env,
            **background_process_options())
        if result.returncode:
            raise RuntimeError((result.stderr.strip() or result.stdout.strip() or 'Buyruq bajarilmadi')[-500:])
        return result.stdout

    def _rpc(self, environment, action, args=None, timeout=35):
        if environment not in ('local', 'server'):
            raise ValueError('Noto‘g‘ri muhit')
        args = args or {}
        if environment == 'local' and action in ('live-work', 'live-work-now'):
            setup = self._setup.invoke('status', {}) if self._setup else {}
            if not setup.get('hermes_ready'):
                raise ValueError('Vazifalar uchun Hermes tayyor bo‘lishi kerak. A01 pastki panelidagi holatni tekshiring.')
            if not setup.get('ai_verified'):
                raise ValueError('Vazifalar uchun Ulanishlar → AI hisobi bo‘limida hisobga kiring va AI javobini sinang.')
        if environment == 'local' and action in ('desktop-job', 'live-work-now'):
            args = {**args, 'standalone_local': True}
        if environment == 'local' and self._home == APP_HOME and action in {'snapshot', 'subagent-roster'}:
            # Both views read local files and SQLite on a background thread.
            from .desktop_rpc import dispatch
            return dispatch(action, args)
        request = json.dumps({'action': action, 'args': args}, ensure_ascii=False)
        if environment == 'local':
            command = [self._worker_python(), '-m', 'personal_agent.cli', 'desktop-rpc']
        else:
            if not self._server_enabled:
                raise ValueError('VPS ulanishi sozlanmagan.')
            command = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=7', self._remote,
                       self._remote_wrapper + ' desktop-rpc']
        try:
            output = self._run(command, input=request, timeout=timeout)
        except RuntimeError as error:
            if environment == 'server' and 'no such file or directory' in str(error).lower():
                raise RuntimeError('VPS’dagi yordamchi fayli topilmadi. Server ulanish sozlamasini tekshiring.') from None
            raise
        try:
            result = json.loads(output)
        except ValueError:
            raise RuntimeError('Xizmatdan noto‘g‘ri javob keldi. Ulanishni yangilang.') from None
        if isinstance(result, dict) and result.get('ok') is False:
            raise RuntimeError(result.get('error') or result.get('detail') or 'Amal bajarilmadi')
        if action in ('desktop-job', 'live-work-now', 'agent-delegate') and isinstance(result, dict):
            job = result.get('job') or {}
            if job.get('standalone') and job.get('status') == 'scheduled':
                def execute():
                    try:
                        self._rpc(environment, 'desktop-job-execute', {'id': job['id']}, timeout=None)
                    finally:
                        self._refresh(environment)
                threading.Thread(target=execute, daemon=True).start()
        return result

    @staticmethod
    def _worker_python():
        # A pythonw venv launcher starts a second GUI process on Windows.
        executable = Path(sys.executable)
        if executable.name.lower() == 'pythonw.exe':
            return str(executable.with_name('python.exe'))
        return sys.executable

    def _load_observations(self):
        # Native WebView shutdown must not wait for external camera feeds.
        env = dict(os.environ, HPA_HOME=str(self._home), PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
        with self._lock:
            if self._closing or self._observation_process is not None:
                raise RuntimeError('Xarita yangilanishi band.')
            process = subprocess.Popen([self._worker_python(), '-m', 'personal_agent.cli', 'desktop-rpc'],
                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                **background_process_options())
            self._observation_process = process
        try:
            output, _ = process.communicate(b'{"action":"hud-observations","args":{}}',timeout=90)
            if process.returncode:
                raise RuntimeError('Xarita ma’lumotlari olinmadi.')
            return json.loads(output)
        except subprocess.TimeoutExpired:
            self._stop_observations()
            raise RuntimeError('Xarita manbalari vaqtida javob bermadi.') from None
        finally:
            with self._lock:
                self._observation_process = None

    def _stop_observations(self):
        import psutil
        with self._lock:
            process = self._observation_process
            if process is None or process.poll() is not None:
                return
            try:
                children = psutil.Process(process.pid).children(recursive=True)
            except psutil.NoSuchProcess:
                return
            process.kill()
            for child in children:
                try:
                    child.kill()
                except psutil.NoSuchProcess:
                    pass
            process.wait(timeout=5)

    def _refresh(self, environment):
        if environment == 'server' and not self._server_enabled:
            return
        with self._lock:
            if environment in self._refreshing:
                return
            self._refreshing.add(environment)
        def work():
            try:
                data = self._rpc(environment, 'snapshot')
                record = {'data': data, 'error': None, 'time': time.time()}
            except Exception as exc:
                record = {'data': self._cache.get(environment, {}).get('data'),
                          'error': str(exc)[:400], 'time': time.time()}
            with self._lock:
                self._cache[environment] = record
                self._refreshing.discard(environment)
        threading.Thread(target=work, daemon=True).start()

    def _phase(self, phase, text, **extra):
        with self._lock:
            self._operation = {'phase': phase, 'text': text, 'updated_at': time.time(), **extra}

    def _check_idle(self, environment):
        state = self._rpc(environment, 'runtime')
        if (state.get('call') != 'idle' or state.get('owner_task_active') or state.get('owner_queue')
                or state.get('background_tasks') or state.get('running_jobs')):
            raise RuntimeError('Faol qo‘ng‘iroq yoki vazifa bor. Avval uni yakunlang.')
        return state

    def _wait(self, environment, ready):
        deadline = time.monotonic() + 70
        while time.monotonic() < deadline:
            state = self._rpc(environment, 'runtime', timeout=15)
            if (ready and state.get('ready')) or (not ready and not state.get('running')):
                return state
            if ready and state.get('setup_issue'):
                raise RuntimeError(state['setup_issue']['message'])
            time.sleep(1.2)
        raise RuntimeError('Xizmat kutilgan vaqtda tayyor bo‘lmadi. Jurnalni tekshiring.')

    def _stop(self, environment):
        if environment == 'server':
            self._run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=7', self._remote,
                'systemctl --user disable --now hermes-personal-agent.service'], timeout=65)
        else:
            self._run([sys.executable, '-m', 'personal_agent.cli', 'stop'], timeout=20)
        self._wait(environment, False)

    def _schedule_runtime(self, target, start, *, automatic=False):
        if not self._operation_lock.acquire(blocking=False):
            if automatic:
                return
            raise RuntimeError('Boshqa boshqaruv amali bajarilmoqda. Kuting.')
        if not automatic:
            self._phase('checking', 'Muhitlar tekshirilmoqda…', target=target)
        threading.Thread(target=self._activate, args=(target, start), kwargs={'automatic': automatic},
                         name='a01-runtime-control', daemon=True).start()

    def _use_server(self, alias, wrapper):
        from .desktop_config import save

        save(alias, wrapper, self._home)
        with self._lock:
            self._remote, self._remote_wrapper = alias, wrapper
            self._server_enabled = True
            self._cache.pop('server', None)

    def _install_server(self, alias, copy_projects=False):
        from .desktop_config import DEFAULT_WRAPPER
        from .server_install import check, install_software, payload, ssh, start_bot
        from .setup_bot import stop as stop_bot
        from .voice_common import CONFIG, STATE, save_config

        restore_local = False
        was_bot = CONFIG.get('desktop_start_bot') and not CONFIG.get('desktop_bot_on_vps')
        bot_transferred = False
        try:
            self._phase('checking', 'Serverga ulanilmoqda…', target='server')
            install_software(alias)
            local = self._check_idle('local')
            self._phase('stopping_other', 'Telegram akkaunti ko‘chirishga tayyorlanmoqda…', target='server')
            if local.get('running'):
                self._stop('local')
                restore_local = True
                with FileLock(str(STATE / 'supervisor.lock'), timeout=40):
                    pass
            if was_bot:
                stop_bot()
            self._phase('starting', 'Tanlangan serverga A01 profili nusxalanmoqda…', target='server')
            data = payload(copy_projects)
            result = json.loads(ssh(alias, DEFAULT_WRAPPER + ' server-import', payload=data, timeout=180))
            if result.get('ok') is not True:
                raise ValueError('Server profilni qabul qilmadi.')
            self._use_server(alias, DEFAULT_WRAPPER)
            server = check(alias, DEFAULT_WRAPPER)
            bot_transferred = start_bot(alias)
            if bot_transferred:
                save_config({'desktop_bot_on_vps': alias})
            if server.get('setup_issue'):
                self._phase('done', 'Server ulandi. ' + server['setup_issue']['message'], target='server')
                return
            ssh(alias, 'systemctl --user enable --now hermes-personal-agent.service', timeout=65)
            self._wait('server', True)
            self._phase('done', 'Server ulandi va Telegram xizmati ishlayapti.', target='server')
        except Exception as error:
            if restore_local:
                try:
                    ssh(alias, 'if systemctl --user is-active --quiet hermes-personal-agent.service; then exit 1; fi')
                    self._run([sys.executable, '-m', 'personal_agent.cli', 'start'], timeout=20)
                except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
                    pass
            if was_bot and not bot_transferred and self._setup:
                try:
                    self._setup.bot_start()
                except (OSError, ValueError, RuntimeError):
                    pass
            self._phase('error', str(error)[:500], target='server')
        finally:
            self._operation_lock.release()
            self._refresh('local')
            self._refresh('server')

    def start_linked_telegram(self):
        from .voice_common import CONFIG

        state = self._home / 'data'
        if (CONFIG.get('desktop_start_telegram', True) and CONFIG.get('owner_id') and CONFIG.get('agent_id')
                and (state / 'telegram.json').is_file() and (state / 'telegram.session').is_file()):
            self._schedule_runtime('local', True, automatic=True)

    def _activate(self, target, start, *, automatic=False):
        try:
            other = 'server' if target == 'local' else 'local'
            if start:
                target_state = self._rpc(target, 'runtime') if automatic else self._check_idle(target)
                automatic_running = automatic and target_state.get('running')
                running_version = target_state.get('app_version') or '0.0.0'
                restart = (automatic_running and target == 'local' and target_state.get('ready')
                           and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', running_version)
                           and tuple(map(int, running_version.split('.'))) < tuple(map(int, __version__.split('.'))))
                if automatic_running and not restart:
                    return
                if restart:
                    target_state = self._check_idle(target)
                issue = target_state.get('setup_issue')
                if issue and not target_state.get('ready') and (target != 'local' or not issue.get('recorded')):
                    if target == 'local':
                        if not automatic:
                            self._phase('done', issue['message'], target=target, telegram_repair=True)
                        return
                    raise RuntimeError(issue['message'])
                check_other = target == 'server' or self._server_enabled
                # Opening A01 must not take over a Telegram session used by a VPS.
                if automatic and check_other:
                    other_state = self._rpc(other, 'runtime', timeout=12)
                    if other_state.get('running'):
                        return
                else:
                    other_state = self._check_idle(other) if check_other else {}
                self._phase('checking', 'Faol qo‘ng‘iroq va vazifalar tekshirilmoqda…', target=target)
                for identity in ('owner_id', 'agent_id'):
                    if target_state.get(identity) and other_state.get(identity) and target_state[identity] != other_state[identity]:
                        raise RuntimeError('Muhitlar turli Telegram akkauntlariga bog‘langan. Sozlamalarni tekshiring.')
                if other_state.get('running'):
                    self._phase('stopping_other', 'Ikkinchi muhit to‘xtatilmoqda…', target=target)
                # Also disarm the other host's login/reboot startup.
                if check_other and not automatic:
                    self._stop(other)
                if target_state.get('ready') and not restart:
                    self._phase('done', 'Yordamchi allaqachon ishlayapti.', target=target)
                    return
                if restart:
                    self._phase('stopping_other', 'Telegram xizmati yangi versiyaga o‘tkazilmoqda…', target=target)
                    self._stop(target)
                # Preserve each host's knowledge, but never replay already seen owner commands.
                self._rpc(target, 'prepare-activation', {
                    'owner_seen_id': max(target_state.get('owner_seen_id', 0), other_state.get('owner_seen_id', 0)),
                    'owner_id': target_state.get('owner_id'), 'agent_id': target_state.get('agent_id')})
                self._phase('starting', 'Yordamchi ishga tushirilmoqda…', target=target)
                if target == 'local':
                    # Wait for the supervisor lock as well as the controller.
                    with FileLock(str(self._home / 'data/supervisor.lock'), timeout=40):
                        pass
                    self._run([sys.executable, '-m', 'personal_agent.cli', 'start'])
                else:
                    self._run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=7', self._remote,
                        'systemctl --user enable --now hermes-personal-agent.service'], timeout=65)
                self._phase('waiting', 'Telegram va ovoz xizmati ulanmoqda…', target=target)
                self._wait(target, True)
                self._phase('done', 'Yordamchi tayyor. Muloqotni boshlashingiz mumkin.', target=target)
            else:
                self._check_idle(target)
                self._phase('stopping', 'Yordamchi xavfsiz to‘xtatilmoqda…', target=target)
                self._stop(target)
                self._phase('done', 'Yordamchi to‘xtatildi.', target=target)
        except Exception as exc:
            self._phase('error', str(exc)[:500], target=target)
        finally:
            self._operation_lock.release()
            self._refresh('local')
            self._refresh('server')

    def invoke(self, action, args=None):
        args = args or {}
        try:
            if action in ('server-settings', 'server-link', 'server-install'):
                from .desktop_config import DEFAULT_WRAPPER, validate
                from .server_install import check

                if action == 'server-settings':
                    return {'ok': True, 'result': {'alias': self._remote if self._server_enabled else '',
                                                   'wrapper': self._remote_wrapper}}
                alias = str(args.get('alias', '')).strip()
                wrapper = str(args.get('wrapper') or DEFAULT_WRAPPER).strip()
                validate(alias, wrapper)
                if action == 'server-link':
                    check(alias, wrapper)
                    self._use_server(alias, wrapper)
                    self._refresh('server')
                    return {'ok': True, 'result': {'configured': True}}
                if args.get('copy_profile') is not True:
                    raise ValueError('Shu serverga profil nusxalanishini tanlang.')
                if not self._operation_lock.acquire(blocking=False):
                    raise ValueError('Boshqa boshqaruv amali bajarilmoqda.')
                self._phase('checking', 'Server tayyorlanmoqda…', target='server')
                threading.Thread(target=self._install_server, args=(alias, args.get('copy_projects') is True),
                                 name='a01-private-server-install', daemon=True).start()
                return {'ok': True, 'result': {'queued': True}}
            if action.startswith('world-widgets-'):
                from .world_widgets import dispatch, https

                operation = action.removeprefix('world-widgets-')
                if operation == 'open':
                    from .desktop_controls import open_url

                    return {'ok': True, 'result': open_url(https(args.get('url')))}
                environment = args.get('environment', 'local')
                if environment == 'server' or self._home != APP_HOME:
                    return {'ok': True, 'result': self._rpc(environment, action, args, timeout=35)}
                return {'ok': True, 'result': dispatch(operation, args)}
            if action == 'release-check':
                result = self._updates.check()
                previous = self._home / 'update-error.txt'
                if previous.is_file():
                    result['error'] = previous.read_text(encoding='utf-8')[:300]
                    previous.unlink(missing_ok=True)
                return {'ok': True, 'result': result}
            if action == 'release-install':
                def idle():
                    if self._operation_lock.locked() or self._live.status()['phase'] not in ('idle', 'error'):
                        raise ValueError('Jonli suhbat yoki boshqaruv amalini avval yakunlang.')
                    self._check_idle('local')
                self._updates.install(self._window.destroy, idle)
                return {'ok': True}
            if action == 'campaign-check':
                from .desktop_campaign import fetch
                self._campaign = fetch()
                return {'ok': True, 'result': {'items': self._campaign}}
            if action == 'campaign-open':
                from .desktop_controls import open_url
                item = next((item for item in self._campaign or [] if item['id'] == args.get('id')), None)
                if item and item['url'] and item['ends'] > time.time():
                    open_url(item['url'])
                return {'ok': True}
            if action in ('installation-status', 'installation-save', 'installation-report'):
                from .desktop_campaign import analytics_setting, configure_analytics, report_installation

                if action == 'installation-save':
                    setting = configure_analytics(args.get('enabled') is True)
                    threading.Thread(target=self.invoke, args=('installation-report',),
                                     name='a01-installation-analytics', daemon=True).start()
                    return {'ok': True, 'result': setting}
                if action == 'installation-report':
                    report_installation()
                return {'ok': True, 'result': analytics_setting()}
            if action == 'trend-radar':
                from .trend_radar import TrendRadar
                with self._lock:
                    if self._trend_radar is None:
                        self._trend_radar = TrendRadar()
                return {'ok': True, 'result': self._trend_radar.snapshot(
                    args.get('scope', 'both'), force=args.get('refresh') is True)}
            if action == 'trend-open-source':
                from .desktop_controls import open_url
                from .trend_radar import allowed_link
                url = args.get('url', '')
                if not allowed_link(url):
                    raise ValueError('Trend manbasi manzilini tekshiring.')
                return {'ok': True, 'result': open_url(url)}
            if action.startswith('camera-'):
                if action == 'camera-list':
                    result = self._cameras.list()
                elif action == 'camera-save':
                    result = self._cameras.save(args)
                elif action == 'camera-remove':
                    result = self._cameras.remove(args.get('id'))
                elif action == 'camera-select':
                    result = self._cameras.select(args.get('id'))
                elif action == 'camera-frames':
                    result = self._cameras.frames(args.get('known', {}))
                elif action == 'camera-ask':
                    result = self._cameras.ask(args.get('question', ''), identity=args.get('id', ''))
                else:
                    raise ValueError('Noma’lum kamera amali.')
                return {'ok': True, 'result': result}
            if action.startswith('setup-'):
                if action.startswith('setup-instagram-') and args.get('environment', 'local') != 'local':
                    raise ValueError('Instagram studiyasi shu kompyuterda ishlaydi.')
                with self._lock:
                    if self._setup is None:
                        from .desktop_setup import DesktopSetup
                        self._setup = DesktopSetup(lambda: self._window)
                result = self._setup.invoke(action[6:], args)
                if (action == 'setup-permission-off' and args.get('name') in ('microphone', 'screen', 'control')
                        and self._live.phase in ('live', 'connecting')):
                    self._live.stop()
                if action == 'setup-finish' and args.get('start_telegram') is True:
                    self._schedule_runtime('local', True)
                if (action in ('setup-telegram-owner', 'setup-telegram-repair') and result.get('phase') == 'connected'
                        or action == 'setup-telegram-autostart' and args.get('enabled') is True):
                    self.start_linked_telegram()
                return {'ok':True,'result':result}
            if action == 'live-key':
                from google import genai
                from .setup_wizard import save_secret
                from .voice_common import CONFIG, gemini_live_model
                key = str(args.get('key', '')).strip()
                if not 10 <= len(key) <= 500:
                    raise ValueError('Gemini API kalitini tekshiring.')
                try:
                    with genai.Client(api_key=key, http_options={'timeout': 15000}) as client:
                        client.models.get(model=gemini_live_model(CONFIG['model']))
                except Exception:
                    raise ValueError('Gemini kaliti yoki ovoz modeliga kirish tekshirilmadi.') from None
                save_secret('GEMINI_API_KEY', key)
                return {'ok': True}
            if action == 'live-status':
                return {'ok': True, 'result': self._live.status()}
            if action == 'live-audio-devices':
                from .desktop_live import audio_devices
                return {'ok': True, 'result': audio_devices()}
            if action == 'hud-memory-uz':
                rows = []
                for text in args.get('values', [])[:24]:
                    value, status = self._uzbek_display.field(str(text)[:2400], '')
                    rows.append({'text':value, 'status':status})
                return {'ok':True, 'result':rows}
            if action == 'hud-caption-uz':
                text=str(args.get('text',''))[:1400]
                value,status=self._uzbek_display.field(text,str(args.get('language',''))[:3])
                return {'ok':True,'result':{'text':value,'status':status}}
            if action == 'hud-tashkent-buses':
                from .tashkent_gps import live_buses
                return {'ok':True,'result':live_buses()}
            if action == 'hud-buses':
                from .observations import boston_buses
                return {'ok':True,'result':boston_buses()}
            if action == 'hud-airspace':
                from .observations import REGIONS, flights
                region=str(args.get('region',''))
                if region not in REGIONS:
                    raise ValueError('Hududni tanlang.')
                return {'ok':True,'result':flights(region)}
            if action == 'hud-tashkent-map':
                from .hud_street import viewport
                return {'ok':True,'result':viewport(41.31,69.28,11,512)}
            if action == 'hud-ground-map':
                from .hud_street import viewport
                return {'ok':True,'result':viewport(float(args['lat']),float(args['lon']),10,512)}
            if action == 'hud-observations':
                return {'ok': True, 'result': self._load_observations()}
            if action == 'hud-open-source':
                from urllib.parse import urlsplit
                from .desktop_controls import open_url
                url = str(args.get('url', ''))
                parsed = urlsplit(url)
                if parsed.scheme != 'https' or parsed.hostname not in {
                    'www.openstreetmap.org', 'kun.uz', 'www.gazeta.uz', 'gazeta.uz', 'nrg-bi.uz', 'yandex.uz', 'atto.uz', 'videos.assemblee-nationale.fr', 'live.house.gov', 'audiovisual.ec.europa.eu', 'www.bundestag.de', 'webtv.un.org', 'www.bbc.com', 'www.bbc.co.uk', 'tass.com', 'mtrk.uz', 'qazaqstan.tv', 'utrk.kg',
                    'www.pbs.org', 'www.republicanleader.senate.gov','snowbro.uz','www.amirsoy.com', 'www.whitehouse.gov', 'president.uz', 'www.president.uz',
                    'www.youtube.com','youtu.be','t.me', 'earthquake.usgs.gov',
                    'www.federalreserve.gov', 'www.ecb.europa.eu', 'news.un.org', 'techcrunch.com',
                    'esrs.jsc.nasa.gov', 'www.aljazeera.com', 'eonet.gsfc.nasa.gov', 'www.gdacs.org',
                    'www.trtworld.com', 'tvbrasil.ebc.com.br'
                } or parsed.username or parsed.password:
                    raise ValueError('Bu manzilni HUD’dan ochib bo‘lmaydi.')
                return {'ok': True, 'result': open_url(url)}
            if action == 'live-mouth':
                return {'ok': True, 'result': self._live.mouth()}
            if action == 'live-mark':
                return {'ok': True, 'result': self._live.annotation()}
            if action == 'live-mute':
                return {'ok': True, 'result': self._live.mute(args.get('muted'))}
            if action == 'live-cut-in':
                return {'ok': True, 'result': self._live.cut_in()}
            if action == 'live-float':
                floating = args.get('enabled') is True
                def resize():
                    position = (self._window.x, self._window.y)
                    dimensions = (self._window.width, self._window.height)
                    if floating and not self._window.on_top:
                        self._full_size = dimensions
                        self._full_position = position
                    elif not floating and self._window.on_top:
                        self._float_size = dimensions
                        self._float_position = position
                    self._window.on_top = floating
                    size = getattr(self, '_float_size', (445, 345)) if floating else getattr(self, '_full_size', (1100, 800))
                    corner = (position[0] + max(0, dimensions[0]-size[0]), position[1])
                    target = getattr(self, '_float_position', corner) if floating else getattr(self, '_full_position', position)
                    self._window.resize(*size)
                    self._window.move(*target)
                if os.name == 'nt':
                    from System import Action
                    self._window.native.BeginInvoke(Action(resize))
                else:
                    resize()
                return {'ok': True}
            if action == 'live-stop':
                return {'ok': True, 'result': self._live.stop()}
            if action == 'live-start':
                return {'ok': True, 'result': self._live.start(
                    args.get('mode'), args.get('environment', 'local'), args.get('headphones'),
                    input_device=args.get('input_device'), output_device=args.get('output_device'))}
            if action == 'poll':
                for env in ('local', 'server'):
                    if time.time() - self._cache.get(env, {}).get('time', 0) > (4 if env == 'local' else 10):
                        self._refresh(env)
                with self._lock:
                    return {'ok': True, 'environments': dict(self._cache), 'operation': self._operation,
                            'refreshing': list(self._refreshing)}
            if action == 'refresh':
                self._refresh(args.get('environment', 'local'))
                return {'ok': True}
            environment = args.pop('environment', 'local')
            if environment not in ('local', 'server'):
                raise ValueError('Noto‘g‘ri muhit')
            if action == 'hud-street':
                return {'ok': True, 'result': self._rpc('local', action, timeout=20)}
            if action in ('runtime-start', 'runtime-stop'):
                if environment == 'server' and not self._server_enabled:
                    raise ValueError('VPS ulanishi sozlanmagan.')
                self._schedule_runtime(environment, action == 'runtime-start')
                return {'ok': True}
            if action in ('phone-pair','phone-unlink'):
                if environment != 'local':
                    raise ValueError('Shu kompyuter muhitini tanlang.')
                from .mobile_link import PhoneLink
                with self._lock:
                    if self._phone is None:
                        self._phone = PhoneLink(self._home)
                return {'ok':True,'result':self._phone.configure(action=='phone-pair')}
            if action == 'chat-speak':
                if environment != 'local':
                    raise ValueError('Shu kompyuter muhitini tanlang.')
                import asyncio
                from .voice_notes import chat_mp3
                audio = asyncio.run(chat_mp3(str(args.get('text', ''))[:8000]))
                return {'ok':True, 'result':{'audio':base64.b64encode(audio).decode('ascii')}}
            chat_audio_actions = {'chat-voice-start','chat-voice-finish','chat-voice-cancel'}
            subagent_audio_actions = {'subagent-voice-start','subagent-voice-finish','subagent-voice-cancel'}
            if action.startswith('subagent-telegram-') or action in chat_audio_actions | subagent_audio_actions:
                if environment != 'local':
                    raise ValueError('Shu kompyuter muhitini tanlang.')
                if action.startswith('subagent-telegram-'):
                    result = self._telegram_for_subagents().submit(action.removeprefix('subagent-telegram-'),args)
                else:
                    from .subagent_voice import SubagentVoice
                    with self._lock:
                        if self._subagent_voice is None:
                            self._subagent_voice = SubagentVoice()
                    voice = self._subagent_voice
                    identifier = args.get('id') if action.startswith('subagent-') else 'desktop-chat'
                    if action == 'subagent-voice-start':
                        result = voice.start(identifier)
                    elif action == 'chat-voice-start':
                        result = voice.record(identifier)
                    else:
                        result = voice.finish(identifier, discard=action.endswith('-cancel'))
                return {'ok':True,'result':result}
            local_workbench = {'agent-workbench','agent-save','agent-mcp','agent-skill','agent-delegate','memory-constellation','subagent-roster'}
            if action.startswith('agent-catalog-'):
                local_workbench.add(action)
            if (action in local_workbench or action in ('project-choose','claude-open','hindsight-enable')) and environment != 'local':
                raise ValueError('Shu kompyuter muhitini tanlang.')
            if action == 'claude-open':
                from .projects import claude
                return {'ok':True,'result':claude(args.get('id'))}
            if action == 'hindsight-enable':
                from .hindsight_memory import configuration, launch_sync
                configuration(self._home/'data',create=True)
                launch_sync(self._home/'data')
                return {'ok':True,'result':{'started':True}}
            if action == 'project-choose':
                import webview
                paths = self._window.create_file_dialog(webview.FileDialog.FOLDER,allow_multiple=False)
                return {'ok':True,'result':{'path':paths[0] if paths else ''}}
            if action == 'public-research':
                from .public_research import search
                return {'ok':True,'result':search(args)}
            if action == 'public-vision-key':
                if environment != 'local':
                    raise ValueError('Shu kompyuter muhitini tanlang.')
                from .setup_wizard import save_secret
                save_secret('GOOGLE_VISION_API_KEY', args.get('key'))
                return {'ok':True}
            if action in local_workbench or action in ('hud-chat','project-save','project-work'):
                if action == 'hud-chat' and args.get('file_token'):
                    path = self._files.get(args['file_token'])
                    if environment != 'local' or path is None:
                        raise ValueError('Faylni shu kompyuterda qayta tanlang.')
                    args = {'text': args.get('text', ''), 'attachment': str(path)}
                result = self._rpc(environment,action,args,timeout=420)
                if action == 'project-save':
                    self._refresh(environment)
                return {'ok':True,'result':result}
            if action in ('office-open-file', 'office-save-file'):
                if environment != 'local':
                    raise ValueError('Fayl saqlangan muhitni tanlang.')
                from .office import export_path

                path = export_path(args.get('path', ''))
                if action == 'office-open-file':
                    if sys.platform == 'win32':
                        os.startfile(str(path))
                    else:
                        command = '/usr/bin/open' if sys.platform == 'darwin' else 'xdg-open'
                        subprocess.run([command, str(path)], check=True, timeout=15)
                    return {'ok': True}
                import shutil
                import webview

                files = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=path.name)
                if not files:
                    return {'ok':True,'cancelled':True}
                target = Path(files[0]).resolve()
                if target != path:
                    shutil.copyfile(path, target)
                return {'ok':True,'path':str(target)}
            if action == 'pick-folder':
                import webview
                if environment != 'local':
                    raise ValueError('Shu kompyuter muhitini tanlang.')
                paths = self._window.create_file_dialog(webview.FileDialog.FOLDER, allow_multiple=False)
                if not paths:
                    return {'ok':True,'cancelled':True}
                result = self._rpc(environment,'memory-folder-add',{'path':paths[0]})
                self._refresh(environment)
                return {'ok':True,'result':result}
            if action == 'pick-file':
                import webview
                files = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False)
                if not files:
                    return {'ok': True, 'cancelled': True}
                path = Path(files[0]).resolve()
                token = uuid.uuid4().hex
                self._files[token] = path
                return {'ok': True, 'token': token, 'name': path.name, 'size': path.stat().st_size}
            if action == 'import-file':
                path = self._files.pop(args['token'], None)
                if path is None:
                    raise ValueError('Faylni qayta tanlang')
                if path.stat().st_size > 100 * 1024 * 1024:
                    raise ValueError('Fayl 100 MB dan kichik bo‘lsin')
                args = {'name': path.name, 'data': base64.b64encode(path.read_bytes()).decode('ascii')}
                result = self._rpc(environment, 'memory-upload', args, timeout=180)
            else:
                allowed = {'workflow-stop','memory-folder-remove', 'memory-text', 'memory-search', 'memory-source', 'memory-facts', 'memory-forget', 'memory-wiki-pages', 'memory-wiki-page',
                           'memory-resolve', 'agent', 'call', 'hangup', 'settings-save', 'desktop-job',
                           'hud-status', 'hud-location', 'hud-topics'}
                if action not in allowed:
                    raise ValueError('Noma’lum amal')
                result = self._rpc(environment, action, args, timeout=60)
                if action == 'hud-status':
                    return {'ok': True, 'result': self._uzbek_display.snapshot(result)}
            self._refresh(environment)
            return {'ok': True, 'result': result}
        except Exception as exc:
            return {'ok': False, 'error': str(exc)[:500]}


def configure_desktop_streams():
    # pythonw starts without console streams. WinForms callbacks and pywebview
    # can still print Unicode, including localised Windows error messages.
    for name in ('stdout', 'stderr'):
        stream = getattr(sys, name)
        if stream is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8', errors='backslashreplace'))
        elif hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='backslashreplace')


def main():
    configure_desktop_streams()
    from .windows_identity import WINDOW_FILE, activate_window, attach_window_identity, set_process_identity

    lock = FileLock(str(APP_HOME / 'desktop.lock'))
    signal = APP_HOME / 'desktop-focus'
    last_focus = signal.stat().st_mtime_ns if signal.exists() else 0
    try:
        lock.acquire(timeout=0)
    except Timeout:
        if not activate_window(APP_HOME, handoff=True):
            signal.touch()
        return
    set_process_identity()
    from .desktop_controls import enable_physical_coordinates
    enable_physical_coordinates()
    import webview
    api = DesktopApi()
    if (api._home / 'data/subagents').is_dir():
        api._telegram_for_subagents().submit('restore')
    from .voice_common import CONFIG
    if CONFIG.get('desktop_start_bot') and not CONFIG.get('desktop_bot_on_vps'):
        from .setup_bot import record
        if record().get('chat_id') and os.environ.get('TELEGRAM_BOT_TOKEN'):
            from .desktop_setup import DesktopSetup
            api._setup = DesktopSetup(lambda: api._window)
            if not api._setup.status()['bot_running']:
                api._setup.bot_start()
    if (api._home/'phone-link.json').exists():
        from .mobile_link import PhoneLink
        api._phone = PhoneLink(api._home)
    if CONFIG.get('desktop_setup_completed'):
        from .hindsight_memory import configuration
        configuration(api._home/'data',create=True)
    ui = Path(__file__).parent / 'desktop/index.html'
    icon = ui.with_name('app.icns' if sys.platform == 'darwin' else 'a01-app.ico')
    window = webview.create_window('A01', url=str(ui), js_api=api,
        width=1440, height=940, min_size=(245, 215), background_color='#080C15', text_select=True)
    api._window = window
    api.start_linked_telegram()
    closed = threading.Event()
    if sys.platform == 'win32':
        window.events.before_show += lambda: attach_window_identity(window, icon, APP_HOME)
        loaded_once = threading.Event()

        def ensure_visible():
            if not loaded_once.is_set():
                loaded_once.set()
                activate_window(APP_HOME, only_if_hidden=True)

        window.events.loaded += ensure_visible
    window.events.closed += lambda: closed.set()
    window.events.closing += lambda: not (api._operation and api._operation.get('phase') not in ('done', 'error'))
    def focus_listener():
        last = last_focus
        while not closed.wait(.25):
            modified = signal.stat().st_mtime_ns if signal.exists() else 0
            if modified > last:
                if not window.events.shown.is_set():
                    continue
                if not activate_window(APP_HOME):
                    window.restore()
                    window.show()
                last = modified
    threading.Thread(target=focus_listener, daemon=True).start()
    from .telegram_desktop import serve
    api._live.wake.thread.start()
    threading.Thread(target=serve, args=(closed, api._live), name='a01-telegram-desktop', daemon=True).start()
    def index_local():
        while not closed.is_set():
            try:
                api._rpc('local','memory-tick',timeout=650)
            except (OSError,RuntimeError,subprocess.TimeoutExpired):
                pass
            closed.wait(30)
    threading.Thread(target=index_local,daemon=True).start()
    def update_local_news():
        from datetime import timedelta
        from .hud_signals import NEWS_INTERVAL, news_window
        while not closed.is_set():
            try:
                api._rpc('local','hud-refresh-news',timeout=90)
            except (OSError, RuntimeError, subprocess.TimeoutExpired):
                pass
            start, now = news_window()
            closed.wait(min(NEWS_INTERVAL, (start + timedelta(days=1) - now).total_seconds()))
    threading.Thread(target=update_local_news,daemon=True).start()
    try:
        webview.start(gui='edgechromium' if sys.platform == 'win32' else None, debug=False,
                      icon=str(icon) if sys.platform in ('win32', 'darwin') else None)
    finally:
        closed.set()
        api._live.wake.closed.set()
        with api._lock:
            api._closing = True
        api._stop_observations()
        if api._phone:
            api._phone.close()
        if api._subagent_telegram:
            api._subagent_telegram.close()
        if api._subagent_voice:
            api._subagent_voice.close()
        api._uzbek_display.pool.shutdown(wait=False,cancel_futures=True)
        api._live.stop()
        api._cameras.close()
        if api._setup:
            api._setup.close()
        if sys.platform == 'win32':
            (APP_HOME / WINDOW_FILE).unlink(missing_ok=True)
        lock.release()


if __name__ == '__main__':
    main()
