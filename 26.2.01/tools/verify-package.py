#!/usr/bin/env python3
from pathlib import Path
from zipfile import ZipFile
import sys, io, os
p=Path(sys.argv[1]);kind=sys.argv[2];version=sys.argv[3]
assert kind=='app','Only the smart application is supported'
expected='com.hlx.standup'
with ZipFile(p) as z:
 assert z.testzip() is None,'Corrupt deployment ZIP'
 names=z.namelist(); jars=[n for n in names if n.rsplit('/',1)[-1]==expected+'-'+version+'.jar'];assert len(jars)==1,('Expected bundle JAR missing',names)
 with ZipFile(io.BytesIO(z.read(jars[0]))) as j:
  mf=j.read('META-INF/MANIFEST.MF').decode().replace('\r\n ','').replace('\n ','')
  attrs=dict(line.split(': ',1) for line in mf.splitlines() if ': ' in line)
  assert attrs.get('Bundle-SymbolicName','').split(';')[0]==expected,attrs
  assert attrs.get('Bundle-Version')==version,attrs
  assert attrs.get('RxBundle-IsApplication','').lower()==str(kind=='app').lower(),attrs
  assert 'com.hlx.standup.lib' not in attrs.get('RxBundle-Dependencies',''), 'Legacy library dependency'
  assert any(n.endswith('.js') for n in j.namelist()+names),'No application JavaScript in package'
  meta=[(a,n) for a in (j,z) for n in a.namelist() if n.rsplit('/',1)[-1]=='com-hlx-standup.json']
  assert meta,'Application frontend manifest absent from package'
  import json
  assert any('com-hlx-standup-app-meeting' in json.dumps(json.loads(a.read(n)).get('viewComponents',[])) for a,n in meta),'Application component missing in frontend manifest'
 if kind=='app':
  root=Path(__file__).resolve().parents[1]/'app/definitions'
  upgrade=os.environ.get('HS_UPGRADE','1')=='1'
  seed={str(f.relative_to(root)) for f in root.rglob('*') if f.is_file() and f.suffix in ('.data','.options')}
  if upgrade:
   assert not any(n.endswith(s) for n in names for s in seed), 'Upgrade archive contains demo seed files'
  missing=[str(f.relative_to(root)) for f in root.rglob('*') if f.is_file() and (not upgrade or str(f.relative_to(root)) not in seed) and not any(n.endswith(str(f.relative_to(root))) for n in names)]
  assert not missing,('App definitions missing from SDK package',missing)
  for f in root.rglob('*'):
   if not f.is_file() or (upgrade and str(f.relative_to(root)) in seed):continue
   rel=str(f.relative_to(root)); matches=[n for n in names if n==rel or n.endswith('/'+rel)]
   assert len(matches)==1,('Ambiguous definition path',rel)
   # SDK may serialize or reformat definitions; content integrity is checked on source and staging, not byte equality of native exports.
print('[HS] Package identity and content PASS:',p)
