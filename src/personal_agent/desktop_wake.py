"""Listen locally for a clap, then transcribe a short wake phrase."""
import asyncio
import re
import threading
import time

import numpy as np

from .voice_common import CONFIG, configured_secret

GREETING = 'Salom, Agent 01!'


def spoken_words(text):
    text = re.sub(r"['’‘ʻʼ`]", '', text.casefold())
    return ' '.join(re.findall(r'\w+', text))


def is_wake_phrase(text):
    return bool(re.fullmatch(
        r'(?:salom|assalomu alaykum) (?:agent|ajent|a)\s*(?:0\s*1|1|nol bir|zero one|bir)(?: face)?',
        spoken_words(text)))


def is_farewell(text):
    return bool(re.fullmatch(
        r'(?:agent (?:0\s*1|nol bir)[ ,]* )?'
        r'(?:xayr|hayr|xayrlashamiz|korishguncha|salomat bol|sog bol|'
        r'(?:iltimos )?(?:suhbatni|gaplashishni|jonli suhbatni|shu suhbatni) '
        r'(?:tugat|tugating|tugataylik|yakunla|yakunlang|toxtat|toxtating|toxtataylik)|'
        r'toxta|toxtang|bas|goodbye|end (?:the )?(?:call|conversation))'
        r'(?: rahmat| iltimos| agent(?: (?:0\s*1|nol bir))?)?', spoken_words(text)))


async def transcribe_phrase(pcm, rate, provider):
    from .voice_notes import wav_bytes

    wav = wav_bytes(pcm, rate)
    if provider == 'openrouter':
        from .openrouter_audio import transcribe
        return await transcribe(wav, 'wav', CONFIG['router_stt_model'],
                                key=configured_secret('OPENROUTER_API_KEY'))
    if provider == 'openai':
        import aiohttp

        form = aiohttp.FormData()
        form.add_field('model', CONFIG.get('openai_live_stt', 'gpt-4o-mini-transcribe'))
        form.add_field('file', wav, filename='wake.wav', content_type='audio/wav')
        async with aiohttp.ClientSession() as http, http.post(
            'https://api.openai.com/v1/audio/transcriptions', data=form,
            headers={'Authorization': 'Bearer ' + configured_secret('OPENAI_API_KEY')},
        ) as response:
            response.raise_for_status()
            return (await response.json()).get('text', '')
    from google import genai
    from google.genai import types

    with genai.Client(api_key=configured_secret('GEMINI_API_KEY')) as client:
        async with client.aio as transport:
            result = await transport.models.generate_content(model=CONFIG['transcription_model'], contents=[
                types.Part.from_bytes(data=wav, mime_type='audio/wav'),
                'Transcribe the audible words verbatim. Preserve Uzbek and digits. Output only the words heard.',
            ])
            return result.text or ''


class ClapGate:
    def __init__(self):
        self.floor = 90.

    def heard(self, samples):
        amplitude = np.abs(samples.astype(np.float32))
        peak = float(amplitude.max())
        level = float(np.sqrt(np.mean(amplitude ** 2)))
        transient = peak > max(4000., self.floor * 9) and peak > 3.8 * level and level > 175.
        if not transient:
            self.floor = .96 * self.floor + .04 * min(level, self.floor * 3)
        return transient


class WakeListener:
    def __init__(self, live):
        self.live = live
        self.closed = threading.Event()
        self.microphone = threading.Lock()
        self.error = ''
        self.listening = False
        self.thread = threading.Thread(target=self._monitor, daemon=True, name='a01-wake')

    def enabled(self):
        permissions = CONFIG.get('desktop_permissions', {})
        return not self.closed.is_set() and bool(permissions.get('microphone') and permissions.get('wake'))

    def idle(self):
        return self.enabled() and not self.live.desktop_busy and self.live.phase in ('idle', 'error')

    def _monitor(self):
        while not self.closed.wait(.25):
            if not self.idle():
                self.error = ''
                continue
            try:
                with self.microphone:
                    if not self.idle():
                        continue
                    phrase = self._listen()
                if not phrase or not self.idle():
                    continue
                provider = CONFIG.get('desktop_voice_provider', 'gemini')
                if is_wake_phrase(asyncio.run(self._transcribe(*phrase, provider))) and self.idle():
                    self.live.start(None, 'local', input_device=self.live.input_device,
                                    output_device=self.live.output_device, greeting=True)
            except Exception:
                if self.idle():
                    self.error = 'Uyg‘otish uchun mikrofon va ovoz xizmatini tekshiring.'
                self.closed.wait(3)

    async def _transcribe(self, pcm, rate, provider):
        async with asyncio.timeout(12):
            return await transcribe_phrase(pcm, rate, provider)

    def _listen(self):
        import sounddevice as sd

        device = self.live.input_device
        rate = int(sd.query_devices(device, 'input')['default_samplerate'])
        channels = 1
        try:
            sd.check_input_settings(device=device, samplerate=rate, channels=channels, dtype='int16')
        except sd.PortAudioError:
            channels = 2
        frames = rate // 50
        gate = ClapGate()
        blocks = []
        deadline = 0.
        self.listening, self.error = True, ''
        try:
            with sd.RawInputStream(device=device, samplerate=rate, channels=channels, dtype='int16',
                                   blocksize=frames) as stream:
                while self.idle():
                    data, overflow = stream.read(frames)
                    if overflow:
                        continue
                    samples = np.frombuffer(data, dtype='<i2')
                    if channels > 1:
                        samples = samples.reshape(-1, channels).mean(axis=1).astype('<i2')
                    if deadline:
                        blocks.append(samples.tobytes())
                        if time.monotonic() >= deadline:
                            return b''.join(blocks), rate
                    elif gate.heard(samples):
                        deadline = time.monotonic() + 3
        finally:
            self.listening = False
