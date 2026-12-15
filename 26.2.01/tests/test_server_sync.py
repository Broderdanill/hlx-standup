from pathlib import Path
import tempfile,subprocess,sys,unittest
R=Path(__file__).resolve().parents[1]
class Sync(unittest.TestCase):
 def test_idempotent(self):
  with tempfile.TemporaryDirectory() as d:
   java=Path(d)/'bundle/src/main/java/com/hlx/standup/bundle';java.mkdir(parents=True);a=java/'MyApplication.java';a.write_text('class MyApplication extends RxBundle { protected void register() { registerStaticWebResource("/app","/webapp"); } }')
   for _ in range(2):subprocess.run([sys.executable,str(R/'tools/sync-server.py'),d],check=True,capture_output=True)
   self.assertEqual(a.read_text().count('registerRestfulResource'),3);self.assertIn('registerStaticWebResource',a.read_text());self.assertEqual({p.name for p in java.parent.joinpath('server').glob('*.java')},{p.name for p in R.glob('app/server/com/hlx/standup/server/*.java')});self.assertEqual(a.read_text().count('registerService(new com.hlx.standup.server.TeamAclService());'),1);self.assertEqual(a.read_text().count('registerService(new com.hlx.standup.server.DirectoryService());'),1);self.assertEqual(a.read_text().count('registerService(new com.hlx.standup.server.MeetingCommandService());'),1);self.assertEqual(a.read_text().count('registerService(new com.hlx.standup.server.TeamBootstrapService());'),1)
 def test_namespace(self):
  with tempfile.TemporaryDirectory() as d:
   java=Path(d)/'bundle/src/main/java/com/hlx/standup/bundle';java.mkdir(parents=True);(java/'MyApplication.java').write_text('class MyApplication extends RxBundle { protected void register() {} }')
   subprocess.run([sys.executable,str(R/'tools/sync-server.py'),d],check=True,capture_output=True)
   sdk=(R/'config/sdk-target.txt').read_text().strip();ns={'26.2.01':'javax','26.3.01':'jakarta'}[sdk];wrong='jakarta' if ns=='javax' else 'javax'
   for resource in ('PilotResource','AccessResource','RlsResource'):
    s=(java.parent/'server'/(resource+'.java')).read_text();self.assertIn('import '+ns+'.ws.rs.*;',s);self.assertIn('import '+ns+'.ws.rs.core.*;',s);self.assertNotIn(wrong+'.ws.rs',s)
 def test_unknown_activator_rejected(self):
  with tempfile.TemporaryDirectory() as d:self.assertNotEqual(subprocess.run([sys.executable,str(R/'tools/sync-server.py'),d],capture_output=True).returncode,0)
if __name__=='__main__':unittest.main(verbosity=2)
