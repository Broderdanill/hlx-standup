#!/usr/bin/env python3
"""Configuration command contract and Java execution with SDK doubles.
Native rule dispatch is simulated explicitly, not a live authorization test.
"""
import pathlib, runpy, subprocess, tempfile, unittest, re
R=pathlib.Path(__file__).resolve().parents[1]
B=runpy.run_path(str(R/'tests/test_team_acl.py')); G=B['G']; J=B['J']; RX=B['RX']; S=G['S']; DB=B['DB']
STUBS={k:v for k,v in B['STUBS'].items()}
svc=RX+'application/common/ServiceLocator.java'
STUBS[svc]=STUBS[svc].replace('public static int writes=0;', 'public static int writes=0;public static java.util.function.Consumer<RecordInstance> beforeWrite=null;').replace('public void updateRecordInstance(RecordInstance r){writes++;','public void deleteRecordInstance(String name,String id){if(getRecordInstance(name,id)==null)throw new IllegalStateException();writes++;ROWS.remove(id);}public void updateRecordInstance(RecordInstance r){if(beforeWrite!=null)beforeWrite.accept(r);writes++;')
mapper='com/fasterxml/jackson/databind/ObjectMapper.java'
STUBS[mapper]=STUBS[mapper].replace('throw new IOException("Mock input not defined");','''if(s.equals("roster-fixture"))return (T)Map.of("members",List.of(Map.of("id","TM","name","Alice","login","alice"),Map.of("id","M2","name","Bob","login","bob")),"inactive",List.of("M2"));if(s.equals("duplicate-fixture"))return (T)Map.of("members",List.of(Map.of("id","TM","name","Alice","login","alice"),Map.of("id","M2","name","Alice again","login","alice")),"inactive",List.of());throw new IOException("Mock input not defined");''')
STUBS[J+'ConfigurationTest.java']='''package com.hlx.standup.server;
import java.util.*;
import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.*;
import static com.hlx.standup.server.ConfigurationCommandService.*;
public class ConfigurationTest {
 static int checks=0;static boolean dispatch=false;
 static void ok(boolean b,String msg){if(!b)throw new AssertionError(msg);checks++;System.out.println("PASS: "+msg);}
 static void reject(Runnable r,String msg){int n=ServiceLocator.writes;boolean denied=false;try{r.run();}catch(RuntimeException e){denied=true;}ok(denied&&n==ServiceLocator.writes,msg);}
 static RecordInstance request(String id,String type,String profile,String rev,String name,String list){var r=new RecordInstance(RECORD,id);put(r,KEY,id,NAME,LABEL,8,LABEL,CAT,"CONFIG",SCOPE,"T",TEAM,"T",PROFILE,profile,VERSION,1,REV,id,ENABLED,"Y",2,"alice",3,Long.toString(System.currentTimeMillis()/1000),REQUEST_STATUS,"pending",EXPECTED_TEAM,"TR",EXPECTED_PROFILE,rev,TYPE,type,TEXT,name,LIST,list);return r;}
 static void seed(){TeamAclTest.row("Team","T","TEAM","GLOBAL","TR","alice",C1,1);TeamAclTest.member("TM","T","TR","alice",0,"","alice");TeamAclTest.profile("P1","P1R","alice");TeamAclTest.row("Template","STANDARD","TEMPLATE","GLOBAL","STD","alice",C1,0,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"Question?");new DirectoryService().publish(ServiceLocator.ROWS.get("T"));}
 static void persist(RecordInstance r){put(r,ADMITTED_ACTOR,"alice");ServiceLocator.ROWS.put(r.getId(),r.copy());}
 static void guardAndApply(ConfigurationCommandService svc,RecordInstance r){AccessResource.admin=false;AccessResource.actor="alice";ok(svc.admit(r).equals("alice"),"current member admission");persist(r);ok(svc.verify(field(r,KEY)).equals(r.getId()),"owner guard returns exact record ID");reject(()->svc.apply(r.getId()),"ordinary user cannot run protected worker directly");AccessResource.admin=true;ok(svc.apply(r.getId()).equals("OK"),"protected worker confirms publication");ok(field(ServiceLocator.ROWS.get(r.getId()),REQUEST_STATUS).equals("done"),"private completion receipt");}
 public static void main(String[] args){seed();var svc=new ConfigurationCommandService();AccessResource.actor="alice";AccessResource.admin=false;
 var create=request("HSCFG-create","create-profile","P1","P1R","Meeting two","");int writes=ServiceLocator.writes;ok(svc.admit(create).equals("alice")&&writes==ServiceLocator.writes,"admission is read-only");
 AccessResource.actor="bob";reject(()->svc.admit(create),"wrong actor rejected");AccessResource.actor="alice";
 var stale=request("HSCFG-stale","create-profile","P1","OLD","Third","");reject(()->svc.admit(stale),"stale revision rejected");
 var fake=request("HSCFG-fake","create-profile","P1","P1R","Third","");put(fake,ADMITTED_ACTOR,"alice");reject(()->svc.admit(fake),"caller stamp rejected");
 var dup=request("HSCFG-dup","replace-roster","P1","P1R","","duplicate-fixture");reject(()->svc.admit(dup),"duplicate linked login rejected");
 ServiceLocator.ROWS.put(create.getId(),create.copy());AccessResource.admin=true;reject(()->svc.apply(create.getId()),"unstamped request rejected by protected worker");
 // Simulate only the existing native parent ACL and directory rule dispatch.
 ServiceLocator.beforeWrite=r->{if(dispatch||!(r.getRecordDefinitionName().equals(RlsResource.NS+"Team")||r.getRecordDefinitionName().equals(RlsResource.NS+"Profile")))return;dispatch=true;try{put(r,ACL,new TeamAclService().recalculate(r));new DirectoryService().publish(r);}finally{dispatch=false;}};
 guardAndApply(svc,create);var store=new PilotStore();var reader=new MembershipReader(store);ok(reader.profiles("T").size()==2,"additional meeting created");ok(reader.roster("T",reader.parent("Profile","HSCFG-create","PROFILE"),reader.parent("Team","T","TEAM")).equals(Set.of("alice")),"creator in own new meeting roster");reject(()->svc.apply(create.getId()),"completed command cannot replay");
 var replace=request("HSCFG-roster","replace-roster","P1","P1R","","roster-fixture");guardAndApply(svc,replace);ok(reader.teamReaders("T").readers().equals(Set.of("alice","bob")),"linked member added to team reader union");ok(field(reader.parent("Profile","P1","PROFILE"),REV).equals("HSCFG-roster"),"roster publication switches revision");ok(field(reader.parent("Team","T","TEAM"),ACL).equals("alice,bob"),"team ACL reconciled by existing rules");
 var inactive=store.queryName(RlsResource.NS+"Profile Inactive Member",eq(SCOPE,"P1")+" AND "+eq(REV,"HSCFG-roster"),2,0,POS,true);ok(inactive.size()==1&&field(inactive.get(0),MID).equals("M2"),"inactive member retained in access union");
 var retire=request("HSCFG-retire","retire-profile","P1","HSCFG-roster","","");guardAndApply(svc,retire);ok(reader.teamReaders("T").readers().equals(Set.of("alice")),"retired meeting removes obsolete member grant");
 var last=request("HSCFG-last","retire-profile","HSCFG-create","HSCFG-create","","");AccessResource.admin=false;reject(()->svc.admit(last),"cannot remove final meeting");
 var team=request("HSCFG-team","retire-team","HSCFG-create","HSCFG-create","","");guardAndApply(svc,team);ok(reader.parent("Team","T","TEAM")==null,"logical team retirement");ok(field(ServiceLocator.ROWS.get("T"),ACL).isEmpty(),"retired team ACL cleared");System.out.println("Configuration command checks: "+checks);
 }
}'''
class Configuration(unittest.TestCase):
 def test_metadata(self):
  d=S['parse']((DB/'record/Helix Standup Configuration Command.def').read_text()); fs={f['id']:f for f in d['fieldDefinitions']};self.assertEqual(d['securityLabels'],[]);self.assertFalse(d['allowNonAdminToDeleteRecordInstances']);self.assertEqual(fs[536871090]['name'],'Admission Actor');self.assertFalse(fs[536871090]['anyUserAllowedToSubmit']);self.assertEqual(fs[536871090]['permissions'],[S['perm'](1,'Administrator','CHANGE')]);self.assertTrue(all(not any(p['ownerId']['value']==3 and p['type']=='CHANGE' for p in f['permissions']) for f in fs.values()));self.assertFalse(fs[536871018]['anyUserAllowedToSubmit'])
  r=S['parse']((DB/'rule/Helix Standup Configuration Command - admit.def').read_text());self.assertEqual(r['triggerEvent']['eventTypes'],['ON_CREATE']);self.assertTrue(r['actions'][1]['runAsUser']);self.assertEqual(r['actions'][1]['outputMap'][0]['assignTarget'],'Admission Actor')
  p=S['parse']((DB/'process/Helix Standup Process configuration command.def').read_text());self.assertTrue(p['runAsUser']);self.assertTrue(p['isEnabled']);self.assertTrue(p['synchronous']);tasks=[x for x in p['flowElements'] if x['resourceType'].endswith('ServiceTaskDefinition')];self.assertEqual(len(tasks),2);self.assertTrue(tasks[0]['runAsUser']);self.assertFalse(tasks[1]['runAsUser']);self.assertEqual(tasks[1]['inputMap'],[{'assignTarget':'Command ID','expression':'${activityResults.'+tasks[0]['guid']+'.output}'}]);self.assertEqual(p['inputParams'][0]['name'],'Command Key');self.assertIn("'ConfigurationCommandService'",(R/'tools/sync-server.py').read_text())
 def test_java(self):
  with tempfile.TemporaryDirectory() as td:
   root=pathlib.Path(td);files=[]
   for name,s in STUBS.items():
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s);files.append(str(p))
   for n in ('ConfigurationCommandService','DirectoryService','TeamAclService','MembershipReader','RosterAccess','MeetingEventRows','MeetingMachine','NativeMeetingHistory','NativeMeetingEventReader','NativeMeetingCommands','NativeMeetingStateProjection','NativeMeetingStartSnapshot','MeetingCommandService','NativeMeetingWorkflowPlan','DirectMeetingState','DirectMeetingRows','DirectMeetingPreview','DirectMeetingReader','DirectMeetingStartService'):files.append(str(R/'app/server'/J/(n+'.java')))
   files.extend(str(R/'tests/java'/J/(n+'.java')) for n in ('MeetingEventFixture','MeetingProjectionFixture'))
   p=subprocess.run(['javac','--release','17','-d',str(root/'classes'),*files],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
   p=subprocess.run(['java','-cp',str(root/'classes'),'com.hlx.standup.server.ConfigurationTest'],capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stdout+p.stderr);print(p.stdout)
if __name__=='__main__':unittest.main(verbosity=2)
