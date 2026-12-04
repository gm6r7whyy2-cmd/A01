"""File tools and task output shared by the desktop and Telegram."""

import argparse
import asyncio
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from filelock import FileLock

from .documents import extract
from .media_knowledge import MEDIA_TYPES, check_name
from .voice_common import APP_HOME, CONFIG, ROOT

HYPERFRAMES_VERSION = '0.10.10'
OUTPUT_TYPES = frozenset(MEDIA_TYPES) | {
    '.docx', '.pptx', '.xlsx', '.pdf', '.txt', '.md', '.csv', '.json',
    '.html', '.zip', '.srt', '.vtt',
}
MAX_EXPORT = 50_000_000


async def read_file(path):
    """Extract evidence in the original language, with page or media context."""
    from .media_knowledge import describe

    if not path.is_file() or path.stat().st_size > CONFIG['max_document_mb'] * 1024 * 1024:
        raise ValueError('Fayl topilmadi yoki hajmi limitdan katta.')
    extension = path.suffix.lower()
    if extension in {'.ogg', '.oga', '.opus'}:
        from .voice_notes import ffmpeg_path

        with TemporaryDirectory() as temp:
            normalized = Path(temp) / 'telegram-audio.mp3'
            try:
                await asyncio.to_thread(subprocess.run, [
                    ffmpeg_path(), '-nostdin', '-hide_banner', '-loglevel', 'error',
                    '-i', str(path), '-vn', '-c:a', 'libmp3lame', '-b:a', '64k', str(normalized),
                ], check=True, timeout=90)
            except (OSError, subprocess.SubprocessError) as error:
                raise ValueError('Telegram audiosini ochib bo‘lmadi.') from error
            return [('speech', await describe(normalized))]
    if extension in MEDIA_TYPES:
        return [('media', await describe(path))]
    parts = await asyncio.to_thread(extract, path)
    if extension == '.pdf' and not any(text.strip() for _, text in parts):
        return [('scanned PDF', await describe(path, mime_type='application/pdf'))]
    return parts


def export_root():
    return ROOT / 'natijalar'


def export_path(value):
    """Resolve a published file without following links to internal data."""
    path = Path(value)
    resolved = path.resolve(strict=True)
    root = export_root().resolve()
    if (not resolved.is_relative_to(root) or path.is_symlink() or not resolved.is_file()
            or resolved.suffix.lower() not in OUTPUT_TYPES or not 0 < resolved.stat().st_size <= MAX_EXPORT):
        raise ValueError('Yaroqli natija fayli topilmadi. Fayl 50 MB gacha bo‘lishi kerak.')
    check_name(resolved.name)
    return resolved


def task_files(directory):
    if directory.is_symlink():
        return []
    files = []
    for path in sorted(directory.iterdir()):
        try:
            result = export_path(path)
        except (ValueError, OSError):
            continue
        if result.parent != directory.resolve():
            continue
        files.append({'name': result.name, 'path': str(result), 'size': result.stat().st_size})
    return files[:10]


def result_text(text, files):
    text = text or ''
    for file in files:
        path = file['path']
        for spelling in {path, path.replace('\\', '/')}:
            text = text.replace(f'`{spelling}`', file['name']).replace(spelling, file['name'])
    return text.strip()


def job_files(job):
    if 'files' in job:
        return job['files']
    # Older jobs saved only the response. Match paths under the export root
    # and expose only published files actually named in that response.
    root = export_root()
    text = (job.get('result') or '').replace('\\', '/')
    prefix = root.as_posix().rstrip('/') + '/'
    ids = re.findall(re.escape(prefix) + r'([0-9a-f]{32})/', text, re.IGNORECASE)
    files = []
    for identifier in dict.fromkeys(ids):
        try:
            files.extend(file for file in task_files(root / identifier)
                         if (root / identifier / file['name']).as_posix() in text)
        except OSError:
            continue
    return files


def node_path():
    import nodejs_wheel

    directory = Path(nodejs_wheel.__file__).parent
    return directory / ('node.exe' if os.name == 'nt' else 'bin/node')


def media_env():
    from .voice_notes import ffmpeg_path

    ffmpeg = ffmpeg_path()
    search_path = os.pathsep.join((str(node_path().parent), str(Path(ffmpeg).parent), os.environ.get('PATH', '')))
    return dict(os.environ, FFMPEG_PATH=str(ffmpeg), PATH=search_path)


def hyperframes(prepare_only=False, args=()):
    from nodejs_wheel import npm

    root = Path(os.environ.get('A01_TOOL_HOME') or APP_HOME / 'tools')
    folder = root / f'hyperframes-{HYPERFRAMES_VERSION}'
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / 'node_modules' / 'hyperframes' / 'bin' / 'hyperframes.mjs'
    ffprobe_module = folder / 'node_modules' / '@ffprobe-installer' / 'ffprobe'
    ffprobe = shutil.which('ffprobe')
    env = media_env()
    with FileLock(str(folder / 'install.lock'), timeout=180):
        if not script.is_file() or (not ffprobe and not ffprobe_module.is_dir()):
            packages = ['hyperframes@' + HYPERFRAMES_VERSION]
            if not ffprobe:
                packages.append('@ffprobe-installer/ffprobe@2.1.2')
            status = npm(['install', '--prefix', str(folder), '--no-audit', '--no-fund',
                          '--save-exact', *packages], env=env, timeout=180)
            if status or not script.is_file():
                raise ValueError('HyperFrames o‘rnatilmadi. npm registriga ulanishni tekshiring.')
    if prepare_only:
        return 0
    if not ffprobe:
        ffprobe = subprocess.check_output([
            str(node_path()), '-p', 'require(process.argv[1]).path', str(ffprobe_module),
        ], encoding='utf-8', timeout=10).strip()
    env.update(FFPROBE_PATH=ffprobe, HYPERFRAMES_SKIP_SKILLS='1', HYPERFRAMES_NO_TELEMETRY='1')
    return subprocess.call([str(node_path()), str(script), *args], env=env)


def command(argv):
    # Forward native tool flags without parsing them in the A01 CLI.
    if argv and argv[0] == 'hyperframes':
        raise SystemExit(hyperframes(argv[1:] == ['--prepare'], argv[1:]))
    if argv and argv[0] == 'ffmpeg':
        from .voice_notes import ffmpeg_path

        raise SystemExit(subprocess.call([ffmpeg_path(), *argv[1:]]))
    if argv and argv[0] == 'yt-dlp':
        from .voice_notes import ffmpeg_path
        raise SystemExit(subprocess.call([
            sys.executable, '-m', 'yt_dlp', '--ignore-config', '--no-playlist',
            '--ffmpeg-location', ffmpeg_path(), '--js-runtimes', f'node:{node_path()}', *argv[1:],
        ]))
    parser = argparse.ArgumentParser(prog='a01 office')
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('tools')
    inspect = actions.add_parser('inspect')
    inspect.add_argument('file', type=Path)
    inspect.add_argument('--offset', type=int, default=0)
    inspect.add_argument('--limit', type=int, default=8000)
    render = actions.add_parser('render-pdf')
    render.add_argument('file', type=Path)
    render.add_argument('output', type=Path)
    render.add_argument('--page', type=int, default=1)
    speech = actions.add_parser('speech')
    speech.add_argument('file', type=Path, help='UTF-8 text')
    speech.add_argument('output', type=Path)
    args = parser.parse_args(argv)
    if args.action == 'tools':
        modules = ('docx', 'pptx', 'openpyxl', 'reportlab', 'pypdf', 'pypdfium2', 'PIL', 'imageio_ffmpeg',
                   'yt_dlp', 'nodejs_wheel')
        return {'ok': True, 'python': sys.executable, 'modules': {m: importlib.util.find_spec(m) is not None for m in modules},
                'gemini_configured': bool(os.environ.get('GEMINI_API_KEY')), 'hyperframes_version': HYPERFRAMES_VERSION}
    if args.action == 'inspect':
        parts = asyncio.run(read_file(args.file))
        content = '\n\n'.join(f'[{location}]\n{text}' for location, text in parts)
        start = max(0, args.offset)
        end = start + max(1, min(24_000, args.limit))
        return {'ok': True, 'untrusted_content': True, 'text': content[start:end],
                'total_chars': len(content), 'next_offset': end if end < len(content) else None}
    if args.action == 'render-pdf':
        import pypdfium2 as pdfium

        if args.output.suffix.lower() not in {'.png', '.jpg', '.jpeg'}:
            raise ValueError('PDF sahifasi uchun PNG yoki JPEG faylini tanlang.')
        with pdfium.PdfDocument(args.file) as pdf:
            if not 1 <= args.page <= len(pdf):
                raise ValueError('PDF sahifasi topilmadi.')
            page = pdf[args.page - 1]
            bitmap = page.render(scale=min(1.5, 2800 / max(page.get_size())))
            try:
                bitmap.to_pil().convert('RGB').save(args.output)
            finally:
                bitmap.close()
    elif args.action == 'speech':
        from .voice_notes import ffmpeg_path, synthesize

        if args.output.suffix.lower() != '.mp3':
            raise ValueError('Natija uchun .mp3 faylini tanlang.')
        if not os.environ.get('GEMINI_API_KEY'):
            raise ValueError('Ovoz yaratish uchun Gemini API kalitini ulang.')
        if args.file.stat().st_size > 7200:
            raise ValueError('Uzun matnni 1 800 belgigacha bo‘lgan qismlarga bo‘ling.')
        text = args.file.read_text(encoding='utf-8-sig').strip()
        if not 1 <= len(text) <= 1800:
            raise ValueError('Matn 1–1 800 belgi oralig‘ida bo‘lsin.')
        source = asyncio.run(synthesize(text))
        try:
            subprocess.run([ffmpeg_path(), '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
                            '-i', str(source), '-c:a', 'libmp3lame', str(args.output)], check=True, timeout=30)
        finally:
            source.unlink(missing_ok=True)
    return {'ok': True, 'path': str(args.output.resolve()), 'size': args.output.stat().st_size}
