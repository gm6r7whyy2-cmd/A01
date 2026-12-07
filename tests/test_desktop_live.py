import asyncio
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

from google.genai import types
import pytest

from personal_agent import desktop_controls as controls
from personal_agent import desktop_live as live


def test_lips_follow_dac_time_not_microphone_or_network(monkeypatch):
    import numpy as np
    audio = live.Audio()
    audio.output_rate = 24000
    audio.output_converter = Mock()
    clock = [12.0]
    monkeypatch.setattr(live.time, 'monotonic', lambda: clock[0])
    signal = (11000 * np.sin(np.arange(480) * .16)).astype('<i2').tobytes()
    audio.mic.append(signal)
    audio.playback.extend(signal)
    assert audio.mouth() == (0, 0)
    out = bytearray(len(signal))
    audio.play(out, 480, SimpleNamespace(outputBufferDacTime=200.09, currentTime=200.), None)
    assert out == signal and audio.mouth() == (0, 0)
    clock[0] += .095
    assert audio.mouth()[0] > .3
    clock[0] += .025
    assert audio.mouth() == (0, 0)
    audio.playback.extend(signal)
    audio.play(out, 480, SimpleNamespace(outputBufferDacTime=0, currentTime=0), None)
    assert audio.mouth()[0] > 0
    audio.interrupt()
    assert audio.mouth() == (0, 0)
    audio.play(out, 480, SimpleNamespace(outputBufferDacTime=0, currentTime=0), None)
    assert not any(out) and audio.mouth() == (0, 0)


def test_speaker_playback_and_delayed_adc_echo_never_reach_microphone_queue(monkeypatch):
    import numpy as np
    audio = live.Audio()
    audio.mic_rate = audio.output_rate = 24000
    audio.input_converter = audio.output_converter = Mock()
    audio.input_converter.resample_chunk.side_effect = lambda frames: frames
    audio.output_converter.resample_chunk.side_effect = lambda frames: frames
    clock = [10.]
    monkeypatch.setattr(live.time, 'monotonic', lambda: clock[0])
    echo = (np.arange(480, dtype='<i2') * 16).tobytes()
    user = b'\x07\x00' * 480
    capture = SimpleNamespace(currentTime=100., inputBufferAdcTime=99.98)
    speaker = SimpleNamespace(currentTime=100., outputBufferDacTime=100.09)

    audio.record(user, 480, capture, None)
    assert audio.pop_audio() == user
    audio.record(user, 480, capture, None)
    audio.output(echo)
    assert audio.echo_blocked() and audio.pop_audio() is None
    audio.record(echo, 480, capture, None)
    assert audio.pop_audio() is None
    out = bytearray(len(echo))
    audio.play(out, 480, speaker, None)
    assert out == echo

    clock[0] = 10.12
    audio.record(echo, 480, capture, None)
    assert audio.pop_audio() is None
    audio.interrupt()
    assert audio.echo_blocked()
    clock[0] = 10.44
    capture.inputBufferAdcTime = 99.91
    audio.record(echo, 480, capture, None)
    assert audio.pop_audio() is None
    clock[0] = 10.54
    audio.record(user, 480, capture, None)
    assert not audio.echo_blocked() and audio.pop_audio() == user


def test_headphones_allow_speech_while_the_assistant_answers():
    audio = live.Audio(headphones=True)
    audio.mic_rate = audio.output_rate = 24000
    audio.input_converter = Mock()
    audio.input_converter.resample_chunk.side_effect = lambda frames: frames
    user = b'\x17\x00' * 480
    audio.playback.extend(b'\x06\x00' * 480)
    audio.play(bytearray(960), 480, SimpleNamespace(currentTime=10., outputBufferDacTime=10.04), None)
    audio.record(user, 480, SimpleNamespace(currentTime=10., inputBufferAdcTime=9.98), None)
    assert not audio.echo_blocked() and audio.pop_audio() == user


def test_speaker_detects_two_near_end_frames_and_rejects_a_delayed_echo():
    import numpy as np
    audio = live.Audio()
    audio.mic_rate = audio.output_rate = 24000
    audio.input_converter = Mock()
    audio.input_converter.resample_chunk.side_effect = lambda frames: frames
    rng = np.random.default_rng(83)
    far = rng.normal(0, .16, 24000).astype(np.float32)
    near = rng.normal(0, .15, 1920).astype(np.float32)
    def pcm(samples):
        return (np.clip(samples,-1,.9999)*32768).astype('<i2').tobytes()
    for i in range(0,12000,480):
        audio.played.append((1+i/24000,1+(i+480)/24000,pcm(far[i:i+480])))
    for i in range(0,1920,960):
        captured = 1.18 + i/24000
        offset = round((captured-1-.032)*24000)
        echo = .6*far[offset:offset+960]
        audio.overlap.append((captured,pcm(echo)))
        assert audio.pop_audio() is None
        assert not audio.barge_in
    for i in range(0,1920,960):
        captured = 1.28 + i/24000
        offset = round((captured-1-.032)*24000)
        echo = .35*far[offset:offset+960]
        audio.overlap.append((captured,pcm(echo+near[i:i+960])))
        data = audio.pop_audio()
    assert audio.barge_in
    assert len(data) == 3840


@pytest.mark.asyncio
async def test_cut_in_discards_old_response_and_accepts_next():
    agent = live.DesktopLive(Mock())
    audio = Mock()
    audio.mouth.return_value = (0., 0.)
    audio.echo_blocked.return_value = False
    audio.input_peak = audio.last_audible_input = 0.
    agent.phase, agent.audio = 'live', audio

    def voice(payload):
        return types.LiveServerMessage(server_content=types.LiveServerContent(
            model_turn={'parts': [{'inline_data': {'data': payload, 'mime_type': 'audio/pcm;rate=24000'}}]}))

    class Connection:
        async def receive(self):
            yield voice(b'first')
            agent.cut_in()
            yield voice(b'old')
            yield types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True))
            yield voice(b'next')
            yield types.LiveServerMessage(go_away=types.LiveServerGoAway())

    with pytest.raises(RuntimeError, match='Jonli seans tugadi'):
        await agent._receive(Connection(), audio, asyncio.Queue())
    audio.interrupt.assert_called_once()
    assert [entry.args[0] for entry in audio.output.call_args_list] == [b'first', b'next']


@pytest.mark.parametrize('mode', ['voice', 'screen', 'control'])
def test_model_permissions(mode):
    config = live.session_config(mode, 'Kore')
    assert 'Faqat suhbatdosh javobni yoki suhbatni aniq boshqa tilda so‘rasa' in config.system_instruction
    names = {f.name for f in config.tools[0].function_declarations}
    assert 'search_memory' in names
    assert {'run_work', 'schedule_work', 'schedule_reminder'} <= names
    assert ('desktop_action' in names) == (mode == 'control')
    assert ('open_url' in names) == (mode == 'control')
    assert ('open_app' in names) == (mode == 'control')
    assert ('play_youtube' in names) == (mode == 'control')
    assert ('show_screen' in names) == (mode != 'voice')


@pytest.mark.asyncio
async def test_browser_and_program_launch_tools_respect_control_mode(monkeypatch):
    monkeypatch.setitem(live.CONFIG, 'desktop_permissions', {'screen': True, 'control': True})
    agent = live.DesktopLive(Mock())
    open_site = Mock(return_value={'sent':'open_url'})
    open_program = Mock(return_value={'sent':'open_app'})
    monkeypatch.setattr(controls, 'open_url', open_site)
    monkeypatch.setattr(controls, 'open_app', open_program)
    site = types.FunctionCall(name='open_url', args={'url':'example.com'})
    program = types.FunctionCall(name='open_app', args={'app':'Notepad'})
    with pytest.raises(ValueError, match='o‘chirilgan'):
        await agent._tool(site)
    open_site.assert_not_called()
    agent.mode = 'control'
    await agent._tool(site)
    await agent._tool(program)
    open_site.assert_called_once_with('example.com')
    open_program.assert_called_once_with('Notepad')
    assert [line['text'] for line in agent.events] == ['open_url','open_app']


def test_browser_and_named_windows_apps_are_launched_without_shell_arguments(monkeypatch):
    start = Mock()
    monkeypatch.setattr(controls.sys, 'platform', 'win32')
    monkeypatch.setattr(controls.os, 'startfile', start, raising=False)
    monkeypatch.setattr(controls, 'windows_apps', lambda: [('Google Chrome','Chrome'), ('Paint','Paint!App')])
    assert controls.open_app('Chrome')['app'] == 'Google Chrome'
    assert controls.open_url('example.com/docs')['url'] == 'https://example.com/docs'
    assert [call.args[0] for call in start.call_args_list] == [
        r'shell:AppsFolder\Chrome', 'https://example.com/docs',
    ]
    for value in ('file:///C:/data.txt', 'javascript:alert(1)', 'https://t.co@other.net', 'https://site.test\\folder'):
        with pytest.raises(ValueError):
            controls.open_url(value)
    assert start.call_count == 2


def test_youtube_search_and_watch_link(monkeypatch):
    search = Mock(return_value=SimpleNamespace(stdout='Olu07fLkfpo\n'))
    browser = Mock(return_value={'sent': 'open_url'})
    monkeypatch.setattr(controls.subprocess, 'run', search)
    monkeypatch.setattr(controls, 'open_url', browser)
    assert controls.play_youtube('O‘zbek musiqa')['sent'] == 'play_youtube'
    assert search.call_args.args[0][-1] == 'ytsearch1:O‘zbek musiqa'
    browser.assert_called_once_with('https://www.youtube.com/watch?v=Olu07fLkfpo&autoplay=1')
    controls.play_youtube('https://youtu.be/Olu07fLkfpo')
    search.assert_called_once()
    with pytest.raises(ValueError, match='video havolasini'):
        controls.play_youtube('https://unrelated.example/watch?v=Olu07fLkfpo')


async def test_spoken_farewell_ends_realtime_stream():
    agent = live.DesktopLive(Mock())
    audio = Mock()

    class Connection:
        async def receive(self):
            for word in ('Suhbatni', ' yakunla.'):
                yield types.LiveServerMessage(server_content=types.LiveServerContent(
                    input_transcription={'text': word}))
            yield types.LiveServerMessage(server_content=types.LiveServerContent(turn_complete=True))
            raise AssertionError('The socket should have stopped reading after the farewell.')

    await agent._receive(Connection(), audio, asyncio.Queue())
    audio.interrupt.assert_called_once()
    assert 'yakunlandi' in agent.events[-1]['text']


@pytest.mark.asyncio
async def test_named_controls_keep_the_selected_window_between_read_and_press(monkeypatch):
    monkeypatch.setitem(live.CONFIG, 'desktop_permissions', {'screen': True, 'control': True})
    from personal_agent import desktop_accessibility
    agent = live.DesktopLive(Mock())
    agent.mode = 'control'
    agent.windows = {'42-123':'Browser fixture'}
    scan = Mock(side_effect=[[{'id':'safe-button'}], {'invoked':'Run Check'}])
    monkeypatch.setattr(desktop_accessibility, 'inspect_controls', scan)
    read = types.FunctionCall(name='read_controls', args={'window_id':'unseen'})
    with pytest.raises(ValueError, match='list_windows'):
        await agent._tool(read)
    read.args = {'window_id':'42-123'}
    await agent._tool(read)
    await agent._tool(types.FunctionCall(name='press_control', args={'id':'safe-button'}))
    assert [entry.args for entry in scan.call_args_list] == [
        (None, agent.cancelled, '42-123'), ('safe-button', agent.cancelled, '42-123'),
    ]


@pytest.mark.asyncio
async def test_dispatch_checks_permission_screen_freshness_and_stop(monkeypatch):
    monkeypatch.setitem(live.CONFIG, 'desktop_permissions', {'screen': True, 'control': True})
    agent = live.DesktopLive(Mock())
    action = types.FunctionCall(id='click1', name='desktop_action', args={'action': 'click', 'x': 100, 'y': 100})
    execute = Mock(return_value={'sent': 'click'})
    monkeypatch.setattr(controls, 'perform', execute)
    agent.size, agent.frame_time = (800, 600), time.monotonic()
    for mode in ('voice', 'screen'):
        agent.mode = mode
        with pytest.raises(ValueError):
            await agent._tool(action)
    agent.mode = 'control'
    assert await agent._tool(action) == {'sent': 'click'}
    monkeypatch.setitem(live.CONFIG, 'desktop_permissions', {'screen': True, 'control': False})
    with pytest.raises(ValueError, match='ruxsatlarini'):
        await agent._tool(action)
    monkeypatch.setitem(live.CONFIG, 'desktop_permissions', {'screen': True, 'control': True})
    with pytest.raises(ValueError):
        await agent._tool(action)
    agent.stop()
    with pytest.raises(asyncio.CancelledError):
        await agent._tool(action)
    execute.assert_called_once()


@pytest.mark.asyncio
async def test_live_stream_keeps_audio_and_tools_on_one_connection(monkeypatch):
    monkeypatch.setitem(live.CONFIG, 'desktop_permissions', {'screen': True, 'control': True})
    agent = live.DesktopLive(Mock())
    agent.mode = 'control'
    microphone = b'\x01\x00' * 160
    audio = Mock()
    audio.pop_audio.side_effect = [microphone] + [None] * 500
    sent = set()
    ready = asyncio.Event()
    played = asyncio.Event()
    answer = []
    action = Mock(return_value={'sent': 'point'})
    monkeypatch.setattr(controls, 'capture', lambda: (b'frame', (800, 600)))
    monkeypatch.setattr(controls, 'perform', action)

    class Connection:
        async def send_realtime_input(self, **parts):
            sent.update(parts)
            if {'audio', 'video'} <= sent:
                ready.set()
        async def receive(self):
            await ready.wait()
            yield types.LiveServerMessage(server_content=types.LiveServerContent(
                input_transcription={'text': 'Qayerga bosaman?'},
                model_turn={'parts': [{'inline_data': {'data': microphone, 'mime_type': 'audio/pcm;rate=24000'}}]}))
            yield types.LiveServerMessage(tool_call=types.LiveServerToolCall(function_calls=[
                types.FunctionCall(id='point1', name='desktop_action', args={'action': 'point', 'x': 4, 'y': 5})]))
            await played.wait()
            await asyncio.Event().wait()
        async def send_tool_response(self, *, function_responses):
            answer.extend(function_responses)
            played.set()

    stream = asyncio.create_task(agent._stream(Connection(), audio))
    try:
        await asyncio.wait_for(played.wait(), 3)
        assert 'audio' in sent
        assert answer[0].id == 'point1' and answer[0].response == {'sent': 'point'}
        audio.output.assert_called_once_with(microphone)
        assert agent.status()['events'][0]['text'] == 'Qayerga bosaman?'
    finally:
        stream.cancel()
        await asyncio.gather(stream, return_exceptions=True)


def test_scaled_coordinates_and_drag_releases_button(monkeypatch):
    mouse = Mock()
    controller = mouse.Controller.return_value
    mouse.Button.left = 'left'
    monkeypatch.setitem(sys.modules, 'pynput', SimpleNamespace(keyboard=Mock(), mouse=mouse))
    monkeypatch.setattr(controls, 'display_size', lambda: (1441, 901))
    result = controls.perform({'action':'drag', 'x':0, 'y':0, 'end_x':1000, 'end_y':500}, (1441, 901))
    assert result['sent'] == 'drag' and controller.position == (1440, 450)
    controller.press.assert_called_once_with('left')
    controller.release.assert_called_once_with('left')
    with pytest.raises(ValueError):
        controls.coordinate({'x':-1}, 'x', 1441)
    with pytest.raises(ValueError):
        controls.perform({'action':'point', 'x':0, 'y':0}, (1920, 1080))


def test_invalid_session_never_opens_devices():
    agent = live.DesktopLive(Mock())
    with pytest.raises(ValueError):
        agent.start('unknown', 'local')
    assert agent.thread is None


def test_windowless_and_legacy_windows_output(monkeypatch):
    import io
    from personal_agent.desktop_app import configure_desktop_streams
    buffer = io.BytesIO()
    redirected = io.TextIOWrapper(buffer, encoding='cp1252')
    with monkeypatch.context() as context:
        context.setattr(sys, 'stdout', redirected)
        context.setattr(sys, 'stderr', None)
        configure_desktop_streams()
        sample = 'O‘zbekcha · Русский · 🎙'
        sys.stdout.write(sample)
        sys.stdout.flush()
        sys.stderr.write(sample)
        sys.stderr.close()
        assert buffer.getvalue().decode('utf-8') == sample


@pytest.mark.asyncio
async def test_advice_can_mark_without_input(monkeypatch):
    agent = live.DesktopLive(Mock())
    agent.mode = 'screen'
    agent.last_frame, agent.frame_time = b'sample', time.monotonic()
    call = types.FunctionCall(name='mark_screen', args={'x': 500, 'y': 900, 'label': 'Qidiruv'})
    assert await agent._tool(call) == {'shown': True}
    assert agent.annotation()['label'] == 'Qidiruv'
    assert agent.annotation()['image'].startswith('data:image/jpeg;base64,')


@pytest.mark.asyncio
async def test_requested_background_work_routes_to_selected_host():
    rpc = Mock(return_value={'ok': True, 'job': {'id': 'example'}})
    agent = live.DesktopLive(rpc)
    agent.environment, agent.mode = 'server', 'voice'
    params = {'text': 'Dars manbalarini jamla', 'local_at': '2027-01-01T10:00', 'repeat': 'weekly'}
    await agent._tool(types.FunctionCall(name='schedule_work', args=params))
    rpc.assert_called_once_with('server', 'live-work', params)


@pytest.mark.asyncio
async def test_gemini_flushes_a_paused_microphone_once_and_resumes():
    agent = live.DesktopLive(Mock())
    audio = Mock()
    packets = iter([b'first!', b'next'])
    sent = []
    paused = asyncio.Event()
    finished = asyncio.Event()

    def capture():
        if not agent.muted.is_set():
            return next(packets, None)

    async def send(**kwargs):
        if 'audio_stream_end' in kwargs:
            sent.append('end')
            paused.set()
            return
        sent.append(kwargs['audio'].data)
        if len(sent) == 1:
            agent.muted.set()
        elif kwargs['audio'].data == b'next':
            finished.set()

    audio.pop_audio.side_effect = capture
    audio.barge_in = False
    session = SimpleNamespace(send_realtime_input=send)
    sender = asyncio.create_task(agent._send_audio(session, audio, 16000, gemini=True))
    try:
        await asyncio.wait_for(paused.wait(), 1)
        await asyncio.sleep(.04)
        agent.muted.clear()
        await asyncio.wait_for(finished.wait(), 1)
        assert sent == [b'first!', 'end', b'next']
    finally:
        sender.cancel()
        await asyncio.gather(sender, return_exceptions=True)
