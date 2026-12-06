"""Launch the packaged desktop app and exercise its native WebView and Python bridge."""
import json
import os
import platform
import plistlib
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
    import faulthandler, json, pathlib, subprocess, traceback, time, webview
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
            assert window.evaluate_js("!document.querySelector('#desktop-setup').open")
            assert window.evaluate_js("!document.querySelector('.workspace > [data-runtime-bar]').hidden")
            window.evaluate_js("document.querySelector('#first-setup').click(); true")
            for attempt in range(100):
                if window.evaluate_js("document.querySelector('#desktop-setup').open"):
                    break
                time.sleep(.1)
            assert window.evaluate_js("document.querySelector('#desktop-setup').open")
            assert window.evaluate_js("document.querySelector('#setup-progress [aria-current=step]').textContent === '1. AI hisobi'")
            wait = time.monotonic() + 1450
            while time.monotonic() < wait:
                setup = window._js_api.invoke('setup-runtime-status', {})
                if setup.get('result', {}).get('hermes_ready'):
                    break
                if window.evaluate_js("!document.querySelector('#setup-runtime [data-setup-action=retry-runtime]').hidden"):
                    raise RuntimeError(window.evaluate_js("document.querySelector('#setup-runtime-message').textContent"))
                time.sleep(.5)
            else:
                raise RuntimeError('Hermes was not ready after automatic setup')
            from docx import Document
            from pptx import Presentation
            document = Document()
            document.add_paragraph('O‘zbekcha qisqa qo‘llanma')
            doc_path = result.parent/'sinov.docx'
            document.save(doc_path)
            assert Document(doc_path).paragraphs[0].text == 'O‘zbekcha qisqa qo‘llanma'
            slides = Presentation()
            slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = 'Vazifalar'
            ppt_path = result.parent/'sinov.pptx'
            slides.save(ppt_path)
            assert Presentation(ppt_path).slides[0].shapes.title.text == 'Vazifalar'
            window.evaluate_js("document.querySelector('#setup-close').click(); true")
            window.evaluate_js("document.querySelector('a[href=\\\"#agent\\\"]').click(); true")
            assert window.evaluate_js("Boolean(window.voiceAvatar && document.querySelector('#voice-avatar').width > 0)")
            assert window.evaluate_js("document.querySelector('#voice-avatar').toDataURL().length > 10000")
            window.evaluate_js("document.querySelector('#live-toggle').click(); true")
            for attempt in range(100):
                if window.evaluate_js("document.querySelector('#desktop-setup').open && document.querySelector('#setup-panel [name=voice]').value==='gemini'"):
                    break
                time.sleep(.1)
            else:
                raise RuntimeError('Missing voice key did not open setup')
            window.evaluate_js("document.querySelector('#setup-close').click(); true")
            if sys.platform == 'win32':
                import ctypes
                from personal_agent.windows_identity import APP_ID, WINDOW_FILE
                process_app_id = ctypes.c_wchar_p()
                assert ctypes.windll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(process_app_id)) == 0
                try:
                    assert process_app_id.value == APP_ID
                finally:
                    ctypes.windll.ole32.CoTaskMemFree(process_app_id)
                assert window.native.ShowInTaskbar
                hwnd = ctypes.c_void_p(window.native.Handle.ToInt64())
                assert ctypes.windll.user32.IsWindowVisible(hwnd), 'A01 started with a hidden window'
                owner, handle = map(int, (result.parent/WINDOW_FILE).read_text().split())
                assert owner == os.getpid() and handle == hwnd.value
                ctypes.windll.user32.SendMessageW.restype = ctypes.c_ssize_t
                assert ctypes.windll.user32.SendMessageW(hwnd, 0x007F, 1, 0), 'Window has no assigned icon'
                window.minimize()
                assert ctypes.windll.user32.IsIconic(hwnd), 'A01 did not minimize'
                launcher = pathlib.Path(__file__).resolve().parents[1]/'A01.exe'
                subprocess.run([str(launcher)], check=True, timeout=5)
                for attempt in range(50):
                    if not ctypes.windll.user32.IsIconic(hwnd):
                        break
                    time.sleep(.1)
                assert not ctypes.windll.user32.IsIconic(hwnd), 'Second launch did not restore the existing A01'
                assert int(window.native.Handle.ToInt64()) == hwnd.value
            else:
                from AppKit import NSApplication, NSImage
                from PyObjCTools import AppHelper
                from threading import Event
                ready = Event()
                dock = []
                def read_dock_icon():
                    path = pathlib.Path(__file__).parent/'personal_agent/desktop/app.icns'
                    expected = NSImage.alloc().initByReferencingFile_(str(path))
                    image = NSApplication.sharedApplication().applicationIconImage()
                    dock.append(bytes(image.TIFFRepresentation()) == bytes(expected.TIFFRepresentation()))
                    ready.set()
                AppHelper.callAfter(read_dock_icon)
                assert ready.wait(10) and dock == [True], 'Dock does not show the bundled A01 icon'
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
            assert not window.evaluate_js("document.querySelector('#desktop-setup').open")
            window.evaluate_js("document.querySelector('#page [data-act=setup-telegram]').click(); true")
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
                probe(root, install, install/'A01.exe')
            finally:
                uninstaller = install/'Uninstall.exe'
                if uninstaller.exists():
                    subprocess.run(f'"{uninstaller}" /S _?={install}',check=True,timeout=60)
            return
        if sys.platform == 'darwin':
            if '--dmg' in sys.argv:
                with tempfile.TemporaryDirectory(prefix='a01-mount-') as mount:
                    subprocess.run(['hdiutil','attach',str(ROOT/'dist/A01-macOS.dmg'),'-nobrowse','-readonly',
                                    '-mountpoint',mount], check=True)
                    try:
                        assert os.readlink(Path(mount)/'Applications') == '/Applications'
                        subprocess.run(['ditto',str(Path(mount)/'A01.app'),str(root/'A01.app')],check=True)
                    finally:
                        subprocess.run(['hdiutil','detach',mount],check=True)
            else:
                subprocess.run(['ditto','-x','-k',str(ROOT/'dist/A01-macOS.zip'),str(root)],check=True)
            contents = root/'A01.app/Contents'
            subprocess.run(['plutil','-lint',str(contents/'Info.plist')],check=True)
            plist = plistlib.loads((contents/'Info.plist').read_bytes())
            assert plist['CFBundleDisplayName'] == 'A01'
            resources = contents/'Resources'
            assert (resources/plist['CFBundleIconFile']).read_bytes() == (
                ROOT/'src/personal_agent/desktop/app.icns').read_bytes()
            launcher = contents/'MacOS'/plist['CFBundleExecutable']
            subprocess.run(['/bin/bash','-n',str(launcher)],check=True)
            probe_macos(root, resources/'a01')
        else:
            with zipfile.ZipFile(ROOT/'dist/A01-Windows.zip') as archive:
                archive.extractall(root)
            probe(root, root/'A01', root/'A01/A01.exe')


def probe_macos(root, project):
    # Exercise the mounted bundle without requiring a WindowServer session.
    # verify-desktop-setup.py covers the onboarding flow with macOS WebKit.
    runtime = root/'package-runtime'
    env = dict(os.environ, HPA_HOME=str(root/'instance'), HERMES_HOME=str(root/'hermes'),
               UV_PROJECT_ENVIRONMENT=str(runtime), PYTHONPATH=str(project/'src'))
    calls = platform.machine() == 'arm64' and int(platform.mac_ver()[0].split('.')[0]) >= 14
    extras = ['--extra', 'desktop']
    if calls:
        extras.extend(('--extra', 'calls'))
    subprocess.run(['uv', 'sync', '--python', '3.11', '--frozen', '--no-install-project', '--no-dev', *extras],
                   cwd=project, env=env, check=True, timeout=120)
    smoke = """
import webview
from docx import Document
from pptx import Presentation
from personal_agent.desktop_rpc import dispatch
from personal_agent.desktop_setup import DesktopSetup

assert dispatch('snapshot')['memory']['sources'] == 0
setup = DesktopSetup(lambda: None)
try:
    assert setup.invoke('ai-install', {})['hermes_ready']
finally:
    setup.close()
"""
    if calls:
        smoke = 'import ntgcalls\n' + smoke
    subprocess.run([str(runtime/'bin/python'), '-c', smoke],
                   cwd=project, env=env, check=True, timeout=1520)
    print('macOS package verified: mounted DMG, app bundle, launcher and packaged runtime')


def probe(root, project, launcher):
    (project/'src/package_probe.py').write_text(PROBE, encoding='utf-8')
    native = project/'src/personal_agent/desktop_app.py'
    assets = native.parent/'desktop'
    for filename in ('a01-app.ico', 'app.icns', 'brand-mark.png', 'setup.js'):
        assert (assets/filename).read_bytes() == (ROOT/'src/personal_agent/desktop'/filename).read_bytes()
    source = native.read_text(encoding='utf-8')
    native.write_text(source.replace('    lock = FileLock(str(APP_HOME', '    import package_probe\n    lock = FileLock(str(APP_HOME'), encoding='utf-8')
    instance = root/'instance'
    instance.mkdir()
    (instance/'desktop.json').write_text(json.dumps({'ssh_alias':'127.0.0.127', 'remote_wrapper':'~/yordamchi/hpa'}))
    env = dict(os.environ, HPA_HOME=str(instance), HERMES_HOME=str(instance/'hermes'), GEMINI_API_KEY='',
               HOME=str(root/'home'), LOCALAPPDATA=str(root/'local'), WEBVIEW2_USER_DATA_FOLDER=str(root/'edge'),
               UV_CACHE_DIR=subprocess.check_output(['uv','cache','dir'],text=True).strip())
    result_path = instance/'result.json'
    logs = (instance/'startup.log', instance/'hermes-install.log',
            root/'home/Library/Application Support/Yordamchi Desktop/launch.log',
            root/'local/Yordamchi-Desktop/setup.log')
    process = subprocess.Popen([str(launcher)],env=env)
    try:
        deadline = time.monotonic() + 1560
        while time.monotonic() < deadline:
            if result_path.exists():
                try:
                    result = json.loads(result_path.read_text())
                except json.JSONDecodeError:  # The native probe is still writing the result.
                    time.sleep(.2)
                    continue
                if not result.get('ok'):
                    details = '\n'.join(log.read_text(encoding='utf-8', errors='replace')[-4000:]
                                        for log in logs[1:] if log.exists())
                    raise RuntimeError(f"{result.get('error')}\n{details}")
                import psutil
                try:
                    psutil.Process(result['pid']).wait(timeout=15)
                except psutil.NoSuchProcess:
                    pass
                print(result)
                return
            code = process.poll()
            if code is not None and (code or sys.platform == 'darwin'):
                break
            time.sleep(.2)
        details = '\n'.join(log.read_text(encoding='utf-8', errors='replace')[-4000:] for log in logs if log.exists())
        raise RuntimeError(f'Desktop package did not complete its UI checks (exit {process.poll()})\n{details}')
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=15)


if __name__ == '__main__':
    main()
