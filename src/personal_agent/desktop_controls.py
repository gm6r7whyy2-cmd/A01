"""Foreground controls for an explicitly shared primary display."""
import io
import json
import os
import re
import subprocess
import sys
import webbrowser
from concurrent.futures import Future
from contextlib import ExitStack
from functools import lru_cache
from pathlib import Path
from threading import current_thread, main_thread
from urllib.parse import parse_qs, urlencode, urlsplit

ACTIONS = ('point', 'click', 'double_click', 'right_click', 'drag', 'scroll', 'type', 'shortcut')
COMMON_APPS = {'notes':('System32/notepad.exe','TextEdit'), 'calculator':('System32/calc.exe','Calculator'),
               'files':('explorer.exe','Finder'), 'settings':('ms-settings:','System Settings'),
               'browser':('shell:AppsFolder\\MSEdge','Safari')}
APP_ALIASES = {'notepad':'notes', 'bloknot':'notes', 'textedit':'notes', 'kalkulyator':'calculator',
               'explorer':'files', 'finder':'files', 'fayllar':'files', 'sozlamalar':'settings',
               'brauzer':'browser', 'chrome':'google chrome', 'edge':'microsoft edge'}


def open_app(app):
    if not isinstance(app, str) or not 1 <= len(app.strip()) <= 100:
        raise ValueError('Dastur nomini tanlang.')
    name = app.strip().casefold()
    target = APP_ALIASES.get(name, name)
    if sys.platform == 'win32':
        if target in COMMON_APPS:
            entry = COMMON_APPS[target][0]
            destination = entry if ':' in entry else str(Path(os.environ['WINDIR']) / entry)
        else:
            name, app_id = find_app(target, windows_apps())
            destination = 'shell:AppsFolder\\' + app_id
        os.startfile(destination)
    elif sys.platform == 'darwin':
        if target in COMMON_APPS:
            destination = COMMON_APPS[target][1]
        else:
            folders = (Path('/Applications'), Path.home() / 'Applications', Path('/System/Applications'),
                       Path('/System/Applications/Utilities'))
            name, destination = find_app(target, [(path.stem, str(path)) for folder in folders
                                                   for path in folder.glob('*.app')])
        subprocess.run(['/usr/bin/open', '-a', destination], check=True, timeout=10)
    else:
        raise ValueError('Dasturlarni ochish uchun Windows yoki macOS kerak.')
    return {'sent':'open_app', 'app':name}


@lru_cache(maxsize=1)
def windows_apps():
    command = "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    system = Path(os.environ['WINDIR']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    result = subprocess.run([str(system), '-NoProfile', '-NonInteractive', '-Command',
        '[Console]::OutputEncoding=[Text.Encoding]::UTF8; ' + command],
        capture_output=True, encoding='utf-8', timeout=8, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    rows = json.loads(result.stdout) if result.stdout.strip() else []
    if isinstance(rows, dict):
        rows = [rows]
    return [(row['Name'], row['AppID']) for row in rows if row.get('Name') and row.get('AppID')]


def find_app(target, entries):
    exact = [item for item in entries if item[0].casefold() == target]
    matches = exact or [item for item in entries if item[0].casefold().startswith(target + ' ')]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise ValueError('Bir necha dastur mos keldi: ' + ', '.join(name for name, _ in matches[:4]))
    raise ValueError('Dastur o‘rnatilgan ilovalar orasidan topilmadi.')


def open_url(address):
    if not isinstance(address, str) or not 1 <= len(address) <= 2048 or any(
        char.isspace() or ord(char) < 32 or char == '\\' for char in address
    ):
        raise ValueError('Sayt manzilini tekshiring.')
    if '://' not in address and '.' in address.split('/')[0] and ':' not in address.split('/')[0]:
        address = 'https://' + address
    try:
        url = urlsplit(address)
        if (url.scheme not in ('http','https') or not url.hostname or
                url.username is not None or url.password is not None or '%' in url.netloc or
                (url.port is not None and url.port == 0)):
            raise ValueError
    except ValueError:
        raise ValueError('Faqat HTTP yoki HTTPS sayt manzilini kiriting.') from None
    if sys.platform == 'win32':
        os.startfile(address)
    elif not webbrowser.open(address, new=2):
        raise ValueError('Standart brauzerni ochib bo‘lmadi.')
    return {'sent':'open_url', 'url':address}


def search_web(query):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 250:
        raise ValueError('Qidiruv matnini tekshiring.')
    return open_url('https://www.google.com/search?' + urlencode({'q': query.strip()}))


def play_youtube(query):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 250:
        raise ValueError('YouTube uchun qo‘shiq nomi yoki video havolasini kiriting.')
    query = query.strip()
    url = urlsplit(query)
    if url.scheme:
        if url.scheme not in ('http', 'https'):
            raise ValueError('YouTube video havolasini tekshiring.')
        if url.hostname == 'youtu.be':
            video_id = url.path.lstrip('/')
        elif url.hostname in ('www.youtube.com', 'youtube.com', 'm.youtube.com'):
            video_id = parse_qs(url.query).get('v', [''])[0]
        else:
            raise ValueError('YouTube video havolasini tekshiring.')
    else:
        try:
            result = subprocess.run([sys.executable, '-m', 'yt_dlp', '--ignore-config', '--no-playlist',
                '--flat-playlist', '--skip-download', '--socket-timeout', '6', '--retries', '0',
                '--print', 'id', '--', 'ytsearch1:' + query], capture_output=True, text=True,
                encoding='utf-8', timeout=18, check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        except (OSError, subprocess.SubprocessError):
            raise ValueError('YouTube qidiruvi ishlamadi. Aniq video havolasini sinab ko‘ring.') from None
        video_id = result.stdout.strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id):
        raise ValueError('YouTube videosi topilmadi. Aniqroq nom yoki havola yuboring.')
    result = open_url('https://www.youtube.com/watch?' + urlencode({'v': video_id, 'autoplay': 1}))
    return {**result, 'sent': 'play_youtube', 'verify': 'Check the player before saying playback started.'}


def require_desktop_permission(name, *, prompt=False):
    if sys.platform not in ('win32', 'darwin'):
        raise ValueError('Kompyuter boshqaruvi Windows va macOS’da mavjud.')
    if sys.platform == 'darwin' and name == 'screen':
        from Quartz import CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess
        if not CGPreflightScreenCaptureAccess() and not (prompt and CGRequestScreenCaptureAccess()):
            raise ValueError('System Settings → Privacy & Security → Screen & System Audio Recording bo‘limida A01’ga ruxsat bering va ilovani qayta oching.')
    if sys.platform == 'darwin' and name == 'control':
        from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
        if not AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: prompt}):
            raise ValueError('System Settings → Privacy & Security → Accessibility bo‘limida A01’ga ruxsat bering. So‘ng A01’da ruxsatlarni qayta tekshiring.')


def macos_main_thread(operation, *args):
    if current_thread() is main_thread():
        return operation(*args)
    from PyObjCTools.AppHelper import callAfter

    result = Future()

    def run():
        if result.set_running_or_notify_cancel():
            try:
                result.set_result(operation(*args))
            except Exception as exc:
                result.set_exception(exc)

    callAfter(run)
    try:
        return result.result(timeout=5)
    except TimeoutError:
        if result.cancel():
            raise ValueError('A01 oynasi javob bermadi. Qayta urinib ko‘ring.') from None
        return result.result()


def install_stop_hotkey(stop):
    if sys.platform != 'darwin':
        from pynput.keyboard import GlobalHotKeys
        listener = GlobalHotKeys({'<ctrl>+<alt>+<esc>': stop})
        listener.start()
        return listener.stop
    # pynput's macOS listener queries HIToolbox from its worker thread. Quartz
    # can match the Escape key and modifier flags without looking up a layout.
    return macos_main_thread(macos_stop_hotkey, stop)


def macos_stop_hotkey(stop):
    import CoreFoundation as cf
    import Quartz as cg

    escape = 0x35  # kVK_Escape
    modifiers = cg.kCGEventFlagMaskControl | cg.kCGEventFlagMaskAlternate
    disallowed = cg.kCGEventFlagMaskCommand | cg.kCGEventFlagMaskShift

    def handle(_proxy, kind, event, _context):
        if kind in (cg.kCGEventTapDisabledByTimeout, cg.kCGEventTapDisabledByUserInput):
            cg.CGEventTapEnable(tap, True)
        elif kind == cg.kCGEventKeyDown and cg.CGEventGetIntegerValueField(event, cg.kCGKeyboardEventKeycode) == escape:
            flags = cg.CGEventGetFlags(event)
            if flags & (modifiers | disallowed) == modifiers:
                stop()
        return event

    # The default tap uses the same Accessibility grant as desktop control.
    # Return each event unchanged so the frontmost app still receives it.
    tap = cg.CGEventTapCreate(cg.kCGSessionEventTap, cg.kCGHeadInsertEventTap, cg.kCGEventTapOptionDefault,
                             cg.CGEventMaskBit(cg.kCGEventKeyDown), handle, None)
    if tap is None:
        raise ValueError('Ctrl + Option + Esc tugmasini ulab bo‘lmadi. Accessibility ruxsatini tekshirib, A01’ni qayta oching.')
    source = cf.CFMachPortCreateRunLoopSource(None, tap, 0)
    if source is None:
        cf.CFMachPortInvalidate(tap)
        raise ValueError('Ctrl + Option + Esc tugmasini ulab bo‘lmadi. A01’ni qayta oching.')
    loop = cf.CFRunLoopGetMain()
    cf.CFRunLoopAddSource(loop, source, cf.kCFRunLoopCommonModes)
    cg.CGEventTapEnable(tap, True)

    def remove():
        # Invalidating the port removes its source and stops future callbacks.
        cf.CFMachPortInvalidate(tap)

    return remove


def enable_physical_coordinates():
    if sys.platform == 'win32':
        from ctypes import c_void_p, windll
        setter = getattr(windll.user32, 'SetProcessDpiAwarenessContext', None)
        if setter:
            setter(c_void_p(-4))  # Per-monitor DPI awareness v2.
        else:
            windll.user32.SetProcessDPIAware()


def display_size():
    if sys.platform == 'darwin':
        from Quartz import CGDisplayBounds, CGMainDisplayID
        size = CGDisplayBounds(CGMainDisplayID()).size
        return int(size.width), int(size.height)
    if sys.platform == 'win32':
        from ctypes import windll
        return windll.user32.GetSystemMetrics(0), windll.user32.GetSystemMetrics(1)
    raise RuntimeError('Desktop boshqaruvi uchun Windows yoki macOS kerak.')


def capture():
    from PIL import ImageGrab
    size = display_size()
    # On macOS a rectangle is in points, even for a Retina display.
    bounds = (0, 0, *size) if sys.platform == 'darwin' else None
    with ImageGrab.grab(bbox=bounds) as frame:
        frame.thumbnail((1280, 900))
        buffer = io.BytesIO()
        frame.convert('RGB').save(buffer, format='JPEG', quality=72)
        return buffer.getvalue(), size


def coordinate(args, key, span):
    value = args.get(key)
    if type(value) not in (int, float) or not 0 <= value <= 1000:
        raise ValueError('Koordinata 0–1000 oralig‘ida bo‘lsin.')
    return round((span - 1) * value / 1000)


def perform(args, observed_size, *, stopped=None):
    if sys.platform == 'darwin' and args.get('action') in ('type', 'shortcut'):
        # Construct the controller on the AppKit thread, where HIToolbox
        # permits reading the current keyboard layout.
        return macos_main_thread(perform_input, args, observed_size, stopped)
    return perform_input(args, observed_size, stopped)


def perform_input(args, observed_size, stopped):
    if stopped is not None and stopped.is_set():
        raise ValueError('Kompyuter boshqaruvi to‘xtatildi.')
    from pynput import keyboard, mouse
    action = args.get('action')
    if action not in ACTIONS or display_size() != observed_size:
        raise ValueError('Ekranni qayta kuzating va amalni tekshiring.')
    if action == 'type':
        text = args.get('text')
        if not isinstance(text, str) or not 1 <= len(text) <= 2000:
            raise ValueError('Matn 1–2000 belgidan iborat bo‘lsin.')
        keyboard.Controller().type(text)
    elif action == 'shortcut':
        names = args.get('keys')
        if not isinstance(names, list) or not 1 <= len(names) <= 4:
            raise ValueError('1–4 ta tugmani tanlang.')
        keys = []
        for name in names:
            if not isinstance(name, str):
                raise ValueError('Noto‘g‘ri tugma.')
            key = getattr(keyboard.Key, name, None)
            if not isinstance(key, keyboard.Key):
                if len(name) != 1 or not name.isascii() or not name.isalnum():
                    raise ValueError('Noma’lum tugma.')
                key = name
            keys.append(key)
        controller = keyboard.Controller()
        with ExitStack() as stack:
            for key in keys:
                controller.press(key)
                stack.callback(controller.release, key)
    else:
        width, height = observed_size
        pointer = mouse.Controller()
        start = coordinate(args, 'x', width), coordinate(args, 'y', height)
        if action == 'drag':
            end = coordinate(args, 'end_x', width), coordinate(args, 'end_y', height)
        if action == 'scroll':
            steps = args.get('steps')
            if type(steps) is not int or not 1 <= abs(steps) <= 10:
                raise ValueError('Aylantirish miqdori 1–10 qadam bo‘lsin.')
        pointer.position = start
        if action == 'drag':
            pointer.press(mouse.Button.left)
            try:
                pointer.position = end
            finally:
                pointer.release(mouse.Button.left)
        elif action == 'scroll':
            pointer.scroll(0, steps)
        elif action != 'point':
            button = mouse.Button.right if action == 'right_click' else mouse.Button.left
            pointer.click(button, 2 if action == 'double_click' else 1)
    return {'sent': action, 'verify': 'Check the next screen frame before reporting success.'}
