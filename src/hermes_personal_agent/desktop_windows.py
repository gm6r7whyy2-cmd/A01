"""List visible applications and bring a selected application forward."""
import sys


def windows():
    if sys.platform == 'darwin':
        from AppKit import NSApplicationActivationPolicyRegular, NSWorkspace
        return {str(app.processIdentifier()): str(app.localizedName())
                for app in NSWorkspace.sharedWorkspace().runningApplications()
                if app.activationPolicy() == NSApplicationActivationPolicyRegular}
    if sys.platform != 'win32':
        return {}
    import ctypes
    from ctypes import wintypes
    user = ctypes.windll.user32
    results = {}
    def collect(hwnd, param):
        if user.IsWindowVisible(hwnd):
            title = ctypes.create_unicode_buffer(256)
            if user.GetWindowTextW(hwnd, title, len(title)):
                pid = wintypes.DWORD()
                user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                results[f'{pid.value}-{hwnd}'] = title.value
        return True
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(collect)
    user.EnumWindows(callback, 0)
    return results


def activate(identifier, seen):
    current = windows()
    if identifier not in seen or identifier not in current:
        raise ValueError('Oynalar ro‘yxatini yangilang.')
    if sys.platform == 'darwin':
        from AppKit import NSApplicationActivateIgnoringOtherApps, NSRunningApplication
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(int(identifier))
        ok = app is not None and app.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
    else:
        from ctypes import windll, wintypes
        hwnd = wintypes.HWND(int(identifier.split('-')[1]))
        user = windll.user32
        if user.IsIconic(hwnd):
            user.ShowWindow(hwnd, 9)
        ok = user.SetForegroundWindow(hwnd)
    if not ok:
        raise ValueError('Tizim oynani oldinga olishga ruxsat bermadi.')
    return {'requested': current[identifier]}
