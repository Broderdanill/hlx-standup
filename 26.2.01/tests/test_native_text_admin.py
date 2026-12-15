#!/usr/bin/env python3
"""Structural regression checks for native text administration (not a Helix runtime test)."""
import json,re,runpy,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
G=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));A=runpy.run_path(str(R/'tools/native-text-admin.py'));DB=R/'app/definitions/db'
parse=G['S']['parse'];perm=A['PERM']

def read(name):return parse((DB/'view'/(name+'.def')).read_text())
def walk(obj):
 yield obj
 for child in obj.get('componentDefinitions',[]):yield from walk(child)

class TextAdmin(unittest.TestCase):
 def test_seed_catalogue(self):
  want=A['catalogue'](R);p=DB/'record'/(A['TEXT']+'.data');name,fields,rows=G['seed_signature'](p.read_text());self.assertEqual(name,A['NS']+A['TEXT'])
  self.assertEqual(len(rows),len(want));self.assertEqual(len({r[379] for r in rows}),len(want));self.assertEqual([r[536871042] for r in rows],[r['key'] for r in want]);self.assertEqual([int(r[536871040]) for r in rows],list(range(len(want))))
  d=parse(p.with_suffix('.def').read_text());self.assertLessEqual(set(fields.values()),{f['id'] for f in d['fieldDefinitions']})
  for r in rows:
   self.assertEqual(r[379],G['guid'](name+':'+r[536871042]));self.assertEqual(r[536870913],r[379]);self.assertEqual(r[536870915],A['CATEGORY']);self.assertEqual(r[536870916],A['SCOPE']);self.assertEqual(r[536870919],'Y');self.assertEqual(r[536871000],A['REVISION']);self.assertIsNone(r[536871043]);self.assertEqual(r[8],r[536871042].split(':',1)[1]);self.assertEqual(r[536871090],','.join(G['ACCOUNTS']))
  self.assertFalse((DB/'record/Helix Standup Text.data').exists(),'No parent manifest for the new independent rows')
  self.assertTrue(all(not f['anyUserAllowedToSubmit'] for f in d['fieldDefinitions']))
  public=set()
  for f in d['fieldDefinitions']:
   self.assertFalse(any(p['ownerId']['value']!=1 and p['type']=='CHANGE' for p in f['permissions']))
   if any(p['ownerId']['value']==0 for p in f['permissions']):
    self.assertIn(G['S']['perm'](0,'Public','VIEW'),f['permissions']);public.add(f['id'])
  self.assertEqual(public,A['PUBLIC_TEXT_FIELDS']);self.assertNotIn(536871090,public)
  self.assertTrue(any(x['indexFieldIds']==[536870913] and x['unique'] for x in d['indexDefinitions']))
  field=next(f for f in d['fieldDefinitions'] if f['id']==536871043);self.assertEqual(field['maxLength'],500);self.assertIn(G['S']['perm'](1,'Administrator','CHANGE'),field['permissions'])
 def test_view_wiring(self):
  gridv,editv=read('Helix Standup Administration'),read(A['EDITOR']);shell=read('BMC Modern Shell');rec=parse((DB/'record'/(A['TEXT']+'.def')).read_text())
  names=(DB/'container/com.hlx.standup.def').read_text()
  ids=set()
  for view in (gridv,editv):
   self.assertEqual(names.count(view['name']+'\\'),1)
   for n in walk(view):
    self.assertEqual(n['permissions'],perm);self.assertNotIn(n['guid'],ids);ids.add(n['guid'])
    if n.get('layout'):
     for outlet in json.loads(n['layout'])['outlets']:
      for col in outlet['columns']:
       self.assertLessEqual(set(col['children']),{c['guid'] for c in n['componentDefinitions']})
  panel=gridv['componentDefinitions'][0];self.assertEqual(panel['type'],'rx-tab-panel')
  tabs=panel['componentDefinitions'];self.assertEqual([x['propertiesByName']['label'] for x in tabs],['Statistik','Frågemallar','Texter'])
  self.assertTrue(all(x['type']=='rx-tab-container' for x in tabs));self.assertEqual(tabs[0]['componentDefinitions'][0]['propertiesByName']['mode'],'admin-stats');self.assertEqual([x['type'] for x in tabs[1]['componentDefinitions']],['rx-action-button','rx-action-button','rx-action-button','rx-record-grid'])
  self.assertTrue(tabs[0]['componentDefinitions'][0]['propertiesByName']['fullPage']=='false')
  self.assertFalse((DB/'view'/(A['GRID']+'.def')).exists());self.assertNotIn(A['NS']+A['GRID']+'\\',names)
  texttab=tabs[2];grid=next(x for x in texttab['componentDefinitions'] if x['type']=='rx-record-grid');editor=editv['componentDefinitions'][0]
  self.assertEqual([x['propertiesByName']['label'] for x in texttab['componentDefinitions'] if x['type']=='rx-action-button'],['Redigera','Uppdatera'])
  self.assertEqual(grid['type'],'rx-record-grid');self.assertEqual(editor['type'],'rx-record-editor')
  for x in (grid,editor):self.assertEqual(x['propertiesByName']['recordDefinitionName'],rec['guid'])
  self.assertIn('UI_TEXT',grid['propertiesByName']['filterExpression']);self.assertEqual(grid['propertiesByName']['enableRowSelection'],'single')
  self.assertEqual(editv['inputParams'],[{'name':'Text Row ID'}]);self.assertEqual(editor['propertiesByName']['recordInstanceId'],'${view.inputParams.Text Row ID}')
  fields={int(x['propertiesByName']['fieldId']):x for x in walk(editor) if x.get('type') in ('rx-textarea-field','rx-character-field')}
  self.assertEqual(set(fields),{8,536871042,536871043});self.assertEqual(fields[8]['propertiesByName']['disabled'],'1');self.assertEqual(fields[536871042]['propertiesByName']['disabled'],'1');self.assertEqual(fields[536871043]['propertiesByName']['disabled'],'0')
  self.assertEqual({x['propertiesByName']['name'] for x in walk(editor) if x.get('type')=='rx-action'},{'rxSaveAction','rxCloseViewAction'})
  self.assertEqual({x['propertiesByName']['name'] for x in walk(texttab) if x.get('type')=='rx-action'},{'rxOpenViewAction','rxRefreshAction'})
  op=next(x['propertiesByName'] for x in walk(texttab) if x.get('type')=='rx-action' and x['propertiesByName']['name']=='rxOpenViewAction');self.assertEqual(op['viewDefinitionName'],editv['guid']);self.assertEqual(op['viewParams.Text Row ID'],'${view.components.'+grid['guid']+'.firstSelectedRow.379}')
  menu=[x for x in walk(shell) if x.get('propertiesByName',{}).get('viewDefinitionName')==gridv['guid']];self.assertEqual(len(menu),1);self.assertEqual(menu[0]['permissions'],perm)
 def test_native_template_admin(self):
  admin=read('Helix Standup Administration');tab=admin['componentDefinitions'][0]['componentDefinitions'][1];grid=next(c for c in tab['componentDefinitions'] if c['type']=='rx-record-grid');record=parse((DB/'record/Helix Standup Template.def').read_text());self.assertEqual(grid['propertiesByName']['recordDefinitionName'],record['guid']);self.assertEqual([x['propertiesByName']['fieldId'] for x in grid['componentDefinitions']],['536870914','536871092','379'])
  fields={f['id']:f for f in record['fieldDefinitions']};self.assertEqual(fields[536871092]['name'],'Template Questions');self.assertEqual(fields[536871092]['maxLength'],4000);self.assertEqual({(p['ownerId']['value'],p['type']) for p in fields[536871092]['permissions']},{(1,'CHANGE'),(0,'VIEW'),(60020,'VIEW')});self.assertFalse(fields[536871092]['anyUserAllowedToSubmit'])
  for name,mode,expected in [('Helix Standup Edit Template','EDIT',{536870914,536871092}),('Helix Standup Create Template','CREATE',{8,536871092})]:
   v=read(name);ed=v['componentDefinitions'][0];self.assertEqual(ed['type'],'rx-record-editor');self.assertEqual(ed['propertiesByName']['mode'],mode);self.assertEqual(ed['propertiesByName']['recordDefinitionName'],record['guid']);self.assertEqual({int(x['propertiesByName']['fieldId']) for x in walk(ed) if x['type'] in ('rx-textarea-field','rx-character-field')},expected);self.assertEqual({x['propertiesByName']['name'] for x in walk(ed) if x.get('type')=='rx-action'},{'rxSaveAction','rxCloseViewAction'});self.assertTrue(all(x['permissions']==perm for x in walk(v)));self.assertIn(v['name']+'\\',(DB/'container/com.hlx.standup.def').read_text())
  _,_,rows=G['seed_signature']((DB/'record/Helix Standup Template.data').read_text());_,_,children=G['seed_signature']((DB/'record/Helix Standup Template Question.data').read_text())
  for row in rows:self.assertEqual(row[536871092].split('\n'),[q[536871041] for q in sorted(children,key=lambda q:int(q[536871040])) if q[536870916]==row[536870913]])
 def test_native_retirement_guard(self):
  rule=parse((DB/'rule/Helix Standup Team Profile - validate retirement.def').read_text());self.assertEqual(rule['triggerEvent']['eventTypes'],['ON_UPDATE']);self.assertEqual(rule['triggerEvent']['executionOrder'],435);self.assertEqual(rule['qualification']['expression'],G['changed'](536870919));self.assertTrue(rule['actions'][0]['runAsUser']);self.assertEqual(rule['actions'][0]['outputMap'],[])
 def test_no_custom_editor_in_installed_mode(self):
  folder=R/'app/src/view-components/hlx-standup/runtime';ts=(folder/'hlx-standup.component.ts').read_text();html=(folder/'hlx-standup.component.html').read_text()
  self.assertIn('if (!this.adminView || this.nativeTextAdmin || !this.actionable',ts);self.assertIn('if (!this.adminView || this.nativeTextAdmin)',ts);self.assertIn('*ngIf="!nativeTextAdmin" [class.active]="tab===\'texts\'"',html);self.assertIn("*ngIf=\"adminView&&isAdministrator&&!nativeTextAdmin&&tab==='texts'\"",html)
if __name__=='__main__':unittest.main(verbosity=2)
