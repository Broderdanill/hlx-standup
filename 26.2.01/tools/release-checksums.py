#!/usr/bin/env python3
from pathlib import Path
import hashlib, sys, tempfile, os
root=Path(sys.argv[1]); version=sys.argv[2]
files=[root/(bundle+'-'+version+'.zip') for bundle in ('com.hlx.standup.lib','com.hlx.standup')]
lines=[]
for p in files:
    if p.is_file():
        with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
        lines.append(digest+'  '+p.name+'\n')
if not lines: raise SystemExit('No release packages')
with tempfile.NamedTemporaryFile(mode='w',dir=root,delete=False,prefix='.checksums-') as f:
    tmp=Path(f.name); f.writelines(lines)
try: os.replace(tmp,root/'SHA256SUMS')
finally: tmp.unlink(missing_ok=True)
print('[HS] Release checksums:',root/'SHA256SUMS')
