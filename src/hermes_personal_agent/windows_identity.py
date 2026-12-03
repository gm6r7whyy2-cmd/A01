"""Use Yordamchi's own Windows shell identity for the Python-hosted window."""

import ctypes
import os
import uuid
from pathlib import Path


APP_ID = 'Uz.AgentOS.Yordamchi'


def set_process_identity():
    if os.name == 'nt':
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_ID))


def attach_window_identity(window, icon):
    if os.name != 'nt':
        return
    from System import Action
    from System.Drawing import Icon

    def install():
        form = window.native
        form.ShowInTaskbar = True
        form.Icon = Icon(str(icon))
        launcher = icon.parents[3] / 'Yordamchi.exe'
        update_shell(int(form.Handle.ToInt64()), launcher, icon)

    window.native.BeginInvoke(Action(install))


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
        fields = {3:f'{icon},0', 4:'Yordamchi', 5:APP_ID}
        if launcher.is_file():
            fields[2] = f'"{launcher}"'
        for field, text in fields.items():
            value = PropVariant()
            value.type = 31  # VT_LPWSTR
            value.value.text = text
            set_value(prop_store, ctypes.byref(PropertyKey(namespace,field)), ctypes.byref(value))
        commit(prop_store)
    finally:
        release(prop_store)
