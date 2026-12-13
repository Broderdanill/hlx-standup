#!/usr/bin/env python3
"""Offline data-shape tests for diagnostic and synthetic write probes; not a Helix runtime test."""
import copy, pathlib, re, runpy, unittest
R=pathlib.Path(__file__).resolve().parents[1]
G=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));D=runpy.run_path(str(R/'tools/diagnose-hlx-startup.py'));P=runpy.run_path(str(R/'tools/test-native-inheritance.py'))
class StartupACL(unittest.TestCase):
 def setUp(self):
  self.rows={}
  for p in (R/'app/definitions/db/record').glob('*.data'):
   name,fields,rows=G['seed_signature'](p.read_text());self.rows[p.stem.removeprefix(G['PREFIX'])]=rows
  self.d=D['Diagnostic'](None,{},'admin',D['selection'](R),None)
  def page(who,kind,q,fields,limit=500):
   filters=[(int(f),v) for f,v in re.findall(r"'(\d+)' = \"([^\"]+)\"",q)];return [copy.deepcopy(r) for r in self.rows.get(kind,[]) if all(r.get(f)==v for f,v in filters)],'mock'
  self.d.page=page
 def test_seed_current_rosters(self):
  for team,expected in G['TEAM_LOGINS'].items():self.assertEqual(self.d.current_team_readers(team)[0],set(expected))
 def explicit(self):
  p=next(x for x in self.rows['Profile'] if x[536870913]=='ATLAS-DAILY');p[536871003]='2';p[536871000]='REV-NEW';members=[]
  for i,login in enumerate(['test_user','test_user2']):
   x=copy.deepcopy(self.rows['Team Member'][0]);x.update({536870913:'KEY'+str(i),536870916:'ATLAS-DAILY',536871000:'REV-NEW',536871040:str(i),536871037:'M'+str(i),536871039:login,536871016:'ATLAS',536871017:'ATLAS-DAILY'});members.append(x)
  self.rows['Team Member'].extend(members);return members
 def test_independent_current_membership(self):
  self.explicit();self.assertEqual(self.d.current_team_readers('ATLAS')[0],{'test_user','test_user2'})
 def test_incomplete_revision_rejected(self):
  self.explicit();self.rows['Team Member'].pop();self.assertRaisesRegex(ValueError,'Incomplete roster',self.d.current_team_readers,'ATLAS')
 def test_duplicate_login_rejected(self):
  rows=self.explicit();rows[1][536871039]='test_user';self.assertRaisesRegex(ValueError,'Invalid member login',self.d.current_team_readers,'ATLAS')
 def test_synthetic_fields_no_acl(self):
  for kind in ('Team Member','Meeting Question'):
   f=P['fields'](kind,'ATLAS','ATLAS-DAILY');self.assertNotIn(536871090,f);self.assertEqual(f[536871017],'ATLAS-DAILY');self.assertTrue(f[536870913].startswith('HSQA-'));self.assertNotIn(f[536871000],{r[536871000] for r in self.rows['Team Member']})
if __name__=='__main__':unittest.main(verbosity=2)
