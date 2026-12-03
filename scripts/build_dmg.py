"""Package an already-built A01 macOS app in a drag-to-install disk image."""
import argparse
import subprocess
import tempfile
from pathlib import Path


def make_dmg(archive: Path, destination: Path):
    archive = archive.resolve(strict=True)
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='a01-dmg-') as folder:
        staging = Path(folder)
        subprocess.run(['ditto', '-x', '-k', str(archive), str(staging)], check=True)
        launcher = staging / 'A01.app/Contents/MacOS/A01'
        if not launcher.is_file() or not launcher.stat().st_mode & 0o111:
            raise ValueError('The archive must contain a runnable A01.app bundle.')
        (staging / 'Applications').symlink_to('/Applications', target_is_directory=True)
        subprocess.run([
            'hdiutil', 'create', '-ov', '-volname', 'A01', '-fs', 'HFS+',
            '-format', 'UDZO', '-srcfolder', str(staging), str(destination),
        ], check=True)
        subprocess.run(['hdiutil', 'verify', str(destination)], check=True)
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    make_dmg(args.archive, args.destination)
