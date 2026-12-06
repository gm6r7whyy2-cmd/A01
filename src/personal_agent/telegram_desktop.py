"""Pass explicitly authorized Telegram desktop commands to the local A01 window."""
import asyncio
import json
import re
import sys
import time
from uuid import uuid4

from filelock import FileLock, Timeout

from . import desktop_controls as controls
from .desktop_wake import spoken_words
from .setup_wizard import private_json
from .voice_common import APP_HOME, CONFIG, STATE

HELP = ('Misollar: /kompyuter dastur Chrome, /kompyuter sayt a01.uz, /kompyuter youtube musiqa, '
        '/kompyuter qidir ob-havo, /kompyuter oynalar, /kompyuter oyna Chrome, '
        '/kompyuter tugmalar, /kompyuter bos Play, /kompyuter yoz salom, /kompyuter tugma ctrl+l.')
CAPABILITIES = ('screen', 'control', 'telegram_control')
MAX_AGE = 90


def command(text):
    text = text.strip()
    head, _, body = text.partition(' ')
    if head.casefold() == '/kompyuter':
        return body.strip()
    plain = spoken_words(text)
    if re.fullmatch(r'(?:youtube|you tube)(?:\s*dan)?\s+.{1,180} (?:qoy|qoying|chal|chaling|ijro et)', plain):
        return text
    if plain.startswith('kompyuterda '):
        return text.split(maxsplit=1)[1]
    if re.fullmatch(r'.{1,160} (?:dasturini|saytini|ilovasini) (?:och|oching)', plain):
        return text
    return None


def action_request(text):
    words = spoken_words(text)
    music = re.fullmatch(r'(?:youtube|you tube)(?:\s*dan)? (.{1,180}) (?:qoy|qoying|chal|chaling|ijro et)', words)
    if music:
        return 'youtube', music[1]
    natural = re.fullmatch(r'(.{1,180}?)\s+(?:ni\s+)?(?:och|oching)[.!]?', text, flags=re.I)
    if natural:
        target = re.sub(r'\s+(?:dasturini|saytini|ilovasini)$', '', natural[1], flags=re.I)
        return ('sayt' if re.search(r'://|\.[a-z]{2,}(?:[/:]|$)', target, flags=re.I) else 'dastur'), target
    verb, _, value = text.partition(' ')
    return verb.casefold(), value.strip()


def desktop_unlocked():
    if sys.platform == 'darwin':
        from Quartz import CGSessionCopyCurrentDictionary
        session = CGSessionCopyCurrentDictionary() or {}
        return bool(session.get('kCGSessionOnConsoleKey') and not session.get('CGSSessionScreenIsLocked'))
    if sys.platform != 'win32':
        return False
    import ctypes as c
    from ctypes import wintypes as w

    user = c.windll.user32
    user.OpenInputDesktop.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    user.OpenInputDesktop.restype = w.HANDLE
    user.GetUserObjectInformationW.argtypes = (w.HANDLE, c.c_int, w.LPVOID, w.DWORD, w.LPDWORD)
    user.CloseDesktop.argtypes = (w.HANDLE,)
    handle = user.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
    if not handle:
        return False
    try:
        name = c.create_unicode_buffer(64)
        length = w.DWORD()
        return bool(user.GetUserObjectInformationW(handle, 2, name, c.sizeof(name), c.byref(length))
                    and name.value.casefold() == 'default')  # UOI_NAME
    finally:
        user.CloseDesktop(handle)


def execute(text, stopped):
    permissions = CONFIG.get('desktop_permissions', {})
    if not all(permissions.get(name) for name in CAPABILITIES):
        raise ValueError('A01 sozlamalarida Telegram orqali boshqarish, ekran va kursor ruxsatlarini yoqing.')
    if stopped.is_set() or not desktop_unlocked():
        raise ValueError('A01 ochiq turgan kompyuterning ish stolini qulfdan oching.')
    controls.require_desktop_permission('screen')
    controls.require_desktop_permission('control')
    verb, value = action_request(text)
    if verb == 'youtube':
        controls.play_youtube(value or 'musiqa')
        return 'YouTube videosi brauzerga yuborildi.'
    if verb == 'dastur' and value:
        result = controls.open_app(value)
        return 'Dasturga ochish buyrug‘i yuborildi · ' + result['app']
    if verb == 'sayt' and value:
        controls.open_url(value)
        return 'Manzil brauzerga yuborildi.'
    if verb == 'qidir' and value:
        controls.search_web(value)
        return 'Qidiruv brauzerga yuborildi.'
    if verb in ('oynalar', 'oyna'):
        from .desktop_windows import activate, windows
        visible = windows()
        if verb == 'oynalar':
            return '\n'.join(visible.values())[:3000] or 'Ochiq oynalar topilmadi.'
        target = value.casefold()
        matches = [key for key, title in visible.items() if target and target in title.casefold()]
        if len(matches) != 1:
            raise ValueError('Bitta oynaga mos keladigan nom kiriting. /kompyuter oynalar')
        return 'Oldinga chiqarildi · ' + activate(matches[0], visible)['requested']
    if verb in ('tugmalar', 'bos'):
        from .desktop_accessibility import inspect_controls
        elements = inspect_controls(None, stopped)
        if verb == 'tugmalar':
            return '\n'.join(dict.fromkeys(row['name'] for row in elements))[:3000] or 'Tugmalar topilmadi.'
        selected = [row['id'] for row in elements if row['name'].casefold() == value.casefold()]
        if len(selected) != 1:
            raise ValueError('Bitta tugmaning aniq nomini kiriting. /kompyuter tugmalar')
        return 'Bosildi · ' + inspect_controls(selected[0], stopped)['invoked']
    if verb in ('yoz', 'tugma') and value:
        action = {'action': 'type', 'text': value} if verb == 'yoz' else {
            'action': 'shortcut', 'keys': [key.strip() for key in value.casefold().split('+')]}
        controls.perform(action, controls.display_size(), stopped=stopped)
        return 'Amal faol oynaga yuborildi.'
    return HELP


async def submit(text, *, sent_at):
    if type(sent_at) not in (int, float) or not -15 <= time.time() - sent_at <= MAX_AGE:
        return 'Buyruq muddati tugagan. Yangidan yuboring.'
    if not text:
        return HELP
    if len(text) > 2000:
        return 'Buyruq 2000 belgidan oshmasin.'
    try:
        with FileLock(str(APP_HOME / 'desktop.lock'), timeout=0):
            return 'Kompyuterda A01 ish stoli ilovasini oching.'
    except Timeout:
        pass
    directory = STATE / 'telegram-desktop'
    directory.mkdir(mode=0o700, exist_ok=True)
    request = directory / (uuid4().hex + '.request')
    response = request.with_suffix('.reply')
    deadline = time.time() + 24
    try:
        private_json(request, {'text': text, 'start_by': min(time.time() + 5, sent_at + MAX_AGE),
                               'reply_by': deadline})
        while time.time() < deadline:
            if response.exists():
                return json.loads(response.read_text(encoding='utf-8'))['text']
            await asyncio.sleep(.15)
        return 'Kompyuterdan javob kelmadi. Amal holatini ish stolida tekshiring.'
    finally:
        request.unlink(missing_ok=True)
        response.unlink(missing_ok=True)


def serve(stopped, live):
    directory = STATE / 'telegram-desktop'
    for old in directory.glob('*.reply'):
        if old.stat().st_mtime < time.time() - MAX_AGE:
            old.unlink(missing_ok=True)
    while not stopped.wait(.2):
        for path in sorted(directory.glob('*.request')):
            try:
                job = json.loads(path.read_text(encoding='utf-8'))
                path.unlink()
            except (FileNotFoundError, ValueError):
                continue
            if time.time() > job['start_by'] or stopped.is_set():
                continue
            try:
                with live.lock:
                    if live.phase not in ('idle', 'error'):
                        raise ValueError('Jonli suhbat davom etmoqda. Suhbat tugagach buyruqni yuboring.')
                    live.desktop_busy = True
                try:
                    result = execute(job['text'], stopped)
                finally:
                    with live.lock:
                        live.desktop_busy = False
            except ValueError as exc:
                result = str(exc)
            except (OSError, RuntimeError):
                result = 'Kompyuter amalini bajarishda xato yuz berdi.'
            if time.time() < job['reply_by']:
                private_json(path.with_suffix('.reply'), {'text': result})
