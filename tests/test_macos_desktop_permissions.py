import sys
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from threading import Event, current_thread, main_thread
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from personal_agent import desktop_controls as controls
from personal_agent import desktop_setup as setup


@pytest.fixture
def macos(monkeypatch):
    monkeypatch.setattr(sys, 'platform', 'darwin')


async def test_permission_all_recovers_after_accessibility_is_granted(monkeypatch, macos):
    app = object.__new__(setup.DesktopSetup)
    saved = {'microphone': True, 'screen': True, 'control': True}
    monkeypatch.setattr(setup, 'CONFIG', {'desktop_permissions': saved})
    trust = Mock(return_value=False)
    monkeypatch.setitem(sys.modules, 'ApplicationServices', SimpleNamespace(
        AXIsProcessTrustedWithOptions=trust, kAXTrustedCheckOptionPrompt='prompt'))
    monkeypatch.setitem(sys.modules, 'Quartz', SimpleNamespace(CGPreflightScreenCaptureAccess=lambda: True,
                                                               CGRequestScreenCaptureAccess=Mock()))
    keyboard = Mock()
    monkeypatch.setitem(sys.modules, 'pynput', SimpleNamespace(keyboard=keyboard))
    monkeypatch.setattr(setup, 'save_config', setup.CONFIG.update)
    monkeypatch.setattr(app, 'status', app.permission_status)

    assert app.permission_status()['control'] is False
    with pytest.raises(ValueError, match='Accessibility'):
        await app.handle('permission-all', {})
    trust.assert_called_with({'prompt': True})
    assert saved['control'] is True
    with pytest.raises(ValueError, match='Kursor va klaviatura'):
        await app.handle('permission', {'name': 'telegram_control'})

    trust.return_value = True
    assert (await app.handle('permission-all', {}))['control'] is True
    assert (await app.handle('permission', {'name': 'telegram_control'}))['telegram_control'] is True
    keyboard.Controller.assert_not_called()


async def test_settings_opens_accessibility_when_cursor_control_is_off(monkeypatch, macos):
    app = object.__new__(setup.DesktopSetup)
    monkeypatch.setattr(app, 'permission_status', lambda: {'microphone': True, 'screen': True})
    run = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(setup.subprocess, 'run', run)
    await app.handle('permission-settings', {})
    run.assert_called_once_with(
        ['/usr/bin/open', 'x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_Accessibility'],
        timeout=10)


def test_macos_keyboard_actions_run_on_appkit_thread(monkeypatch, macos):
    work = Queue()
    monkeypatch.setitem(sys.modules, 'PyObjCTools.AppHelper', SimpleNamespace(callAfter=work.put))
    keyboard = Mock()
    mouse = Mock()
    monkeypatch.setitem(sys.modules, 'pynput', SimpleNamespace(keyboard=keyboard, mouse=mouse))
    size = (1440, 900)
    monkeypatch.setattr(controls, 'display_size', lambda: size)

    def controller():
        assert current_thread() is main_thread()
        return Mock()

    keyboard.Controller.side_effect = controller
    action = {'action': 'type', 'text': 'Salom'}
    stopped = Event()
    with ThreadPoolExecutor(max_workers=1) as worker:
        result = worker.submit(controls.perform, action, size, stopped=stopped)
        work.get(timeout=2)()
        assert result.result(timeout=2)['sent'] == 'type'
        result = worker.submit(controls.perform, action, size, stopped=stopped)
        stopped.set()
        work.get(timeout=2)()
        with pytest.raises(ValueError, match='to‘xtatildi'):
            result.result(timeout=2)
    keyboard.Controller.assert_called_once()


def test_macos_stop_hotkey_matches_escape_and_releases_event_tap(monkeypatch, macos):
    cf = Mock()
    cg = Mock(kCGEventKeyDown=10, kCGEventTapDisabledByTimeout=-2, kCGEventTapDisabledByUserInput=-1,
              kCGEventFlagMaskControl=1, kCGEventFlagMaskAlternate=2, kCGEventFlagMaskCommand=4,
              kCGEventFlagMaskShift=8)
    monkeypatch.setitem(sys.modules, 'CoreFoundation', cf)
    monkeypatch.setitem(sys.modules, 'Quartz', cg)
    stop = Mock()
    remove = controls.install_stop_hotkey(stop)
    callback = cg.CGEventTapCreate.call_args.args[4]
    event = object()
    cg.CGEventGetIntegerValueField.return_value = 0x35
    cg.CGEventGetFlags.return_value = 7
    assert callback(None, cg.kCGEventKeyDown, event, None) is event
    stop.assert_not_called()
    cg.CGEventGetFlags.return_value = 3
    assert callback(None, cg.kCGEventKeyDown, event, None) is event
    stop.assert_called_once_with()
    remove()
    cf.CFMachPortInvalidate.assert_called_once_with(cg.CGEventTapCreate.return_value)
