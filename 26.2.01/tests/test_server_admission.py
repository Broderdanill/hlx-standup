#!/usr/bin/env python3
"""Source contract only: actual Helix rule invocation requires live acceptance."""
import re
import unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]/'app/server/com/hlx/standup/server'
class Admission(unittest.TestCase):
 def test_rule_intake_before_admission_stamp(self):
  s=(R/'MeetingCommandService.java').read_text(); v=s.split('public String validate(',1)[1].split('public String verifyOwnAdmitted(',1)[0]
  self.assertIn('AccessResource.nativeLogin(null)',v)
  self.assertIn('validateAdmission(request, values)',v)
  self.assertLess(v.index('validateAdmission(request, values)'),v.index('phase=accepted'))
  self.assertNotIn('processAdmitted(',s)
 def test_action_authorization_boundaries(self):
  # The global template editors are admin-only; meeting intake and publication
  # must remain in the authenticated caller's own context.
  s=(R/'MeetingCommandService.java').read_text()
  actions=re.findall(r'@Action\(name\s*=\s*"[^"\n]+"\)\s*@AccessControlledMethod\(authorization\s*=\s*AuthorizationLevel\.(\w+)\)\s*public\s+[\w.<>]+\s+(\w+)\s*\(',s)
  self.assertEqual(len(actions),s.count('@Action('))
  self.assertEqual(len(actions),s.count('@AccessControlledMethod('))
  self.assertEqual(len(actions),len({name for _,name in actions}))
  expected={
   'prepareTemplate':'Administrator','validateTemplateText':'Administrator',
   **dict.fromkeys(('validateRetirement','validateTemplateSelection','validateProfileQuestionText',
                    'validate','verifyOwnAdmitted','planNative','readPlanRow','confirmNative',
                    'planPublication','preparePublication'),'ValidUser')}
  self.assertEqual({name:level for level,name in actions},expected)
  for name in ('prepareTemplate','validateTemplateText'):
   body=re.search(r'public\s+[\w.<>]+\s+'+name+r'\([^\n]*\)\s*\{\s*AccessResource\.admin\(\);',s)
   self.assertIsNotNone(body, name+' must explicitly verify administrator authorization')
 def test_shared_control_validation(self):
  s=(R/'NativeMeetingCommands.java').read_text(); v=s.split('void validateAdmission(',1)[1].split('MeetingEventRows.Batch planStart(',1)[0]
  self.assertIn('current(request)',v); self.assertIn('prepareControl(request, input, history)',v); self.assertNotIn('append(',v)
  self.assertIn('var values = prepareControl(request, input, history);',s)
  self.assertIn('history.admit(admission(event, values));',s)
if __name__=='__main__':unittest.main(verbosity=2)
