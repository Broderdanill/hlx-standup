#!/usr/bin/env python3
"""Reject ARERR 12074 before SDK build/deployment."""
from pathlib import Path
import json,re,sys
root=Path(__file__).resolve().parents[1]
files=sorted((root/'app/definitions/db/association').glob('*.def'))
if len(files)!=20: sys.exit(f'Expected 20 association definitions, found {len(files)}')
for f in files:
    d=json.loads('\n'.join(re.findall(r'^\s*definition\s+: (.*)$',f.read_text(),re.M)))
    if len(d.get('nodeAKeys',[]))!=1 or len(d.get('nodeBKeys',[]))!=1:
        sys.exit(f'ARERR 12074 risk: {f.name} must have exactly one key on each side')
print('[HS] Association single-key preflight PASS (20 definitions)')
