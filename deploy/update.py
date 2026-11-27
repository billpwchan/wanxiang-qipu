"""Run over authorized SSH: sudo python3 - <release-id> <uploaded-archive>.

Unpacks the release under /srv/sites/wanxiang, checks every file against release.json, swaps `current` atomically,
confirms the public site serves the new release, and then removes older releases. On any failure `current` goes
back to the previous release. The shared gateway reads the files directly: nothing restarts or reloads.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tarfile
import urllib.request

PUBLIC = 'https://wanxiang.52-198-144-26.sslip.io'
release, archive = sys.argv[1:]
assert re.fullmatch(r"\d{8}-\d{6}", release)
base = Path('/srv/sites/wanxiang')
current = base / 'current'
previous = os.readlink(current) if current.is_symlink() else None
assert previous is None or re.fullmatch(r'releases/\d{8}-\d{6}', previous)
destination = base / 'releases' / release
assert not destination.exists(), 'Release already exists; do not overwrite'

(base / 'releases').mkdir(mode=0o755, parents=True, exist_ok=True)
destination.mkdir(mode=0o755)
try:
    with tarfile.open(archive) as bundle:
        for member in bundle.getmembers():
            assert not member.issym() and not member.islnk()
            assert member.isfile() or member.isdir()
            target = (destination / member.name).resolve()
            assert target == destination or destination in target.parents
        bundle.extractall(destination)

    manifest = json.loads((destination / 'release.json').read_text())
    assert manifest['release'] == release
    for name, digest in manifest['files'].items():
        path = (destination / name).resolve()
        assert destination in path.parents and path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, name
    for path in destination.rglob('*'):
        path.chmod(0o755 if path.is_dir() else 0o644)
except Exception:
    shutil.rmtree(destination)
    raise


def switch(target):
    temporary = base / ('next-' + release)
    temporary.symlink_to(target)
    os.replace(temporary, current)


def fetch(path):
    with urllib.request.urlopen(PUBLIC + path, timeout=20) as response:
        return response.read().decode()


switch('releases/' + release)
try:
    assert fetch('/healthz') == 'ok'
    assert json.loads(fetch('/release.json'))['release'] == release
except Exception:
    if previous is None:
        current.unlink()
    else:
        switch(previous)
    shutil.rmtree(destination)
    raise

removed = []
for old in (base / 'releases').iterdir():
    if old.name != release:
        shutil.rmtree(old)
        removed.append(old.name)
print(json.dumps({'release': release, 'previous': previous, 'removed': removed,
    'verifiedFiles': len(manifest['files']), 'served': True}))
