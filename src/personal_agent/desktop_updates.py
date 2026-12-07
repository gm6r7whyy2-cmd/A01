"""Stable desktop releases from A01's GitHub repository."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.request import Request, urlopen

from . import __version__
from .windows_identity import background_process_options

REPO = 'xamidjonovk/A01'
LATEST = f'https://api.github.com/repos/{REPO}/releases/latest'
MAX_SIZE = 256 * 1024 * 1024


def release_asset(release, installed, filename):
    tag = release.get('tag_name', '')
    if release.get('draft') or release.get('prerelease') or not re.fullmatch(r'v\d+\.\d+\.\d+', tag):
        return None
    if tuple(map(int, tag[1:].split('.'))) <= tuple(map(int, installed.split('.'))):
        return None
    url = f'https://github.com/{REPO}/releases/download/{tag}/{filename}'
    for asset in release.get('assets', []):
        if (asset.get('name') == filename and asset.get('browser_download_url') == url
                and re.fullmatch(r'sha256:[a-f0-9]{64}', asset.get('digest') or '')
                and 0 < asset.get('size', 0) <= MAX_SIZE):
            return dict(version=tag[1:], url=url, digest=asset['digest'][7:], size=asset['size'])
    raise ValueError('Yangi reliz paketi hali tayyor emas. Keyinroq tekshiring.')


def download(asset, path):
    digest = hashlib.sha256()
    size = 0
    with urlopen(Request(asset['url'], headers={'User-Agent':'A01-Updater'}), timeout=45) as response, path.open('xb') as out:
        if not response.geturl().startswith('https://'):
            raise ValueError('Yangilash uchun himoyalangan aloqa kerak.')
        while chunk := response.read(128 * 1024):
            size += len(chunk)
            if size > asset['size']:
                raise ValueError('Paket hajmi mos kelmadi.')
            digest.update(chunk)
            out.write(chunk)
    if size != asset['size'] or digest.hexdigest() != asset['digest']:
        raise ValueError('Paket nazorat summasi mos kelmadi. Qayta yuklang.')


def destination():
    root = Path(__file__).resolve().parents[2]
    if sys.platform == 'win32' and (root/'A01.exe').is_file():
        return root, 'A01-Setup.exe'
    if sys.platform == 'darwin' and root.parent.name == 'Resources':
        app = root.parents[2]
        if (app/'Contents/MacOS/A01').is_file() and os.access(app.parent, os.W_OK):
            return app, 'A01-macOS.zip'
    return None, None


class Updates:
    def __init__(self, home):
        self.home = home
        self.lock = threading.Lock()
        self.asset = None
        self.target, self.filename = destination()

    def check(self):
        if not self.target:
            return {'installed': __version__, 'supported': False}
        with self.lock:
            with urlopen(Request(LATEST, headers={'User-Agent':'A01-Updater',
                         'Accept':'application/vnd.github+json'}), timeout=15) as response:
                release = json.loads(response.read(512 * 1024))
            self.asset = release_asset(release, __version__, self.filename)
            return {'installed': __version__, 'supported': True,
                    'available': self.asset['version'] if self.asset else None}

    def install(self, close, check_idle):
        if not self.lock.acquire(blocking=False):
            raise ValueError('Yangilash davom etmoqda.')
        temp = None
        proc = None
        try:
            if not self.asset or not self.target:
                raise ValueError('Avval yangi versiyani tekshiring.')
            check_idle()
            temp = Path(tempfile.mkdtemp(prefix='a01-update-'))
            path = temp/self.filename
            download(self.asset, path)
            check_idle()
            helper = temp/'apply_update.py'
            shutil.copyfile(Path(__file__).with_name('apply_update.py'), helper)
            proc = subprocess.Popen([sys.executable, str(helper), str(os.getpid()), str(path),
                str(self.target), self.asset['version'], str(self.home)], cwd=temp,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **background_process_options())
            close()
        except Exception:
            if proc is not None:
                proc.terminate()
                proc.wait(timeout=5)
            if temp:
                shutil.rmtree(temp, ignore_errors=True)
            raise
        finally:
            self.lock.release()
