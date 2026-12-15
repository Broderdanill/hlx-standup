#!/usr/bin/env python3
import json, os, pathlib, re, runpy, subprocess, sys, tempfile, unittest
R=pathlib.Path(__file__).resolve().parents[1];N=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));S=N['S'];DB=R/'app/definitions/db';LEG=R/'app/legacy-definitions/db';DOC=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text())
class Fresh(unittest.TestCase):
 def test_materialized_tree(self):
  subprocess.run([sys.executable,str(R/'tools/stage-fresh-rls.py'),'--check'],check=True,capture_output=True)
 def test_real_native_definitions(self):
  self.assertEqual(len(list((DB/'rule').glob('*.def'))),39)
  spec=runpy.run_path(str(R/'tools/native-meeting-dispatch.py'));boot=runpy.run_path(str(R/'tools/team-bootstrap.py'))
  for kind in S['KINDS']:
   p=DB/'record'/(S['PREFIX']+kind+'.def');d=S['parse'](p.read_text());old=S['parse']((LEG/'record'/p.name).read_text());self.assertEqual(d['guid'],old['guid']);self.assertEqual([i for i in d['indexDefinitions'] if i['indexName'] not in {'HS_EVENT_REQUEST_IX','HS_PUB_0_IX','HS_PUB_1_IX','HS_PUB_2_IX','HS_PUB_3_IX','HS_BOOT_MEMBER_KEY_IX'}],[dict(i,unique=True) if kind in ('Team','Profile','Template') and i['indexFieldIds']==[536870913] else i for i in old['indexDefinitions']]+([{'indexName':{'Membership Request':'HS_JOIN_KEY_IX','Event':'HS_EVENT_KEY_IX','Text Value':'HS_UI_TEXT_KEY_IX'}[kind],'unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False}] if kind in ('Membership Request','Event','Text Value') else []));self.assertEqual(d['securityLabels'][0]['name'],'Standup Readers');self.assertEqual(d['securityLabels'][0]['id'],60020)
   fs={x['id']:x for x in d['fieldDefinitions']};self.assertEqual(fs[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')]);self.assertEqual(fs[536871090]['explicitPermissions'],fs[536871090]['permissions'])
   for fid,f in fs.items():
    self.assertEqual(f['anyUserAllowedToSubmit'],(kind=='Membership Request' and fid in N['JOIN_SUBMIT']) or fid in spec['SUBMIT'].get(kind,set()) or fid in boot['SUBMIT'].get(kind,set()));expected=set() if fid==536871090 else {(60020,'VIEW')}
    if kind=='Membership Request' and fid!=536871090:expected.add((3,'VIEW'))
    if kind=='Text Value' and fid in {1,379,536870915,536870916,536870919,536871042,536871043}:expected.add((0,'VIEW'))
    if fid in N['GLOBAL_TEMPLATE_READ_FIELDS'].get(kind,[]):expected.add((0,'VIEW'))
    if fid in N['EDIT_FIELDS'].get(kind,set()):expected.add((60021,'CHANGE'))
    self.assertEqual({(p['ownerId']['value'],p['type']) for p in f['permissions'] if p['ownerId']['value']!=1},expected)
   self.assertEqual({l['name'] for l in d['securityLabels']},{'Standup Readers','Standup Edit'} if kind in N['EDIT_FIELDS'] else {'Standup Readers'})
  for role,kinds in [('View',S['KINDS']),('Edit',N['EDIT_FIELDS'])]:
   for op in ('replace','clear'):
    for suffix,events in [('', ['ON_CREATE','ON_IMPORT']),(' on update',['ON_UPDATE'])]:
     rule=S['parse']((DB/'rule'/('Helix Standup RLS - Ordinary '+role+' '+op+suffix+'.def')).read_text());self.assertEqual(rule['triggerEvent']['eventTypes'],events);self.assertEqual(set(rule['recordDefinitionNames']),{N['NS']+S['PREFIX']+k for k in list(kinds)+(['Direct Meeting','Direct Participant','Direct Question'] if role=='View' else []) if not(role=='View' and not suffix and k=='Membership Request')});self.assertIn(rule['name']+'\\',(DB/'container/com.hlx.standup.def').read_text());self.assertTrue(rule['isEnabled']);self.assertEqual('OLDVALUE(' in rule['qualification']['expression'],bool(suffix))
 def test_java_edit_policy_matches_generated_metadata(self):
  source=(R/'app/server/com/hlx/standup/server/RlsResource.java').read_text()
  pairs=re.findall(r'record\.equals\(NS\+"([^"\n]+)"\)\?Set\.of\(([0-9,]+)\)',next(line for line in source.splitlines() if 'Set<Integer> editFields=' in line))
  self.assertEqual({name:set(map(int,ids.split(','))) for name,ids in pairs},N['EDIT_FIELDS'])
  profile=S['parse']((DB/'record'/(S['PREFIX']+'Profile.def')).read_text())
  field=next(f for f in profile['fieldDefinitions'] if f['id']==536871092)
  self.assertEqual(field['name'],'Custom Questions');self.assertEqual(field['maxLength'],4000);self.assertFalse(field['anyUserAllowedToSubmit'])
 def test_question_text_guard(self):
  d=S['parse']((DB/'rule'/'Helix Standup Profile Question - validate text change.def').read_text());self.assertEqual(d['triggerEvent']['eventTypes'],['ON_UPDATE']);self.assertEqual(d['triggerEvent']['executionOrder'],440);self.assertEqual(d['qualification']['expression'],N['changed'](536871041));self.assertTrue(d['isEnabled']);self.assertEqual(d['recordDefinitionNames'],[N['NS']+S['PREFIX']+'Profile Question']);self.assertIn(d['name']+'\\',(DB/'container/com.hlx.standup.def').read_text());a=d['actions'][0];self.assertTrue(a['runAsUser']);self.assertEqual(a['actionTypeName'],N['NS']+'Validate Standup Profile Question Text');self.assertEqual(a['inputMap'],[{'assignTarget':'Question Record','expression':r'$\ENTRY$'}]);self.assertEqual(a['outputMap'],[])
 def test_native_command_admission_and_sync_execution(self):
  record=S['parse']((DB/'record'/(S['PREFIX']+'Meeting Command.def')).read_text())
  fields={f['id']:f for f in record['fieldDefinitions']}
  self.assertFalse(fields[536871090]['anyUserAllowedToSubmit'])
  self.assertEqual(fields[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')])
  self.assertTrue(fields[2]['anyUserAllowedToSubmit'])
  event=S['parse']((DB/'record'/(S['PREFIX']+'Event.def')).read_text())
  event_fields={f['id']:f for f in event['fieldDefinitions']}
  for fid in (536871026,536871028,536871030,536871031,536871032,536871033,536871034,536871035,536871036,536871037,536871038,536871039):
   self.assertTrue(fields[fid]['anyUserAllowedToSubmit']);self.assertEqual(fields[fid]['resourceType'],event_fields[fid]['resourceType']);self.assertIsNone(fields[fid]['defaultValue']);self.assertFalse(any(p['ownerId']['value']==3 and p['type']=='CHANGE' for p in fields[fid]['permissions']))
  self.assertEqual(fields[536871091]['maxLength'],32767);self.assertEqual(fields[536871027]['name'],'Command Text')
  self.assertTrue(any(x['indexFieldIds']==[536870913] and x['unique'] for x in record['indexDefinitions']))
  validation=S['parse']((DB/'rule'/'Helix Standup Meeting Command - validate.def').read_text())
  self.assertEqual(validation['qualification']['expression'],'1 = 1')
  self.assertEqual(validation['triggerEvent']['eventTypes'],['ON_CREATE'])
  self.assertEqual(len(validation['actions']),2)
  init=validation['actions'][0];self.assertEqual(init['actionTypeName'],'updateRecord');self.assertIsNone(init['runAsUser'])
  self.assertEqual({x['assignTarget']:x['expression'] for x in init['inputMap']},{'record':r'$\ENTRY$','values["536870918"]':'1','values["536870919"]':'"Y"','values["536871000"]':'${ruleContext.536870913}','values["536871018"]':'"pending"'})
  for fid in (536870918,536870919,536871000,536871018):
   self.assertFalse(fields[fid]['anyUserAllowedToSubmit']);self.assertFalse(any(p['ownerId']['value']==3 and p['type']=='CHANGE' for p in fields[fid]['permissions']))
  self.assertTrue(validation['actions'][1]['runAsUser'])
  self.assertEqual(validation['actions'][1]['outputMap'][0]['assignTarget'],'RLS Readers Input')
  self.assertFalse((DB/'rule'/'Helix Standup Meeting Command - execute.def').exists())
  process=S['parse']((DB/'process'/'Helix Standup Process admitted meeting command.def').read_text())
  self.assertTrue(process['isEnabled'] and process['synchronous'] and process['runAsUser']);self.assertEqual(process['scope'],'BUNDLE');self.assertEqual(process['permissions'],[S['perm'](0,'Public','EXECUTE')])
  spec=runpy.run_path(str(R/'tools/native-meeting-dispatch.py'))
  nodes=[n for n in process['flowElements'] if not n['resourceType'].endswith('SequenceFlowDefinition')]
  self.assertEqual(len(nodes),8)
  self.assertEqual([x['actionTypeName'] for x in nodes if x['resourceType'].endswith('ServiceTaskDefinition')],['com.hlx.standup:Plan Own Meeting Publication','createRecord'])
  def walk(entries):
   for e in entries:
    yield e
    yield from walk(e.get('flowElements',[]))
  tasks=[x for x in walk(process['flowElements']) if x['resourceType'].endswith('ServiceTaskDefinition')]
  self.assertTrue(all(x['runAsUser'] is True for x in tasks));self.assertEqual(len(tasks),6)
  builtins=[x for x in tasks if x['actionTypeName']=='createRecord'];self.assertEqual(len(builtins),5)
  kinds=[(k,fs) for k,_,fs in spec['KINDS']]+[('Event',spec['EVENT'])]
  for task,(kind,protected) in zip(builtins,kinds):
   target=S['parse']((DB/'record'/(S['PREFIX']+kind+'.def')).read_text());inputs={x['assignTarget']:x['expression'] for x in task['inputMap']}
   self.assertEqual(inputs['recordDefinitionName'],json.dumps(target['guid']))
   self.assertEqual({k for k in inputs if k.startswith('values[')},{f'values["{i}"]' for i in spec['SUBMIT'][kind]})
   self.assertEqual(inputs['values["8"]'],json.dumps(spec['PUBLICATION_DESCRIPTION']))
   self.assertNotIn('values["536871090"]',inputs)
   rd=S['parse']((DB/'rule'/('Helix Standup '+kind+' - validate publication.def')).read_text());self.assertTrue(rd['isEnabled']);self.assertEqual(rd['triggerEvent']['eventTypes'],['ON_CREATE']);self.assertEqual(rd['triggerEvent']['executionOrder'],440);self.assertEqual(rd['qualification']['expression'],'1 = 1');self.assertEqual(rd['recordDefinitionNames'],[target['name']]);self.assertEqual(len(rd['actions']),1)
   action=rd['actions'][0];self.assertTrue(action['runAsUser']);self.assertEqual(action['actionTypeName'],'com.hlx.standup:Prepare Own Meeting Publication Row');self.assertEqual(action['inputMap'],[{'assignTarget':'Publication Record','expression':r'$\ENTRY$'}]);names={f['id']:f['name'] for f in target['fieldDefinitions']};self.assertEqual({x['assignTarget']:x['expression'] for x in action['outputMap']},{names[f]:'${actionResult.output.'+spec['FIELD_PROPERTIES'][f]+'}' for f in protected+[536871090] if f!=2})
   expected_index=[536871000] if kind=='Event' else [536870916,536871000,536871040]
   self.assertTrue(any(x['unique'] and x['indexFieldIds']==expected_index for x in target['indexDefinitions']))
  self.assertEqual(len(process['inputParams']),1);self.assertEqual(process['inputParams'][0]['name'],'Command Key');self.assertEqual(process['inputParams'][0]['id'],536870912)
  flows=[x for x in process['flowElements'] if x['resourceType'].endswith('SequenceFlowDefinition')];self.assertEqual([(x['sourceNode'],x['targetNode']) for x in flows],[(x['guid'],y['guid']) for x,y in zip(nodes,nodes[1:])])
  for loop,(_,prop,_) in zip(nodes[2:6],spec['KINDS']):
   self.assertTrue(loop['multiInstanceLoopDefinition']['isSequential']);self.assertTrue(loop['multiInstanceLoopDefinition']['loopDataInputRef'].endswith('.output.'+prop+'}'))
  self.assertFalse(any('TimerTriggerEvent' in q.read_text() and 'Meeting Command' in q.read_text() for q in (DB/'rule').glob('*.def')))
  self.assertIn(process['name']+'\\',(DB/'container/com.hlx.standup.def').read_text())
  self.assertTrue(all(not f['anyUserAllowedToSubmit'] for f in fields.values() if f['id']==536871090))
 def test_member_template_guard(self):
  d=S['parse']((DB/'rule'/'Helix Standup Profile - validate template selection.def').read_text());self.assertEqual(d['triggerEvent']['eventTypes'],['ON_UPDATE']);self.assertEqual(d['triggerEvent']['executionOrder'],440);self.assertEqual(d['qualification']['expression'],' OR '.join(N['changed'](f) for f in (536871004,536871005,536871092)));self.assertTrue(d['isEnabled']);self.assertEqual(d['recordDefinitionNames'],[N['NS']+S['PREFIX']+'Profile']);self.assertIn(d['name']+'\\',(DB/'container/com.hlx.standup.def').read_text());self.assertEqual(len(d['actions']),1);a=d['actions'][0];self.assertTrue(a['runAsUser']);self.assertEqual(a['actionTypeName'],N['NS']+'Validate Standup Template Selection');self.assertEqual(a['inputMap'],[{'assignTarget':'Profile Record','expression':r'$\ENTRY$'}]);self.assertEqual(a['outputMap'],[])
 def test_event_command_key_is_unique(self):
  event=S['parse']((DB/'record'/(S['PREFIX']+'Event.def')).read_text())
  indexes=[i for i in event['indexDefinitions'] if i['indexFieldIds']==[536870913]]
  self.assertEqual(len(indexes),1)
  self.assertTrue(indexes[0]['unique'])
  self.assertEqual({f['id'] for f in event['fieldDefinitions'] if f['anyUserAllowedToSubmit']},{2,8,536870913})
 def test_parent_acl_inheritance(self):
  staged={'Team Member','Profile Question','Profile Inactive Member'}
  inherited={kind for _,_,kinds in N['INHERIT_RULES'] for kind in kinds}
  self.assertFalse(staged & inherited)
  for parent,link,kinds in N['INHERIT_RULES']:
   rule=S['parse']((DB/'rule'/('Helix Standup RLS - Ordinary inherit '+parent+' on create.def')).read_text())
   self.assertEqual(rule['triggerEvent']['eventTypes'],['ON_CREATE']);self.assertLess(rule['triggerEvent']['executionOrder'],500)
   self.assertEqual(rule['recordDefinitionNames'],[N['NS']+S['PREFIX']+k for k in kinds]);self.assertIn(rule['name']+'\\',(DB/'container/com.hlx.standup.def').read_text())
   a=rule['actions'][0];self.assertEqual(a['actionTypeName'],'getRecordsByQuery');self.assertIsNone(a['runAsUser']);self.assertEqual(a['outputMap'],[{'assignTarget':'RLS Readers Input','expression':'${actionResult.output[0].RLS Readers Input}'}])
   inp={x['assignTarget']:x['expression'] for x in a['inputMap']};self.assertIn('${ruleContext.'+str(link)+'}',inp['queryExpression']);self.assertIn('536870919',inp['queryExpression']);parent_def=S['parse']((DB/'record'/(S['PREFIX']+parent+'.def')).read_text());self.assertEqual(json.loads(inp['recordDefinitionName']),parent_def['guid']);self.assertTrue(any(i['indexFieldIds']==[536870913] and i['unique'] for i in parent_def['indexDefinitions']))
   for kind in kinds:
    fs={x['id']:x for x in S['parse']((DB/'record'/(S['PREFIX']+kind+'.def')).read_text())['fieldDefinitions']};self.assertIn(link,fs);self.assertEqual(fs[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')]);self.assertFalse(fs[link]['anyUserAllowedToSubmit']);self.assertFalse(fs[536871090]['anyUserAllowedToSubmit'])
 def test_native_data_and_membership(self):
  seeds={};manifest={(x['kind'],x['id']):x for x in DOC['rows']};self.assertEqual(len(manifest),40+N['SCALE_TEAMS']*2+sum(max(1,len(N['TEAM_LOGINS'][f'LOAD-{i:03d}'])) for i in range(1,N['SCALE_TEAMS']+1))+len(runpy.run_path(str(R/'tools/native-text-admin.py'))['catalogue'](R)));self.assertEqual(DOC['teams'],N['TEAM_LOGINS']);self.assertEqual(DOC['accounts'],N['ACCOUNTS'])
  for p in (DB/'record').glob('*.data'):
   if p.stem==S['PREFIX']+'Directory':continue
   name,fields,rows=N['seed_signature'](p.read_text());kind=p.stem.removeprefix(S['PREFIX']);seeds[kind]=rows
   self.assertEqual(name,N['NS']+p.stem);self.assertIn(536871090,fields.values());self.assertEqual(N['options_signature'](p.with_suffix('.options').read_text())['IgnoreRuleExecution'],'false')
   for r in rows:
    m=manifest.pop((kind,r[379]));self.assertEqual(m['key'],r[536870913]);self.assertEqual(m['scope'],r[536870916]);self.assertEqual(r.get(536871090) or '',','.join(m['readers']));self.assertEqual(m['readers'],N['acl'](kind,{str(k):v for k,v in r.items()}))
  self.assertFalse(manifest);self.assertEqual({k:len(v) for k,v in seeds.items()},{'Team':124,'Profile':125,'Team Member':156,'Template':4,'Template Question':11,'Text Value':len(runpy.run_path(str(R/'tools/native-text-admin.py'))['catalogue'](R))})
  for team,logins in N['TEAM_LOGINS'].items():
   roster=[r for r in seeds['Team Member'] if r[536870916]==team];self.assertEqual(sorted(r[536871039] for r in roster if r.get(536871039)),sorted(logins));self.assertEqual(len(roster),int(next(r[536871001] for r in seeds['Team'] if r[536870913]==team)))
 def test_member_login_explicit_null_and_order(self):
  p=DB/'record'/(S['PREFIX']+'Team Member.data');raw=p.read_text();ET=N['ET'];mapping=ET.fromstring(N['part'](raw,'data-mapping'));data=ET.fromstring(N['part'](raw,'data'));fields=N['mapped'](mapping);order=list(fields);self.assertEqual(len(data),156)
  for row in data:
   self.assertEqual([x.tag for x in row],order)
   byid={fields[x.tag]:x for x in row};expected=N['MEMBER_LOGINS'].get(byid[536871037].text);f=byid[536871039]
   self.assertEqual(f.text,expected)
   self.assertEqual(f.get('{'+N['XSI']+'}nil'),'true' if expected is None else None)
 def test_profile_inherited_roster_explicit_null(self):
  p=DB/'record'/(S['PREFIX']+'Profile.data');raw=p.read_text();ET=N['ET'];mapping=ET.fromstring(N['part'](raw,'data-mapping'));data=ET.fromstring(N['part'](raw,'data'));fields=N['mapped'](mapping)
  tag=next(k for k,v in fields.items() if v==536871003)
  self.assertEqual(next(x for x in mapping.iter() if x.get('name')==tag).get('dataType'),'int')
  self.assertEqual(len(data),125)
  for row in data:
   self.assertEqual([x.tag for x in row],list(fields));f=row.find(tag);self.assertIsNotNone(f);self.assertIsNone(f.text);self.assertEqual(f.get('{'+N['XSI']+'}nil'),'true')
  # All imported Profile records inherit their Team's roster; no explicit child roster exists in the fixtures.
  _,_,profiles=N['seed_signature'](raw);_,_,teams=N['seed_signature']((DB/'record'/(S['PREFIX']+'Team.data')).read_text());_,_,members=N['seed_signature']((DB/'record'/(S['PREFIX']+'Team Member.data')).read_text())
  for profile in profiles:
   self.assertIsNone(profile[536871003]);team=next(t for t in teams if t[536870913]==profile[536870916]);roster=[m for m in members if m[536870916]==team[536870913] and m[536871000]==team[536871000]];self.assertEqual(len(roster),int(team[536871001]));self.assertEqual(sorted(int(m[536871040]) for m in roster),list(range(len(roster))))
 def test_reactor_default(self):
  self.assertIn('built=no; reactor=yes',(R/'tools/deploy.sh').read_text())
 def test_defaults(self):
  env={k:v for k,v in os.environ.items() if k not in ('HS_UPGRADE','HS_RLS_MODE','HS_SDK_TARGET')};p=subprocess.run(['bash','-c','source "$1" && printf "%s|%s|%s" "$HS_UPGRADE" "$HS_RLS_MODE" "$RELEASE_DIR"','bash',str(R/'tools/common.sh')],env=env,capture_output=True,text=True,check=True);self.assertTrue(p.stdout.startswith('0|native|'));self.assertTrue(p.stdout.endswith('/0.10.67/first-deploy-native-rls'))
 def test_no_legacy_auto_deploy(self):
  p=subprocess.run(['bash',str(R/'deploy.sh'),'--all','--first-deploy'],env={**os.environ,'HS_RLS_MODE':'legacy','HS_UPGRADE':'0'},capture_output=True,text=True);self.assertNotEqual(p.returncode,0);self.assertIn('Legacy deployment disabled',p.stderr)
if __name__=='__main__':unittest.main(verbosity=2)
