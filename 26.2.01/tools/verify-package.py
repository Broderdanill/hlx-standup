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
  assert all('com/hlx/standup/server/'+c+'.class' in j.namelist() for c in ('PilotResource','PilotStore','MeetingMachine','AccessResource','MembershipReader','RosterAccess','RlsResource','TeamAclService','DirectoryService','MeetingCommandService','NativeMeetingCommands','NativeMeetingEventReader','NativeMeetingHistory','NativeMeetingStateProjection','NativeMeetingStartSnapshot','MeetingEventRows','NativeMeetingWorkflowPlan','DirectMeetingState','DirectMeetingRows','DirectMeetingPreview','DirectMeetingReader','DirectMeetingStartService','TeamBootstrapService','ConfigurationCommandService')), 'Server pilot classes missing'
  assert not any(n.endswith(('/WorkflowProbeService.class','/NativeMeetingEventWriter.class')) for n in j.namelist()), 'Retired Java classes in runtime JAR'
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
   assert not any('HS Workflow Probe' in n or 'HS Probe - ' in n for n in names), 'Retired diagnostic definitions in package'
   assert sum(1 for _ in (root/'db/rule').glob('*.def'))==40, 'Missing native workflow definitions in source'
   assert sum(1 for _ in (root/'db/record').glob('*.data'))==7, 'Missing native seed data in source'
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
    pattern=r'value\s+: 4\\\d+\\(com\.hlx\.standup:(?:Helix Standup )?RLS - Ordinary [^\\]+)\\'
    expected=[rls['parse'](p.read_text())['name'] for p in (root/'db/rule').glob('*RLS - Ordinary *.def')]
    source=re.findall(pattern,f.read_text());actual=re.findall(pattern,z.read(matches[0]).decode())
    assert expected and sorted(expected)==sorted(source)==sorted(actual), 'Missing, duplicate or unexpected native rule container registration' 
    if not upgrade:
     for rule in (root/'db/rule').glob('*.def'):
      name=rls['parse'](rule.read_text())['name']+'\\'
      assert f.read_text().count(name)==1 and z.read(matches[0]).decode().count(name)==1, 'Missing or duplicate native rule registration'
     for process in (root/'db/process').glob('*.def'):
      name=rls['parse'](process.read_text())['name']+'\\'
      assert f.read_text().count(name)==1 and z.read(matches[0]).decode().count(name)==1, 'Missing or duplicate native process registration'
   if mode=='native' and not upgrade and f.suffix in ('.data','.options'):
    fresh=runpy.run_path(str(Path(__file__).with_name('stage-fresh-rls.py')))
    if f.suffix=='.data':
     assert fresh['seed_signature'](f.read_text())==fresh['seed_signature'](z.read(matches[0]).decode()), ('Native seed data changed',rel)
    else:
     assert fresh['options_signature'](f.read_text())==fresh['options_signature'](z.read(matches[0]).decode()), ('Native seed options changed',rel)
   if mode=='native' and not upgrade and f.parent.name=='view' and f.stem in ('Helix Standup Administration','Helix Standup Edit Text','Helix Standup Edit Template','Helix Standup Create Template'):
    def native_view_signature(d):
     return (d.get('name'),d.get('guid'),d.get('type'),d.get('propertiesByName'),d.get('permissions'),d.get('layout'),d.get('inputParams'),[native_view_signature(c) for c in d.get('componentDefinitions',[])])
    assert native_view_signature(rls['parse'](f.read_text()))==native_view_signature(rls['parse'](z.read(matches[0]).decode())), ('Native text admin view changed',rel)
   if mode=='native' and not upgrade and f.parent.name=='container':
    for name in ('Helix Standup Administration','Helix Standup Edit Text','Helix Standup Edit Template','Helix Standup Create Template'):
     full='com.hlx.standup:'+name+'\\'
     assert f.read_text().count(full)==1 and z.read(matches[0]).decode().count(full)==1, 'Missing native text administration view registration'
   if f.suffix=='.def' and f.parent.name=='rule':
    def rule_signature(text):
     d=rls['parse'](text);t=d['triggerEvent'];return (d['name'],d['guid'],d['scope'],d['isEnabled'],d['recordDefinitionNames'],t['resourceType'],t.get('eventTypes'),t.get('executionOrder'),t.get('poolNumber'),t.get('timeCriteria'),d['qualification']['expression'],[(a['resourceType'],a.get('actionTypeName'),a.get('processDefinitionName'),a['inputMap'],a.get('outputMap'),a.get('runAsUser')) for a in d['actions']])
    assert rule_signature(f.read_text())==rule_signature(z.read(matches[0]).decode()), ('Native rule changed in SDK archive',rel)
   if f.suffix=='.def' and f.parent.name=='process':
    def process_signature(text):
     d=rls['parse'](text)
     def flow(items):
      return [(x['guid'],x['resourceType'],x.get('actionTypeName'),x.get('inputMap'),x.get('outputMap'),x.get('runAsUser'),x.get('sourceNode'),x.get('targetNode'),x.get('condition'),x.get('multiInstanceLoopDefinition'),flow(x.get('flowElements',[]))) for x in items]
     return (d['name'],d['guid'],d['scope'],d['isEnabled'],d['runAsUser'],d['synchronous'],d['permissions'],d.get('contextKeyParam'),flow(d['flowElements']),
       [(x['id'],x['name'],x['fieldOption'],x['resourceType']) for x in d['inputParams']],[(x['id'],x['name'],x['fieldOption'],x['resourceType']) for x in d.get('localVariables',[])])
    assert process_signature(f.read_text())==process_signature(z.read(matches[0]).decode()), ('Native process changed in SDK archive',rel)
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
    if ordinary or f.stem in ('Helix Standup Directory','Helix Standup Meeting Command','Helix Standup Direct Meeting','Helix Standup Direct Participant','Helix Standup Direct Question'):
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
