"""Detached helper copied outside the application before it closes."""
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import psutil


def replace_mac(archive, app, version):
    with tempfile.TemporaryDirectory(prefix='.a01-upgrade-', dir=app.parent) as folder:
        staging = Path(folder)
        subprocess.run(['/usr/bin/ditto', '-x', '-k', str(archive), folder], check=True)
        new = staging/'A01.app'
        with (new/'Contents/Info.plist').open('rb') as stream:
            meta = plistlib.load(stream)
        if meta.get('CFBundleIdentifier') != 'uz.codify.yordamchi' or meta.get('CFBundleShortVersionString') != version:
            raise ValueError('macOS paketi mos kelmadi.')
        old = staging/'previous.app'
        app.rename(old)
        try:
            new.rename(app)
        except OSError:
            old.rename(app)
            raise


def apply(pid, package, target, version, home):
    error = home/'update-error.txt'
    try:
        try:
            psutil.Process(pid).wait(timeout=90)
        except psutil.NoSuchProcess:
            pass
        if sys.platform == 'win32':
            # NSIS consumes the rest of the raw command line after /D=, including spaces.
            command = subprocess.list2cmdline([str(package)]) + ' /S /D=' + str(target)
            result = subprocess.run(command, executable=str(package), timeout=240)
            with (target/'pyproject.toml').open('rb') as stream:
                installed = tomllib.load(stream)['project']['version']
            if result.returncode or installed != version:
                raise ValueError('O‘rnatuvchi versiyani tasdiqlamadi.')
        else:
            replace_mac(package, target, version)
        error.unlink(missing_ok=True)
    except psutil.TimeoutExpired:
        error.write_text('A01 yopilmadi. Yangilashni qayta boshlang.', encoding='utf-8')
        return
    except Exception:
        error.write_text('Yangilanish yakunlanmadi. Internet va disk joyini tekshirib qayta urining.', encoding='utf-8')
    if sys.platform == 'win32':
        os.startfile(target/'A01.exe')
    else:
        subprocess.Popen(['/usr/bin/open', str(target)])


if __name__ == '__main__':
    package = Path(sys.argv[2])
    try:
        apply(int(sys.argv[1]), package, Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5]))
    finally:
        os.chdir(Path.home())
        # The helper and downloaded package live in a private temporary directory.
        package.unlink(missing_ok=True)
        Path(__file__).unlink(missing_ok=True)
        try:
            package.parent.rmdir()
        except OSError:
            pass
