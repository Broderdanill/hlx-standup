#!/usr/bin/env python3
from pathlib import Path
from zipfile import ZipFile
import sys, io, os, re, json, runpy, tempfile, shutil
rls=runpy.run_path(str(Path(__file__).with_name("stage-rls.py")))
mode=os.environ.get("HS_RLS_MODE","native")
assert mode in ("legacy","strict","native")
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
  assert all('com/hlx/standup/server/'+c+'.class' in j.namelist() for c in ('PilotResource','PilotStore','MeetingMachine','AccessResource','MembershipReader','RosterAccess','RlsResource','TeamAclService','DirectoryService')), 'Server pilot classes missing'
  # Validate the actual REST annotation/class references in compiled resources.
  # Do not silently package a legacy javax resource in a Jakarta runtime.
  sdk=(Path(__file__).resolve().parents[1]/'config/sdk-target.txt').read_text().strip()
  expected_ns={'26.2.01':b'javax/ws/rs/','26.3.01':b'jakarta/ws/rs/'}[sdk]
  wrong_ns=b'jakarta/ws/rs/' if sdk=='26.2.01' else b'javax/ws/rs/'
  for resource in ('PilotResource','AccessResource','RlsResource'):
   data=j.read('com/hlx/standup/server/'+resource+'.class')
   assert expected_ns+b'Path' in data and expected_ns+b'core/SecurityContext' in data and wrong_ns not in data, ('Wrong REST API namespace',sdk,resource)
  assert any(n.endswith('.js') for n in j.namelist()+names),'No application JavaScript in package'
  meta=[(a,n) for a in (j,z) for n in a.namelist() if n.rsplit('/',1)[-1]=='com-hlx-standup.json']
  assert meta,'Application frontend manifest absent from package'
  assert any('com-hlx-standup-app-meeting' in json.dumps(json.loads(a.read(n)).get('viewComponents',[])) for a,n in meta),'Application component missing in frontend manifest'
 if kind=='app':
  root=Path(__file__).resolve().parents[1]/'app/legacy-definitions'
  upgrade=os.environ.get('HS_UPGRADE','0')=='1'
  seed={str(f.relative_to(root)) for f in root.rglob('*') if f.is_file() and f.suffix in ('.data','.options')}
  assert mode!='strict' or upgrade, 'Strict mode requires seed-free upgrade'
  if mode=='native' and not upgrade:
   root=Path(__file__).resolve().parents[1]/'app/definitions'
   assert sum(1 for _ in (root/'db/rule').glob('*.def'))==21, 'Missing native workflow definitions in source'
   assert sum(1 for _ in (root/'db/record').glob('*.data'))==6, 'Missing native seed data in source'
  elif mode=='native':
   staged=tempfile.TemporaryDirectory();target=Path(staged.name)/'definitions';shutil.copytree(root,target)
   for f in (target/'db/record').iterdir():
    if f.suffix in ('.data','.options'):f.unlink()
   runpy.run_path(str(Path(__file__).with_name('stage-native-rls.py')))['stage'](target/'db');root=target
  if upgrade:
   assert not any(n.endswith(s) for n in names for s in seed), 'Upgrade archive contains demo seed files'
  missing=[str(f.relative_to(root)) for f in root.rglob('*') if f.is_file() and (not upgrade or str(f.relative_to(root)) not in seed) and not any(n.endswith(str(f.relative_to(root))) for n in names)]
  assert not missing,('App definitions missing from SDK package',missing)
  for f in root.rglob('*'):
   if not f.is_file() or (upgrade and str(f.relative_to(root)) in seed):continue
   rel=str(f.relative_to(root)); matches=[n for n in names if n==rel or n.endswith('/'+rel)]
   assert len(matches)==1,('Ambiguous definition path',rel)
   if mode=='native' and f.parent.name=='container':
    actual=z.read(matches[0]).decode();expected=set(re.findall(r'value\s+: 4\\\d+\\(com\.hlx\.standup:RLS - Ordinary [^\\]+)\\',f.read_text()));assert len(expected)==(42 if upgrade else 13) and all(x+'\\' in actual for x in expected),'Missing native rule container registration'
   if mode=='native' and not upgrade and f.suffix in ('.data','.options'):
    fresh=runpy.run_path(str(Path(__file__).with_name('stage-fresh-rls.py')))
    if f.suffix=='.data':
     assert fresh['seed_signature'](f.read_text())==fresh['seed_signature'](z.read(matches[0]).decode()), ('Native seed data changed',rel)
    else:
     assert fresh['options_signature'](f.read_text())==fresh['options_signature'](z.read(matches[0]).decode()), ('Native seed options changed',rel)
   if f.suffix=='.def' and f.parent.name=='rule':
    def rule_signature(text):
     d=rls['parse'](text);t=d['triggerEvent'];return (d['name'],d['guid'],d['scope'],d['isEnabled'],d['recordDefinitionNames'],t['resourceType'],t.get('eventTypes'),t.get('executionOrder'),t.get('poolNumber'),t.get('timeCriteria'),d['qualification']['expression'],[(a['actionTypeName'],a['inputMap'],a.get('outputMap'),a.get('runAsUser')) for a in d['actions']])
    assert rule_signature(f.read_text())==rule_signature(z.read(matches[0]).decode()), ('Native rule changed in SDK archive',rel)
   if f.suffix=='.def' and f.parent.name=='association':
    def assoc(text):
     d=json.loads('\n'.join(re.findall(r'^\s*definition\s+: (.*)$',text,re.M)))
     assert len(d.get('nodeAKeys',[]))==len(d.get('nodeBKeys',[]))==1, ('ARERR 12074: expected one key per side',d.get('name'))
     return tuple(d.get(k) for k in ('name','nodeAId','nodeBId','nodeAKeys','nodeBKeys','cardinality','shouldCascadeDelete','enforceReferentialIntegrity','scope','isEnabled'))
    assert assoc(f.read_text()) == assoc(z.read(matches[0]).decode()), ('Association changed in SDK archive',rel)
   # The SDK can rewrite metadata and index names. Verify semantic index definitions.
   if f.suffix=='.def' and f.parent.name=='record':
    def index_signatures(text):
     d=json.loads('\n'.join(re.findall(r'^\s*definition\s+: (.*)$',text,re.M)))
     return {(tuple(x['indexFieldIds']),bool(x['unique']),bool(x.get('ignoreBlankValues',False))) for x in d.get('indexDefinitions',[])}
    assert index_signatures(f.read_text()) <= index_signatures(z.read(matches[0]).decode()), ('Native indexes missing from SDK archive',rel)
    original=rls['parse'](f.read_text()); actual=rls['parse'](z.read(matches[0]).decode())
    ordinary=f.stem in {rls['PREFIX']+k for k in rls['KINDS']}
    if ordinary or f.stem=='Helix Standup Directory':
     probe=rls['parse']((f.parent/'Helix Standup Server Pilot Security.def').read_text())
     target=rls['strict'](original,probe) if mode=='strict' else original
     def signature(d):
      def perms(p):return sorted((x['ownerId']['value'],x['ownerId']['type'],x['type']) for x in p)
      return (d.get('securityLabels'),perms(d.get('permissions',[])),perms(d.get('fullPermissions',[])),d.get('allowNonAdminToDeleteRecordInstances'),{x['id']:(perms(x.get('permissions',[])),perms(x.get('explicitPermissions',[])),x.get('anyUserAllowedToSubmit')) for x in d['fieldDefinitions']})
     assert signature(target)==signature(actual),('RLS permission mismatch',mode,rel)
    if f.stem=='Helix Standup Server Pilot Security':
     def security(text):
      d=json.loads('\n'.join(re.findall(r'^\s*definition\s+: (.*)$',text,re.M)))
      return (d.get('securityLabels'), {x['id']: {(p['ownerId']['value'],p['ownerId']['type'],p['type']) for p in x.get('permissions',[])} for x in d['fieldDefinitions']})
     assert security(f.read_text())==security(z.read(matches[0]).decode()), 'Native RLS probe permissions changed in SDK archive' 
print('[HS] Package identity and content PASS:',p)
