import json,re,unittest,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]; DB=R/'app/legacy-definitions/db'; NS='com.hlx.standup:'
def read(p):return json.loads('\n'.join(re.findall(r'^   definition     : (.*)$',p.read_text(),re.M)))
def parts(p,k):return ''.join(re.findall(r'^   '+k+r'\s+: (.*)$',p.read_text(),re.M)).replace('\x01','\n')
class Definitions(unittest.TestCase):
 def test_records(self):
  files=list((DB/'record').glob('*.def'));self.assertEqual(len(files),26);ids=set();legacy={'Team','Template','Profile','Event','Text'}
  schema=(R/'app/src/shared/native-schema.ts').read_text();native=json.loads(re.search(r'export const N=(.*?) as const;',schema,re.S).group(1));spec=json.loads(re.search(r'export const nativeFields:Record<string,NativeKey\[\]>=(.*?);',schema,re.S).group(1));
  for f in files:
   d=read(f);self.assertEqual(d['name'],NS+f.stem);self.assertEqual(d['overlayGroupId'],'1');self.assertNotIn(d['guid'],ids);ids.add(d['guid']);kind=f.stem.removeprefix('Helix Standup ');fields={x['id']:x for x in d['fieldDefinitions']};self.assertEqual(len(fields),len(d['fieldDefinitions']));
   if kind=='Server Pilot Security':
    self.assertEqual(d['securityLabels'][0]['id'],60020);self.assertEqual(d['securityLabels'][0]['name'],'Standup Pilot Readers');self.assertTrue(all(not f.get('anyUserAllowedToSubmit') for f in fields.values()));self.assertTrue(all({(p['ownerId']['value'],p['type']) for p in f['permissions']} <= {(1,'VIEW'),(1,'CHANGE'),(60020,'VIEW')} for f in fields.values()));self.assertTrue(all(any(p['ownerId']['value']==60020 and p['type']=='VIEW' for p in f['permissions']) for f in fields.values()));self.assertNotIn(536870917,fields);continue
   if kind.startswith('Server Pilot '):
    self.assertTrue(all(x['ownerId']['value']==1 for x in d['permissions']));self.assertTrue(all(p['ownerId']['value']==1 for f in fields.values() for p in f['permissions']));self.assertTrue(all(not f.get('anyUserAllowedToSubmit') for f in fields.values()));self.assertNotIn(536870917,fields);continue
   self.assertEqual(set(fields),{1,2,3,4,5,6,7,8,16,379,536870913,536870914,536870915,536870916,536870918,536870919}|({536870917} if kind in legacy else set())|{native[x] for x in spec[kind]});
   if kind in legacy:self.assertEqual(fields[536870917]['fieldOption'],'OPTIONAL')
   else:self.assertNotIn(536870917,fields)
   self.assertEqual(fields[native['rev']]['resourceType'].rsplit('.',1)[-1],'CharacterFieldDefinition')
  avatar=read(DB/'record/Helix Standup User Profile.def');self.assertEqual(next(f for f in avatar['fieldDefinitions'] if f['name']=='Avatar')['maxLength'],16384)
 def test_index_plan(self):
  plan=json.loads((R/'docs/index-plan.json').read_text());names=set();count=0
  for path in (DB/'record').glob('*.def'):
   data=read(path);fields={f['id']:f for f in data['fieldDefinitions']};indexes=data['indexDefinitions'];self.assertTrue(indexes,path.name)
   expected=[r for r in plan if r['record']==path.stem];self.assertEqual(len(expected),len(indexes))
   for idx,entry in zip(indexes,expected):
    self.assertNotIn(idx['indexName'],names);names.add(idx['indexName']);self.assertEqual(idx['unique'],entry.get('unique',False));self.assertFalse(idx['ignoreBlankValues']);self.assertEqual(idx['indexName'],entry['index']);self.assertEqual(idx['indexFieldIds'],[f['id'] for f in entry['fields']]);self.assertEqual([fields[i]['name'] for i in idx['indexFieldIds']],[f['name'] for f in entry['fields']]);self.assertNotIn(536871015,idx['indexFieldIds']);self.assertNotIn(536870917,idx['indexFieldIds']);count+=1
  self.assertEqual(count,len(plan));self.assertEqual(len({x['record'] for x in plan}),26)
 def test_team_avatar(self):
  team=read(DB/'record/Helix Standup Team.def');field=next(f for f in team['fieldDefinitions'] if f['name']=='Avatar');self.assertEqual(field['id'],536871015);self.assertEqual(field['maxLength'],16384);self.assertEqual(field['fieldOption'],'OPTIONAL')
 def test_seeds(self):
  flat=json.loads((R/'app/demo/native-seeds.json').read_text());self.assertEqual({k:len(v) for k,v in flat.items()},{'Team':4,'Template':4,'Profile':5,'Team Member':16,'Template Question':11});
  for name,expected in flat.items():
   f='Helix Standup '+name;p=DB/'record'/(f+'.data');m=ET.fromstring(parts(p,'data-mapping'));rows=ET.fromstring(parts(p,'data'));self.assertEqual(len(rows),len(expected));self.assertEqual(next(x for x in m.iter() if x.tag.endswith('form')).attrib['formName'],NS+f)
   mapped={x.attrib['name']:int(y.attrib['arFieldId']) for x in m.iter() if x.tag.endswith('element') and 'name' in x.attrib for y in x if y.tag.endswith('fieldMapping')};self.assertNotIn(536870917,mapped.values());self.assertLessEqual(set(mapped.values()),{x['id'] for x in read(DB/'record'/(f+'.def'))['fieldDefinitions']})
   for row,want in zip(rows,expected):
    vals={mapped[x.tag.split('}')[-1]]:x.text for x in row};self.assertTrue(vals[379]);self.assertEqual(vals[536870919],'Y');self.assertTrue(vals[536871000]);self.assertNotIn(536870917,vals)
    for key,v in want.items():self.assertEqual(vals.get(int(key)),None if v is None else str(v))
  self.assertFalse((DB/'record/Helix Standup Event.data').exists())
 def test_relations(self):
  load=lambda n:json.loads((R/'app/demo'/('Helix Standup '+n+'.json')).read_text());teams=load('Team');p=load('Profile');t=load('Template');self.assertEqual(set(x[3] for x in p),set(x[0] for x in teams));self.assertTrue(all(x[4]['template'] in {y[0] for y in t} for x in p));self.assertIn('STANDARD',{x[0] for x in t});self.assertEqual({x[4]['timer'] for x in p},{'up','down','off','color'})
 def test_views(self):
  v=read(DB/'view/Helix Standup Dashboard.def');s=read(DB/'view/BMC Modern Shell.def');c=v['componentDefinitions'][0]['componentDefinitions'][0];self.assertEqual(c['type'],'com-hlx-standup-app-meeting');self.assertNotIn('currentUser',c['propertiesByName']);self.assertEqual(s['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['viewDefinitionName'],v['guid']);self.assertEqual({c['propertiesByName'][x] for x in ['teamRecord','templateRecord','profileRecord','eventRecord']},{NS+x for x in ['Helix Standup Team','Helix Standup Template','Helix Standup Profile','Helix Standup Event']})
  for d in [v,s,read(DB/'view/Helix Standup Administration.def')]:
   def check(n):
    if 'layout' in n and isinstance(n['layout'],str):
     children={x['guid'] for x in n.get('componentDefinitions',[])}
     for outlet in json.loads(n['layout']).get('outlets',[]):
      for col in outlet.get('columns',[]):self.assertTrue(set(col.get('children',[]))<=children)
    for x in n.get('componentDefinitions',[]):check(x)
   check(d)
 def test_admin_and_text(self):
  a=read(DB/'view/Helix Standup Administration.def');v=read(DB/'view/Helix Standup Dashboard.def');t=read(DB/'record/Helix Standup Text.def');shell=read(DB/'view/BMC Modern Shell.def');self.assertEqual(a['permissions'][0]['ownerId']['value'],1);self.assertEqual(a['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['mode'],'admin');self.assertEqual(v['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['textRecord'],t['name']);self.assertEqual(shell['componentDefinitions'][0]['componentDefinitions'][1]['propertiesByName']['viewDefinitionName'],a['guid']);self.assertEqual(t['permissions'][0]['type'],'VISIBLE');self.assertTrue(all(f['permissions'][0]['type']=='VIEW' and not f['anyUserAllowedToSubmit'] for f in t['fieldDefinitions']))
 def test_container(self):
  p=DB/'container/com.hlx.standup.def';s=p.read_text();refs=re.findall(r'reference \{.*?\n\}',s,re.S);self.assertEqual(len(refs),262);self.assertIn('num-references : 262',s);self.assertNotIn('kanban',s.lower());names=[x.stem for x in (DB/'record').glob('*.def')]+[x.stem for x in (DB/'view').glob('*.def')]+[x.stem for x in (DB/'association').glob('*.def')]+[x.stem for x in (DB/'rule').glob('*.def')];self.assertEqual({m.group(2) for m in re.finditer(r'4\\(\d+)\\(com\.hlx\.standup:[^\\]+)\\',s)},{NS+x for x in names});self.assertTrue(all(int(m.group(1))==len(m.group(2)) for m in re.finditer(r'4\\(\d+)\\(com\.hlx\.standup:[^\\]+)\\',s)))
 def test_simplified_ui(self):
  rt=R/'app/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  for token in ['timerState','timerVisible','d.timer','d.warning','d.limit','toggleSound','Presentera','Fokusläge']:
   self.assertNotIn(token,h)
  for token in ['AudioContext','createOscillator','checkSound','toggleSound']:
   self.assertNotIn(token,ts)
  self.assertIn('meetingSeconds(this.current,this.now)',re.sub(r'\s+','',ts));self.assertIn("navigateSpeaker('previous')",h);self.assertIn('navigationLocked',h);self.assertIn('hs-theme-button',h);self.assertIn('hs-home-list',h)
 def test_regression_86(self):
  rt=R/'app/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  refs=set(re.findall(r'#([A-Za-z_$][\w$]*)[\s>]',h));calls=set(re.findall(r'(?<![.\w])([A-Za-z_$][\w$]*)\s*\(',h));self.assertFalse(refs & calls,refs & calls)
  self.assertIn('else speakerInitials',h);self.assertNotIn('uploadAvatar(m',h);self.assertIn('uploadPersonalAvatar($event)',h);self.assertIn('savePersonalAvatar()',h);self.assertIn('map(({avatar,...member})=>member)',re.sub(r'\s+','',ts))
  self.assertEqual(read(DB/'view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['userRecord'],'ARS:User')
 def test_avatar_template_entity_regression(self):
  rt=R/'app/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  self.assertIn('*ngIf="showProfileMenuAvatar; else moreDots"',h)
  self.assertIn('getshowProfileMenuAvatar():boolean',re.sub(r'\s+','',ts))
  # Raw &&identifier; can be lexed as an unknown named HTML entity.
  self.assertFalse(re.findall(r'&&[A-Za-z][A-Za-z0-9]*;',h))
  self.assertIn('#moreDots',h);self.assertIn('#topInitial',h)
 def test_design_preview_and_record_picker(self):
  d=R/'app/src/view-components/hlx-standup/design';m=(d/'hlx-standup-design.model.ts').read_text();p=(d/'hlx-standup-design.component.ts').read_text();h=(d/'hlx-standup-design.component.html').read_text()
  self.assertIn('RxDefinitionPickerType.RegularRecord',m);self.assertIn('RxDefinitionPickerComponent',m);self.assertIn('getComponentPropertyValue',m);self.assertIn('themeProperties',p);self.assertIn('unsubscribe()',p);self.assertIn("color('Primary')",h);self.assertIn("color('Focus')",h)
 def test_association_plan_keys(self):
  plan=json.loads((R/'docs/association-plan.json').read_text());self.assertEqual(len(plan),20)
  for a in plan:
   actual=read(DB/'association'/(a['name']+'.def'));self.assertEqual(actual['name'],NS+a['name']);self.assertEqual(actual['nodeAId'],a['firstRecord']);self.assertEqual(actual['nodeBId'],a['secondRecord']);self.assertEqual(actual['nodeAKeys'],[f['id'] for f in a['firstFields']]);self.assertEqual(actual['nodeBKeys'],[f['id'] for f in a['secondFields']]);self.assertEqual(actual['cardinality'],'ONE_TO_MANY');self.assertFalse(actual['shouldCascadeDelete']);self.assertFalse(actual['enforceReferentialIntegrity']);self.assertEqual(actual['scope'],'BUNDLE')
   one=read(DB/'record'/(a['firstRecord'].split(':',1)[1]+'.def'));two=read(DB/'record'/(a['secondRecord'].split(':',1)[1]+'.def'));af={f['id']:f for f in one['fieldDefinitions']};bf={f['id']:f for f in two['fieldDefinitions']}
   for ak,bk in zip(a['firstFields'],a['secondFields']):
    self.assertEqual(af[ak['id']]['name'],ak['name']);self.assertEqual(bf[bk['id']]['name'],bk['name']);self.assertEqual(af[ak['id']]['resourceType'],bf[bk['id']]['resourceType'])
   self.assertEqual(len(a['firstFields']),len(a['secondFields']));self.assertFalse(a['enforceReferentialIntegrity']);self.assertFalse(a['cascadeDelete'])
   self.assertFalse(a['requiresCompositeKey']);self.assertEqual(len(actual['nodeAKeys']),1);self.assertEqual(len(actual['nodeBKeys']),1)
   if a.get('revisionOnly'):self.assertEqual(actual['nodeAKeys'],[536871000]);self.assertEqual(actual['nodeBKeys'],[536871000])
  self.assertEqual(sum(bool(a.get('revisionOnly')) for a in plan),12)
 def test_revision_association_seed_equivalence(self):
  plan=json.loads((R/'docs/association-plan.json').read_text());seed=json.loads((R/'app/demo/native-seeds.json').read_text())
  for a in plan:
   if not a.get('revisionOnly'):continue
   parents=seed.get(a['firstRecord'].split('Helix Standup ',1)[1],[]);children=seed.get(a['secondRecord'].split('Helix Standup ',1)[1],[])
   revisions=[p['536871000'] for p in parents];self.assertTrue(all(revisions));self.assertEqual(len(set(revisions)),len(revisions))
   for parent in parents:
    expected=[c for c in children if all(parent.get(str(x['id'])) is not None and parent.get(str(x['id']))==c.get(str(y['id'])) for x,y in zip(a['previousKeyPairs']['firstFields'],a['previousKeyPairs']['secondFields']))]
    actual=[c for c in children if c.get('536871000')==parent['536871000']];self.assertEqual(expected,actual,a['name'])
  runtime=(R/'app/src/view-components/hlx-standup/runtime/hlx-standup.component.ts').read_text();self.assertIn('revision = this.uid()',runtime);self.assertGreaterEqual(runtime.count('[N.rev, revision]'),2)
 def test_user_mapping_staging(self):
  import tempfile,subprocess,sys,os,shutil
  with tempfile.TemporaryDirectory() as d:
   staged=Path(d)/'definitions';shutil.copytree(R/'app/legacy-definitions',staged)
   env={**os.environ,'HS_USER_RECORD':'com.example:Directory','HS_USER_LOGIN_FIELD':'123','HS_USER_NAME_FIELD':'456'}
   cmd=[sys.executable,str(R/'tools/configure-view-mapping.py'),str(staged)]
   subprocess.run(cmd,env=env,check=True,capture_output=True)
   props=read(staged/'db/view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']
   self.assertEqual((props['userRecord'],props['userLoginField'],props['userNameField']),('com.example:Directory','123','456'))
   self.assertNotEqual(read(DB/'view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['userRecord'],'com.example:Directory')
   self.assertNotEqual(subprocess.run(cmd,env={**env,'HS_USER_LOGIN_FIELD':'abc'},capture_output=True).returncode,0)
   self.assertNotEqual(subprocess.run(cmd,env={**env,'HS_REPLAY_CHECKPOINTS':'true','HS_REPORTING_MODE':'events'},capture_output=True).returncode,0)
   subprocess.run(cmd,env={**env,'HS_REPLAY_CHECKPOINTS':'true','HS_REPORTING_MODE':'native'},check=True,capture_output=True)
   for name in ('Dashboard','Administration'):
    p=read(staged/('db/view/Helix Standup '+name+'.def'))['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName'];self.assertEqual((p['replayCheckpoints'],p['reportingMode']),('true','native'))
 def test_create_team_only_on_home(self):
  h=(R/'app/src/view-components/hlx-standup/runtime/hlx-standup.component.html').read_text()
  self.assertEqual(h.count('(click)="openCreateTeam()"'),1)
  self.assertIn("*ngIf=\"!adminView&&tab==='home'\" class=\"primary hs-create-action\" (click)=\"openCreateTeam()\"",h)
  settings=h.split('class="hs-settings"',1)[1].split('class="hs-popup-backdrop"',1)[0]
  self.assertNotIn('(click)="openCreateTeam()"',settings)
  self.assertIn('(click)="openCreateMeeting()"',settings)
  self.assertIn('(ngSubmit)="submitCreateMeeting()"',h)
  self.assertNotIn('>+ Standup<',h)
  self.assertIn("(click)=\"createTemplate()\"",h)
  self.assertNotIn("(click)=\"openQuestionAdmin()\"",settings)
  self.assertNotIn("Ändringar gäller kommande möten.",settings)
 def test_ui_source_has_no_definition_files(self):
  self.assertFalse(list((R/'app/src').rglob('*.def')));self.assertFalse(list((R/'app/src').rglob('*.data')));self.assertNotIn('com.hlx.standup:HS',(R/'app/src/view-components/hlx-standup/runtime/hlx-standup.component.ts').read_text())
if __name__=='__main__':unittest.main(verbosity=2)
