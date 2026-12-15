#!/usr/bin/env python3
"""Check the package validator with synthetic archive shapes, not actual BMC bundles."""
from pathlib import Path
from zipfile import ZipFile
import io, tempfile, os, sys, subprocess, unittest
R=Path(__file__).resolve().parents[1]
class Upgrade(unittest.TestCase):
 def check_archive(self,seeds,mode,success,frontend=True,legacy=False,drop_indexes=False,server=True,wrong_rest=False,bad_assoc=False,strict=False,strict_archive=False,native=False,native_archive=False,corrupt_seed=False,ignore_rules=False,drop_rule=False):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'fixture.zip'; jar=io.BytesIO()
   with ZipFile(jar,'w') as j:
    j.writestr('META-INF/MANIFEST.MF','Bundle-SymbolicName: com.hlx.standup\nBundle-Version: 0.10.69\nRxBundle-IsApplication: true\nRxBundle-Dependencies: '+('com.hlx.standup.lib;0.10.69' if legacy else 'standardlib;26.2.01-SNAPSHOT')+'\n')
    if server:
     ns={'26.2.01':b'javax/ws/rs/','26.3.01':b'jakarta/ws/rs/'}[(R/'config/sdk-target.txt').read_text().strip()]
     if wrong_rest: ns=b'jakarta/ws/rs/' if ns==b'javax/ws/rs/' else b'javax/ws/rs/'
     for c in ('PilotResource','PilotStore','MeetingMachine','AccessResource','MembershipReader','RosterAccess','RlsResource','TeamAclService','DirectoryService','MeetingCommandService','NativeMeetingCommands','NativeMeetingEventReader','NativeMeetingHistory','NativeMeetingStateProjection','NativeMeetingStartSnapshot','MeetingEventRows','NativeMeetingWorkflowPlan','DirectMeetingState','DirectMeetingRows','DirectMeetingPreview','DirectMeetingReader','DirectMeetingStartService','TeamBootstrapService','ConfigurationCommandService'):
      data=b'fixture'+ns+b'Path '+ns+b'core/SecurityContext' if c in ('PilotResource','AccessResource','RlsResource') else b'fixture'
      j.writestr('com/hlx/standup/server/'+c+'.class',data)
    if frontend:
     j.writestr('web/remoteEntry.js','// synthetic fixture')
     j.writestr('web/com-hlx-standup.json','{"viewComponents":["com-hlx-standup-app-meeting"]}')
   with ZipFile(p,'w') as z:
    z.writestr('com.hlx.standup-0.10.69.jar',jar.getvalue())
    base=R/'app/legacy-definitions'
    if native_archive and seeds:
     base=R/'app/definitions'
    elif strict_archive or native_archive:
     import shutil,runpy
     base=Path(td)/'definitions';shutil.copytree(R/'app/legacy-definitions',base)
     for f in (base/'db/record').iterdir():
      if f.suffix in ('.data','.options'):f.unlink()
     runpy.run_path(str(R/'tools'/('stage-native-rls.py' if native_archive else 'stage-rls.py')))['stage'](base/'db')
    for f in base.rglob('*'):
     if f.is_file() and (seeds or f.suffix not in ('.data','.options')):
      if corrupt_seed and f.name=='Helix Standup Team.data':
       data=f.read_text().replace('test_user','fake_user',1);self.assertNotEqual(data,f.read_text());z.writestr(str(f.relative_to(base)),data)
      elif ignore_rules and f.name=='Helix Standup Team.options':
       z.writestr(str(f.relative_to(base)),f.read_text().replace('IgnoreRuleExecution=false','IgnoreRuleExecution=true'))
      elif drop_rule and f.name=='Helix Standup RLS - Ordinary View replace.def':
       continue
      elif bad_assoc and f.name=='Helix Standup Profile to Current Members.def':
       data=f.read_text().replace('   definition     :     536871000\n','   definition     :     536871000,\n   definition     :     536870913\n',1)
       z.writestr(str(f.relative_to(base)),data)
      elif drop_indexes and f.name=='Helix Standup Event.def':
       import re
       data=re.sub(r'   definition     :   "indexDefinitions": \[.*?   definition     :   \],', '   definition     :   "indexDefinitions": [],',f.read_text(),count=1,flags=re.S)
       z.writestr(str(f.relative_to(base)),data)
      else:z.write(f,str(f.relative_to(base)))
   out=subprocess.run([sys.executable,str(R/'tools/verify-package.py'),str(p),'app','0.10.69'],env={**os.environ,'HS_UPGRADE':mode,'HS_RLS_MODE':'native' if native else 'strict' if strict else 'legacy'},capture_output=True)
   self.assertEqual(out.returncode==0,success,out.stderr.decode())
 def test_fresh_native_package(self):self.check_archive(True,'0',True,native=True,native_archive=True)
 def test_fresh_native_rejects_legacy(self):self.check_archive(True,'0',False,native=True)
 def test_fresh_native_rejects_changed_seed(self):self.check_archive(True,'0',False,native=True,native_archive=True,corrupt_seed=True)
 def test_fresh_native_rejects_ignored_rules(self):self.check_archive(True,'0',False,native=True,native_archive=True,ignore_rules=True)
 def test_fresh_native_rejects_missing_rule(self):self.check_archive(True,'0',False,native=True,native_archive=True,drop_rule=True)
 def test_native_package(self):self.check_archive(False,'1',True,native=True,native_archive=True)
 def test_native_rejects_legacy(self):self.check_archive(False,'1',False,native=True)
 def test_legacy_rejects_native(self):self.check_archive(False,'1',False,native_archive=True)
 def test_strict_package_accepts_only_strict(self):self.check_archive(False,'1',True,strict=True,strict_archive=True)
 def test_strict_rejects_legacy(self):self.check_archive(False,'1',False,strict=True)
 def test_legacy_rejects_strict(self):self.check_archive(False,'1',False,strict_archive=True)
 def test_multi_key_association_rejected(self):self.check_archive(False,'1',False,bad_assoc=True)
 def test_seed_free_upgrade(self):self.check_archive(False,'1',True)
 def test_upgrade_rejects_seeds(self):self.check_archive(True,'1',False)
 def test_fresh_requires_seeds(self):self.check_archive(False,'0',False)
 def test_fresh_accepts_seeds(self):self.check_archive(True,'0',True)
 def test_wrong_rest_namespace_rejected(self):self.check_archive(False,'1',False,wrong_rest=True)
 def test_server_required(self):self.check_archive(False,'1',False,server=False)
 def test_frontend_required(self):self.check_archive(False,'1',False,frontend=False)
 def test_missing_indexes_rejected(self):self.check_archive(False,'1',False,drop_indexes=True)
 def test_legacy_dependency_rejected(self):self.check_archive(False,'1',False,legacy=True)
if __name__=='__main__':unittest.main(verbosity=2)
