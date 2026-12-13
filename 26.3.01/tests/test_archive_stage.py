import importlib.util,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('archive_stage',R/'tools/stage-archive-policy.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ArchiveStage(unittest.TestCase):
 def test_review_only(self):
  db=R/'app/legacy-definitions/db'
  with tempfile.TemporaryDirectory() as t:
   out=Path(t)/'review';m.stage(db,out)
   self.assertEqual(len(list(out.glob('*.def'))),3)
   for i,n in enumerate(m.NAMES):
    a=m.read_definition(db/'record'/(n+'.def'));b=m.read_definition(out/(n+'.def'))
    d=b.pop('archiveDescriptor');rels=b.pop('associationsToFollowForArchive');a.pop('archiveDescriptor');a.pop('associationsToFollowForArchive');self.assertEqual(a,b)
    self.assertFalse(d['isEnabled']);self.assertEqual(d['ageQualifierInDays'],365);self.assertEqual(d['appearInArchivePolicy'],i==0);self.assertEqual(rels['specificAssociationNames'],m.RELATIONS if i==0 else [])
    self.assertEqual(d['ageQualifierFieldId'],536871047 if i==0 else 3)
   with self.assertRaises(ValueError):m.stage(db,out)
   with self.assertRaises(ValueError):m.stage(db,Path(t)/'other',0)
   with self.assertRaises(ValueError):m.stage(db,db/'archive-review')
if __name__=='__main__':unittest.main()
