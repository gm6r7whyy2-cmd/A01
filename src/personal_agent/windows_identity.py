"""Use A01’s Windows shell identity for the Python-hosted window."""

import ctypes
import os
import subprocess
import uuid
from pathlib import Path


APP_ID = 'Uz.Codify.A01'
WINDOW_PROPERTY = 'Uz.Codify.A01.DesktopWindow'
WINDOW_FILE = 'desktop-window'


def background_process_options():
    if os.name != 'nt':
        return {}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= 0x80  # STARTF_FORCEOFFFEEDBACK
    return {'startupinfo': startup, 'creationflags': subprocess.CREATE_NO_WINDOW}


def set_process_identity():
    if os.name == 'nt':
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_ID))


def attach_window_identity(window, icon, state):
    if os.name != 'nt':
        return
    # before_show runs on the WinForms thread. Observe the handle without
    # changing styles or forcing WinForms to create it before showing the form.
    form = window.native
    launcher = icon.parents[3] / 'A01.exe'
    last = None

    def register(*_):
        nonlocal last
        hwnd = int(form.Handle.ToInt64())
        if hwnd == last:
            return
        user = ctypes.windll.user32
        user.SetPropW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_void_p]
        if user.SetPropW(hwnd, WINDOW_PROPERTY, 1):
            destination = state / WINDOW_FILE
            temporary = destination.with_suffix('.tmp')
            temporary.write_text(f'{os.getpid()} {hwnd}\n', encoding='ascii')
            temporary.replace(destination)
        update_shell(hwnd, launcher, icon)
        last = hwnd

    form.HandleCreated += register
    form.Shown += register
    if form.IsHandleCreated:
        register()


def activate_window(state, *, only_if_hidden=False, handoff=False):
    if os.name != 'nt':
        return False
    try:
        pid, handle = map(int, (state / WINDOW_FILE).read_text(encoding='ascii').split())
    except (OSError, ValueError):
        return False
    hwnd = ctypes.c_void_p(handle)
    user = ctypes.windll.user32
    user.GetPropW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    user.GetPropW.restype = ctypes.c_void_p
    owner = ctypes.c_ulong()
    if (not user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner)) or owner.value != pid
            or user.GetPropW(hwnd, WINDOW_PROPERTY) != 1):
        return False
    visible = user.IsWindowVisible(hwnd)
    if only_if_hidden and visible:
        return True
    if user.IsIconic(hwnd):
        user.ShowWindowAsync(hwnd, 9)  # SW_RESTORE
    elif not visible:
        user.ShowWindowAsync(hwnd, 5)  # SW_SHOW
    if not user.SetForegroundWindow(hwnd):
        if handoff:
            user.AllowSetForegroundWindow(owner.value)
            return False
        user.FlashWindow(hwnd, True)
    return True


def update_shell(hwnd, launcher: Path, icon: Path):
    class Guid(ctypes.Structure):
        _fields_ = [('value', ctypes.c_ubyte * 16)]

        @classmethod
        def parse(cls, value):
            return cls.from_buffer_copy(uuid.UUID(value).bytes_le)

    class PropertyKey(ctypes.Structure):
        _fields_ = [('fmtid', Guid), ('pid', ctypes.c_ulong)]

    class PropVariantValue(ctypes.Union):
        _fields_ = [('text', ctypes.c_wchar_p), ('padding', ctypes.c_void_p * 2)]

    class PropVariant(ctypes.Structure):
        _fields_ = [('type', ctypes.c_ushort), ('reserved', ctypes.c_ushort * 3),
                    ('value', PropVariantValue)]

    prop_store = ctypes.c_void_p()
    iid = Guid.parse('886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99')
    namespace = Guid.parse('9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3')
    get_store = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    get_store.argtypes = [ctypes.c_void_p, ctypes.POINTER(Guid), ctypes.POINTER(ctypes.c_void_p)]
    get_store.restype = ctypes.c_long
    if get_store(hwnd, ctypes.byref(iid), ctypes.byref(prop_store)) < 0:
        return
    table = ctypes.cast(prop_store,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])
    set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PropertyKey),
                                  ctypes.POINTER(PropVariant))(table[6])
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(table[7])
    try:
        fields = {3:f'{icon},0', 4:'A01'}
        if launcher.is_file():
            fields[2] = f'"{launcher}"'
        fields[5] = APP_ID  # Assign the ID after setting the relaunch properties.
        for field, text in fields.items():
            value = PropVariant()
            value.type = 31  # VT_LPWSTR
            value.value.text = text
            set_value(prop_store, ctypes.byref(PropertyKey(namespace,field)), ctypes.byref(value))
        commit(prop_store)
    finally:
        release(prop_store)
