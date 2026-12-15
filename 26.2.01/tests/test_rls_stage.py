import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, unittest, zipfile
R=pathlib.Path(__file__).resolve().parents[1]
M=runpy.run_path(str(R/'tools/stage-rls.py')); A=runpy.run_path(str(R/'tools/rls-admin.py'))
class Rls(unittest.TestCase):
 def staged(self,tmp):
  db=pathlib.Path(tmp)/'db';shutil.copytree(R/'app/legacy-definitions/db',db)
  for p in (db/'record').iterdir():
   if p.suffix in ('.data','.options'):p.unlink()
  M['stage'](db);return db
 def test_all_records_and_no_public_field_access(self):
  with tempfile.TemporaryDirectory() as t:
   db=self.staged(t)
   for k in M['KINDS']:
    rel='record/Helix Standup '+k+'.def';a=M['parse']((R/'app/legacy-definitions/db'/rel).read_text());b=M['parse']((db/rel).read_text())
    self.assertEqual(b['guid'],a['guid']);self.assertEqual(b['indexDefinitions'],a['indexDefinitions']);self.assertEqual([x['id'] for x in b['fieldDefinitions']],[x['id'] for x in a['fieldDefinitions']]);self.assertEqual(b['securityLabels'][0]['name'],'Standup Readers');self.assertFalse(b['allowNonAdminToDeleteRecordInstances'])
    for f in b['fieldDefinitions']:
     self.assertFalse(f['anyUserAllowedToSubmit']);self.assertEqual(f['permissions'],f['explicitPermissions']);self.assertEqual({(p['ownerId']['value'],p['type']) for p in f['permissions'] if p['ownerId']['value']!=1},{(60020,'VIEW')})
   for p in (db/'association').glob('*.def'):self.assertEqual(p.read_bytes(),(R/'app/legacy-definitions/db/association'/p.name).read_bytes())
   for p in (db/'record').glob('*Server Pilot*.def'):self.assertEqual(p.read_bytes(),(R/'app/legacy-definitions/db/record'/p.name).read_bytes())
 def test_no_seed_or_unknown_record(self):
  with tempfile.TemporaryDirectory() as t:
   db=pathlib.Path(t)/'db';shutil.copytree(R/'app/legacy-definitions/db',db)
   with self.assertRaises(ValueError):M['stage'](db)
   for p in (db/'record').iterdir():
    if p.suffix in ('.data','.options'):p.unlink()
   shutil.copyfile(db/'record/Helix Standup Team.def',db/'record/Helix Standup Unknown.def')
   with self.assertRaises(ValueError):M['stage'](db)
 def test_acl_explicit_and_inventory(self):
  r=dict(kind='Event',id='ID1',key='key',scope='scope',revision='rev',category='event',modified='123',readers=None)
  with self.assertRaises(ValueError):A['validate']([r])
  A['validate']([r],False)
  plan=[dict(r,readers=['alice'])]; A['exact'](plan,[r]);A['validate']([dict(r,readers=[])])
  for bad in ([dict(r,readers=['alice','ALICE'])],[dict(r,readers=[''])],[plan[0],plan[0]]):
   with self.assertRaises(ValueError):A['validate'](bad)
  for current in ([],[dict(r,modified='124')],[dict(r,scope='other')]):
   with self.assertRaises(ValueError):A['exact'](plan,current)
 def test_strict_auto_deploy_rejected_before_sdk(self):
  env={**os.environ,'HS_RLS_MODE':'strict','HS_UPGRADE':'1'}
  p=subprocess.run(['bash',str(R/'deploy.sh'),'--all','--upgrade','--reactor'],env=env,capture_output=True,text=True)
  self.assertNotEqual(p.returncode,0);self.assertIn('reviewed manual import',p.stderr)
 def test_distinct_paths(self):
  env={**os.environ,'HS_RLS_MODE':'strict','HS_UPGRADE':'1'}
  p=subprocess.run(['bash','-c','source "$1" && echo "$RELEASE_DIR" && project_path app','bash',str(R/'tools/common.sh')],env=env,capture_output=True,text=True,check=True)
  self.assertIn('upgrade-strict-rls',p.stdout);self.assertIn('0.10.69-strict-rls/smart-app',p.stdout)
if __name__=='__main__':unittest.main(verbosity=2)
