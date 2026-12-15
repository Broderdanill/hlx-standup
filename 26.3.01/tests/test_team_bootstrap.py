#!/usr/bin/env python3
"""Current-user initial team derivation, native metadata and scale fixture checks."""
import pathlib,runpy,subprocess,tempfile,unittest,json
R=pathlib.Path(__file__).resolve().parents[1];G=runpy.run_path(str(R/'tools/stage-fresh-rls.py'));B=runpy.run_path(str(R/'tests/test_team_acl.py'));T=runpy.run_path(str(R/'tools/team-bootstrap.py'));S=G['S'];J=B['J'];DB=R/'app/definitions/db'
JAVA=r'''package com.hlx.standup.server;
import java.util.*;import com.bmc.arsys.rx.application.common.ServiceLocator;import com.bmc.arsys.rx.services.record.domain.RecordInstance;import static com.hlx.standup.server.PilotStore.*;import static com.hlx.standup.server.TeamBootstrapService.*;
public class BootstrapTest {
 static String K="HSBOOT-0123456789abcdef0123456789abcdef";static TeamBootstrapService svc=new TeamBootstrapService();static int checks;
 static void ok(boolean b,String m){if(!b)throw new AssertionError(m);checks++;System.out.println("PASS: "+m);}
 static RecordInstance req(String kind,Object...fields){var r=new RecordInstance(NS+kind,UUID.randomUUID().toString());put(r,2,AccessResource.actor,8,MARKER);put(r,fields);return r;}
 static RecordInstance commit(RecordInstance r){var c=svc.prepare(r);for(var e:c.values.entrySet())r.setFieldValue(e.getKey(),e.getValue());ServiceLocator.ROWS.put(r.getId(),r.copy());return r;}
 static void reject(RecordInstance r,String m){boolean failed=false;try{svc.prepare(r);}catch(RuntimeException e){failed=true;}ok(failed,m);}
 public static void main(String[] args){AccessResource.admin=false;AccessResource.actor="alice";
  reject(req("Team Member",SCOPE,K),"member requires persisted team");reject(req("Directory",KEY,K),"directory requires complete private rows");
  reject(req("Team",KEY,K,NAME,"Alpha",ACL,"bob"),"reject client ACL");reject(req("Team",KEY,K,NAME,"Alpha",2,"bob"),"reject wrong actor");reject(req("Team",KEY,K,NAME,"Alpha",8,"other"),"ordinary caller cannot use admin path");
  var t=commit(req("Team",KEY,K,NAME,"Alpha",DESC,"Example"));ok(field(t,ACL).equals("alice")&&field(t,C1).equals("1")&&field(t,REV).equals(K+"-REV"),"derive self-only team");
  reject(req("Profile",SCOPE,K,NAME,"Daily"),"profile requires roster");reject(req("Team Member",SCOPE,K,MLOGIN,"bob"),"reject caller-selected roster login");AccessResource.actor="bob";reject(req("Team Member",SCOPE,K),"outsider cannot create roster");AccessResource.actor="alice";
  var m=commit(req("Team Member",SCOPE,K));ok(field(m,KEY).equals(K+"-MEMBER")&&field(m,MLOGIN).equals("alice")&&field(m,ACL).equals("alice")&&field(m,POS).equals("0"),"derive exactly one self member");
  reject(req("Directory",KEY,K),"directory requires profile");var p=commit(req("Profile",SCOPE,K,NAME,"Daily"));ok(field(p,KEY).equals(K+"-DAILY")&&field(p,C3).isEmpty()&&field(p,ACL).equals("alice")&&field(p,536871004).equals("STANDARD"),"initial profile inherits roster and template");
  AccessResource.actor="bob";reject(req("Directory",KEY,K),"outsider cannot publish directory");reject(req("Profile",SCOPE,K,NAME,"Daily"),"outsider cannot create profile");AccessResource.actor="alice";
  var d=commit(req("Directory",KEY,K));var dp=commit(req("Directory",KEY,K+"-DAILY"));ok(field(d,CAT).equals("TEAM")&&field(d,NAME).equals("Alpha")&&field(dp,CAT).equals("PROFILE")&&field(dp,SCOPE).equals(K)&&field(dp,ACL).isEmpty(),"directory contains only public metadata");
  reject(req("Team",KEY,K+"abc",NAME,"Alpha"),"reject published duplicate name");ok(ServiceLocator.writes==0,"validation action performs no writes");
  AccessResource.admin=true;var a=svc.prepare(req("Team",8,"Admin path",KEY,"ADMIN",NAME,"Admin Team",ACL,"alice,bob",C1,2));ok(a.getFieldReaders().equals("alice,bob")&&a.getFieldCount1()==2,"admin path preserves existing fields");
  System.out.println("Checks: "+checks);
 }
}'''
class Bootstrap(unittest.TestCase):
 def test_java(self):
  stubs={k:v for k,v in B['STUBS'].items() if not k.endswith('TeamAclTest.java')};stubs[J+'BootstrapTest.java']=JAVA
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);files=[]
   for name,value in stubs.items():
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value);files.append(str(p))
   files += [str(R/'app/server'/J/x) for x in ('TeamBootstrapService.java','MeetingMachine.java')]
   p=subprocess.run(['javac','--release','17','-d',str(root/'classes'),*files],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
   p=subprocess.run(['java','-cp',str(root/'classes'),'com.hlx.standup.server.BootstrapTest'],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stdout+p.stderr);print(p.stdout)
 def test_metadata(self):
  for kind,fields in T['SUBMIT'].items():
   d=S['parse']((DB/'record'/('Helix Standup '+kind+'.def')).read_text());fs={x['id']:x for x in d['fieldDefinitions']};self.assertEqual({f['id'] for f in fs.values() if f['anyUserAllowedToSubmit']},fields);self.assertNotIn(536871090,fields)
   rule=S['parse']((DB/'rule'/('Helix Standup '+kind+' - validate bootstrap.def')).read_text());self.assertEqual(rule['triggerEvent']['eventTypes'],['ON_CREATE']);self.assertEqual(rule['triggerEvent']['executionOrder'],430);self.assertEqual(rule['qualification']['expression'],'1 = 1');self.assertTrue(rule['actions'][0]['runAsUser']);self.assertEqual({x['assignTarget']:x['expression'] for x in rule['actions'][0]['outputMap']},{fs[f]['name']:'${actionResult.output.field'+v[0].upper()+v[1:]+'}' for f,v in T['OUTPUTS'][kind].items()});self.assertTrue(rule['isEnabled'])
  d=S['parse']((DB/'record'/'Helix Standup Team Member.def').read_text());self.assertTrue(any(x['unique'] and x['indexFieldIds']==[536870913] for x in d['indexDefinitions']))
  d=S['parse']((DB/'rule'/'Helix Standup Directory - publish on create.def').read_text());self.assertIn(T['MARKER'],d['qualification']['expression'])
 def test_scale_fixtures(self):
  doc=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text());self.assertEqual(len(doc['teams']),124)
  for login,count in [('test_user',82),('test_user2',52)]:
   self.assertEqual(sum(login in v for v in doc['teams'].values()),count)
  rows=G['seed_signature']((DB/'record'/'Helix Standup Directory.data').read_text())[2];self.assertEqual(len(rows),253);self.assertEqual(len({(r[536870915],r[536870913]) for r in rows}),253)
  for kind in ('Team','Profile','Team Member'):
   rows=G['seed_signature']((DB/'record'/('Helix Standup '+kind+'.data')).read_text())[2];self.assertEqual(len({r[379] for r in rows}),len(rows));self.assertEqual(len({r[536870913] for r in rows}),len(rows))
if __name__=='__main__':unittest.main(verbosity=2)
