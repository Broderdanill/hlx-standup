#!/usr/bin/env python3
"""Exercise the generated POM patch without replacing SDK aspect libraries or runtime dependencies."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
NS={'m':'http://maven.apache.org/POM/4.0.0'}
POM='''<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion><packaging>bundle</packaging>
<dependencies><dependency><groupId>org.apache.servicemix.bundles</groupId><artifactId>org.apache.servicemix.bundles.aspectj</artifactId><version>1.9.1_1</version></dependency></dependencies>
<build><plugins><plugin><groupId>org.codehaus.mojo</groupId><artifactId>aspectj-maven-plugin</artifactId><version>${aspectj-maven-plugin.version}</version><configuration><source>${aspectj-complianceLevel.version}</source><target>10</target><complianceLevel>10</complianceLevel><aspectLibraries><aspectLibrary><groupId>com.bmc.arsys</groupId><artifactId>com.bmc.arsys.rx.services</artifactId></aspectLibrary></aspectLibraries></configuration><executions><execution><id>default</id><goals><goal>compile</goal></goals><configuration><source>10</source></configuration></execution></executions><dependencies><dependency><groupId>org.aspectj</groupId><artifactId>aspectjtools</artifactId><version>${aspectj.version}</version></dependency></dependencies></plugin></plugins></build>
<profiles><profile><id>sdk</id><build><plugins><plugin><groupId>org.codehaus.mojo</groupId><artifactId>aspectj-maven-plugin</artifactId><configuration><target>10</target></configuration></plugin></plugins></build></profile></profiles></project>'''
class AspectJ(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name); self.pom=self.root/'bundle/pom.xml';self.pom.parent.mkdir();self.pom.write_text(POM)
 def run_patch(self, **overrides):
  env={k:v for k,v in os.environ.items() if k not in ('HS_ASPECTJ_TOOLS_VERSION','HS_ASPECTJ_PLUGIN_VERSION')};env.update(overrides)
  return subprocess.run([sys.executable,str(ROOT/'tools/pin-aspectj.py'),str(self.root)],env=env,capture_output=True,text=True)
 def test_compiler_and_weaving(self):
  out=self.run_patch();self.assertEqual(out.returncode,0,out.stderr);r=ET.parse(self.pom).getroot()
  for p in r.findall('.//m:plugin',NS):
   self.assertEqual(p.findtext('m:version',namespaces=NS),'1.16.1')
   for name in ('source','target','complianceLevel'):
    self.assertEqual(p.findtext('m:configuration/m:'+name,namespaces=NS),'17')
    for ex in p.findall('m:executions/m:execution',NS):self.assertEqual(ex.findtext('m:configuration/m:'+name,namespaces=NS),'17')
   self.assertEqual(p.findtext('m:dependencies/m:dependency/m:version',namespaces=NS),'1.9.22.1')
  self.assertEqual(r.findtext('.//m:aspectLibrary/m:artifactId',namespaces=NS),'com.bmc.arsys.rx.services')
  self.assertEqual(r.findtext('./m:dependencies/m:dependency/m:version',namespaces=NS),'1.9.1_1')
  self.assertEqual(r.findtext('.//m:execution/m:goals/m:goal',namespaces=NS),'compile')
  self.assertEqual((self.pom.parent/'pom.xml.hs-before-aspectj').read_text(),POM)
  self.assertIsNone(r.find('.//m:skip',NS))
 def test_idempotent(self):
  self.assertEqual(self.run_patch().returncode,0); first=self.pom.read_bytes();self.assertEqual(self.run_patch().returncode,0);self.assertEqual(self.pom.read_bytes(),first)
 def test_reject_old_compiler(self):
  self.assertNotEqual(self.run_patch(HS_ASPECTJ_TOOLS_VERSION='1.9.7').returncode,0);self.assertEqual(self.pom.read_text(),POM)
 def test_override(self):
  self.assertEqual(self.run_patch(HS_ASPECTJ_TOOLS_VERSION='1.9.21.2').returncode,0);self.assertIn('1.9.21.2',self.pom.read_text())
if __name__=='__main__':unittest.main(verbosity=2)
