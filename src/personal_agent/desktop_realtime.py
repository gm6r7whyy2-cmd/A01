"""OpenAI Realtime adapter for the desktop's existing audio and tool loop."""
import asyncio
import base64
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace as NS

import aiohttp


@asynccontextmanager
async def connect(key, model, config, voice, *, stt='gpt-4o-mini-transcribe'):
    async with aiohttp.ClientSession() as client:
        try:
            async with client.ws_connect('wss://api.openai.com/v1/realtime', params={'model': model},
                    headers={'Authorization': 'Bearer ' + key}, heartbeat=20) as socket:
                async with asyncio.timeout(18):
                    await socket.send_json({'type': 'session.update', 'session': {
                        'type': 'realtime', 'instructions': config.system_instruction,
                        'output_modalities': ['audio'], 'tool_choice': 'auto',
                        'tools': [{'type': 'function', 'name': tool.name, 'description': tool.description,
                                   'parameters': tool.parameters_json_schema}
                                  for group in config.tools for tool in group.function_declarations],
                        'audio': {'input': {'format': {'type': 'audio/pcm', 'rate': 24000},
                            'transcription': {'model': stt},
                            'turn_detection': {'type': 'server_vad', 'interrupt_response': True}},
                            'output': {'format': {'type': 'audio/pcm', 'rate': 24000}, 'voice': voice}}}})
                    while True:
                        event = await socket.receive_json()
                        if event['type'] == 'session.updated':
                            break
                        if event['type'] == 'error':
                            raise ValueError('OpenAI Realtime ovoz modelini ocholmadi. Kalit va limitni tekshiring.')
                yield RealtimeSession(socket)
        except (aiohttp.ClientError, TimeoutError) as exc:
            raise ValueError('OpenAI Realtime bilan aloqa o‘rnatilmadi yoki uzildi. Kalit va internetni tekshiring.') from exc


class RealtimeSession:
    input_rate = 24000

    def __init__(self, socket):
        self.socket = socket
        self.pending_image = None
        self.pending_calls = set()

    async def send_realtime_input(self, *, audio=None, video=None, text=None):
        if video is not None:
            self.pending_image = video.data
        elif text is not None:
            await self.socket.send_json({'type': 'conversation.item.create', 'item': {
                'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': text}]}})
            await self.socket.send_json({'type': 'response.create'})
        else:
            await self.socket.send_json({'type': 'input_audio_buffer.append',
                                         'audio': base64.b64encode(audio.data).decode('ascii')})

    async def send_tool_response(self, *, function_responses):
        for response in function_responses:
            self.pending_calls.discard(response.id)
            result = dict(response.response)
            image = result.pop('_realtime_image', False)
            if image and self.pending_image:
                image_url = 'data:image/jpeg;base64,' + base64.b64encode(self.pending_image).decode('ascii')
                await self.socket.send_json({'type': 'conversation.item.create', 'item': {
                    'type':'message', 'role':'user', 'content':[{'type':'input_image', 'image_url':image_url}]}})
            await self.socket.send_json({'type': 'conversation.item.create', 'item': {
                'type': 'function_call_output', 'call_id': response.id, 'output': json.dumps(result, ensure_ascii=False)}})
        await self.socket.send_json({'type':'response.create'})

    async def receive(self):
        async for frame in self.socket:
            if frame.type != aiohttp.WSMsgType.TEXT:
                continue
            event = frame.json()
            kind = event['type']
            if kind == 'error':
                # Ignore an overlapping continuation. The active response is already running.
                if event.get('error', {}).get('code') == 'conversation_already_has_active_response':
                    continue
                raise ValueError('OpenAI Realtime seansida xato. Qayta ulaning.')
            msg = NS(tool_call=None, tool_call_cancellation=None, server_content=None, data=None, go_away=None)
            if kind == 'response.function_call_arguments.done':
                args = json.loads(event.get('arguments') or '{}')
                self.pending_calls.add(event['call_id'])
                msg.tool_call = NS(function_calls=[NS(name=event['name'], id=event['call_id'], args=args)])
            elif kind in {'response.output_audio.delta', 'response.output_audio_transcript.delta',
                          'conversation.item.input_audio_transcription.completed',
                          'input_audio_buffer.speech_started', 'response.done'}:
                msg.server_content = NS(interrupted=kind == 'input_audio_buffer.speech_started',
                    turn_complete=kind == 'response.done', input_transcription=None, output_transcription=None)
                if kind == 'response.output_audio.delta':
                    msg.data = base64.b64decode(event['delta'])
                elif kind == 'input_audio_buffer.speech_started' and self.pending_calls:
                    msg.tool_call_cancellation = NS(ids=list(self.pending_calls))
                    self.pending_calls.clear()
                elif kind == 'response.output_audio_transcript.delta':
                    msg.server_content.output_transcription = NS(text=event['delta'])
                elif kind == 'conversation.item.input_audio_transcription.completed':
                    msg.server_content.input_transcription = NS(text=event.get('transcript', ''), finished=True)
            else:
                continue
            yield msg
