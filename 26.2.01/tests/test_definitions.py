import json,re,unittest,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]; DB=R/'app/definitions/db'; NS='com.hlx.standup:'
def read(p):return json.loads('\n'.join(re.findall(r'^   definition     : (.*)$',p.read_text(),re.M)))
def parts(p,k):return ''.join(re.findall(r'^   '+k+r'\s+: (.*)$',p.read_text(),re.M)).replace('\x01','\n')
class Definitions(unittest.TestCase):
 def test_records(self):
  files=list((DB/'record').glob('*.def'));self.assertEqual(len(files),20);ids=set();legacy={'Team','Template','Profile','Event','Text'}
  schema=(R/'app/src/shared/native-schema.ts').read_text();native=json.loads(re.search(r'export const N=(.*?) as const;',schema,re.S).group(1));spec=json.loads(re.search(r'export const nativeFields:Record<string,NativeKey\[\]>=(.*?);',schema,re.S).group(1));
  for f in files:
   d=read(f);self.assertEqual(d['name'],NS+f.stem);self.assertEqual(d['overlayGroupId'],'1');self.assertNotIn(d['guid'],ids);ids.add(d['guid']);kind=f.stem.removeprefix('Helix Standup ');fields={x['id']:x for x in d['fieldDefinitions']};self.assertEqual(len(fields),len(d['fieldDefinitions']));self.assertEqual(set(fields),{1,2,3,4,5,6,7,8,16,379,536870913,536870914,536870915,536870916,536870918,536870919}|({536870917} if kind in legacy else set())|{native[x] for x in spec[kind]});
   if kind in legacy:self.assertEqual(fields[536870917]['fieldOption'],'OPTIONAL')
   else:self.assertNotIn(536870917,fields)
   self.assertEqual(fields[native['rev']]['resourceType'].rsplit('.',1)[-1],'CharacterFieldDefinition')
  avatar=read(DB/'record/Helix Standup User Profile.def');self.assertEqual(next(f for f in avatar['fieldDefinitions'] if f['name']=='Avatar')['maxLength'],16384)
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
  p=DB/'container/com.hlx.standup.def';s=p.read_text();refs=re.findall(r'reference \{.*?\n\}',s,re.S);self.assertEqual(len(refs),169);self.assertIn('num-references : 169',s);self.assertNotIn('kanban',s.lower());names=[x.stem for x in (DB/'record').glob('*.def')]+[x.stem for x in (DB/'view').glob('*.def')];self.assertEqual({m.group(2) for m in re.finditer(r'4\\(\d+)\\(com\.hlx\.standup:[^\\]+)\\',s)},{NS+x for x in names});self.assertTrue(all(int(m.group(1))==len(m.group(2)) for m in re.finditer(r'4\\(\d+)\\(com\.hlx\.standup:[^\\]+)\\',s)))
 def test_simplified_ui(self):
  rt=R/'app/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  for token in ['timerState','timerVisible','d.timer','d.warning','d.limit','toggleSound','Presentera','Fokusläge']:
   self.assertNotIn(token,h)
  for token in ['AudioContext','createOscillator','checkSound','toggleSound']:
   self.assertNotIn(token,ts)
  self.assertIn('meetingSeconds(this.current,this.now)',ts);self.assertIn("navigateSpeaker('previous')",h);self.assertIn('navigationLocked',h);self.assertIn('hs-theme-button',h);self.assertIn('hs-home-list',h)
 def test_regression_86(self):
  rt=R/'app/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  refs=set(re.findall(r'#([A-Za-z_$][\w$]*)[\s>]',h));calls=set(re.findall(r'(?<![.\w])([A-Za-z_$][\w$]*)\s*\(',h));self.assertFalse(refs & calls,refs & calls)
  self.assertIn('else speakerInitials',h);self.assertNotIn('uploadAvatar(m',h);self.assertIn('uploadPersonalAvatar($event)',h);self.assertIn('savePersonalAvatar()',h);self.assertIn('map(({avatar,...member})=>member)',ts)
  self.assertEqual(read(DB/'view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['userRecord'],'ARS:User')
 def test_avatar_template_entity_regression(self):
  rt=R/'app/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  self.assertIn('*ngIf="showProfileMenuAvatar; else moreDots"',h)
  self.assertIn('get showProfileMenuAvatar():boolean',ts)
  # Raw &&identifier; can be lexed as an unknown named HTML entity.
  self.assertFalse(re.findall(r'&&[A-Za-z][A-Za-z0-9]*;',h))
  self.assertIn('#moreDots',h);self.assertIn('#topInitial',h)
 def test_design_preview_and_record_picker(self):
  d=R/'app/src/view-components/hlx-standup/design';m=(d/'hlx-standup-design.model.ts').read_text();p=(d/'hlx-standup-design.component.ts').read_text();h=(d/'hlx-standup-design.component.html').read_text()
  self.assertIn('RxDefinitionPickerType.RegularRecord',m);self.assertIn('RxDefinitionPickerComponent',m);self.assertIn('getComponentPropertyValue',m);self.assertIn('themeProperties',p);self.assertIn('unsubscribe()',p);self.assertIn("color('Primary')",h);self.assertIn("color('Focus')",h)
 def test_association_plan_keys(self):
  plan=json.loads((R/'docs/association-plan.json').read_text());self.assertEqual(len(plan),17)
  for a in plan:
   one=read(DB/'record'/(a['firstRecord'].split(':',1)[1]+'.def'));two=read(DB/'record'/(a['secondRecord'].split(':',1)[1]+'.def'));af={f['id']:f for f in one['fieldDefinitions']};bf={f['id']:f for f in two['fieldDefinitions']}
   for ak,bk in zip(a['firstFields'],a['secondFields']):
    self.assertEqual(af[ak['id']]['name'],ak['name']);self.assertEqual(bf[bk['id']]['name'],bk['name']);self.assertEqual(af[ak['id']]['resourceType'],bf[bk['id']]['resourceType'])
   self.assertEqual(len(a['firstFields']),len(a['secondFields']));self.assertFalse(a['enforceReferentialIntegrity']);self.assertFalse(a['cascadeDelete'])
   if a['requiresCompositeKey']:self.assertEqual(a['firstFields'][-1]['id'],536871000);self.assertEqual(a['secondFields'][-1]['id'],536871000)
 def test_user_mapping_staging(self):
  import tempfile,subprocess,sys,os,shutil
  with tempfile.TemporaryDirectory() as d:
   staged=Path(d)/'definitions';shutil.copytree(R/'app/definitions',staged)
   env={**os.environ,'HS_USER_RECORD':'com.example:Directory','HS_USER_LOGIN_FIELD':'123','HS_USER_NAME_FIELD':'456'}
   cmd=[sys.executable,str(R/'tools/configure-view-mapping.py'),str(staged)]
   subprocess.run(cmd,env=env,check=True,capture_output=True)
   props=read(staged/'db/view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']
   self.assertEqual((props['userRecord'],props['userLoginField'],props['userNameField']),('com.example:Directory','123','456'))
   self.assertNotEqual(read(DB/'view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['userRecord'],'com.example:Directory')
   self.assertNotEqual(subprocess.run(cmd,env={**env,'HS_USER_LOGIN_FIELD':'abc'},capture_output=True).returncode,0)
 def test_ui_source_has_no_definition_files(self):
  self.assertFalse(list((R/'app/src').rglob('*.def')));self.assertFalse(list((R/'app/src').rglob('*.data')));self.assertNotIn('com.hlx.standup:HS',(R/'app/src/view-components/hlx-standup/runtime/hlx-standup.component.ts').read_text())
if __name__=='__main__':unittest.main(verbosity=2)
