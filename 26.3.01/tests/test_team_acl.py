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
 RX+'services/common/annotation/AccessControlledMethod.java':'''package com.bmc.arsys.rx.services.common.annotation; public @interface AccessControlledMethod { AuthorizationLevel authorization(); enum AuthorizationLevel {Administrator, ValidUser} }''',
 RX+'services/common/annotation/RxInstanceTransactional.java':'''package com.bmc.arsys.rx.services.common.annotation; public @interface RxInstanceTransactional {boolean readOnly(); Class<?>[] rollbackFor();}''',
 RX+'services/record/domain/RecordInstance.java':'''package com.bmc.arsys.rx.services.record.domain;
import java.util.*; public class RecordInstance {private final String name,id;private final Map<Integer,String> f=new HashMap<>();public RecordInstance(String name,String id){this.name=name;this.id=id;}public RecordInstance(RecordInstance r){this(r.name,r.id);f.putAll(r.f);}public Map<Integer,String> getFieldInstances(){return f;}public String getId(){return id;}public String getRecordDefinitionName(){return name;}public String getFieldValue(int i){return i==379?id:f.get(i);} public void setFieldValue(int i,String v){f.put(i,v);}public RecordInstance copy(){var r=new RecordInstance(name,id);r.f.putAll(f);return r;}}''',
 RX+'application/common/ServiceLocator.java':'''package com.bmc.arsys.rx.application.common;
import java.util.*;import com.bmc.arsys.rx.services.record.domain.RecordInstance;
public class ServiceLocator {public static final Map<String,RecordInstance> ROWS=new LinkedHashMap<>();public static int writes=0;public static boolean currentUserAdmin=true;public static UserService getUserService(){return new UserService();}public static RecordService getRecordService(){return new RecordService();} public record User(String login){public String getLoginName(){return login;} public String getFullName(){return login;}} public static class UserService {public boolean isCurrentUserAdmin(){return currentUserAdmin;}public User getUser(String login){return new User(login);}} public static class RecordService {public List<String> getRecordDefinitionNames(){return List.of("com.hlx.standup:Helix Standup Direct Meeting");}public RecordInstance buildRecordInstance(String name){return new RecordInstance(name,UUID.randomUUID().toString());}public void createRecordInstance(RecordInstance r){r.setFieldValue(1,String.format("%015d",writes+1));r.setFieldValue(3,Long.toString(System.currentTimeMillis()/1000));updateRecordInstance(r);}public void updateRecordInstance(RecordInstance r){writes++;ROWS.put(r.getId(),r.copy());} public RecordInstance getRecordInstance(String name,String id){var r=ROWS.get(id);return r!=null&&r.getRecordDefinitionName().equals(name)?r.copy():null;}}}''',
 J+'AccessResource.java':'''package com.hlx.standup.server; class AccessResource {static boolean admin=true;static String actor="bob";static String nativeLogin(Object ctx){return actor;}static void admin(){if(!admin)throw new SecurityException();}}''',
 J+'RlsResource.java':'''package com.hlx.standup.server; class RlsResource {static final String NS="com.hlx.standup:Helix Standup ";static boolean strict(String s,boolean b){return b&&s.startsWith(NS);}}''',
 J+'PilotStore.java':r'''package com.hlx.standup.server;
import java.util.*;import java.util.regex.*;import com.bmc.arsys.rx.application.common.ServiceLocator;import com.bmc.arsys.rx.services.record.domain.RecordInstance;
class PilotStore {
 static final int ID=379,KEY=536870913,NAME=536870914,CAT=536870915,SCOPE=536870916,VERSION=536870918,ENABLED=536870919,REV=536871000,C1=536871001,C2=536871002,C3=536871003,MEETING=536871019,TYPE=536871021,BASE=536871022,TITLE=536871023,SID=536871026,
 TEXT=536871027,KIND=536871028,QUICK=536871030,PEOPLE=536871031,DONE=536871034,
 MID=536871037,MNAME=536871038,MLOGIN=536871039,POS=536871040,QUESTION=536871041,REORDER=536871010;
 static String eq(int f,String v){return "'"+f+"' = \""+MeetingMachine.key(v)+"\"";}
 static String field(RecordInstance r,int f){return Objects.toString(r.getFieldValue(f),"");}static int integer(RecordInstance r,int f){return Integer.parseInt(field(r,f));}static void put(RecordInstance r,Object...fs){for(int i=0;i<fs.length;i+=2)r.setFieldValue((int)fs[i],Objects.toString(fs[i+1],""));}
 static boolean staleProfileLookup; static int inheritedRosterQueries;
 static boolean match(RecordInstance r,String q){q=q.trim();int depth=0;for(int i=0;i<q.length();i++){char c=q.charAt(i);if(c=='(')depth++;else if(c==')')depth--;else if(depth==0&&q.startsWith(" OR ",i))return match(r,q.substring(0,i))||match(r,q.substring(i+4));}depth=0;for(int i=0;i<q.length();i++){char c=q.charAt(i);if(c=='(')depth++;else if(c==')')depth--;else if(depth==0&&q.startsWith(" AND ",i))return match(r,q.substring(0,i))&&match(r,q.substring(i+5));}if(q.startsWith("(")&&q.endsWith(")"))return match(r,q.substring(1,q.length()-1));var m=Pattern.compile("'(\\d+)' = \"([^\"]+)\"").matcher(q);if(!m.matches())throw new IllegalStateException("Mock cannot parse "+q);return field(r,Integer.parseInt(m.group(1))).equals(m.group(2));}
 List<RecordInstance> queryName(String name,String q,int size,int offset,int sort,boolean asc){if(name.equals(RlsResource.NS+"Team Member")&&q.contains(eq(SCOPE,"T")))inheritedRosterQueries++;var result=ServiceLocator.ROWS.values().stream().filter(r->r.getRecordDefinitionName().equals(name)&&match(r,q)).sorted(Comparator.comparing(r->sort==ID?r.getId():field(r,sort))).skip(offset).limit(size).map(RecordInstance::copy).toList();
 if(staleProfileLookup&&name.equals(RlsResource.NS+"Profile")&&q.equals(eq(KEY,"P2"))&&result.size()==1)
   put(result.get(0),REV,"STALE");
 return result;}
}''',
 'com/fasterxml/jackson/core/JsonFactory.java':'''package com.fasterxml.jackson.core; public class JsonFactory { public static Builder builder(){return new Builder();} public static class Builder {public Builder enable(StreamReadFeature feature){return this;}public JsonFactory build(){return new JsonFactory();}}}''',
 'com/fasterxml/jackson/core/StreamReadFeature.java':'''package com.fasterxml.jackson.core; public enum StreamReadFeature {STRICT_DUPLICATE_DETECTION}''',
 'com/fasterxml/jackson/core/type/TypeReference.java':'''package com.fasterxml.jackson.core.type; public abstract class TypeReference<T>{}''',
 'com/fasterxml/jackson/databind/ObjectMapper.java':'''package com.fasterxml.jackson.databind;import java.util.*;import java.io.*;import com.fasterxml.jackson.core.JsonFactory;import com.fasterxml.jackson.core.type.TypeReference; public class ObjectMapper {public ObjectMapper(JsonFactory f){} @SuppressWarnings("unchecked") public <T> T readValue(String s,TypeReference<T> t)throws IOException{if(s.equals("{}"))return (T)new LinkedHashMap<>();if(s.equals("start-fixture"))return (T)new LinkedHashMap<>(Map.of("attendance",List.of(Map.of("id","TM"))));throw new IOException("Mock input not defined");}}''',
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
 static String fixturePublish(NativeMeetingCommands.Request request, MeetingEventRows.Batch batch) {
  new MeetingEventFixture().append(batch,request.expected());
  String id=batch.event().fields().get(KEY);
  new MeetingProjectionFixture(new PilotStore()).publish(request,id);
  return id;
 }
 static String fixtureStart(NativeMeetingCommands commands,NativeMeetingCommands.Request request,List<NativeMeetingStartSnapshot.Selection> attendance) {
  return fixturePublish(request,commands.planStart(request,attendance));
 }
 static String fixtureControl(NativeMeetingCommands commands,NativeMeetingCommands.Request request,Map<String,Object> input) {
  return fixturePublish(request,commands.planControl(request,input));
 }
 public static void main(String[] args){
  row("Team","T","TEAM","GLOBAL","TR",A,C1,1);member("TM","T","TR",A,0,"",A);profile("P1","P1R",A);profile("P2","P2R",A);
  row("Event","E","EVENT","P2","ER",A,PROFILE,"P2");row("Meeting Question","Q","NATIVE","E","ER",A,PROFILE,"P2");row("Meeting","M","MEETING_RESULT","P2","MR",A,TEAM,"T",PROFILE,"P2");row("Meeting Participant Result","H","NATIVE","M","MR",A,TEAM,"T",PROFILE,"P2");row("Replay Checkpoint","RC","REPLAY_CHECKPOINT","P2","RCR",A);
  row("Membership Request","REQ","JOIN","JOIN-P-P2","RR",A+","+C,TEAM,"T",PROFILE,"P2",LOGIN,C,2,C);row("User Profile","UP","AVATAR","PRIVATE","UR",B,LOGIN,B);
  publish(staged("P1","R1",A,B));for(String k:List.of("T","P1","P2","TM","R1-0","R1-1","E","Q","M","H","RC"))expect(k,A+","+B);expect("REQ",A+","+B+","+C);expect("UP",B);
  var membership=new MembershipReader(new PilotStore());
  PilotStore.inheritedRosterQueries=0;
  ok(membership.teamReaders("T").readers().equals(Set.of(A,B))&&PilotStore.inheritedRosterQueries==1,"inherited team roster read once per authorization calculation");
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
  var writer=new MeetingEventFixture();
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
  int writesBeforePreview=ServiceLocator.writes;
  var directPreview=new DirectMeetingPreview(new PilotStore());
  var directResult=directPreview.preview(B,"P4").orElseThrow();
  ok(directResult.get("roundTrip").equals(true)&&directResult.get("persisted").equals(false)&&directResult.get("participants").equals(1)&&directResult.get("questions").equals(1),"direct preview derives roster and questions from native configuration");
  ok(directPreview.preview(C,"P4").isEmpty(),"direct preview denies outsider");
  ok(ServiceLocator.writes==writesBeforePreview,"direct preview performs no writes");
  // Emulate fixed native Rule outputs and record persistence, not Helix execution.
  var startService=new DirectMeetingStartService();String qa="HSQA-0123456789abcdef0123456789abcdef";
  var h=new RecordInstance(DirectMeetingStartService.H,"QA-H");put(h,2,B,8,"Direct meeting sandbox",PROFILE,"P4",MEETING,qa);
  AccessResource.admin=false;AccessResource.actor=C;boolean outsiderStart=false;
  try{startService.prepare(h);}catch(MeetingMachine.Rejected e){outsiderStart=true;}ok(outsiderStart,"direct start rejects another caller identity");
  var outHeader=new RecordInstance(DirectMeetingStartService.H,"QA-OUT");put(outHeader,2,C,8,"Direct meeting sandbox",PROFILE,"P4",MEETING,qa);
  boolean deniedStart=false;try{startService.prepare(outHeader);}catch(MeetingMachine.Rejected e){deniedStart=true;}ok(deniedStart,"direct start rejects nonmember");
  AccessResource.actor=B;int startWrites=ServiceLocator.writes;
  ok(startService.validateInput("P4",qa).getActor().equals(B),"direct process admission returns authenticated actor");
  AccessResource.actor=C;boolean deniedProcess=false;try{startService.validateInput("P4",qa);}catch(MeetingMachine.Rejected e){deniedProcess=true;}ok(deniedProcess,"direct process admission denies nonmember");AccessResource.actor=B;
  var hf=startService.prepare(h).fields();hf.forEach(h::setFieldValue);ServiceLocator.ROWS.put(h.getId(),h.copy());
  ok(field(h,DirectMeetingRows.STATUS).equals("Preparing")&&field(h,ACL).equals(A+","+B),"direct header uses server-derived status and readers");
  boolean duplicateStart=false;try{startService.prepare(new RecordInstance(h.getRecordDefinitionName(),h.getId()){{put(this,2,B,8,"Direct meeting sandbox",PROFILE,"P4",MEETING,qa);}});}catch(MeetingMachine.Rejected e){duplicateStart=true;}ok(duplicateStart,"direct start denies second header for profile");
  var preparingIdentity=new DirectMeetingState.Identity("T","P4",qa);
  boolean notPublished=false;try{new DirectMeetingReader(new PilotStore(),true).load(B,preparingIdentity);}catch(MeetingMachine.Conflict e){notPublished=true;}
  ok(notPublished,"preparing direct snapshot returns a conflict rather than partial state");
  ok(new DirectMeetingReader(new PilotStore(),true).load(C,preparingIdentity).isEmpty(),"preparing snapshot does not reveal existence to outsider");
  ok(DirectMeetingReader.normalize(DirectMeetingRows.START,"2026-12-14T15:00:00+01:00").equals("1797256800"),"native offset timestamp normalizes to epoch seconds");
  var planned=startService.readByIdentity("P4",qa);ok(planned.getRecordId().equals(h.getId()),"direct process resolves exact persisted header ID");
  boolean deniedWrong=false;try{startService.readByIdentity("P4","HSQA-1123456789abcdef0123456789abcdef");}catch(MeetingMachine.Rejected e){deniedWrong=true;}ok(deniedWrong,"direct process refuses different meeting identity");
  ok(planned.getParticipants().size()==1&&planned.getQuestions().size()==1&&planned.getActor().equals(B),"native start plans participant and question positions");
  var publishRequest=h.copy();put(publishRequest,DirectMeetingStartService.PUBLISH,1);
  boolean missingChildren=false;try{startService.publish(publishRequest);}catch(MeetingMachine.Rejected e){missingChildren=true;}ok(missingChildren,"direct publication refuses incomplete children");
  var qaKeys=new ArrayList<String>();qaKeys.add(h.getId());
  for(String kind:List.of(DirectMeetingStartService.P,DirectMeetingStartService.Q)){
    var child=new RecordInstance(kind,"QA-C-"+qaKeys.size());put(child,2,B,8,"Direct meeting sandbox",SCOPE,field(h,KEY),POS,0);
    AccessResource.actor=A;boolean deniedChild=false;try{var foreign=child.copy();put(foreign,2,A);startService.child(foreign);}catch(MeetingMachine.Rejected e){deniedChild=true;}ok(deniedChild,"direct child rejects nonowner even when team member");
    AccessResource.actor=B;startService.child(child).fields().forEach(child::setFieldValue);ServiceLocator.ROWS.put(child.getId(),child.copy());qaKeys.add(child.getId());
  }
  AccessResource.actor=A;boolean deniedPublish=false;try{startService.publish(publishRequest);}catch(MeetingMachine.Rejected e){deniedPublish=true;}ok(deniedPublish,"direct publication rejects nonowner");
  AccessResource.actor=B;ok(startService.publish(publishRequest).equals("Running"),"complete direct child set can be published");
  put(h,DirectMeetingRows.STATUS,"Running",DirectMeetingStartService.PUBLISH,1);ServiceLocator.ROWS.put(h.getId(),h.copy());
  var qaId=new DirectMeetingState.Identity("T","P4",qa);ok(new DirectMeetingReader(new PilotStore(),true).load(B,qaId).isPresent(),"direct header and children read back without Event");
  ok(ServiceLocator.writes==startWrites,"direct service performs no record writes; native rule/process persists outputs");
  AccessResource.admin=true;
  var directId=new DirectMeetingState.Identity("T","P4","DIRECT-LIVE");
  var directState=DirectMeetingState.start(directId,B,Map.of("name","Direct test","members",List.of(Map.of("id","TM","name","Alice","login",A)),"questions",List.of("Native question"),"reorder",true),1797243012345L,(login,team,profile)->true);
  var directRows=DirectMeetingRows.encodeRows(directState);
  var directFixture=new LinkedHashMap<String,Map<Integer,String>>();
  directFixture.put("Meeting",directRows.header());directFixture.put("Meeting Participant Result",directRows.participants().get(0));directFixture.put("Meeting Question",directRows.questions().get(0));
  for(var f:directFixture.entrySet()){String k=f.getValue().get(KEY);var rr=new RecordInstance(RlsResource.NS+f.getKey(),k);f.getValue().forEach(rr::setFieldValue);put(rr,ACL,A+","+B);ServiceLocator.ROWS.put(k,rr);}
  var reader=new DirectMeetingReader(new PilotStore());int beforeDirect=ServiceLocator.writes;
  ok(reader.load(B,directId).orElseThrow().equals(directState),"read persisted direct native snapshot without Event");
  ok(reader.load(C,directId).isEmpty(),"direct snapshot denies nonmember before reading rows");
  ok(reader.load(B,new DirectMeetingState.Identity("OTHER","P4","DIRECT-LIVE")).isEmpty(),"direct snapshot rejects wrong team");
  ok(reader.load(B,new DirectMeetingState.Identity("T","P4","MISSING")).isEmpty(),"direct snapshot missing meeting returns empty");
  String directHeader=directRows.header().get(KEY),directParticipant=directRows.participants().get(0).get(KEY),directQuestion=directRows.questions().get(0).get(KEY);
  var participantFixture=ServiceLocator.ROWS.remove(directParticipant);boolean incomplete=false;try{reader.load(B,directId);}catch(MeetingMachine.Rejected e){incomplete=true;}finally{ServiceLocator.ROWS.put(directParticipant,participantFixture);}
  ok(incomplete,"missing native child never returns partial state");
  put(participantFixture,REV,"STALE");boolean staleChild=false;try{reader.load(B,directId);}catch(MeetingMachine.Rejected e){staleChild=true;}finally{put(participantFixture,REV,directRows.header().get(REV));}
  ok(staleChild,"stale native child never returns partial state");
  put(participantFixture,536871016,"OTHER");boolean wrongChild=false;try{reader.load(B,directId);}catch(MeetingMachine.Rejected e){wrongChild=true;}finally{put(participantFixture,536871016,"T");}
  ok(wrongChild,"wrong direct child relation is rejected");
  var directHeaderRow=ServiceLocator.ROWS.get(directHeader);put(directHeaderRow,DirectMeetingRows.START,"2026-12-14T09:30:12Z",DirectMeetingRows.REORDER,"true");
  // Use exact epoch-second fixture for the alternate ISO representation.
  put(directHeaderRow,DirectMeetingRows.START,java.time.Instant.ofEpochSecond(Long.parseLong(directRows.header().get(DirectMeetingRows.START))).toString());
  ok(reader.load(B,directId).orElseThrow().equals(directState),"native ISO timestamps and Boolean values normalize without truncation");
  ok(ServiceLocator.writes==beforeDirect,"native snapshot read does not write or elevate");
  var duplicateHeader=new RecordInstance(RlsResource.NS+"Meeting","DUP-DIRECT-HEADER");directRows.header().forEach(duplicateHeader::setFieldValue);ServiceLocator.ROWS.put(duplicateHeader.getId(),duplicateHeader);
  boolean duplicateDirect=false;try{reader.load(B,directId);}catch(MeetingMachine.Rejected e){duplicateDirect=true;}finally{ServiceLocator.ROWS.remove(duplicateHeader.getId());}
  ok(duplicateDirect,"duplicate native meeting header rejected");
  put(directHeaderRow,DirectMeetingRows.PAUSED,"Y");boolean invalidBool=false;try{reader.load(B,directId);}catch(MeetingMachine.Rejected e){invalidBool=true;}finally{put(directHeaderRow,DirectMeetingRows.PAUSED,"0");}
  ok(invalidBool,"legacy non-Boolean values not silently interpreted as new native state");
  // Reconciliation must revoke orphaned or stale child labels, not publish them.
  var orphanId=new DirectMeetingState.Identity("T","P4","ORPHAN-DIRECT");
  var orphanKey=DirectMeetingRows.childKey(orphanId,"Participant","TM");
  var orphan=new RecordInstance(RlsResource.NS+"Meeting Participant Result",orphanKey);directRows.participants().get(0).forEach(orphan::setFieldValue);
  put(orphan,KEY,orphanKey,SCOPE,DirectMeetingRows.meetingKey(orphanId),MEETING,orphanId.meeting(),ACL,A+","+B);ServiceLocator.ROWS.put(orphanKey,orphan);

  var startRequest=new NativeMeetingCommands.Request("REQUEST","P4",B,"LIVE","start","",grant);
  var selection=List.of(new NativeMeetingStartSnapshot.Selection("TM",null,null));
  int beforeAdmission=ServiceLocator.writes;
  nativeCommands.validateAdmission(startRequest,Map.of());
  ok(ServiceLocator.writes==beforeAdmission,"start admission is read-only");
  var startId=fixtureStart(nativeCommands,startRequest,selection);
  String stateKey=MeetingProjectionFixture.stateKey("P4","LIVE");
  var stateRows=new PilotStore().queryName(MeetingProjectionFixture.RECORD,eq(KEY,stateKey),2,0,ID,true);
  ok(stateRows.size()==1&&field(stateRows.get(0),CAT).equals("MEETING_STATE")&&field(stateRows.get(0),ACL).equals(A+","+B),"server materializes one protected meeting state header");
  ok(field(stateRows.get(0),MeetingProjectionFixture.STATUS).equals("Running")&&field(stateRows.get(0),MeetingProjectionFixture.SOURCE_REV).equals(startId),"meeting state records running status and control revision");
  var projectedParticipants=new PilotStore().queryName(RlsResource.NS+"Meeting Participant Result",eq(SCOPE,stateKey),10,0,ID,true);
  ok(projectedParticipants.size()==1&&field(projectedParticipants.get(0),536871050).equals("active")&&field(projectedParticipants.get(0),REV).equals(field(stateRows.get(0),REV))&&field(projectedParticipants.get(0),ACL).equals(A+","+B),"native participant projection shares committed revision and ACL");
  var replay=new NativeMeetingEventReader(new PilotStore()).history("T","P4");
  ok(replay.target("LIVE").controlRevision().equals(startId),"native command dispatch persists and reloads a started meeting");
  ok(replay.target("LIVE").state().speakers().get(0).login().equals(A)
          &&replay.target("LIVE").state().questions().equals(List.of("Native question")),
     "start uses the native roster and questions rather than client-supplied values");
  var wrongActor=new NativeMeetingCommands.Request("ATTEMPT","P4",A,"LIVE","next",startId,
        membership.meetingAccess(A,"P4").orElseThrow());
  boolean forbidden=false;
  try {fixtureControl(nativeCommands,wrongActor,Map.of());}
  catch(MeetingMachine.Rejected expected){forbidden=true;}
  ok(forbidden,"team member who does not lead the meeting cannot move to the next speaker");
  int beforeDenied=ServiceLocator.writes;
  boolean deniedAtSubmit=false;
  try {nativeCommands.validateAdmission(wrongActor,Map.of());}
  catch(MeetingMachine.Rejected expected){deniedAtSubmit=true;}
  ok(deniedAtSubmit&&ServiceLocator.writes==beforeDenied,"nonleader denied at intake without writes");
  nativeCommands.validateAdmission(new NativeMeetingCommands.Request("NEXT","P4",B,"LIVE","next",startId,grant),Map.of());
  ok(ServiceLocator.writes==beforeDenied,"leader control admission is read-only");
  for(String disabled:List.of("pause","resume")){
    boolean blocked=false;try{nativeCommands.validateAdmission(new NativeMeetingCommands.Request("BLOCKED-"+disabled,"P4",B,"LIVE",disabled,startId,grant),Map.of());}catch(MeetingMachine.Rejected expected){blocked=true;}
    ok(blocked&&ServiceLocator.writes==beforeDenied,"normal meeting rejects "+disabled+" without writes");
  }
  boolean startDenied=false;
  try {nativeCommands.validateAdmission(new NativeMeetingCommands.Request("RACE","P4",B,"OTHER","start","",grant),Map.of());}
  catch(MeetingMachine.Conflict expected){startDenied=true;}
  ok(startDenied&&ServiceLocator.writes==beforeDenied,"second start denied at intake without writes");
  boolean racing=false;
  try {fixtureStart(nativeCommands,new NativeMeetingCommands.Request("RACE","P4",B,"OTHER","start","",grant),selection);}
  catch(MeetingMachine.Conflict expected){racing=true;}
  ok(racing,"native replay rejects a second start while the meeting is open");
  var topicId=fixtureControl(nativeCommands,new NativeMeetingCommands.Request("TOPIC","P4",B,"LIVE","topic",startId,grant),Map.of("kind","help","text","Native help","speakerId","TM","people","","quick",false));
  var projectedHelp=new PilotStore().queryName(RlsResource.NS+"Help",eq(SCOPE,stateKey),10,0,ID,true);
  ok(projectedHelp.size()==1&&field(projectedHelp.get(0),TEXT).equals("Native help")&&field(projectedHelp.get(0),ACL).equals(A+","+B),"native help projection carries text and ACL");
  var helpId=field(projectedHelp.get(0),536871053);
  fixtureControl(nativeCommands,new NativeMeetingCommands.Request("RESOLVE","P4",B,"LIVE","resolve",startId,grant),Map.of("id",helpId,"done",true));
  var resolvedHelp=new PilotStore().queryName(RlsResource.NS+"Help",eq(SCOPE,stateKey),10,0,ID,true);
  ok(resolvedHelp.size()==1&&resolvedHelp.get(0).getId().equals(projectedHelp.get(0).getId())&&field(resolvedHelp.get(0),DONE).equals("1"),"native help resolution updates stable row");
  var nextId=fixtureControl(nativeCommands,new NativeMeetingCommands.Request("NEXT","P4",B,"LIVE","next",startId,grant),Map.of());
  var readyState=new PilotStore().queryName(MeetingProjectionFixture.RECORD,eq(KEY,stateKey),2,0,ID,true);
  ok(readyState.size()==1&&field(readyState.get(0),MeetingProjectionFixture.STATUS).equals("Ready"),"next updates the same native state record");
  var beforeLiveProfile=ServiceLocator.ROWS.get("P4").copy();var liveTemplateProfile=beforeLiveProfile.copy();put(liveTemplateProfile,536871005,0);ServiceLocator.ROWS.put("P4",liveTemplateProfile);
  var liveTemplateChange=new RecordInstance(RlsResource.NS+"Profile","P4");put(liveTemplateChange,536871004,"STANDARD");
  ServiceLocator.currentUserAdmin=false;AccessResource.actor=B;int liveBefore=ServiceLocator.writes;boolean deniedLive=false;
  try{new MeetingCommandService().validateTemplateSelection(liveTemplateChange);}catch(MeetingMachine.Conflict expected){deniedLive=true;}
  ok(deniedLive&&ServiceLocator.writes==liveBefore,"template change rejected during open meeting");
  var liveRetire=new RecordInstance(RlsResource.NS+"Profile","P4");put(liveRetire,ENABLED,"N");boolean blockedRetire=false;try{new MeetingCommandService().validateRetirement(liveRetire);}catch(RuntimeException expected){blockedRetire=true;}ok(blockedRetire&&ServiceLocator.writes==liveBefore,"cannot retire a live meeting");
  ServiceLocator.ROWS.put("P4",beforeLiveProfile);ServiceLocator.currentUserAdmin=true;
  var liveQuestionChange=new RecordInstance(RlsResource.NS+"Profile Question","P4Q");put(liveQuestionChange,QUESTION,"Updated text");
  ServiceLocator.currentUserAdmin=false;AccessResource.actor=B;boolean liveQuestionDenied=false;try{new MeetingCommandService().validateProfileQuestionText(liveQuestionChange);}catch(RuntimeException expected){liveQuestionDenied=true;}
  ok(liveQuestionDenied&&ServiceLocator.writes==liveBefore,"question text change rejected during open meeting");ServiceLocator.currentUserAdmin=true;
  var endId=fixtureControl(nativeCommands,new NativeMeetingCommands.Request("END","P4",B,"LIVE","end",nextId,grant),Map.of());
  ok(new NativeMeetingEventReader(new PilotStore()).history("T","P4").startPredecessor().equals(endId),
     "native replay reloads the committed end as the next start predecessor");
  var endedState=new PilotStore().queryName(MeetingProjectionFixture.RECORD,eq(KEY,stateKey),2,0,ID,true);
  ok(endedState.size()==1&&field(endedState.get(0),MeetingProjectionFixture.STATUS).equals("Ended")&&field(endedState.get(0),MeetingProjectionFixture.SOURCE_COUNT).equals("5")&&!field(endedState.get(0),MeetingProjectionFixture.END).isEmpty(),"end updates status, end timestamp and accepted count");
  ok(endedState.get(0).getId().equals(stateRows.get(0).getId())&&!stateKey.equals("LIVE"),"state has stable physical identity and a separate key namespace");
  var finalParticipants=new PilotStore().queryName(RlsResource.NS+"Meeting Participant Result",eq(SCOPE,stateKey),10,0,ID,true);
  ok(finalParticipants.size()==1&&finalParticipants.get(0).getId().equals(projectedParticipants.get(0).getId())&&field(finalParticipants.get(0),REV).equals(field(endedState.get(0),REV))&&!field(finalParticipants.get(0),536871050).equals("active"),"participant projection updates stable record at end");
  // Retirement guard checks Current User, including active meetings and outsider denial.
  var retirement=new MeetingCommandService();var retire=new RecordInstance(RlsResource.NS+"Profile","P4");put(retire,ENABLED,"N");
  ServiceLocator.currentUserAdmin=false;AccessResource.actor=B;int retirementWrites=ServiceLocator.writes;
  ok(retirement.validateRetirement(retire).equals("OK")&&ServiceLocator.writes==retirementWrites,"linked member validates idle meeting retirement without writes");
  AccessResource.actor=C;boolean outsiderRetire=false;try{retirement.validateRetirement(retire);}catch(RuntimeException expected){outsiderRetire=true;}ok(outsiderRetire&&ServiceLocator.writes==retirementWrites,"outsider cannot retire meeting");
  ServiceLocator.currentUserAdmin=true;AccessResource.actor=A;ok(retirement.validateRetirement(retire).equals("OK"),"administrator validates idle meeting retirement");
  var ownTemplate=new RecordInstance(RlsResource.NS+"Template","NEW-TEMPLATE");put(ownTemplate,8,"New template",NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"One?\\nTwo?");
  AccessResource.admin=true;var preparedTemplate=retirement.prepareTemplate(ownTemplate);ok(preparedTemplate.getFieldKey().startsWith("HSTPL-")&&preparedTemplate.getFieldCount()==0&&preparedTemplate.getFieldName().equals("New template"),"native template editor generates a protected new header");
  AccessResource.admin=false;boolean blockedTemplate=false;try{retirement.prepareTemplate(ownTemplate);}catch(RuntimeException expected){blockedTemplate=true;}ok(blockedTemplate,"ordinary user cannot initialize a global template");AccessResource.admin=true;
  // Existing custom question text: only current revision, valid membership and idle meeting.
  ServiceLocator.currentUserAdmin=false;AccessResource.actor=B;int beforeQuestion=ServiceLocator.writes;
  var qEdit=new RecordInstance(RlsResource.NS+"Profile Question","P4Q");put(qEdit,QUESTION,"Rephrased question?");
  var questionService=new MeetingCommandService();
  ok(questionService.validateProfileQuestionText(qEdit).equals("OK")&&ServiceLocator.writes==beforeQuestion,"current custom question text validated without writes");
  for(String invalid:List.of("", " ", "two\\nlines", "x".repeat(251))){put(qEdit,QUESTION,invalid);boolean denied=false;try{questionService.validateProfileQuestionText(qEdit);}catch(RuntimeException expected){denied=true;}ok(denied&&ServiceLocator.writes==beforeQuestion,"invalid custom question rejected");}
  put(qEdit,QUESTION,"Rephrased question?");AccessResource.actor=C;boolean outsiderQuestion=false;try{questionService.validateProfileQuestionText(qEdit);}catch(RuntimeException expected){outsiderQuestion=true;}
  ok(outsiderQuestion&&ServiceLocator.writes==beforeQuestion,"outsider cannot edit question");AccessResource.actor=B;
  var qPrior=ServiceLocator.ROWS.get("P4Q").copy();var staleQuestion=qPrior.copy();put(staleQuestion,REV,"STALE");ServiceLocator.ROWS.put("P4Q",staleQuestion);boolean staleDenied=false;try{questionService.validateProfileQuestionText(qEdit);}catch(RuntimeException expected){staleDenied=true;}
  ok(staleDenied&&ServiceLocator.writes==beforeQuestion,"stale question revision cannot be edited");ServiceLocator.ROWS.put("P4Q",qPrior);
  ServiceLocator.currentUserAdmin=true;
  // Scalar template selection uses current membership, does not alter ACL/revision or write data.
  var templateChange=new RecordInstance(RlsResource.NS+"Profile","P4");put(templateChange,536871004,"STANDARD");
  var selectTemplate=new MeetingCommandService();
  ServiceLocator.currentUserAdmin=false;AccessResource.actor=B;
  int beforeTemplate=ServiceLocator.writes;
  boolean deniedCustom=false;try{selectTemplate.validateTemplateSelection(templateChange);}catch(RuntimeException expected){deniedCustom=true;}
  ok(deniedCustom&&ServiceLocator.writes==beforeTemplate,"custom-question profile cannot change template as ordinary member");
  var oldP4=ServiceLocator.ROWS.get("P4").copy();var templateP4=oldP4.copy();put(templateP4,536871005,0);ServiceLocator.ROWS.put("P4",templateP4);
  row("Template","STANDARD","TEMPLATE","GLOBAL","STDREV",A+","+B,C1,1);
  row("Template Question","STDQ","NATIVE","STANDARD","STDREV",A+","+B,POS,0,QUESTION,"Native template question");
  ok(selectTemplate.validateTemplateSelection(templateChange).equals("OK")&&ServiceLocator.writes==beforeTemplate,"member can select an existing template without writes in validator");
  for(String invalid:List.of("MISSING","")){put(templateChange,536871004,invalid);boolean denied=false;try{selectTemplate.validateTemplateSelection(templateChange);}catch(RuntimeException expected){denied=true;}ok(denied&&ServiceLocator.writes==beforeTemplate,"unknown or empty template rejected");}
  put(templateChange,536871004,"STANDARD");var oldQuestion=ServiceLocator.ROWS.remove("STDQ");boolean missingQuestion=false;try{selectTemplate.validateTemplateSelection(templateChange);}catch(RuntimeException expected){missingQuestion=true;}
  ok(missingQuestion&&ServiceLocator.writes==beforeTemplate,"incomplete template rejected");ServiceLocator.ROWS.put("STDQ",oldQuestion);AccessResource.actor=C;
  boolean deniedTemplate=false;try{selectTemplate.validateTemplateSelection(templateChange);}catch(RuntimeException expected){deniedTemplate=true;}
  ok(deniedTemplate&&ServiceLocator.writes==beforeTemplate,"outsider cannot select template");
  AccessResource.actor=B;
  var customMode=new RecordInstance(RlsResource.NS+"Profile","P4");
  put(customMode,536871004,"",536871005,1,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"First?\\nSecond?\\nThird?");
  ok(selectTemplate.validateTemplateSelection(customMode).equals("OK")&&ServiceLocator.writes==beforeTemplate,"member can activate a complete custom list without revision or ACL writes");
  var persistedCustom=templateP4.copy();put(persistedCustom,536871004,"",536871005,1,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"First?\\nSecond?\\nThird?");ServiceLocator.ROWS.put("P4",persistedCustom);
  var preview=new NativeMeetingStartSnapshot(new PilotStore()).preview(new NativeMeetingCommands.Request("CUSTOM-PREVIEW","P4",B,"CUSTOM-MEETING","start","",grant));
  ok(preview.questions().equals(List.of("First?","Second?","Third?"))&&preview.settings().template().isEmpty()&&preview.settings().custom(),"native start uses the custom list and no template");
  var customEdit=new RecordInstance(RlsResource.NS+"Profile","P4");put(customEdit,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"New first?\\nNew second?");
  ok(selectTemplate.validateTemplateSelection(customEdit).equals("OK"),"sparse custom edit supports adding/removing/reordering questions");
  for(String invalid:List.of(""," ","First?\\n","First?\\n\\nThird?","x".repeat(251),"a\\n".repeat(15)+"b")){put(customEdit,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,invalid);boolean denied=false;try{selectTemplate.validateTemplateSelection(customEdit);}catch(RuntimeException expected){denied=true;}ok(denied,"invalid question list rejected");}
  put(customEdit,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"Other?");AccessResource.actor=C;boolean customOutsider=false;try{selectTemplate.validateTemplateSelection(customEdit);}catch(RuntimeException expected){customOutsider=true;}ok(customOutsider,"outsider cannot change custom configuration");AccessResource.actor=B;
  var returnToTemplate=new RecordInstance(RlsResource.NS+"Profile","P4");put(returnToTemplate,536871004,"STANDARD",536871005,0,NativeMeetingStartSnapshot.CUSTOM_QUESTIONS,"");
  ok(selectTemplate.validateTemplateSelection(returnToTemplate).equals("OK")&&ServiceLocator.writes==beforeTemplate,"member can return to template and clear custom list");
  ServiceLocator.currentUserAdmin=true;AccessResource.actor=A;ok(selectTemplate.validateTemplateSelection(returnToTemplate).equals("OK"),"administrator uses same validated question configuration");AccessResource.actor=B;
  ServiceLocator.ROWS.put("P4",oldP4);ServiceLocator.ROWS.remove("STANDARD");ServiceLocator.ROWS.remove("STDQ");
  ServiceLocator.currentUserAdmin=true;AccessResource.actor=B;
  // Scheduler receives a persisted command ID, never a caller-controlled action payload.
  var service=new MeetingCommandService();
  var command=new RecordInstance(MeetingCommandService.RECORD,"CMD-RECORD");
  put(command,KEY,"SYNC-REQUEST",NAME,"Meeting command",8,"Meeting command",CAT,"COMMAND",SCOPE,"P4",REV,"SYNC-REQUEST",ENABLED,"Y",VERSION,1,TEAM,"T",PROFILE,"P4",MEETING,"SYNC-MEETING",TYPE,"start",BASE,"",2,B,
      MeetingCommandService.STATUS,"pending",MeetingCommandService.TEAM_REVISION,grant.teamRevision(),MeetingCommandService.PROFILE_REVISION,grant.profileRevision(),MeetingCommandService.LIST_PAYLOAD,"start-fixture");
  var scalar=new RecordInstance(MeetingCommandService.RECORD,"SCALAR");
  put(scalar,TYPE,"next");ok(MeetingCommandService.payload(scalar).isEmpty(),"next needs no JSON or scalar argument");
  for(String disabled:List.of("pause","resume")){put(scalar,TYPE,disabled);boolean blocked=false;try{MeetingCommandService.payload(scalar);}catch(MeetingMachine.Rejected expected){blocked=true;}ok(blocked,"native command decoder rejects "+disabled);}
  put(scalar,TYPE,"resolve",536871035,"TOPIC",DONE,0);ok(MeetingCommandService.payload(scalar).equals(Map.of("id","TOPIC","done",false)),"native resolve boolean and target decoded");
  put(scalar,DONE,1);ok(MeetingCommandService.payload(scalar).equals(Map.of("id","TOPIC","done",true)),"native resolve true decoded");
  put(scalar,DONE,2);boolean badFlag=false;try {MeetingCommandService.payload(scalar);}catch(MeetingMachine.Rejected expected){badFlag=true;}ok(badFlag,"invalid flag rejected");
  put(scalar,TYPE,"next");boolean extraArgument=false;try {MeetingCommandService.payload(scalar);}catch(MeetingMachine.Rejected expected){extraArgument=true;}ok(extraArgument,"unrelated native fields rejected");
  int beforeCommand=ServiceLocator.writes;
  boolean missing=false;
  try {service.verifyOwnAdmitted(command.getId());} catch(MeetingMachine.Rejected expected){missing=true;}
  ok(missing&&ServiceLocator.writes==beforeCommand,"execution rejects unpersisted command");
  AccessResource.actor=A;boolean mismatch=false;
  try {service.validate(command);} catch(MeetingMachine.Rejected expected){mismatch=true;}
  ok(mismatch&&ServiceLocator.writes==beforeCommand,"validation rejects different authenticated identity");
  AccessResource.actor=B;String stamp=service.validate(command);ok(stamp.equals(B)&&ServiceLocator.writes==beforeCommand,"caller validation stamps without writing events");
  put(command,3,System.currentTimeMillis()/1000);
  ServiceLocator.ROWS.put(command.getId(),command.copy());
  put(command,ACL,stamp);ServiceLocator.ROWS.put(command.getId(),command.copy());
  AccessResource.admin=false;
  AccessResource.actor=A;boolean otherOwner=false;
  try {service.verifyOwnAdmitted(command.getId());} catch(MeetingMachine.Rejected expected){otherOwner=true;}
  ok(otherOwner&&ServiceLocator.writes==beforeCommand,"current-user process guard rejects another person's command");
  AccessResource.actor=B;
  ok(service.verifyOwnAdmitted(command.getId()).equals(command.getId())&&ServiceLocator.writes==beforeCommand,"current-user guard permits own validated command without writes");
  var plan=service.planNative(command.getId());
  ok(ServiceLocator.writes==beforeCommand&&plan.getParticipants().size()==1&&!plan.getQuestions().isEmpty(),"native planner produces start rows without writes");
  var eventCells=service.readPlanRow(plan.getEventRow());
  ok(eventCells.getFieldCreatedBy().equals(B)&&eventCells.getFieldMeetingId().equals("SYNC-MEETING")&&eventCells.getFieldKey().equals(plan.getEventKey()),"native planner fixes event actor, meeting and key");
  ok(service.readPlanRow(plan.getParticipants().get(0)).getFieldPosition()==0,"native planner maps typed child position");
  AccessResource.actor=A;boolean otherPlan=false;
  try {service.planNative(command.getId());} catch(MeetingMachine.Rejected expected){otherPlan=true;}
  ok(otherPlan&&ServiceLocator.writes==beforeCommand,"native planner rejects other user's command");AccessResource.actor=B;
  boolean noPublication=false;try {service.confirmNative(command.getId(),plan.getEventKey());} catch(MeetingMachine.Rejected expected){noPublication=true;}
  ok(noPublication&&ServiceLocator.writes==beforeCommand,"native receipt confirmation rejects missing event without writes");
  var publication=service.planPublication("SYNC-REQUEST");
  ok(publication.getActor().equals(B)&&publication.getParticipants().size()==1&&!publication.getQuestions().isEmpty(),"direct native plan derives actor and positions");
  var ev=ServiceLocator.getRecordService().buildRecordInstance(RlsResource.NS+"Event");put(ev,2,B,8,"Native meeting publication",KEY,"SYNC-REQUEST");
  boolean incompletePublication=false;try{service.preparePublication(ev);}catch(MeetingMachine.Conflict expected){incompletePublication=true;}
  ok(incompletePublication&&ServiceLocator.writes==beforeCommand,"event publication blocked until complete children");
  AccessResource.actor=A;boolean foreign=false;try{service.planPublication("SYNC-REQUEST");}catch(MeetingMachine.Rejected expected){foreign=true;}ok(foreign,"foreign command cannot be launched");AccessResource.actor=B;
  var nativeBatch=nativeCommands.planStart(new NativeMeetingCommands.Request("SYNC-REQUEST","P4",B,"SYNC-MEETING","start","",grant),selection);
  var rival=nativeCommands.planStart(new NativeMeetingCommands.Request("RIVAL-REQUEST","P4",B,"RIVAL-MEETING","start","",grant),selection);
  ok(nativeBatch.event().fields().get(KEY).equals(rival.event().fields().get(KEY))&&!nativeBatch.event().fields().get(REV).equals(rival.event().fields().get(REV)),"rival claims share unique key but have separate revisions");
  for(var child:nativeBatch.children()){
    var instance=ServiceLocator.getRecordService().buildRecordInstance(child.definition());put(instance,2,B,8,"Native meeting publication",SCOPE,"SYNC-REQUEST",POS,child.fields().get(POS));
    var derived=service.preparePublication(instance);ok(child.fields().entrySet().stream().allMatch(f->f.getValue().equals(derived.fields().get(f.getKey()))),"native rule derives canonical child");
    derived.fields().forEach(instance::setFieldValue);ServiceLocator.getRecordService().createRecordInstance(instance);
  }
  var prepared=service.preparePublication(ev);ok(prepared.fields().get(REV).equals("SYNC-REQUEST")&&prepared.fields().get(ACL).contains(B),"native event rule derives revision and readers");
  prepared.fields().forEach(ev::setFieldValue);ServiceLocator.getRecordService().createRecordInstance(ev);
  String fixtureId=prepared.getFieldKey();
  ok(service.confirmNative(command.getId(),fixtureId).equals("ok-"+fixtureId),"read-only confirmation accepts the matching committed event");
  // Ordinary direct publication for control commands, not the legacy fixture writer.
  String predecessor=fixtureId;
  for(String action:List.of("next","previous","end")){
    String commandKey="NORMAL-"+action;
    var control=new RecordInstance(MeetingCommandService.RECORD,commandKey+"-record");
    command.getFieldInstances().forEach(control::setFieldValue);put(control,KEY,commandKey,REV,commandKey,TYPE,action,BASE,predecessor,MeetingCommandService.LIST_PAYLOAD,"",ACL,"",3,System.currentTimeMillis()/1000);
    String approval=service.validate(control);put(control,ACL,approval);ServiceLocator.ROWS.put(control.getId(),control.copy());
    var cp=service.planPublication(commandKey);ok(cp.getParticipants().isEmpty()&&cp.getQuestions().isEmpty(),"no start children on "+action);
    var actionRow=ServiceLocator.getRecordService().buildRecordInstance(RlsResource.NS+"Event");put(actionRow,2,B,8,"Native meeting publication",KEY,commandKey);
    var actionCells=service.preparePublication(actionRow);actionCells.fields().forEach(actionRow::setFieldValue);ServiceLocator.getRecordService().createRecordInstance(actionRow);
    predecessor=actionCells.getFieldKey();var state=new NativeMeetingEventReader(new PilotStore()).history("T","P4").target("SYNC-MEETING");
    ok(state.controlRevision().equals(predecessor),"native publication replay accepts "+action);
    if(action.equals("end"))ok(state.state().ended()!=null,"ordinary native publication ends meeting");
  }
  AccessResource.admin=false;var raw=ServiceLocator.getRecordService().buildRecordInstance(RlsResource.NS+"Event");put(raw,2,B,8,"Unvalidated event");boolean arbitrary=false;try{service.preparePublication(raw);}catch(SecurityException expected){arbitrary=true;}ok(arbitrary,"ordinary caller denied direct unvalidated Event");
  var expired=new RecordInstance(MeetingCommandService.RECORD,"EXPIRED-COMMAND");
  command.getFieldInstances().forEach(expired::setFieldValue);
  put(expired,KEY,"EXPIRED",REV,"EXPIRED",MEETING,"EXPIRED-MEETING",MeetingCommandService.STATUS,"pending",3,(System.currentTimeMillis()-20000)/1000);
  ServiceLocator.ROWS.put(expired.getId(),expired.copy());
  int beforeExpired=ServiceLocator.writes;
  AccessResource.admin=false;boolean expiredGuard=false;
  try {service.verifyOwnAdmitted(expired.getId());} catch(MeetingMachine.Rejected expected){expiredGuard=true;}
  ok(expiredGuard&&ServiceLocator.writes==beforeExpired,"current-user guard rejects expired command without writes");AccessResource.admin=true;
  publish(staged("P2","R4",A));for(String k:List.of("T","P1","P2","E","Q","M","H","RC","R3-0","R4-0"))expect(k,A);expect("R2-1","");expect("REQ",A+","+C);expect("UP",B);
  expect(endedState.get(0).getId(),A);expect(finalParticipants.get(0).getId(),A);expect(resolvedHelp.get(0).getId(),A);
  for(String k:List.of(directHeader,directParticipant,directQuestion))expect(k,A);
  expect(orphanKey,"");
  for(String k:qaKeys)expect(k,A);
  ok(new DirectMeetingReader(new PilotStore(),true).load(B,qaId).isEmpty(),"candidate direct read denies revoked member");
  ok(reader.load(B,directId).isEmpty(),"direct snapshot denies revoked member");
  ok(reader.load(A,directId).isPresent(),"remaining member retains direct snapshot access");
  var staleDirect=ServiceLocator.ROWS.get(directParticipant);put(staleDirect,REV,"STALE-DIRECT");
  publish(staged("P2","DIRECT-ACL-RECHECK",A));expect(directParticipant,"");
  put(ServiceLocator.ROWS.get(directParticipant),REV,directRows.header().get(REV));
  publish(staged("P2","DIRECT-ACL-RESTORE",A));expect(directParticipant,A);

  var invalid=staged("P1","BAD",A,B);put(invalid,C3,3);reject(invalid,"incomplete roster rejected before writes");expect("T",A);
  var duplicate=staged("P1","DUP",A,A);reject(duplicate,"duplicate identity rejected before writes");
  var unauthorized=staged("P1","NOAUTH",A,B);AccessResource.admin=false;reject(unauthorized,"ordinary caller rejected before writes");AccessResource.admin=true;
  var p3=profile("P3","NEW","");ServiceLocator.ROWS.remove("P3");put(p3,C3,1);member("NEW-M","P3","NEW",B,0,"P3",A);publish(p3);expect("T",A+","+B);expect("P3",A+","+B);expect("NEW-M",A+","+B);
  var disable=ServiceLocator.ROWS.get("P3").copy();put(disable,ENABLED,"N");publish(disable);expect("T",A);expect("NEW-M","");
  var off=ServiceLocator.ROWS.get("T").copy();put(off,ENABLED,"N");publish(off);expect("T","");expect("H","");expect(endedState.get(0).getId(),"");expect("REQ",C);expect("UP",B);
  System.out.println("Team ACL action checks: "+n);
 }
}'''
}
class TeamAcl(unittest.TestCase):
 def test_native_registration_and_qualifications(self):
  paths=sorted((DB/'rule').glob('Helix Standup RLS - Ordinary recalculate *.def'));self.assertEqual(len(paths),3)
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
   for name in ('ConfigurationCommandService','TeamAclService','MembershipReader','RosterAccess','MeetingEventRows','MeetingMachine','NativeMeetingHistory','NativeMeetingEventReader','NativeMeetingCommands','NativeMeetingStateProjection','NativeMeetingStartSnapshot','MeetingCommandService','NativeMeetingWorkflowPlan','DirectMeetingState','DirectMeetingRows','DirectMeetingPreview','DirectMeetingReader','DirectMeetingStartService'):files.append(str(R/'app/server'/J/(name+'.java')))
   files.extend(str(R/'tests/java'/J/(name+'.java')) for name in ('MeetingEventFixture','MeetingProjectionFixture'))
   proc=subprocess.run(['javac','--release','17','-d',str(root/'classes'),*files],capture_output=True,text=True);self.assertEqual(proc.returncode,0,proc.stderr)
   proc=subprocess.run(['java','-cp',str(root/'classes'),'com.hlx.standup.server.TeamAclTest'],capture_output=True,text=True);self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr);print(proc.stdout)
 def test_acceptance_syntax(self):
  ast.parse((R/'tools/test-membership-rls.py').read_text());s=(R/'tools/test-membership-rls.py').read_text();self.assertIn('Final revocation including history',s);self.assertIn('Rollback retained existing access',s);self.assertIn('ACL not in fields',s)
if __name__=='__main__':unittest.main(verbosity=2)
