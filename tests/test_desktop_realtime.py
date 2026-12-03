import base64
import json
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import aiohttp
import pytest

from hermes_personal_agent.desktop_realtime import RealtimeSession


class Socket:
    def __init__(self, events=()):
        self.events = events
        self.send_json = AsyncMock()

    async def __aiter__(self):
        for event in self.events:
            yield NS(type=aiohttp.WSMsgType.TEXT, json=lambda: event)


@pytest.mark.asyncio
async def test_realtime_desktop_uses_pcm_and_sends_screens_only_when_requested():
    socket = Socket()
    session = RealtimeSession(socket)
    await session.send_realtime_input(audio=NS(data=b'\x12\x34'))
    await session.send_realtime_input(video=NS(data=b'jpeg'))
    assert socket.send_json.await_count == 1
    await session.send_tool_response(function_responses=[
        NS(id='call', response={'_realtime_image':True, 'result':'Current display'})])
    sent = [call.args[0] for call in socket.send_json.await_args_list]
    assert sent[0] == {'type':'input_audio_buffer.append','audio':base64.b64encode(b'\x12\x34').decode()}
    assert sent[1]['item']['content'][0]['image_url'] == 'data:image/jpeg;base64,anBlZw=='
    assert sent[2]['item']['call_id'] == 'call'
    assert json.loads(sent[2]['item']['output']) == {'result':'Current display'}
    assert sent[3] == {'type':'response.create'}


@pytest.mark.asyncio
async def test_realtime_playback_and_pending_actions_are_interrupted():
    session = RealtimeSession(Socket([
        {'type':'response.function_call_arguments.done','name':'show_screen','call_id':'one','arguments':'{}'},
        {'type':'response.output_audio.delta','delta':'EjQ='},
        {'type':'input_audio_buffer.speech_started'}]))
    tool, speech, interrupt = [msg async for msg in session.receive()]
    assert tool.tool_call.function_calls[0].id == 'one'
    assert speech.data == b'\x12\x34'
    assert interrupt.server_content.interrupted
    assert interrupt.tool_call_cancellation.ids == ['one']
