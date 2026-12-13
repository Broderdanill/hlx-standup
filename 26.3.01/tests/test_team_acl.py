#!/usr/bin/env python3
"""Compile the actual membership action against small SDK-shape test doubles.
These tests exercise the calculation and write plan, not actual Helix rule dispatch,
Security Labels, or database transaction rollback.
"""
import pathlib, runpy, subprocess, tempfile, unittest, json, ast
R=pathlib.Path(__file__).resolve().parents[1]
G=runpy.run_path(str(R/'tools/stage-fresh-rls.py')); DB=R/'app/definitions/db'
J='com/hlx/standup/server/'
RX='com/bmc/arsys/rx/'
STUBS={
 RX+'services/common/Service.java':'''package com.bmc.arsys.rx.services.common; public interface Service {}''',
 RX+'services/action/domain/Action.java':'''package com.bmc.arsys.rx.services.action.domain; public @interface Action {String name();}''',
 RX+'services/action/domain/ActionParameter.java':'''package com.bmc.arsys.rx.services.action.domain; public @interface ActionParameter {String name();}''',
 RX+'services/common/annotation/AccessControlledMethod.java':'''package com.bmc.arsys.rx.services.common.annotation; public @interface AccessControlledMethod { AuthorizationLevel authorization(); enum AuthorizationLevel {Administrator} }''',
 RX+'services/common/annotation/RxInstanceTransactional.java':'''package com.bmc.arsys.rx.services.common.annotation; public @interface RxInstanceTransactional {boolean readOnly(); Class<?>[] rollbackFor();}''',
 RX+'services/record/domain/RecordInstance.java':'''package com.bmc.arsys.rx.services.record.domain;
import java.util.*; public class RecordInstance {private final String name,id;private final Map<Integer,String> f=new HashMap<>();public RecordInstance(String name,String id){this.name=name;this.id=id;}public RecordInstance(RecordInstance r){this(r.name,r.id);f.putAll(r.f);}public Map<Integer,String> getFieldInstances(){return f;}public String getId(){return id;}public String getRecordDefinitionName(){return name;}public String getFieldValue(int i){return i==379?id:f.get(i);} public void setFieldValue(int i,String v){f.put(i,v);}public RecordInstance copy(){var r=new RecordInstance(name,id);r.f.putAll(f);return r;}}''',
 RX+'application/common/ServiceLocator.java':'''package com.bmc.arsys.rx.application.common;
import java.util.*;import com.bmc.arsys.rx.services.record.domain.RecordInstance;
public class ServiceLocator {public static final Map<String,RecordInstance> ROWS=new LinkedHashMap<>();public static int writes=0;public static UserService getUserService(){return new UserService();}public static RecordService getRecordService(){return new RecordService();} public record User(String login){public String getLoginName(){return login;} public String getFullName(){return login;}} public static class UserService {public User getUser(String login){return new User(login);}} public static class RecordService {public RecordInstance buildRecordInstance(String name){return new RecordInstance(name,UUID.randomUUID().toString());}public void createRecordInstance(RecordInstance r){r.setFieldValue(1,String.format("%015d",writes+1));r.setFieldValue(3,Long.toString(System.currentTimeMillis()/1000));updateRecordInstance(r);}public void updateRecordInstance(RecordInstance r){writes++;ROWS.put(r.getId(),r.copy());} public RecordInstance getRecordInstance(String name,String id){var r=ROWS.get(id);return r!=null&&r.getRecordDefinitionName().equals(name)?r.copy():null;}}}''',
 J+'AccessResource.java':'''package com.hlx.standup.server; class AccessResource {static boolean admin=true;static void admin(){if(!admin)throw new SecurityException();}}''',
 J+'RlsResource.java':'''package com.hlx.standup.server; class RlsResource {static final String NS="com.hlx.standup:Helix Standup ";static boolean strict(String s,boolean b){return b&&s.startsWith(NS);}}''',
 J+'PilotStore.java':r'''package com.hlx.standup.server;
import java.util.*;import java.util.regex.*;import com.bmc.arsys.rx.application.common.ServiceLocator;import com.bmc.arsys.rx.services.record.domain.RecordInstance;
class PilotStore {
 static final int ID=379,KEY=536870913,NAME=536870914,CAT=536870915,SCOPE=536870916,VERSION=536870918,ENABLED=536870919,REV=536871000,C1=536871001,C2=536871002,C3=536871003,MEETING=536871019,TYPE=536871021,BASE=536871022,TITLE=536871023,SID=536871026,
 TEXT=536871027,KIND=536871028,QUICK=536871030,PEOPLE=536871031,DONE=536871034,
 MID=536871037,MNAME=536871038,MLOGIN=536871039,POS=536871040,QUESTION=536871041,REORDER=536871010;
 static String eq(int f,String v){return "'"+f+"' = \""+MeetingMachine.key(v)+"\"";}
 static String field(RecordInstance r,int f){return Objects.toString(r.getFieldValue(f),"");}static int integer(RecordInstance r,int f){return Integer.parseInt(field(r,f));}static void put(RecordInstance r,Object...fs){for(int i=0;i<fs.length;i+=2)r.setFieldValue((int)fs[i],Objects.toString(fs[i+1],""));}
 static boolean staleProfileLookup;
 static boolean match(RecordInstance r,String q){q=q.trim();int depth=0;for(int i=0;i<q.length();i++){char c=q.charAt(i);if(c=='(')depth++;else if(c==')')depth--;else if(depth==0&&q.startsWith(" OR ",i))return match(r,q.substring(0,i))||match(r,q.substring(i+4));}depth=0;for(int i=0;i<q.length();i++){char c=q.charAt(i);if(c=='(')depth++;else if(c==')')depth--;else if(depth==0&&q.startsWith(" AND ",i))return match(r,q.substring(0,i))&&match(r,q.substring(i+5));}if(q.startsWith("(")&&q.endsWith(")"))return match(r,q.substring(1,q.length()-1));var m=Pattern.compile("'(\\d+)' = \"([^\"]+)\"").matcher(q);if(!m.matches())throw new IllegalStateException("Mock cannot parse "+q);return field(r,Integer.parseInt(m.group(1))).equals(m.group(2));}
 List<RecordInstance> queryName(String name,String q,int size,int offset,int sort,boolean asc){var result=ServiceLocator.ROWS.values().stream().filter(r->r.getRecordDefinitionName().equals(name)&&match(r,q)).sorted(Comparator.comparing(r->sort==ID?r.getId():field(r,sort))).skip(offset).limit(size).map(RecordInstance::copy).toList();
 if(staleProfileLookup&&name.equals(RlsResource.NS+"Profile")&&q.equals(eq(KEY,"P2"))&&result.size()==1)
   put(result.get(0),REV,"STALE");
 return result;}
}''',
 J+'TeamAclTest.java':'''package com.hlx.standup.server;
import java.util.*;import com.bmc.arsys.rx.application.common.ServiceLocator;import com.bmc.arsys.rx.services.record.domain.RecordInstance;import static com.hlx.standup.server.PilotStore.*;import static com.hlx.standup.server.TeamAclService.*;
public class TeamAclTest {
 static int n=0;static String A="alice",B="bob",C="charlie";
 static void ok(boolean b,String label){if(!b)throw new AssertionError(label);n++;System.out.println("PASS: "+label);}
 static RecordInstance row(String kind,String k,String cat,String scope,String rev,String acl,Object... extra){var r=new RecordInstance(RlsResource.NS+kind,k);put(r,KEY,k,NAME,k,CAT,cat,SCOPE,scope,REV,rev,ENABLED,"Y",VERSION,1,ACL,acl);put(r,extra);ServiceLocator.ROWS.put(k,r.copy());return r;}
 static void expect(String k,String acl){ok(field(ServiceLocator.ROWS.get(k),ACL).equals(acl),k+" ACL = "+acl);}
 static RecordInstance profile(String p,String rev,String acl){return row("Profile",p,"PROFILE","T",rev,acl,TEAM,"T",C1,0,C2,0);}
 static void member(String k,String scope,String rev,String login,int pos,String profile,String acl){row("Team Member",k,"NATIVE",scope,rev,acl,TEAM,"T",PROFILE,profile,MID,k,MNAME,k,MLOGIN,login,POS,pos);}
 static RecordInstance staged(String p,String rev,String... names){var r=ServiceLocator.ROWS.get(p).copy();put(r,REV,rev,C3,names.length);for(int i=0;i<names.length;i++)member(rev+"-"+i,p,rev,names[i],i,p,field(r,ACL));return r;}
 static void publish(RecordInstance r){String acl=new TeamAclService().recalculate(r);put(r,ACL,acl);ServiceLocator.getRecordService().updateRecordInstance(r);}
 static void reject(RecordInstance r,String label){int before=ServiceLocator.writes;boolean failed=false;try{publish(r);}catch(RuntimeException e){failed=true;}ok(failed&&before==ServiceLocator.writes,label);}
 public static void main(String[] args){
  row("Team","T","TEAM","GLOBAL","TR",A,C1,1);member("TM","T","TR",A,0,"",A);profile("P1","P1R",A);profile("P2","P2R",A);
  row("Event","E","EVENT","P2","ER",A,PROFILE,"P2");row("Meeting Question","Q","NATIVE","E","ER",A,PROFILE,"P2");row("Meeting","M","MEETING_RESULT","P2","MR",A,TEAM,"T",PROFILE,"P2");row("Meeting Participant Result","H","NATIVE","M","MR",A,TEAM,"T",PROFILE,"P2");row("Replay Checkpoint","RC","REPLAY_CHECKPOINT","P2","RCR",A);
  row("Membership Request","REQ","JOIN","JOIN-P-P2","RR",A+","+C,TEAM,"T",PROFILE,"P2",LOGIN,C,2,C);row("User Profile","UP","AVATAR","PRIVATE","UR",B,LOGIN,B);
  publish(staged("P1","R1",A,B));for(String k:List.of("T","P1","P2","TM","R1-0","R1-1","E","Q","M","H","RC"))expect(k,A+","+B);expect("REQ",A+","+B+","+C);expect("UP",B);
  var membership=new MembershipReader(new PilotStore());
  var commandAccess=membership.meetingAccess(B,"P2").orElseThrow();
  ok(commandAccess.team().equals("T")&&commandAccess.teamRevision().equals("TR")&&commandAccess.profileRevision().equals("P2R"),
     "native access uses team union and the target revisions");
  ok(membership.meetingAccess(C,"P2").isEmpty(),"outsider cannot obtain meeting access");
  PilotStore.staleProfileLookup=true;
  boolean staleRejected=false;
  try { membership.meetingAccess(B,"P2"); } catch (IllegalStateException expected) { staleRejected=true; }
  finally { PilotStore.staleProfileLookup=false; }
  ok(staleRejected,"membership check rejects a changed target revision");


  var p2=staged("P2","R2",A,B);
  var sparse=new RecordInstance(p2.getRecordDefinitionName(),p2.getId());put(sparse,REV,"R2",C3,2);
  String sparseAcl=new TeamAclService().recalculate(sparse);ok(sparseAcl.equals(A+","+B),"sparse update preserves stored parent links");put(p2,ACL,sparseAcl);ServiceLocator.getRecordService().updateRecordInstance(p2);
  var changedScope=new RecordInstance(p2.getRecordDefinitionName(),p2.getId());put(changedScope,SCOPE,"OTHER");reject(changedScope,"sparse update cannot rebind the profile");
  publish(staged("P1","R3",A));expect("T",A+","+B);expect("R1-1","");expect("R3-0",A+","+B);
  var event=new MeetingEventRows.Event("START","P2","T","MEETING",B,"start","");
  var settings=new MeetingEventRows.Settings("Team","Daily","Bob","STANDARD",false,"up",120,90,false,true,null,false,List.of("guest"),true);
  var batch=MeetingEventRows.start(event,settings,List.of(new MeetingEventRows.Participant("member","Bob",B)),List.of("Status?"));
  var racingStart=new MeetingEventRows.Event("RACING","P2","T","RACING-MEETING",A,"start","");
  var laterStart=new MeetingEventRows.Event("LATER","P2","T","LATER-MEETING",A,"start","END");
  ok(event.id().equals(racingStart.id())&&!event.id().equals(laterStart.id()),
     "concurrent starts contend for one native event key until the predecessor changes");
  var writer=new NativeMeetingEventWriter();
  writer.append(batch,membership.meetingAccess(B,"P2").orElseThrow());
  var eventRows=ServiceLocator.ROWS.values().stream().filter(r->field(r,KEY).equals(event.id())).toList();
  ok(eventRows.size()==1&&field(eventRows.get(0),2).equals(B)&&field(eventRows.get(0),ACL).equals(A+","+B),
     "native writer retains actor and server-derived reader union");
  var children=ServiceLocator.ROWS.values().stream().filter(r->field(r,SCOPE).equals(event.id())).toList();
  ok(children.size()==3&&children.stream().allMatch(r->field(r,REV).equals(event.id())&&field(r,PROFILE).equals("P2")&&field(r,ACL).equals(A+","+B)),
     "start children share event revision and protected scope");
  var reorderEvent=new MeetingEventRows.Event("ORDER","P2","T","MEETING",B,"reorder",event.id());
  var reorder=MeetingEventRows.action(reorderEvent,Map.of("ids",List.of("member")));
  writer.append(reorder,membership.meetingAccess(B,"P2").orElseThrow());
  ok(ServiceLocator.ROWS.values().stream().anyMatch(r->field(r,SCOPE).equals(reorderEvent.id())&&field(r,MID).equals("member")),
     "reorder saves native child positions");
  int writes=ServiceLocator.writes;
  boolean duplicateRejected=false;
  try {writer.append(MeetingEventRows.start(racingStart,settings,List.of(new MeetingEventRows.Participant("member","Bob",B)),List.of("Status?")),
        membership.meetingAccess(A,"P2").orElseThrow());}
  catch(ConcurrentModificationException expected){duplicateRejected=true;}
  ok(duplicateRejected&&writes==ServiceLocator.writes,"a claimed start rejects retries before creating another roster");
  boolean revoked=false;
  try {writer.append(reorder,new MembershipReader.MeetingAccess("T","TR","STALE"));}
  catch(IllegalStateException expected){revoked=true;}
  ok(revoked&&writes==ServiceLocator.writes,"native writer denies stale profile before writing");
  var foreignChild=new MeetingEventRows.Row(RlsResource.NS+"Membership Request",batch.children().get(0).fields());
  boolean wrongDefinition=false;
  try {writer.append(new MeetingEventRows.Batch(batch.event(),List.of(foreignChild)),commandAccess);}
  catch(IllegalStateException expected){wrongDefinition=true;}
  ok(wrongDefinition&&writes==ServiceLocator.writes,"native writer cannot be redirected to another record type");


  var p4=profile("P4","P4R",A+","+B);
  put(p4,536871005,1,C1,1);
  ServiceLocator.ROWS.put("P4",p4.copy());
  row("Profile Question","P4Q","NATIVE","P4","P4R",A+","+B,PROFILE,"P4",POS,0,QUESTION,"Native question");
  var nativeCommands=new NativeMeetingCommands(new PilotStore());
  var grant=membership.meetingAccess(B,"P4").orElseThrow();
  var startRequest=new NativeMeetingCommands.Request("REQUEST","P4",B,"LIVE","start","",grant);
  var selection=List.of(new NativeMeetingStartSnapshot.Selection("TM",null,null));
  var startId=nativeCommands.start(startRequest,selection);
  var replay=new NativeMeetingEventReader(new PilotStore()).history("T","P4");
  ok(replay.target("LIVE").controlRevision().equals(startId),"native command dispatch persists and reloads a started meeting");
  ok(replay.target("LIVE").state().speakers().get(0).login().equals(A)
          &&replay.target("LIVE").state().questions().equals(List.of("Native question")),
     "start uses the native roster and questions rather than client-supplied values");
  var wrongActor=new NativeMeetingCommands.Request("ATTEMPT","P4",A,"LIVE","pause",startId,
        membership.meetingAccess(A,"P4").orElseThrow());
  boolean forbidden=false;
  try {nativeCommands.applyControl(wrongActor,Map.of());}
  catch(MeetingMachine.Rejected expected){forbidden=true;}
  ok(forbidden,"team member who does not lead the meeting cannot pause it");
  boolean racing=false;
  try {nativeCommands.start(new NativeMeetingCommands.Request("RACE","P4",B,"OTHER","start","",grant),selection);}
  catch(MeetingMachine.Conflict expected){racing=true;}
  ok(racing,"native replay rejects a second start while the meeting is open");
  var pauseId=nativeCommands.applyControl(new NativeMeetingCommands.Request("PAUSE","P4",B,"LIVE","pause",startId,grant),Map.of());
  var endId=nativeCommands.applyControl(new NativeMeetingCommands.Request("END","P4",B,"LIVE","end",pauseId,grant),Map.of());
  ok(new NativeMeetingEventReader(new PilotStore()).history("T","P4").startPredecessor().equals(endId),
     "native replay reloads the committed end as the next start predecessor");
  publish(staged("P2","R4",A));for(String k:List.of("T","P1","P2","E","Q","M","H","RC","R3-0","R4-0"))expect(k,A);expect("R2-1","");expect("REQ",A+","+C);expect("UP",B);
  var invalid=staged("P1","BAD",A,B);put(invalid,C3,3);reject(invalid,"incomplete roster rejected before writes");expect("T",A);
  var duplicate=staged("P1","DUP",A,A);reject(duplicate,"duplicate identity rejected before writes");
  var unauthorized=staged("P1","NOAUTH",A,B);AccessResource.admin=false;reject(unauthorized,"ordinary caller rejected before writes");AccessResource.admin=true;
  var p3=profile("P3","NEW","");ServiceLocator.ROWS.remove("P3");put(p3,C3,1);member("NEW-M","P3","NEW",B,0,"P3",A);publish(p3);expect("T",A+","+B);expect("P3",A+","+B);expect("NEW-M",A+","+B);
  var disable=ServiceLocator.ROWS.get("P3").copy();put(disable,ENABLED,"N");publish(disable);expect("T",A);expect("NEW-M","");
  var off=ServiceLocator.ROWS.get("T").copy();put(off,ENABLED,"N");publish(off);expect("T","");expect("H","");expect("REQ",C);expect("UP",B);
  System.out.println("Team ACL action checks: "+n);
 }
}'''
}
class TeamAcl(unittest.TestCase):
 def test_native_registration_and_qualifications(self):
  paths=sorted((DB/'rule').glob('RLS - Ordinary recalculate *.def'));self.assertEqual(len(paths),3)
  for p in paths:
   d=G['S']['parse'](p.read_text());self.assertEqual(d['triggerEvent']['executionOrder'],470);a=d['actions'][0];self.assertEqual(a['actionTypeName'],'com.hlx.standup:Recalculate Standup Team Access');self.assertEqual(a['inputMap'],[{'assignTarget':'Parent Record','expression':'$\\ENTRY$'}]);self.assertEqual(a['outputMap'],[{'assignTarget':'RLS Readers Input','expression':'${actionResult.output}'}]);self.assertIsNone(a['runAsUser']);self.assertIn(d['name']+'\\',(DB/'container/com.hlx.standup.def').read_text());self.assertNotIn('ON_IMPORT',d['triggerEvent']['eventTypes'])
   if 'update' in p.stem:self.assertIn('OLDVALUE(${ruleContext.536871000})',d['qualification']['expression']);self.assertNotIn('536871090',d['qualification']['expression'])
  sync=(R/'tools/sync-server.py').read_text()
  for service in ('TeamAclService','DirectoryService','MeetingCommandService'):
   self.assertIn(repr(service),sync)
 def test_action_and_write_plan(self):
  with tempfile.TemporaryDirectory() as td:
   root=pathlib.Path(td);files=[]
   for name,s in STUBS.items():
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s);files.append(str(p))
   for name in ('TeamAclService','MembershipReader','RosterAccess','MeetingEventRows','NativeMeetingEventWriter','MeetingMachine','NativeMeetingHistory','NativeMeetingEventReader','NativeMeetingCommands','NativeMeetingStartSnapshot'):files.append(str(R/'app/server'/J/(name+'.java')))
   proc=subprocess.run(['javac','--release','17','-d',str(root/'classes'),*files],capture_output=True,text=True);self.assertEqual(proc.returncode,0,proc.stderr)
   proc=subprocess.run(['java','-cp',str(root/'classes'),'com.hlx.standup.server.TeamAclTest'],capture_output=True,text=True);self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr);print(proc.stdout)
 def test_acceptance_syntax(self):
  ast.parse((R/'tools/test-membership-rls.py').read_text());s=(R/'tools/test-membership-rls.py').read_text();self.assertIn('Final revocation including history',s);self.assertIn('Rollback retained existing access',s);self.assertIn('ACL not in fields',s)
if __name__=='__main__':unittest.main(verbosity=2)
