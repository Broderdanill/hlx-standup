from pathlib import Path
import unittest,runpy,json,re
R=Path(__file__).resolve().parents[1];G=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));parse=G['S']['parse'];D=R/'app/definitions/db';spec=runpy.run_path(str(R/'tools/direct-meeting-start.py'))
class DirectStart(unittest.TestCase):
 def test_permissions(self):
  for i,k in enumerate(spec['KINDS']):
   d=parse((D/'record'/('Helix Standup '+k+'.def')).read_text());fs={f['id']:f for f in d['fieldDefinitions']}
   self.assertEqual({f['id'] for f in fs.values() if f['anyUserAllowedToSubmit']},spec['SUBMIT'][i]);self.assertFalse(d['allowNonAdminToDeleteRecordInstances']);self.assertEqual({l['id'] for l in d['securityLabels']},{60020})
   for f in fs.values():
    self.assertFalse(any(p['ownerId']['value']==0 for p in f['permissions']))
    readers={(p['ownerId']['value'],p['type']) for p in f['permissions'] if p['ownerId']['value']!=1}
    self.assertEqual(readers,set() if f['id']==536871090 else {(60020,'CHANGE' if f['id']==536871068 else 'VIEW')})
   self.assertEqual({tuple(x['indexFieldIds']) for x in d['indexDefinitions'] if x['unique']},{(536870913,),(536870916,) if i==0 else (536870916,536871040)})
   rule=parse((D/'rule'/('Helix Standup '+k+' - validate.def')).read_text());self.assertEqual(rule['triggerEvent']['eventTypes'],['ON_CREATE']);self.assertEqual(rule['qualification']['expression'],'1 = 1');self.assertTrue(rule['actions'][0]['runAsUser']);self.assertEqual(rule['actions'][0]['inputMap'][0]['expression'],r'$\ENTRY$')
 def test_process(self):
  p=parse((D/'process'/'Helix Standup Start Meeting.def').read_text());self.assertTrue(p['runAsUser'] and p['synchronous'] and p['isEnabled']);self.assertEqual([x['name'] for x in p['inputParams']],['Profile ID','Meeting ID'])
  def walk(entries):
   for x in entries:yield x;yield from walk(x.get('flowElements',[]))
  tasks=[x for x in walk(p['flowElements']) if x['resourceType'].endswith('ServiceTaskDefinition')]
  self.assertEqual([x['actionTypeName'] for x in tasks],['com.hlx.standup:Validate Direct Meeting Input','createRecord','com.hlx.standup:Read Direct Meeting By Identity','createRecord','createRecord','updateRecord']);self.assertTrue(all(x['runAsUser'] for x in tasks))
  for x in tasks[3:5]:self.assertEqual({a['assignTarget'] for a in x['inputMap']},{'recordDefinitionName','values["2"]','values["8"]','values["536870916"]','values["536871040"]'})
  self.assertEqual({a['assignTarget'] for a in tasks[-1]['inputMap']},{'recordDefinitionName','recordID','values["536871068"]'})
  self.assertFalse((D/'rule'/'Helix Standup Direct Meeting - initialize children.def').exists())
  self.assertEqual({x['assignTarget'] for x in tasks[1]['inputMap']},{'recordDefinitionName','values["2"]','values["8"]','values["536871017"]','values["536871019"]'})
  self.assertEqual({x['assignTarget']:x['expression'] for x in tasks[-1]['inputMap']}['recordID'],'${activityResults.'+tasks[2]['guid']+'.output.recordId}')
  q=parse((D/'rule'/'Helix Standup Direct Meeting - publish.def').read_text());self.assertEqual(q['triggerEvent']['eventTypes'],['ON_UPDATE']);self.assertIn('536871068',q['qualification']['expression']);self.assertTrue(q['actions'][0]['runAsUser'])
 def test_layout_and_names(self):
  def validate(p):
   layout=json.loads(p['layout'])['cells'];ids=[c['id'] for c in layout]
   self.assertEqual(len(ids),len(set(ids)))
   self.assertEqual(set(ids),{e['guid'][3:] for e in p['flowElements']})
   for e in p['flowElements']:
    if e.get('flowElements'):validate(e)
  c=(D/'container/com.hlx.standup.def').read_text()
  for folder in ('rule','process'):
   for path in (D/folder).glob('*.def'):
    d=parse(path.read_text());self.assertEqual(d['name'],'com.hlx.standup:'+path.stem)
    self.assertRegex(path.stem,r'^[A-Za-z0-9 _-]+$');self.assertTrue(path.stem.startswith('Helix Standup '));self.assertEqual(c.count(d['name']+'\\'),1)
    if folder=='process':validate(d)
  self.assertFalse(any('initialize children' in x.name for x in (D/'rule').glob('*.def')))
 def test_registration(self):
  c=(D/'container/com.hlx.standup.def').read_text()
  for folder,pattern in [('record','Helix Standup Direct *.def'),('association','Helix Standup Direct *.def'),('rule','Helix Standup Direct *.def'),('process','Helix Standup Start Meeting.def')]:
   for path in (D/folder).glob(pattern):self.assertEqual(c.count(parse(path.read_text())['name']+'\\'),1)
 def test_snapshot_response(self):
  source=(R/'app/server/com/hlx/standup/server/AccessResource.java').read_text()
  body=source.split('public Response directState(',1)[1].split('static String probe(',1)[0]
  self.assertNotIn('throw new WebApplicationException',body)
  for status in (403,404,409,503):self.assertIn(f'Response.status({status}).build()',body)
  self.assertIn('if(access.isEmpty())return Response.status(404).build()',body)
  self.assertIn('if(snapshot.isEmpty())return Response.status(404).build()',body)
  self.assertIn('new DirectMeetingReader(store,true).load(login,identity)',body)
  self.assertIn('Response.ok(Map.of(',body)
if __name__=='__main__':unittest.main(verbosity=2)
