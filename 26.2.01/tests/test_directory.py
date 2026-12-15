#!/usr/bin/env python3
"""Real Java action against SDK-shape test doubles; not a Helix execution."""
import pathlib, runpy, subprocess, tempfile, unittest, ast
R=pathlib.Path(__file__).resolve().parents[1];G=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));DB=R/'app/definitions/db';S=G['S'];B=runpy.run_path(str(R/'tests/test_team_acl.py'));RX=B['RX'];J=B['J']
STUBS={k:v for k,v in B['STUBS'].items() if not k.endswith('TeamAclTest.java')}
STUBS[RX+'services/common/annotation/AccessControlledMethod.java']=STUBS[RX+'services/common/annotation/AccessControlledMethod.java'].replace('{Administrator}', '{Administrator,ValidUser}')
STUBS[J+'AccessResource.java']='package com.hlx.standup.server; class AccessResource {static boolean admin=true;static String actor="alice";static String nativeLogin(Object ctx){return actor;}static void admin(){if(!admin)throw new SecurityException();}}'
STUBS[RX+'application/common/ServiceLocator.java']=STUBS[RX+'application/common/ServiceLocator.java'].replace('public void updateRecordInstance', '''public void deleteRecordInstance(String name,String id){if(getRecordInstance(name,id)==null)throw new IllegalStateException();writes++;ROWS.remove(id);}public void updateRecordInstance''')
STUBS[J+'DirectoryTest.java']='''package com.hlx.standup.server;
import java.util.*;import com.bmc.arsys.rx.application.common.ServiceLocator;import com.bmc.arsys.rx.services.record.domain.RecordInstance;import static com.hlx.standup.server.PilotStore.*;import static com.hlx.standup.server.DirectoryService.*;
public class DirectoryTest {
 static int checks=0;
 static void ok(boolean b,String m){if(!b)throw new AssertionError(m);checks++;System.out.println("PASS: "+m);}
 static RecordInstance row(String kind,String k,String cat,String scope,Object... more){var r=new RecordInstance(NS+kind,k);put(r,KEY,k,NAME,k,CAT,cat,SCOPE,scope,ENABLED,"Y",REV,"REV",VERSION,1,ACL,"secret",536871039,"private login");put(r,more);return r;}
 static void commit(RecordInstance r){ServiceLocator.ROWS.put(r.getId(),r.copy());}
 static List<RecordInstance> dirs(){return ServiceLocator.ROWS.values().stream().filter(r->r.getRecordDefinitionName().equals(DIR)).toList();}
 static RecordInstance dir(String key){return dirs().stream().filter(r->field(r,KEY).equals(key)).findFirst().orElse(null);}
 static RecordInstance req(String k){var r=row("Membership Request",k,"JOIN","JOIN-P-P",NAME,"Membership request",8,"Membership request",TEAM,"T",PROFILE,"P",LOGIN,"alice",FULLNAME,"alice",STATUS,"pending",2,"alice",ACL,"");return r;}
 static void reject(Runnable r,String m){boolean failed=false;int before=ServiceLocator.writes;try{r.run();}catch(RuntimeException e){failed=true;}ok(failed&&before==ServiceLocator.writes,m);}
 public static void main(String[] args){var service=new DirectoryService();var t=row("Team","T","TEAM","GLOBAL");var p=row("Profile","P","PROFILE","T",TEAM,"T");service.publish(t);commit(t);service.publish(p);commit(p);ok(dirs().size()==2,"creates two independent catalog rows");for(var r:dirs()){ok(field(r,ACL).isEmpty()&&field(r,536871039).isEmpty()&&field(r,REV).isEmpty()&&field(r,2).isEmpty(),"no private source fields copied");}
 int writes=ServiceLocator.writes;service.publish(t);ok(writes==ServiceLocator.writes,"no write when catalog unchanged");put(p,NAME,"New name");service.publish(p);commit(p);ok(field(dir("P"),NAME).equals("New name"),"meeting name updated");var sparse=new RecordInstance(NS+"Profile",p.getId());put(sparse,ENABLED,"N");service.publish(sparse);put(p,ENABLED,"N");commit(p);ok(dir("P")==null,"disabled meeting removed via sparse update");put(p,ENABLED,"Y");service.publish(p);commit(p);ok(dir("P")!=null,"enabled meeting published");
 AccessResource.admin=false;reject(()->service.publish(t),"ordinary caller cannot publish");reject(()->service.remove(t),"ordinary caller cannot remove");var r=req("R");writes=ServiceLocator.writes;ok(service.validate(r).equals("OK")&&writes==ServiceLocator.writes,"ordinary valid request performs no privileged write");
 for(Object[] test:new Object[][]{{LOGIN,"bob"},{FULLNAME,"bob"},{2,"bob"},{STATUS,"approved"},{ACL,"bob"},{PROFILE,"wrong"},{SCOPE,"JOIN-P-wrong"},{TEAM,"wrong"},{VERSION,"2"},{ENABLED,"N"}}){var bad=req("BAD");put(bad,test[0],test[1]);reject(()->service.validate(bad),"reject invalid initial field "+test[0]);}
 var unknown=req("U");put(unknown,PROFILE,"UNKNOWN",SCOPE,"JOIN-P-UNKNOWN");reject(()->service.validate(unknown),"unknown meeting rejected");commit(r);reject(()->service.validate(req("DUP")),"duplicate pending rejected");put(r,STATUS,"denied");commit(r);ok(service.validate(req("R2")).equals("OK"),"new request after denial");
 AccessResource.admin=true;put(t,ENABLED,"N");service.publish(t);commit(t);ok(dirs().isEmpty(),"disabled team and children removed");put(t,ENABLED,"Y");service.publish(t);commit(t);ok(dirs().size()==2,"reenabled team repopulates children");service.remove(p);ServiceLocator.ROWS.remove(p.getId());ok(dir("P")==null,"meeting deletion removes projection");service.remove(t);ok(dirs().isEmpty(),"team deletion removes projection");System.out.println("Directory checks: "+checks);
 }
}'''
class Directory(unittest.TestCase):
 def test_metadata(self):
  p=DB/'record'/(S['PREFIX']+'Directory.def');d=S['parse'](p.read_text());self.assertEqual(d['securityLabels'],[]);self.assertFalse(d['allowNonAdminToDeleteRecordInstances']);self.assertEqual({f['id'] for f in d['fieldDefinitions'] if f['id']>=536870000},G['DIR_FIELDS']-{1,379});self.assertEqual({f['id'] for f in d['fieldDefinitions'] if f['anyUserAllowedToSubmit']},{2,8,536870913});self.assertEqual({f['id'] for f in d['fieldDefinitions'] if any(x['ownerId']['value']==0 and x['type']=='VIEW' for x in f['permissions'])},G['DIR_FIELDS']);self.assertTrue(all(x['ownerId']['value']==1 or x['ownerId']['value']==0 and x['type']=='VIEW' for f in d['fieldDefinitions'] for x in f['permissions']));
  name,m,rows=G['seed_signature'](p.with_suffix('.data').read_text());expected=[]
  for kind in ('Team','Profile','Template'):
   _,_,data=G['seed_signature']((DB/'record'/(S['PREFIX']+kind+'.data')).read_text());expected.extend((r[536870913],r[536870914],r[536870915],r[536870916],r[536870919]) for r in data)
  self.assertEqual(len(rows),len(expected));self.assertCountEqual(expected,[(r[536870913],r[536870914],r[536870915],r[536870916],r[536870919]) for r in rows]);self.assertNotIn(536871090,m.values());self.assertNotIn(536871000,m.values());self.assertIn(name+'\\',(DB/'container/com.hlx.standup.def').read_text())
  rules=list((DB/'rule').glob('Helix Standup Directory -*.def'))+list((DB/'rule').glob('Helix Standup Membership -*.def'));self.assertEqual(len(rules),5);rules=[p for p in rules if p.name!='Helix Standup Directory - validate bootstrap.def'];self.assertEqual(len(rules),4)
  for p in rules:
   d=S['parse'](p.read_text());self.assertIn(d['name']+'\\',(DB/'container/com.hlx.standup.def').read_text());self.assertEqual(d['actions'][0]['outputMap'],[]);self.assertIsNone(d['actions'][0]['runAsUser']);self.assertTrue(d['isEnabled'])
  request=S['parse']((DB/'record'/(S['PREFIX']+'Membership Request.def')).read_text())
  fields={f['id']:f for f in request['fieldDefinitions']}
  self.assertTrue(fields[2]['anyUserAllowedToSubmit'])
  self.assertFalse(fields[536871090]['anyUserAllowedToSubmit'])
  validate=S['parse']((DB/'rule'/'Helix Standup Membership - validate on create.def').read_text())
  self.assertEqual(validate['qualification']['expression'],'1 = 1')
  ast.parse((R/'tools/test-directory-join.py').read_text())
 def test_java(self):
  with tempfile.TemporaryDirectory() as td:
   root=pathlib.Path(td);files=[]
   for name,s in STUBS.items():
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s);files.append(str(p))
   files.extend(str(R/'app/server'/J/name) for name in ('DirectoryService.java','MeetingMachine.java'))
   p=subprocess.run(['javac','--release','17','-d',str(root/'classes'),*files],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
   p=subprocess.run(['java','-cp',str(root/'classes'),'com.hlx.standup.server.DirectoryTest'],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stdout+p.stderr);print(p.stdout)
if __name__=='__main__':unittest.main(verbosity=2)
