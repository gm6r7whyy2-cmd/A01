import threading
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import numpy as np
from filelock import FileLock

from personal_agent import setup_bot, telegram_desktop
from personal_agent.desktop_wake import ClapGate, is_farewell, is_wake_phrase


def test_clap_and_spoken_phrases():
    gate = ClapGate()
    assert not gate.heard(np.zeros(960, dtype='int16'))
    assert not gate.heard((9000 * np.sin(np.arange(960) * .14)).astype('int16'))
    impulse = np.zeros(960, dtype='int16')
    impulse[80:92] = 14000
    assert gate.heard(impulse)
    assert is_wake_phrase('Salom, Agent nol bir!')
    assert is_wake_phrase('Salom Agent 01.')
    assert not is_wake_phrase('U aytdi, salom Agent 01.')
    assert is_farewell('Suhbatni to‘xtat, iltimos.')
    assert is_farewell('Iltimos, suhbatni to‘xtat.')
    assert not is_farewell('Musiqani to‘xtat.')


async def test_private_bot_owner_controls_desktop(monkeypatch):
    from personal_agent import desktop_rpc
    send = AsyncMock()
    submit = AsyncMock(return_value='Brauzer ochildi.')
    monkeypatch.setattr(setup_bot, 'call', send)
    monkeypatch.setattr(setup_bot, 'owner_chat', lambda _: 7)
    monkeypatch.setattr(desktop_rpc, 'scheduler_snapshot', dict)
    monkeypatch.setattr(telegram_desktop, 'submit', submit)
    msg = {'text': '/kompyuter@fixture sayt a01.uz', 'chat': {'type': 'private', 'id': 7},
           'from': {'id': 7}, 'date': 100, 'message_id': 11}
    await setup_bot.handle_message(None, 'fixture', {'username': 'fixture'}, msg, AsyncMock())
    submit.assert_awaited_once_with('sayt a01.uz', sent_at=100)
    assert send.await_args.kwargs['text'] == 'Brauzer ochildi.'
    await setup_bot.handle_message(None, 'fixture', {'username': 'fixture'}, {
        **msg, 'chat': {'type': 'private', 'id': 8}, 'from': {'id': 8}}, AsyncMock())
    submit.assert_awaited_once()


async def test_desktop_rejects_stale_commands_and_dispatches_in_open_window(tmp_path, monkeypatch):
    monkeypatch.setattr(telegram_desktop, 'STATE', tmp_path)
    monkeypatch.setattr(telegram_desktop, 'APP_HOME', tmp_path)
    monkeypatch.setattr(telegram_desktop, 'desktop_unlocked', lambda: True)
    monkeypatch.setitem(telegram_desktop.CONFIG, 'desktop_permissions',
                        dict.fromkeys(telegram_desktop.CAPABILITIES, True))
    monkeypatch.setattr(telegram_desktop.controls, 'require_desktop_permission', Mock())
    player = Mock()
    monkeypatch.setattr(telegram_desktop.controls, 'play_youtube', player)
    stop = threading.Event()
    live = SimpleNamespace(phase='idle', lock=threading.Lock(), desktop_busy=False)
    worker = threading.Thread(target=telegram_desktop.serve, args=(stop, live), daemon=True)
    assert 'muddati' in await telegram_desktop.submit('youtube musiqa', sent_at=time.time() - 91)
    assert 'ilovasini oching' in await telegram_desktop.submit('youtube musiqa', sent_at=time.time())
    with FileLock(str(tmp_path / 'desktop.lock')):
        worker.start()
        try:
            request = telegram_desktop.command("YouTube dan musiqa qo'y.")
            assert 'brauzerga yuborildi' in await telegram_desktop.submit(request, sent_at=time.time())
            player.assert_called_once_with('musiqa')
            monkeypatch.setitem(telegram_desktop.CONFIG, 'desktop_permissions', {})
            assert 'ruxsatlarini yoqing' in await telegram_desktop.submit(request, sent_at=time.time())
            player.assert_called_once()
        finally:
            stop.set()
            worker.join(timeout=2)
