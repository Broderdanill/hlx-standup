#!/usr/bin/env python3
"""Mirror the already validated SDK archive, without modifying the build artifact."""
import filecmp
import os
from pathlib import Path
import shutil
import sys
import tempfile


def sync(source: Path, destination: Path):
    if not source.is_file():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and filecmp.cmp(source, destination, shallow=False):
        return
    if destination.exists():
        fd, backup = tempfile.mkstemp(prefix=destination.name + '.bak-', dir=destination.parent)
        os.close(fd)
        shutil.copy2(destination, backup)
        print('[HS] Previous release preserved:', backup)
    fd, name = tempfile.mkstemp(prefix='.' + destination.name + '.', dir=destination.parent)
    os.close(fd)
    try:
        shutil.copy2(source, name)
        if not filecmp.cmp(source, name, shallow=False):
            raise IOError('SDK target changed during copy')
        os.replace(name, destination)
    finally:
        Path(name).unlink(missing_ok=True)
    print('[HS] Release synchronized from validated SDK target:', destination)


if __name__ == '__main__':
    sync(Path(sys.argv[1]), Path(sys.argv[2]))
