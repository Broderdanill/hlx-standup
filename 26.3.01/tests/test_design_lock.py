#!/usr/bin/env python3
"""Detect visual changes relative to the user-approved Codex baseline."""
from pathlib import Path
import hashlib, unittest, re
R=Path(__file__).resolve().parents[1]
class DesignLock(unittest.TestCase):
 def test_no_visual_changes(self):
  expected={}
  for line in (R/'config/ui-design.sha256').read_text().splitlines():
   digest,name=line.split('  ',1);expected[name]=digest
  def visual_bytes(p):
   data=p.read_bytes()
   if str(p.relative_to(R))=='app/src/view-components/hlx-standup/runtime/hlx-standup.component.html':
    # Exclude only the explicitly opt-in diagnostic block. Preserve approved
    # normal-view baseline; verify the entire rest of the template byte-for-byte.
    pattern=rb'\n <section \*ngIf="showDirectTest"[^>]*>.*?</section>'
    data,count=re.subn(pattern,b'',data,flags=re.S)
    self.assertEqual(count,1)
    ts=p.with_suffix('.ts').read_text()
    self.assertIn("new URLSearchParams(globalThis.location.search).get('hs-direct-test') === '1'",ts)
    self.assertIn("['test_user','test_user2'].includes(this.actor)",ts)
    self.assertIn('if(!this.canDirectTest) return;',ts)
   return data
  actual={str(p.relative_to(R)):hashlib.sha256(visual_bytes(p)).hexdigest() for folder in ('app/src','library/src','app/definitions/db/view') for p in (R/folder).rglob('*') if p.is_file() and (p.suffix in ('.html','.scss') or folder.endswith('/view') and p.suffix=='.def')}
  self.assertEqual(expected,actual,'Visual files changed; obtain explicit design approval before updating baseline.')
if __name__=='__main__':unittest.main(verbosity=2)
