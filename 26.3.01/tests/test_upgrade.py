#!/usr/bin/env python3
"""Check the package validator with synthetic archive shapes, not actual BMC bundles."""
from pathlib import Path
from zipfile import ZipFile
import io, tempfile, os, sys, subprocess, unittest
R=Path(__file__).resolve().parents[1]
class Upgrade(unittest.TestCase):
 def check_archive(self,seeds,mode,success):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'fixture.zip'; jar=io.BytesIO()
   with ZipFile(jar,'w') as j:j.writestr('META-INF/MANIFEST.MF','Bundle-SymbolicName: com.hlx.standup\nBundle-Version: 0.10.0\nRxBundle-IsApplication: true\nRxBundle-Dependencies: com.hlx.standup.lib;0.10.0\n')
   with ZipFile(p,'w') as z:
    z.writestr('com.hlx.standup-0.10.0.jar',jar.getvalue())
    base=R/'app/definitions'
    for f in base.rglob('*'):
     if f.is_file() and (seeds or f.suffix not in ('.data','.options')):z.write(f,str(f.relative_to(base)))
   out=subprocess.run([sys.executable,str(R/'tools/verify-package.py'),str(p),'app','0.10.0'],env={**os.environ,'HS_UPGRADE':mode},capture_output=True)
   self.assertEqual(out.returncode==0,success,out.stderr.decode())
 def test_seed_free_upgrade(self):self.check_archive(False,'1',True)
 def test_upgrade_rejects_seeds(self):self.check_archive(True,'1',False)
 def test_fresh_requires_seeds(self):self.check_archive(False,'0',False)
 def test_fresh_accepts_seeds(self):self.check_archive(True,'0',True)
if __name__=='__main__':unittest.main(verbosity=2)
