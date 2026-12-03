"""Read named controls from the front window and invoke a freshly matched control."""
import hashlib
import sys
import time
from collections import deque


def signature(*fields):
    return hashlib.sha256(repr(fields).encode('utf-8')).hexdigest()[:20]


def win32_controls(target, stopped, window_id=None):
    import uiautomation as ui
    if window_id is not None:
        from .desktop_windows import windows
        if window_id not in windows():
            raise ValueError('Tanlangan oyna yopilgan yoki ko‘rinmayapti.')
        handle = int(window_id.split('-', 1)[1])
        get_root = lambda: ui.ControlFromHandle(handle)
    else:
        get_root = ui.GetForegroundControl
    with ui.UIAutomationInitializerInThread():
        root = get_root()
        if root is None:
            raise ValueError('Oyna elementlari olinmadi.')
        window = (root.ProcessId, root.NativeWindowHandle, root.Name)
        queue, result = deque([root]), []
        deadline = time.monotonic() + 2
        examined = 0
        while queue and examined < 180 and time.monotonic() < deadline and not stopped.is_set():
            node = queue.popleft()
            examined += 1
            if node.IsPassword:
                continue
            name, role = node.Name, node.ControlTypeName
            if name and not node.IsOffscreen:
                identifier = signature(window, node.GetRuntimeId(), name, role)
                if identifier == target:
                    fresh = get_root()
                    if (stopped.is_set() or not fresh or
                            (fresh.ProcessId, fresh.NativeWindowHandle, fresh.Name) != window):
                        raise ValueError('Oyna yoki brauzer sahifasi almashdi.')
                    pattern = node.GetPattern(ui.PatternId.InvokePattern) if node.IsEnabled else None
                    if pattern is None or not pattern.Invoke(0):
                        raise ValueError('Element ushbu amalni qabul qilmadi.')
                    return {'invoked': name}
                result.append({'id': identifier, 'name': name[:120], 'role': role})
            child = node.GetFirstChildControl()
            while child and len(queue) < 180 and time.monotonic() < deadline:
                queue.append(child)
                child = child.GetNextSiblingControl()
        return result


def mac_controls(target, stopped):
    import ApplicationServices as ax
    from AppKit import NSWorkspace
    workspace = NSWorkspace.sharedWorkspace()
    pid = workspace.frontmostApplication().processIdentifier()
    app = ax.AXUIElementCreateApplication(pid)

    def attr(node, key):
        error, value = ax.AXUIElementCopyAttributeValue(node, key, None)
        return value if error == 0 else None

    root = attr(app, 'AXFocusedWindow')
    if root is None:
        raise ValueError('Faol oynani o‘qish uchun Accessibility ruxsatini tekshiring.')
    result, queue = [], deque([((), root)])
    deadline = time.monotonic() + 2
    examined = 0
    while queue and examined < 180 and time.monotonic() < deadline and not stopped.is_set():
        path, node = queue.popleft()
        examined += 1
        if attr(node, 'AXSubrole') == 'AXSecureTextField':
            continue
        role = attr(node, 'AXRole')
        name = str(attr(node, 'AXTitle') or attr(node, 'AXDescription') or '')
        if name:
            identifier = signature(pid, str(attr(root, 'AXTitle')), path, role, name)
            if identifier == target:
                if stopped.is_set() or workspace.frontmostApplication().processIdentifier() != pid:
                    raise ValueError('Faol oyna almashdi.')
                if ax.AXUIElementPerformAction(node, 'AXPress') != 0:
                    raise ValueError('Element bosishni qabul qilmadi.')
                return {'invoked': name}
            result.append({'id': identifier, 'name': name[:120], 'role': str(role)})
        for index, child in enumerate((attr(node, 'AXChildren') or [])[:180-len(queue)]):
            queue.append((path + (index,), child))
    return result


def inspect_controls(target, stopped, window_id=None):
    if sys.platform == 'darwin':
        if window_id:
            from AppKit import NSWorkspace
            front = NSWorkspace.sharedWorkspace().frontmostApplication()
            if str(front.processIdentifier()) != window_id:
                raise ValueError('Tanlangan dastur oynasini oldinga chiqaring.')
        result = mac_controls(target, stopped)
    else:
        result = win32_controls(target, stopped, window_id)
    if target and isinstance(result, list):
        raise ValueError('Element o‘zgargan yoki ko‘rinmayapti. Oynani qayta o‘qing.')
    return result
