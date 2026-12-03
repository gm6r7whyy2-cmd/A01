"""Build launchable distributions using the project's locked runtime on first launch."""
import os
import plistlib
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT/'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
ASSETS = ROOT / 'src/personal_agent/desktop'


def add_project(bundle, prefix):
    files = [ROOT / name for name in ('uv.lock', 'pyproject.toml', 'README.md', 'LICENSE')]
    files.append(ROOT / 'docs/jonli-desktop.md')
    files.extend(ROOT/'scripts'/name for name in ('ensure-hermes.ps1', 'ensure-hermes.sh',
                                                'coolify-entrypoint.sh'))
    files.append(ROOT/'Dockerfile')
    files.extend(p for p in (ROOT / 'src').rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    from privacy_scan import SENSITIVE_NAMES, inspect
    for path in files:
        if (path.is_symlink() or path.name in SENSITIVE_NAMES or path.suffix.lower() in
                {'.pem','.key','.session','.sqlite3','.db','.crt'} or inspect(path.read_bytes(),str(path))):
            raise ValueError('Desktop paketida maxfiy fayl topildi: '+path.name)
        bundle.write(path, prefix + path.relative_to(ROOT).as_posix())


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    contents = 'A01.app/Contents/'
    with zipfile.ZipFile(output / 'A01-macOS.zip', 'w', zipfile.ZIP_DEFLATED) as bundle:
        add_project(bundle, contents + 'Resources/a01/')
        bundle.writestr(contents + 'Info.plist', plistlib.dumps({
            'CFBundleName': 'A01', 'CFBundleDisplayName': 'A01', 'CFBundleIdentifier': 'uz.codify.yordamchi',
            'CFBundlePackageType': 'APPL', 'CFBundleExecutable': 'A01', 'CFBundleIconFile': 'A01.icns',
            'CFBundleVersion': VERSION, 'CFBundleShortVersionString': VERSION,
            'NSMicrophoneUsageDescription': 'Jonli suhbat uchun mikrofon kerak.',
            'NSScreenCaptureUsageDescription': 'Ekran bo‘yicha savollarga javob berish uchun.',
            'NSHighResolutionCapable': True}))
        bundle.write(ASSETS / 'app.icns', contents + 'Resources/A01.icns')
        executable = zipfile.ZipInfo(contents + 'MacOS/A01')
        executable.create_system = 3
        executable.external_attr = 0o100755 << 16
        bundle.writestr(executable, (ROOT / 'scripts/desktop-launch-mac.sh').read_text(encoding='utf-8').encode())
    if sys.platform == 'win32':
        compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        with tempfile.TemporaryDirectory() as temp:
            launcher = Path(temp) / 'A01.exe'
            subprocess.run([compiler, '/nologo', '/codepage:65001', '/target:winexe', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll',
                '/win32icon:' + str(ASSETS / 'a01-app.ico'),
                '/out:' + str(launcher), str(ROOT / 'scripts/DesktopLauncher.cs')], check=True)
            with zipfile.ZipFile(output / 'A01-Windows.zip', 'w', zipfile.ZIP_DEFLATED) as bundle:
                add_project(bundle, 'A01/')
                bundle.write(launcher, 'A01/A01.exe')
                bundle.write(ROOT / 'scripts/desktop-launch.ps1', 'A01/scripts/desktop-launch.ps1')
            nsis = os.environ.get('NSIS_COMPILER')
            if nsis:
                with zipfile.ZipFile(output/'A01-Windows.zip') as bundle:
                    bundle.extractall(temp)
                subprocess.run([nsis, '/INPUTCHARSET', 'UTF8', f'/DVERSION={VERSION}',
                    f'/DOUTPUT={output/"A01-Setup.exe"}', f'/DPAYLOAD={Path(temp)/"A01"}',
                    str(ROOT/'scripts/A01.nsi')], check=True)


if __name__ == '__main__':
    build(ROOT / 'dist')
