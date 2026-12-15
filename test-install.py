#!/usr/bin/env python3
import tempfile, subprocess, sys, pathlib, unittest, os
R=pathlib.Path(__file__).resolve().parent
class Install(unittest.TestCase):
 def run_install(self,d,ok=True):
  p=subprocess.run([sys.executable,str(R/'install.py'),str(d)],capture_output=True,text=True)
  self.assertEqual(p.returncode==0,ok,p.stdout+p.stderr)
 def test_fresh_and_repeat(self):
  with tempfile.TemporaryDirectory() as t:
   d=pathlib.Path(t)/'repo';d.mkdir();(d/'.git').mkdir();(d/'.git/config').write_text('keep');(d/'unknown').write_text('keep');self.run_install(d)
   z=d/'26.2.01/release/26.2.01/0.7.1/old.zip';z.parent.mkdir(parents=True);z.write_bytes(b'old');b=d/'26.3.01/.sdk-build/keep';b.parent.mkdir();b.write_text('build');(d/'.gitignore').write_text('old ignore');
   self.run_install(d)
   self.assertEqual(z.read_bytes(),b'old');self.assertEqual(b.read_text(),'build');self.assertEqual((d/'.git/config').read_text(),'keep');self.assertEqual((d/'unknown').read_text(),'keep');self.assertTrue(any(x.joinpath('.gitignore').is_file() for x in d.parent.glob('repo-source-backup-*')))
 def test_retired_rules_backed_up(self):
  with tempfile.TemporaryDirectory() as t:
   d=pathlib.Path(t)/'repo';self.run_install(d)
   namespace={};import ast
   tree=ast.parse((R/'install.py').read_text());retired=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='retired')
   old=d/retired[0];old.write_text('old rule');extra=old.parent/'custom.def';extra.write_text('keep');self.run_install(d)
   self.assertFalse(old.exists());self.assertEqual(extra.read_text(),'keep');self.assertTrue(any((x/retired[0]).is_file() for x in d.parent.glob('repo-source-backup-*')))
 def test_retired_workflow_backed_up(self):
  with tempfile.TemporaryDirectory() as t:
   d=pathlib.Path(t)/'repo';self.run_install(d)
   paths=['app/definitions/db/rule/Helix Standup Meeting Command - execute.def','app/definitions/db/process/Helix Standup Start Direct Meeting Sandbox.def','app/definitions/db/rule/Helix Standup Direct Meeting - initialize children.def','app/definitions/db/process/Helix Standup Start Direct Meeting (sandbox).def','app/definitions/db/record/HS Workflow Probe Result.def','app/definitions/db/rule/HS Probe - Native Create.def','app/definitions/db/process/HS Probe - Native Process.def','app/server/com/hlx/standup/server/WorkflowProbeService.java','app/server/com/hlx/standup/server/NativeMeetingEventWriter.java','tools/native-workflow-probe.py','tools/test-hlx-native-workflow.py','tests/test_native_workflow_probe.py']
   for sdk in ('26.2.01','26.3.01'):
    for rel in paths:(d/sdk/rel).write_text('retired file')
   self.run_install(d)
   for sdk in ('26.2.01','26.3.01'):
    for rel in paths:
     self.assertFalse((d/sdk/rel).exists());self.assertTrue(any((x/sdk/rel).is_file() for x in d.parent.glob('repo-source-backup-*')))
 def test_unknown_sdk_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   d=pathlib.Path(t)/'repo';(d/'26.2.01').mkdir(parents=True);(d/'26.2.01/unrelated').write_text('keep');self.run_install(d,False);self.assertFalse((d/'26.3.01').exists())
 def test_symlink_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   d=pathlib.Path(t)/'repo';d.mkdir();other=pathlib.Path(t)/'other';other.mkdir();(d/'26.3.01').symlink_to(other,target_is_directory=True);self.run_install(d,False);self.assertEqual(list(other.iterdir()),[])
 def test_target_isolation(self):
  for sdk,other in [('26.2.01','26.3.01'),('26.3.01','26.2.01')]:
   env={**os.environ,'HS_SDK_TARGET':other};p=subprocess.run(['bash',str(R/sdk/'doctor.sh')],env=env,capture_output=True,text=True);self.assertNotEqual(p.returncode,0);self.assertIn('targets '+sdk,p.stderr)
 def test_release_paths(self):
  for sdk in ['26.2.01','26.3.01']:
   for mode,folder in [('0','first-deploy'),('1','upgrade')]:
    env={**os.environ,'HS_SDK_TARGET':sdk,'HS_UPGRADE':mode,'HS_RLS_MODE':'legacy'};p=subprocess.run(['bash','-c','source "$1" && printf "%s" "$RELEASE_DIR"','bash',str(R/sdk/'tools/common.sh')],env=env,capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(p.stdout,str(R/sdk/'release'/sdk/'0.10.69'/folder))
if __name__=='__main__':unittest.main(verbosity=2)
