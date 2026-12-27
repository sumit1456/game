"""Install the latest stable official Linux x86-64 Stockfish without replacing older copies."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent / 'engines'
API = 'https://api.github.com/repos/official-stockfish/Stockfish/releases/latest'
ASSET = 'stockfish-linux-x86-64-universal.tar.gz'


def install():
    if platform.machine() != 'x86_64':
        raise SystemExit('This installer supports x86-64 Linux.')
    print("Checking the latest Stockfish release on GitHub…", flush=True)
    with urlopen(API, timeout=30) as response:
        release = json.load(response)
    asset = next((a for a in release['assets'] if a['name'] == ASSET), None)
    if not asset or not (asset.get('digest') or '').startswith('sha256:'):
        raise SystemExit('No matching official binary with a SHA-256 digest.')
    ROOT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as work:
        archive = Path(work) / ASSET
        print("Downloading", asset['name'], flush=True)
        with urlopen(asset['browser_download_url'], timeout=120) as src, archive.open('wb') as dst:
            total = 0
            while chunk := src.read(1024 * 1024):
                dst.write(chunk)
                total += len(chunk)
                print(f"Downloaded {total / 1048576:.1f} MiB", end="\r", flush=True)
            print("\nChecking checksum and extracting…", flush=True)
        with archive.open('rb') as src:
            if 'sha256:' + hashlib.file_digest(src, 'sha256').hexdigest() != asset['digest']:
                raise SystemExit('Stockfish checksum mismatch.')
        stage = Path(work) / 'release'
        stage.mkdir()
        with tarfile.open(archive) as tar:
            tar.extractall(stage, filter='data')
        binary = next((p for p in stage.rglob('*') if p.is_file() and
                      p.name in ('stockfish', ASSET.removesuffix('.tar.gz'))), None)
        if binary is None:
            raise SystemExit('Stockfish executable missing from the downloaded archive.')
        print('Testing the engine…', flush=True)
        binary.chmod(0o755)
        test = subprocess.run([binary], input='uci\nisready\nposition startpos\ngo perft 1\nquit\n',
                              text=True, capture_output=True, check=True, timeout=30).stdout
        version = re.search(r'^id name Stockfish (\d+)', test, re.M)
        if not version or int(version[1]) < 19 or 'readyok' not in test or 'Nodes searched: 20' not in test:
            raise SystemExit('Engine validation failed. Keeping the current installation.')
        dest = ROOT / ('release-' + asset['digest'][7:23])
        rel = binary.relative_to(stage)
        if not dest.exists():
            stage.rename(dest)
        elif (dest / rel).read_bytes() != binary.read_bytes():
            raise SystemExit('Existing release differs. Keeping current installation.')
        link = Path(work) / 'current'
        link.symlink_to(dest.name + '/' + str(rel))
        os.replace(link, ROOT / 'current')
        print('Verified', version[0][8:], '· Restart Tempo to use it.')


if __name__ == '__main__':
    try:
        install()
    except (OSError, subprocess.SubprocessError, tarfile.TarError, StopIteration) as exc:
        raise SystemExit(f'Installation failed ({exc}). Current engine unchanged.')
