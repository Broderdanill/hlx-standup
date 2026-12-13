#!/usr/bin/env python3
import json, os, re, runpy, shutil, subprocess, tempfile, unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1];N=runpy.run_path(str(R/'tools/stage-native-rls.py'));S=N['S'];A=runpy.run_path(str(R/'tools/prepare-native-plan.py'))
class NativeStage(unittest.TestCase):
 def test_stage(self):
  with tempfile.TemporaryDirectory() as t:
   db=Path(t)/'db';shutil.copytree(R/'app/legacy-definitions/db',db)
   for p in (db/'record').iterdir():
    if p.suffix in ('.data','.options'):p.unlink()
   N['stage'](db);rules=list((db/'rule').glob('*.def'));self.assertEqual(len(rules),44)
   container=(db/'container/com.hlx.standup.def').read_text();self.assertEqual(int(re.search(r'num-references : (\d+)',container).group(1)),388);self.assertEqual(container.count('reference {'),388)
   for k in S['KINDS']:
    p=db/'record'/(S['PREFIX']+k+'.def');orig=S['parse']((R/'app/legacy-definitions/db/record'/p.name).read_text());d=S['parse'](p.read_text());self.assertEqual(d['guid'],orig['guid']);self.assertEqual(d['indexDefinitions'],orig['indexDefinitions']);self.assertEqual(len(d['fieldDefinitions']),len(orig['fieldDefinitions'])+1)
    f=d['fieldDefinitions'][-1];self.assertEqual(f['id'],N['FIELD']);self.assertEqual(f['permissions'],[S['perm'](1,'Administrator','CHANGE')]);self.assertEqual(f['permissions'],f['explicitPermissions']);self.assertFalse(f['anyUserAllowedToSubmit'])
    for i,base in enumerate(N['RULES']):
     n=base+' - '+k;q=S['parse']((db/'rule'/(n+'.def')).read_text());self.assertIn(q['name']+'\\',container);self.assertEqual(q['recordDefinitionNames'],[N['NS']+S['PREFIX']+k]);self.assertTrue(q['isEnabled']);self.assertEqual(q['triggerEvent']['eventTypes'],['ON_CREATE','ON_UPDATE']);m={x['assignTarget']:x['expression'] for x in q['actions'][0]['inputMap']};self.assertEqual(m['securityLabel'],'"Standup Readers"');self.assertEqual(m['record'],'$\\ENTRY$');self.assertEqual(q['actions'][0]['actionTypeName'],'setSecurityLabel' if i==0 else 'removeSecurityLabel');self.assertIn('536871090',q['qualification']['expression']);self.assertEqual(m.get('userNames'), '${ruleContext.536871090}' if i==0 else None)
   for p in (db/'association').glob('*.def'):self.assertEqual(p.read_bytes(),(R/'app/legacy-definitions/db/association'/p.name).read_bytes())
 def test_manual_only(self):
  p=subprocess.run(['bash',str(R/'deploy.sh'),'--all','--upgrade','--reactor'],env={**os.environ,'HS_RLS_MODE':'native','HS_UPGRADE':'1'},capture_output=True,text=True);self.assertNotEqual(p.returncode,0);self.assertIn('reviewed manual import',p.stderr)
 def test_plan_unmapped_stays_null(self):
  row=dict(kind='Team',id='ID1',key='T',scope='GLOBAL',revision='rev',category='TEAM',modified='1',proposedReaders=None,reason='review')
  out=A['convert']({'schema':'team-policy-preview-1','url':'http://ars.sandbox:8008','applyAllowed':False,'rows':[row]});self.assertIsNone(out['rows'][0]['readers']);self.assertEqual(out['schema'],1)
  with self.assertRaises(ValueError):A['A']['validate'](out['rows'])
 def test_native_branch(self):
  s=(R/'app/server/com/hlx/standup/server/RlsResource.java').read_text();self.assertIn('if(checked.add(record)&&!strict(record,workflow))',s);b=s.split('if(workflow){\n                // Only change',1)[1].split('}else{',1)[0];self.assertIn('put(r,536871090',b);self.assertNotIn('setPermitted',b);self.assertIn('login.contains(",")',s)
if __name__=='__main__':unittest.main(verbosity=2)
