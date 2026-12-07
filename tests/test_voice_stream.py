import asyncio
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import pytest
from personal_agent.voice_service import CallBridge, FRAME_BYTES, PLAYBACK_START_BYTES


@pytest.mark.asyncio
async def test_playback_buffers_jitter_and_finishes_short_tail():
    sent = []
    class Calls:
        async def send_frame(self, owner, device, chunk):
            sent.append(chunk)
            if len(sent) == 1:
                bridge.output.extend(b'\x01' * (PLAYBACK_START_BYTES - FRAME_BYTES))
            if len(sent) == 3:
                bridge.output.clear()
                bridge.output.extend(b'\x02' * 100)
                bridge.output_complete = True
            if len(sent) == 4:
                raise RuntimeError('done')
    bridge = CallBridge(Calls(), 1)
    bridge.output.extend(b'\x01' * FRAME_BYTES)
    with pytest.raises(RuntimeError, match='done'):
        await bridge.play_output()
    assert sent[0] == bytes(FRAME_BYTES)
    assert sent[1] == b'\x01' * FRAME_BYTES
    assert sent[3] == b'\x02' * 100 + bytes(FRAME_BYTES - 100)


@pytest.mark.asyncio
async def test_receive_flushes_short_audio_at_turn_end():
    samples = np.arange(80, dtype='<i2').tobytes()
    class Session:
        async def receive(self):
            yield SimpleNamespace(server_content=None, data=samples, tool_call=None, go_away=None)
            yield SimpleNamespace(server_content=SimpleNamespace(input_transcription=None, output_transcription=None,
                turn_complete=True, interrupted=False), data=None, tool_call=None, go_away=None)
            bridge.stopped.set()
    bridge = CallBridge(None, 1)
    bridge.session = Session()
    await bridge.receive()
    assert bridge.output_complete
    assert len(bridge.output) > 0
    assert not bridge.output_has_audio


@pytest.mark.asyncio
@pytest.mark.parametrize('gemini', [True, False])
async def test_telegram_flushes_speech_then_silence_only_for_gemini(gemini):
    bridge = CallBridge(None, 1)
    frames = [np.full(640, 400, dtype='<i2')] + [np.zeros(640, dtype='<i2')] * 35
    bridge.input_resampler = SimpleNamespace(resample_chunk=lambda samples: samples)
    sent = []
    done = asyncio.Event()

    async def send(**values):
        sent.append(values)
        if not bridge.input.qsize() and 'audio' in values:
            done.set()

    bridge.session = SimpleNamespace(send_realtime_input=send)
    for frame in frames:
        bridge.input.put_nowait(frame.tobytes())
    task = asyncio.create_task(bridge.send_input(gemini=gemini))
    try:
        await asyncio.wait_for(done.wait(), timeout=2)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert sum('audio' in packet for packet in sent) == len(frames)
    assert sum(packet.get('audio_stream_end') is True for packet in sent) == int(gemini)
