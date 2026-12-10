import json,re,unittest,xml.etree.ElementTree as ET
from pathlib import Path
R=Path(__file__).resolve().parents[1]; DB=R/'app/definitions/db'; NS='com.hlx.standup:'
def read(p):return json.loads('\n'.join(re.findall(r'^   definition     : (.*)$',p.read_text(),re.M)))
def parts(p,k):return ''.join(re.findall(r'^   '+k+r'\s+: (.*)$',p.read_text(),re.M)).replace('\x01','\n')
class Definitions(unittest.TestCase):
 def test_records(self):
  files=list((DB/'record').glob('*.def'));self.assertEqual(len(files),5);ids=set()
  for f in files:
   d=read(f);self.assertEqual(d['name'],NS+f.stem);self.assertEqual(d['overlayGroupId'],'1');self.assertNotIn(d['guid'],ids);ids.add(d['guid']);self.assertEqual([x['id'] for x in d['fieldDefinitions']], [1,2,3,4,5,6,7,8,16,379,*range(536870913,536870920)]);self.assertEqual(d['fieldDefinitions'][-3]['maxLength'],0)
 def test_seeds(self):
  for f,num in [('Helix Standup Team',4),('Helix Standup Profile',5),('Helix Standup Template',4)]:
   p=DB/'record'/(f+'.data');m=ET.fromstring(parts(p,'data-mapping'));rows=ET.fromstring(parts(p,'data'));self.assertEqual(len(rows),num);self.assertEqual(next(x for x in m.iter() if x.tag.endswith('form')).attrib['formName'],NS+f)
   mapped={x.attrib['name']:int(y.attrib['arFieldId']) for x in m.iter() if x.tag.endswith('element') and 'name' in x.attrib for y in x if y.tag.endswith('fieldMapping')};self.assertEqual(len(mapped),17)
   for row in rows:
    vals={mapped[x.tag]:x.text for x in row};self.assertTrue(vals[379]);self.assertEqual(vals[536870919],'Y');self.assertIsInstance(json.loads(vals[536870917]),dict)
  self.assertFalse((DB/'record/Helix Standup Event.data').exists())
 def test_relations(self):
  load=lambda n:json.loads((R/'app/demo'/('Helix Standup '+n+'.json')).read_text());teams=load('Team');p=load('Profile');t=load('Template');self.assertEqual(set(x[3] for x in p),set(x[0] for x in teams));self.assertTrue(all(x[4]['template'] in {y[0] for y in t} for x in p));self.assertIn('STANDARD',{x[0] for x in t});self.assertEqual({x[4]['timer'] for x in p},{'up','down','off','color'})
 def test_views(self):
  v=read(DB/'view/Helix Standup Dashboard.def');s=read(DB/'view/BMC Modern Shell.def');c=v['componentDefinitions'][0]['componentDefinitions'][0];self.assertEqual(c['type'],'com-hlx-standup-meeting');self.assertNotIn('currentUser',c['propertiesByName']);self.assertEqual(s['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['viewDefinitionName'],v['guid']);self.assertEqual({c['propertiesByName'][x] for x in ['teamRecord','templateRecord','profileRecord','eventRecord']},{NS+x for x in ['Helix Standup Team','Helix Standup Template','Helix Standup Profile','Helix Standup Event']})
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
  p=DB/'container/com.hlx.standup.def';s=p.read_text();refs=re.findall(r'reference \{.*?\n\}',s,re.S);self.assertEqual(len(refs),49);self.assertIn('num-references : 49',s);self.assertNotIn('kanban',s.lower());names=[x.stem for x in (DB/'record').glob('*.def')]+[x.stem for x in (DB/'view').glob('*.def')];self.assertEqual({m.group(2) for m in re.finditer(r'4\\(\d+)\\(com\.hlx\.standup:[^\\]+)\\',s)},{NS+x for x in names});self.assertTrue(all(int(m.group(1))==len(m.group(2)) for m in re.finditer(r'4\\(\d+)\\(com\.hlx\.standup:[^\\]+)\\',s)))
 def test_simplified_ui(self):
  rt=R/'library/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  for token in ['timerState','timerVisible','d.timer','d.warning','d.limit','toggleSound','Presentera','Fokusläge']:
   self.assertNotIn(token,h)
  for token in ['AudioContext','createOscillator','checkSound','toggleSound']:
   self.assertNotIn(token,ts)
  self.assertIn('meetingSeconds(this.current,this.now)',ts);self.assertIn("navigateSpeaker('previous')",h);self.assertIn('navigationLocked',h);self.assertIn('hs-theme-button',h);self.assertIn('hs-home-list',h)
 def test_regression_86(self):
  rt=R/'library/src/view-components/hlx-standup/runtime';h=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
  refs=set(re.findall(r'#([A-Za-z_$][\w$]*)[\s>]',h));calls=set(re.findall(r'(?<![.\w])([A-Za-z_$][\w$]*)\s*\(',h));self.assertFalse(refs & calls,refs & calls)
  self.assertIn('else speakerInitials',h);self.assertNotIn('uploadAvatar(m',h);self.assertIn('uploadPersonalAvatar($event)',h);self.assertIn('savePersonalAvatar()',h);self.assertIn('map(({avatar,...member})=>member)',ts)
  self.assertEqual(read(DB/'view/Helix Standup Dashboard.def')['componentDefinitions'][0]['componentDefinitions'][0]['propertiesByName']['userRecord'],'ARS:User')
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
 def test_library_has_no_app_owned_records(self):
  self.assertFalse(list((R/'library').rglob('*.def')));self.assertFalse(list((R/'library').rglob('*.data')));self.assertNotIn('com.hlx.standup:HS',(R/'library/src/view-components/hlx-standup/runtime/hlx-standup.component.ts').read_text())
if __name__=='__main__':unittest.main(verbosity=2)
