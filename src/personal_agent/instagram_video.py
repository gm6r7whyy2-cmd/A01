"""Prepare a vertical MP4 from a local source without modifying the source."""
import asyncio
import math
import os
from uuid import uuid4

from .voice_common import ROOT
from .voice_notes import ffmpeg_path

VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v'}


def seconds(value, label):
    try:
        number = float(value)
        if isinstance(value, bool) or not math.isfinite(number) or not 0 <= number <= 86400:
            raise ValueError
        return number
    except (TypeError, ValueError):
        raise ValueError(label + ' uchun soniyalarda vaqt kiriting.') from None


async def render(source, *, start=0, end=None, framing='crop', mute=False):
    start = seconds(start, 'Boshlanish')
    duration = seconds(end, 'Tugash') - start if end not in (None, '') else 900
    if not 3 <= duration <= 900 or framing not in ('crop', 'fit'):
        raise ValueError('Rolik 3 soniyadan 15 daqiqagacha bo‘lsin. Tanlangan vaqtni tekshiring.')
    if not source.is_file() or source.suffix.casefold() not in VIDEO_EXTENSIONS:
        raise ValueError('Video faylni qayta tanlang.')
    sizing = ('scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920' if framing == 'crop' else
              'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2')
    folder = ROOT / 'instagram'
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / ('Reel-' + uuid4().hex[:16] + '.mp4')
    args = [ffmpeg_path(), '-nostdin', '-hide_banner', '-loglevel', 'error', '-ss', str(start),
            '-i', str(source), '-t', str(duration), '-map', '0:v:0', '-vf', sizing + ',setsar=1',
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p',
            '-r', '30', '-maxrate', '20M', '-bufsize', '40M', '-movflags', '+faststart',
            '-map_metadata', '-1']
    args += ['-an'] if mute else ['-map', '0:a:0?', '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '128k']
    process = await asyncio.create_subprocess_exec(*args, str(target), stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
        creationflags=0x08000000 if os.name == 'nt' else 0)
    try:
        async with asyncio.timeout(480):
            if await process.wait() or not target.is_file() or target.stat().st_size == 0:
                raise ValueError('Videoni eksport qilib bo‘lmadi. Fayl va tanlangan vaqtni tekshiring.')
        return target
    except (TimeoutError, asyncio.CancelledError, ValueError):
        if process.returncode is None:
            process.kill()
            await process.wait()
        target.unlink(missing_ok=True)
        raise
