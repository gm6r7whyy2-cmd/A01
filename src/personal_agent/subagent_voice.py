"""Record and transcribe a short microphone message for the selected subagent."""

import asyncio
import threading
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic


class SubagentVoice:
    def __init__(self):
        self.lock = threading.Lock()
        self.recording = None

    def start(self, identifier):
        from .agent_workbench import find_agent
        find_agent(identifier)
        return self.record(identifier)

    def record(self, identifier):
        from .voice_common import CONFIG
        from .voice_notes import require_chat_speech
        import sounddevice as audio

        if not CONFIG.get('desktop_permissions', {}).get('microphone'):
            raise ValueError('Mikrofonga ilovani sozlashda ruxsat bering.')
        require_chat_speech()
        with self.lock:
            if self.recording:
                raise ValueError('Boshqa ovozli xabar yozilmoqda.')
            rate = int(audio.query_devices(kind='input')['default_samplerate'])
            data = bytearray()
            seconds = min(90, 18_000_000 // (2 * rate))
            maximum = 2 * rate * seconds

            def capture(buffer, frames, timing, status):
                remain = maximum - len(data)
                if remain > 0:
                    data.extend(bytes(buffer)[:remain])

            stream = audio.RawInputStream(samplerate=rate, channels=1, dtype='int16', callback=capture)
            try:
                stream.start()
            except BaseException:
                stream.close()
                raise
            self.recording = (identifier, stream, rate, data, monotonic())
        return {'seconds':seconds}

    def finish(self, identifier, *, discard=False):
        from .voice_notes import transcribe

        with self.lock:
            if not self.recording or self.recording[0] != identifier:
                if discard:
                    return {}
                raise ValueError('Yozilayotgan ovozli xabar topilmadi.')
            _, stream, rate, data, started = self.recording
            self.recording = None
            stream.close()
        if discard:
            return {}
        if monotonic() - started < 0.35 or not data:
            raise ValueError('Ovoz yozilmadi. Qayta urinib ko‘ring.')
        with TemporaryDirectory(prefix='agentos-voice-') as folder:
            path = Path(folder) / 'xabar.wav'
            with wave.open(str(path),'wb') as file:
                file.setparams((1,2,rate,0,'NONE','not compressed'))
                file.writeframes(data)
            text = asyncio.run(transcribe(path))
        if not text:
            raise ValueError('Ovozda so‘z aniqlanmadi.')
        return {'text':text[:4000]}

    def close(self):
        if self.recording:
            self.finish(self.recording[0],discard=True)
