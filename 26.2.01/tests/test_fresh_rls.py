#!/usr/bin/env python3
import json, os, pathlib, re, runpy, subprocess, sys, tempfile, unittest
R=pathlib.Path(__file__).resolve().parents[1];N=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));S=N['S'];DB=R/'app/definitions/db';LEG=R/'app/legacy-definitions/db';DOC=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text())
class Fresh(unittest.TestCase):
 def test_materialized_tree(self):
  subprocess.run([sys.executable,str(R/'tools/stage-fresh-rls.py'),'--check'],check=True,capture_output=True)
 def test_real_native_definitions(self):
  self.assertEqual(len(list((DB/'rule').glob('*.def'))),21)
  for kind in S['KINDS']:
   p=DB/'record'/(S['PREFIX']+kind+'.def');d=S['parse'](p.read_text());old=S['parse']((LEG/'record'/p.name).read_text());self.assertEqual(d['guid'],old['guid']);self.assertEqual(d['indexDefinitions'],[dict(i,unique=True) if kind in ('Team','Profile') and i['indexFieldIds']==[536870913] else i for i in old['indexDefinitions']]+([{'indexName':{'Membership Request':'HS_JOIN_KEY_IX','Event':'HS_EVENT_KEY_IX'}[kind],'unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False}] if kind in ('Membership Request','Event') else []));self.assertEqual(d['securityLabels'][0]['name'],'Standup Readers');self.assertEqual(d['securityLabels'][0]['id'],60020)
   fs={x['id']:x for x in d['fieldDefinitions']};self.assertEqual(fs[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')]);self.assertEqual(fs[536871090]['explicitPermissions'],fs[536871090]['permissions'])
   for fid,f in fs.items():
    self.assertEqual(f['anyUserAllowedToSubmit'],kind=='Membership Request' and fid in N['JOIN_SUBMIT']);expected=set() if fid==536871090 else {(60020,'VIEW')}
    if kind=='Membership Request' and fid!=536871090:expected.add((3,'VIEW'))
    if fid in N['EDIT_FIELDS'].get(kind,set()):expected.add((60021,'CHANGE'))
    self.assertEqual({(p['ownerId']['value'],p['type']) for p in f['permissions'] if p['ownerId']['value']!=1},expected)
   self.assertEqual({l['name'] for l in d['securityLabels']},{'Standup Readers','Standup Edit'} if kind in N['EDIT_FIELDS'] else {'Standup Readers'})
  for role,kinds in [('View',S['KINDS']),('Edit',N['EDIT_FIELDS'])]:
   for op in ('replace','clear'):
    for suffix,events in [('', ['ON_CREATE','ON_IMPORT']),(' on update',['ON_UPDATE'])]:
     rule=S['parse']((DB/'rule'/('RLS - Ordinary '+role+' '+op+suffix+'.def')).read_text());self.assertEqual(rule['triggerEvent']['eventTypes'],events);self.assertEqual(set(rule['recordDefinitionNames']),{N['NS']+S['PREFIX']+k for k in kinds if not(role=='View' and not suffix and k=='Membership Request')});self.assertIn(rule['name']+'\\',(DB/'container/com.hlx.standup.def').read_text());self.assertTrue(rule['isEnabled']);self.assertEqual('OLDVALUE(' in rule['qualification']['expression'],bool(suffix))
 def test_native_command_admission_and_timer(self):
  record=S['parse']((DB/'record'/(S['PREFIX']+'Meeting Command.def')).read_text())
  fields={f['id']:f for f in record['fieldDefinitions']}
  self.assertFalse(fields[536871090]['anyUserAllowedToSubmit'])
  self.assertEqual(fields[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')])
  self.assertTrue(fields[2]['anyUserAllowedToSubmit'])
  self.assertTrue(any(x['indexFieldIds']==[536870913] and x['unique'] for x in record['indexDefinitions']))
  validation=S['parse']((DB/'rule'/'Meeting Command - validate.def').read_text())
  self.assertEqual(validation['qualification']['expression'],'1 = 1')
  self.assertEqual(validation['triggerEvent']['eventTypes'],['ON_CREATE'])
  self.assertTrue(validation['actions'][0]['runAsUser'])
  self.assertEqual(validation['actions'][0]['outputMap'][0]['assignTarget'],'RLS Readers Input')
  timer=S['parse']((DB/'rule'/'Meeting Command - execute.def').read_text())
  self.assertEqual(timer['triggerEvent']['timeCriteria']['seconds'],5)
  self.assertFalse(timer['actions'][0]['runAsUser'])
  self.assertEqual(timer['actions'][0]['outputMap'][0]['assignTarget'],'Request Status')
 def test_event_command_key_is_unique(self):
  event=S['parse']((DB/'record'/(S['PREFIX']+'Event.def')).read_text())
  indexes=[i for i in event['indexDefinitions'] if i['indexFieldIds']==[536870913]]
  self.assertEqual(len(indexes),1)
  self.assertTrue(indexes[0]['unique'])
  self.assertTrue(all(not f['anyUserAllowedToSubmit'] for f in event['fieldDefinitions']))
 def test_parent_acl_inheritance(self):
  staged={'Team Member','Profile Question','Profile Inactive Member'}
  inherited={kind for _,_,kinds in N['INHERIT_RULES'] for kind in kinds}
  self.assertFalse(staged & inherited)
  for parent,link,kinds in N['INHERIT_RULES']:
   rule=S['parse']((DB/'rule'/('RLS - Ordinary inherit '+parent+' on create.def')).read_text())
   self.assertEqual(rule['triggerEvent']['eventTypes'],['ON_CREATE']);self.assertLess(rule['triggerEvent']['executionOrder'],500)
   self.assertEqual(rule['recordDefinitionNames'],[N['NS']+S['PREFIX']+k for k in kinds]);self.assertIn(rule['name']+'\\',(DB/'container/com.hlx.standup.def').read_text())
   a=rule['actions'][0];self.assertEqual(a['actionTypeName'],'getRecordsByQuery');self.assertIsNone(a['runAsUser']);self.assertEqual(a['outputMap'],[{'assignTarget':'RLS Readers Input','expression':'${actionResult.output[0].RLS Readers Input}'}])
   inp={x['assignTarget']:x['expression'] for x in a['inputMap']};self.assertIn('${ruleContext.'+str(link)+'}',inp['queryExpression']);self.assertIn('536870919',inp['queryExpression']);parent_def=S['parse']((DB/'record'/(S['PREFIX']+parent+'.def')).read_text());self.assertEqual(json.loads(inp['recordDefinitionName']),parent_def['guid']);self.assertTrue(any(i['indexFieldIds']==[536870913] and i['unique'] for i in parent_def['indexDefinitions']))
   for kind in kinds:
    fs={x['id']:x for x in S['parse']((DB/'record'/(S['PREFIX']+kind+'.def')).read_text())['fieldDefinitions']};self.assertIn(link,fs);self.assertEqual(fs[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')]);self.assertFalse(fs[link]['anyUserAllowedToSubmit']);self.assertFalse(fs[536871090]['anyUserAllowedToSubmit'])
 def test_native_data_and_membership(self):
  seeds={};manifest={(x['kind'],x['id']):x for x in DOC['rows']};self.assertEqual(len(manifest),40);self.assertEqual(DOC['teams'],N['TEAM_LOGINS']);self.assertEqual(DOC['accounts'],N['ACCOUNTS'])
  for p in (DB/'record').glob('*.data'):
   if p.stem==S['PREFIX']+'Directory':continue
   name,fields,rows=N['seed_signature'](p.read_text());kind=p.stem.removeprefix(S['PREFIX']);seeds[kind]=rows
   self.assertEqual(name,N['NS']+p.stem);self.assertIn(536871090,fields.values());self.assertEqual(N['options_signature'](p.with_suffix('.options').read_text())['IgnoreRuleExecution'],'false')
   for r in rows:
    m=manifest.pop((kind,r[379]));self.assertEqual(m['key'],r[536870913]);self.assertEqual(m['scope'],r[536870916]);self.assertEqual(r.get(536871090) or '',','.join(m['readers']));self.assertEqual(m['readers'],N['acl'](kind,{str(k):v for k,v in r.items()}))
  self.assertFalse(manifest);self.assertEqual({k:len(v) for k,v in seeds.items()},{'Team':4,'Profile':5,'Team Member':16,'Template':4,'Template Question':11})
  for team,logins in N['TEAM_LOGINS'].items():
   roster=[r for r in seeds['Team Member'] if r[536870916]==team];self.assertEqual(sorted(r[536871039] for r in roster if r.get(536871039)),sorted(logins));self.assertEqual(len(roster),int(next(r[536871001] for r in seeds['Team'] if r[536870913]==team)))
 def test_member_login_explicit_null_and_order(self):
  p=DB/'record'/(S['PREFIX']+'Team Member.data');raw=p.read_text();ET=N['ET'];mapping=ET.fromstring(N['part'](raw,'data-mapping'));data=ET.fromstring(N['part'](raw,'data'));fields=N['mapped'](mapping);order=list(fields);self.assertEqual(len(data),16)
  for row in data:
   self.assertEqual([x.tag for x in row],order)
   byid={fields[x.tag]:x for x in row};expected=N['MEMBER_LOGINS'].get(byid[536871037].text);f=byid[536871039]
   self.assertEqual(f.text,expected)
   self.assertEqual(f.get('{'+N['XSI']+'}nil'),'true' if expected is None else None)
 def test_profile_inherited_roster_explicit_null(self):
  p=DB/'record'/(S['PREFIX']+'Profile.data');raw=p.read_text();ET=N['ET'];mapping=ET.fromstring(N['part'](raw,'data-mapping'));data=ET.fromstring(N['part'](raw,'data'));fields=N['mapped'](mapping)
  tag=next(k for k,v in fields.items() if v==536871003)
  self.assertEqual(next(x for x in mapping.iter() if x.get('name')==tag).get('dataType'),'int')
  self.assertEqual(len(data),5)
  for row in data:
   self.assertEqual([x.tag for x in row],list(fields));f=row.find(tag);self.assertIsNotNone(f);self.assertIsNone(f.text);self.assertEqual(f.get('{'+N['XSI']+'}nil'),'true')
  # All imported Profile records inherit their Team's roster; no explicit child roster exists in the fixtures.
  _,_,profiles=N['seed_signature'](raw);_,_,teams=N['seed_signature']((DB/'record'/(S['PREFIX']+'Team.data')).read_text());_,_,members=N['seed_signature']((DB/'record'/(S['PREFIX']+'Team Member.data')).read_text())
  for profile in profiles:
   self.assertIsNone(profile[536871003]);team=next(t for t in teams if t[536870913]==profile[536870916]);roster=[m for m in members if m[536870916]==team[536870913] and m[536871000]==team[536871000]];self.assertEqual(len(roster),int(team[536871001]));self.assertEqual(sorted(int(m[536871040]) for m in roster),list(range(len(roster))))
 def test_reactor_default(self):
  self.assertIn('built=no; reactor=yes',(R/'tools/deploy.sh').read_text())
 def test_defaults(self):
  env={k:v for k,v in os.environ.items() if k not in ('HS_UPGRADE','HS_RLS_MODE','HS_SDK_TARGET')};p=subprocess.run(['bash','-c','source "$1" && printf "%s|%s|%s" "$HS_UPGRADE" "$HS_RLS_MODE" "$RELEASE_DIR"','bash',str(R/'tools/common.sh')],env=env,capture_output=True,text=True,check=True);self.assertTrue(p.stdout.startswith('0|native|'));self.assertTrue(p.stdout.endswith('/0.10.34/first-deploy-native-rls'))
 def test_no_legacy_auto_deploy(self):
  p=subprocess.run(['bash',str(R/'deploy.sh'),'--all','--first-deploy'],env={**os.environ,'HS_RLS_MODE':'legacy','HS_UPGRADE':'0'},capture_output=True,text=True);self.assertNotEqual(p.returncode,0);self.assertIn('Legacy deployment disabled',p.stderr)
if __name__=='__main__':unittest.main(verbosity=2)
