#!/usr/bin/env python3
import json,re,unittest,ast
from pathlib import Path
R=Path(__file__).resolve().parents[1];DB=R/'app/legacy-definitions/db'
def read(p):return json.loads('\n'.join(re.findall(r'^   definition     : (.*)$',p.read_text(),re.M)))
class NativeRules(unittest.TestCase):
 def test_native_scope_and_action(self):
  paths=sorted((DB/'rule').glob('*.def'));self.assertEqual(len(paths),2)
  for p in paths:
   d=read(p);self.assertEqual(d['name'],'com.hlx.standup:'+p.stem);self.assertTrue(d['isEnabled']);self.assertEqual(d['recordDefinitionNames'],['com.hlx.standup:Helix Standup Server Pilot Security']);self.assertEqual(d['scope'],'BUNDLE');self.assertIn('NATIVE_RULE_PROBE',d['qualification']['expression']);self.assertEqual(len(d['actions']),1)
   a=d['actions'][0];m={x['assignTarget']:x['expression'] for x in a['inputMap']};self.assertEqual(m['record'],'$\\ENTRY$');self.assertEqual(m['securityLabel'],'"Standup Pilot Readers"');self.assertIsNone(a['runAsUser'])
   if 'grant' in p.stem:
    self.assertEqual(d['triggerEvent']['eventTypes'],['ON_CREATE','ON_UPDATE']);self.assertEqual(a['actionTypeName'],'setSecurityLabel');self.assertEqual(m['appendExistingValues'],'"false"');self.assertEqual(m['userNames'],'${ruleContext.536870914}');self.assertTrue(d['qualification']['expression'].endswith('= "Y")'))
   else:
    self.assertEqual(d['triggerEvent']['eventTypes'],['ON_UPDATE']);self.assertEqual(a['actionTypeName'],'removeSecurityLabel');self.assertEqual(m['removeAll'],'"true"');self.assertTrue(d['qualification']['expression'].endswith('= "N")'))
   self.assertNotIn('groupNames',m);self.assertNotIn('roleNames',m)
 def test_transport_no_acl_setters(self):
  s=(R/'app/server/com/hlx/standup/server/AccessResource.java').read_text().split('private static final String WORKFLOW_CATEGORY',1)[1]
  self.assertNotIn('setPermitted',s);self.assertEqual(s.count('AuthorizationLevel.Administrator'),3);self.assertEqual(s.count('admin();'),3);self.assertIn('!WORKFLOW_CATEGORY.equals',s);self.assertIn('service.createRecordInstance(row)',s);self.assertIn('updateRecordInstance(row)',s)
 def test_acceptance_script_syntax(self):
  s=(R/'tools/test-native-rule-rls.py').read_text();ast.parse(s);self.assertIn('Former reader after native replacement',s);self.assertIn('Second reader after native removal',s);self.assertIn('Synthetic workflow record removed',s)
if __name__=='__main__':unittest.main(verbosity=2)
