#!/usr/bin/env python3
import importlib.util, unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('policy',R/'tools/preview-team-rls.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
def row(kind,key,scope,category,**kw):
 return dict(kind=kind,id=kind+'-'+key,key=key,scope=scope,category=category,revision='r-'+key,modified='1',enabled='Y',submitter='creator',**kw)
class Policy(unittest.TestCase):
 def test_scope_and_history(self):
  a=row('Team','T','GLOBAL','TEAM');b=row('Team','U','GLOBAL','TEAM');profile=row('Profile','P','T','PROFILE',team='T');other=row('Profile','Q','U','PROFILE',team='U');removed=row('Profile','OLD','T','PROFILE',team='T');removed['enabled']='N'
  event=row('Event','E','OLD','EVENT',profile='OLD');result=row('Meeting','M','OLD','MEETING_RESULT',profile='OLD',team='T');child=row('Meeting Participant Result','C','M','NATIVE',profile='OLD',team='T');child['revision']=result['revision'];bad=row('Help','X','M','NATIVE',profile='OLD',team='U');bad['revision']=result['revision']
  request=row('Membership Request','J','JOIN-P-P','JOIN',profile='P',team='T',login='creator');forged=row('Membership Request','F','JOIN-P-P','JOIN',profile='P',team='T',login='forged');preference=row('Personal Selection','S','PREF-1','PREFERENCE',login='creator');avatar=row('User Profile','A','AVATAR-1','AVATAR',login='creator');glob=row('Template','G','GLOBAL','TEMPLATE')
  member=row('Team Member','W','P','NATIVE',profile='P',team='T');member['revision']=profile['revision'];stale=row('Team Member','W2','P','NATIVE',profile='P',team='T')
  rows=[a,b,profile,other,removed,event,result,child,bad,request,forged,preference,avatar,glob,member,stale]
  out={r['key']:r['proposedReaders'] for r in p.proposal(rows,{'T':['alice','bob'],'U':['charlie']})}
  for key in ('T','P','OLD','E','M','C','W'):self.assertEqual(out[key],['alice','bob'],key)
  for key in ('U','Q'):self.assertEqual(out[key],['charlie'],key)
  for key in ('X','F','A','G','W2'):self.assertIsNone(out[key],key)
  self.assertEqual(out['J'],['alice','bob','creator']);self.assertEqual(out['S'],['creator'])
  after={r['key']:r['proposedReaders'] for r in p.proposal(rows,{'T':['bob'],'U':['charlie']})};self.assertEqual(after['E'],['bob']);self.assertEqual(after['J'],['bob','creator'])
 def test_duplicate_key_fails(self):
  a=row('Team','T','GLOBAL','TEAM')
  with self.assertRaises(ValueError):p.proposal([a,a],{'T':['a']})
 def test_no_native_revision_and_disabled_team(self):
  a=row('Team','T','GLOBAL','TEAM');a['enabled']='N';b=row('Profile','P','T','PROFILE');c=row('Event','E','P','EVENT');c['revision']=''
  self.assertTrue(all(x['proposedReaders'] is None for x in p.proposal([a,b,c],{'T':['a']})))
if __name__=='__main__':unittest.main(verbosity=2)
