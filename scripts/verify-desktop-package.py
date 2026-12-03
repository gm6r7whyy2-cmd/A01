"""Launch the packaged Windows app and exercise its real WebView and Python bridge."""
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# This UI probe exists only in the temporary test installation.
PROBE = """
import os, sys
if __name__ == 'package_probe':
    import faulthandler, json, pathlib, traceback, time, webview
    log = (pathlib.Path(os.environ['HPA_HOME'])/'startup.log').open('w')
    faulthandler.dump_traceback_later(20, file=log)
    original = webview.start
    def check():
        result = pathlib.Path(os.environ['HPA_HOME'])/'result.json'
        window = webview.windows[0]
        try:
            for attempt in range(100):
                if window.evaluate_js("!!document.querySelector('a[href=\\\"#agent\\\"]')"):
                    break
                time.sleep(.1)
            for attempt in range(100):
                if window.evaluate_js("document.body.dataset.setupReady==='true'"):
                    break
                time.sleep(.1)
            assert window.evaluate_js("!document.querySelector('#desktop-setup').open && !document.querySelector('#agent-studio').hidden")
            window.evaluate_js("document.querySelector('#first-setup').click(); true")
            for attempt in range(100):
                if window.evaluate_js("document.querySelector('#desktop-setup').open"):
                    break
                time.sleep(.1)
            assert window.evaluate_js("document.querySelector('#desktop-setup').open")
            window.evaluate_js("document.querySelector('#setup-close').click(); true")
            window.evaluate_js("document.querySelector('a[href=\\\"#agent\\\"]').click(); true")
            assert window.evaluate_js("Boolean(window.jarvisFace && document.querySelector('#jarvis-face').width > 0)")
            assert window.evaluate_js("document.querySelector('.studio-robot').naturalWidth > 0")
            window.evaluate_js("document.querySelector('#live-toggle').click(); true")
            for attempt in range(100):
                if window.evaluate_js("document.querySelector('#live-error').textContent.includes('Gemini')"):
                    break
                time.sleep(.1)
            else:
                raise RuntimeError('Missing key was not shown during live startup')
            import ctypes
            from personal_agent.windows_identity import APP_ID
            process_app_id = ctypes.c_wchar_p()
            assert ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(process_app_id)) == 0
            try:
                assert process_app_id.value == APP_ID
            finally:
                ctypes.windll.ole32.CoTaskMemFree(process_app_id)
            assert window.native.ShowInTaskbar
            hwnd = ctypes.c_void_p(window.native.Handle.ToInt64())
            ctypes.windll.user32.SendMessageW.restype = ctypes.c_ssize_t
            assert ctypes.windll.user32.SendMessageW(hwnd, 0x007F, 1, 0), 'Window has no assigned icon'
            sys.stdout.write("O‘zbekcha · Привет · 🎙")
            sys.stderr.write("O‘zbekcha · Привет · 🎙")
            # Round-trip Unicode through the native JavaScript bridge and real RPC.
            data = window._js_api.invoke('memory-text', {'title':'Sinov 🎙', 'text':'O‘zbekcha va русский текст'})
            assert data['ok'], data
            hits = window._js_api.invoke('memory-search', {'query':'русский'})
            assert hits['ok'] and 'русский' in str(hits['result']), hits
            # Save a named subagent in the isolated profile and load the native card.
            sub = window._js_api.invoke('agent-save', {'name':'Paket subagenti','role':'Sinov',
                'context':'Paketdagi profilni tekshirish','folder':str(result.parent)})
            assert sub['ok'], sub
            for attempt in range(100):
                if window.evaluate_js("document.querySelector('#subagent-cards').textContent.includes('Paket subagenti')"):
                    break
                time.sleep(.1)
            else:
                raise RuntimeError('The subagent card did not load in the native window')
            status = window._js_api.invoke('subagent-telegram-status', {'id':sub['result']['id']})
            assert status['ok'] and not status['result'], status
            # WebView2's evaluate_js installs a global "value" variable.
            for route, expected in [('tasks', '.kanban'), ('calendar', '.calendar-legend'),
                                    ('memory','#memory-form'), ('calls','#call-form'),
                                    ('settings','#settings-form'), ('logs','#log-filter')]:
                window.evaluate_js("location.hash=" + json.dumps(route) + "; true")
                for attempt in range(75):
                    if window.evaluate_js("document.querySelector('#page').dataset.view===" +
                        json.dumps('local:'+route) + " && !!document.querySelector(" + json.dumps(expected) + ")"):
                        break
                    time.sleep(.1)
                else:
                    raise RuntimeError('Native menu failed: ' + route)
                if route == 'calls':
                    for attempt in range(75):
                        if window.evaluate_js("document.querySelector('#desktop-setup').open"):
                            break
                        time.sleep(.1)
                    else:
                        raise RuntimeError('Telegram recovery did not open automatically')
                    assert window.evaluate_js("!!document.querySelector('#setup-panel [name=api_hash]')")
                    window.evaluate_js("document.querySelector('#setup-close').click(); true")
            window.evaluate_js("location.hash='calls'; true")
            for attempt in range(75):
                if window.evaluate_js("document.querySelector('#page').dataset.view==='local:calls'"):
                    break
                time.sleep(.1)
            assert window.evaluate_js("!!document.querySelector('#page [data-act=setup-telegram]')")
            for attempt in range(75):
                if window.evaluate_js("document.querySelector('#desktop-setup').open"):
                    break
                time.sleep(.1)
            assert window.evaluate_js("document.querySelector('#setup-title').textContent==='Telegram akkaunt'")
            assert window.evaluate_js("!!document.querySelector('#setup-panel [name=api_hash]')")
            window.evaluate_js("document.querySelector('#setup-close').click(); true")
            window.evaluate_js("location.hash='agent'; true")
            window.evaluate_js("document.querySelector('#live-float').click(); true")
            for attempt in range(50):
                if window.evaluate_js("document.body.classList.contains('floating')"):
                    break
                time.sleep(.1)
            assert window.on_top
            result.write_text(json.dumps({'ok': True, 'compact_width': window.width, 'unicode_rpc': True, 'pid': os.getpid()}))
        except Exception:
            result.write_text(json.dumps({'error':traceback.format_exc()}))
        finally:
            window.destroy()
    def start(*args, **kwargs):
        return original(check, **kwargs)
    webview.start = start
"""


def main():
    with tempfile.TemporaryDirectory(prefix='yordamchi-package-', ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        if '--installer' in sys.argv:
            import winreg
            registry_path = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi'
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path):
                    raise RuntimeError('Installer probe requires a user profile without an existing Yordamchi installation.')
            except FileNotFoundError:
                pass
            install = root/'A01'
            try:
                subprocess.run(f'"{ROOT / "dist/A01-Setup.exe"}" /S /D={install}',check=True,timeout=60)
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
                    assert str(install) in winreg.QueryValueEx(key, 'UninstallString')[0]
                probe(root)
            finally:
                uninstaller = install/'Uninstall.exe'
                if uninstaller.exists():
                    subprocess.run(f'"{uninstaller}" /S _?={install}',check=True,timeout=60)
            return
        with zipfile.ZipFile(ROOT/'dist/A01-Windows.zip') as archive:
            archive.extractall(root)
        probe(root)


def probe(root):
    (root/'A01/src/package_probe.py').write_text(PROBE, encoding='utf-8')
    native = root/'A01/src/personal_agent/desktop_app.py'
    source = native.read_text(encoding='utf-8')
    native.write_text(source.replace('    lock = FileLock(str(APP_HOME', '    import package_probe\n    lock = FileLock(str(APP_HOME'), encoding='utf-8')
    instance = root/'instance'
    instance.mkdir()
    (instance/'desktop.json').write_text(json.dumps({'ssh_alias':'127.0.0.127', 'remote_wrapper':'~/yordamchi/hpa'}))
    env = dict(os.environ, HPA_HOME=str(instance), HERMES_HOME=str(instance/'hermes'), GEMINI_API_KEY='',
               LOCALAPPDATA=str(root/'local'), WEBVIEW2_USER_DATA_FOLDER=str(root/'edge'),
               UV_CACHE_DIR=subprocess.check_output(['uv','cache','dir'],text=True).strip())
    subprocess.run([str(root/'A01/A01.exe')],env=env,check=True,timeout=100)
    result_path = instance/'result.json'
    for _ in range(450):
        if result_path.exists():
            result = json.loads(result_path.read_text())
            assert result.get('ok'), result
            import psutil
            try:
                psutil.Process(result['pid']).wait(timeout=15)
            except psutil.NoSuchProcess:
                pass
            print(result)
            return
        time.sleep(.2)
    log = instance/'startup.log'
    raise RuntimeError(log.read_text() if log.exists() else 'Desktop package did not complete its UI checks')


if __name__ == '__main__':
    main()
