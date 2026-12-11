#!/usr/bin/env python3
"""Install reviewed dual SDK source without touching generated files or Git."""
from pathlib import Path
import sys, shutil, hashlib, tempfile, os, re
src=Path(__file__).resolve().parent
raw=Path(sys.argv[1]).expanduser()
if raw.is_symlink(): raise SystemExit('Destination is a symlink')
dst=raw.resolve()
if src==dst or src in dst.parents or dst in src.parents: raise SystemExit('Source and destination overlap')
files=[]
for line in (src/'SHA256SUMS').read_text().splitlines():
    h,n=line.split('  ',1); rel=Path(n)
    if rel.is_absolute() or '..' in rel.parts or '.git' in rel.parts or any(x in rel.parts for x in ('release','.sdk-build','target','node_modules','diagnostics')): raise SystemExit('Invalid source path: '+n)
    p=src/rel
    if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h: raise SystemExit('Checksum failure: '+n)
    files.append(n)
if len(files)!=len(set(files)): raise SystemExit('Duplicate manifest entries')
files.append('SHA256SUMS')
for target in ('26.2.01','26.3.01'):
    d=dst/target
    if d.exists() and not d.is_dir(): raise SystemExit('Expected SDK directory: '+str(d))
    if d.is_symlink(): raise SystemExit('SDK directory is symlink: '+str(d))
    if d.is_dir() and any(d.iterdir()):
        marker=d/'config/sdk-target.txt'; component=d/'library/src/view-components/hlx-standup/runtime/hlx-standup.component.ts'; common=d/'tools/common.sh'
        if not (marker.is_file() and marker.read_text().strip()==target and (component.is_file() or (d/'app/src/view-components/hlx-standup/runtime/hlx-standup.component.ts').is_file()) and common.is_file() and re.search(r'^VERSION=(?:0\.8\.[3456789]|0\.9\.0|0\.10\.(?:[0-9]|10|11|12|13|14|15|16|17|18|19|20|21))$',common.read_text(),re.M)): raise SystemExit('Unrecognized SDK source at '+str(d)+'; preserve it and use an empty SDK directory')
for n in files:
    d=dst/n
    if any(q.is_symlink() for q in [d,*[q for q in d.parents if q!=dst and dst in q.parents]]): raise SystemExit('Symlink in destination: '+str(d))
    if d.exists() and not d.is_file(): raise SystemExit('Expected file: '+str(d))
dst.mkdir(parents=True,exist_ok=True)
existing=any((dst/n).exists() for n in files)
backup=Path(tempfile.mkdtemp(prefix=dst.name+'-source-backup-',dir=dst.parent)) if existing else None
replaced=[]
try:
    if backup:
        for n in files:
            d=dst/n
            if d.exists():
                b=backup/n; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(d,b)
    for n in files:
        d=dst/n; d.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix='.hs-install-',dir=d.parent);os.close(fd)
        try: shutil.copy2(src/n,tmp);os.replace(tmp,d);replaced.append(n)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
except BaseException:
    for n in reversed(replaced):
        d=dst/n
        if backup and (backup/n).exists(): shutil.copy2(backup/n,d)
        elif d.exists(): d.unlink()
    raise
if backup: print('Source backup:',backup)
if (dst/'tools/common.sh').exists(): print('Legacy root project retained; use SDK subdirectories only.')
print('Installed:',dst,'— existing builds, releases, unknown files and .git preserved. No Git or server commands.')
