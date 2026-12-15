package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.action.domain.Action;
import com.bmc.arsys.rx.services.action.domain.ActionParameter;
import com.bmc.arsys.rx.services.common.Service;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.common.annotation.RxInstanceTransactional;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.MeetingMachine.*;
import static com.hlx.standup.server.TeamAclService.TEAM;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.ACL;

/** Private, immutable configuration requests. The ordinary caller can only submit a
 * request and run the fixed process. Current User admission and ownership checks
 * precede the administrator-only task. That task rechecks the persisted actor's
 * membership, revision and meeting status before using existing native rules.
 * No arbitrary record/field updates, caller-supplied ACL, or user role changes. */
public class ConfigurationCommandService implements Service {
    static final String NS=RlsResource.NS, RECORD=NS+"Configuration Command", LABEL="Standup configuration command";
    static final int REQUEST_STATUS=536871018, EXPECTED_PROFILE=536871055, EXPECTED_TEAM=536871058,
            ADMITTED_ACTOR=536871090, LIST=536871091, HAS_INACTIVE=536871013;
    private static final ObjectMapper JSON=new ObjectMapper(JsonFactory.builder().enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION).build());
    private static final Set<String> TYPES=Set.of("create-profile","replace-roster","retire-profile","retire-team");
    private static void need(boolean yes,String message){if(!yes)throw new Rejected(message);}
    private static String actor(){return text(AccessResource.nativeLogin(null),150,true);}
    private static String commandKey(String value){need(value.matches("HSCFG-[A-Za-z0-9_-]{1,60}"),"Invalid configuration command key");return value;}
    private static String cleanName(Object value){String name=text(value,150,true);need(name.equals(name.strip())&&name.chars().noneMatch(c->c<32||c==127),"Invalid name");return name;}
    private static String login(Object value){String s=text(value,150,true);need(s.equals(s.strip())&&!s.contains(",")&&s.chars().noneMatch(c->c<32||c==127),"Invalid member login");var u=ServiceLocator.getUserService().getUser(s);need(u!=null&&s.equals(u.getLoginName()),"Unknown member account");return s;}
    private record Member(String id,String name,String login){}
    private record Roster(List<Member> members,List<String> inactive,boolean hasInactive){}
    private record Request(String id,String actor,String type,String team,String profile,String teamRevision,String profileRevision,String name,Roster roster){}
    private record Context(RecordInstance team,RecordInstance profile,List<RecordInstance> profiles,MembershipReader.TeamReaders readers){}
    private static Roster roster(String raw){
        need(!raw.isBlank()&&raw.length()<=32767,"Invalid roster payload size");
        try{
            Map<String,Object> value=JSON.readValue(raw,new TypeReference<Map<String,Object>>(){});
            need(value!=null&&value.keySet().equals(Set.of("members","inactive")),"Invalid roster payload");
            need(value.get("members") instanceof List<?>,"Invalid member list");var rows=(List<?>)value.get("members");need(rows.size()<=100,"Too many members");
            var ids=new HashSet<String>();var logins=new HashSet<String>();var members=new ArrayList<Member>();
            for(Object item:rows){need(item instanceof Map<?,?>,"Invalid member");var m=(Map<?,?>)item;
                need(m.containsKey("id")&&m.containsKey("name")&&Set.of("id","name","login").containsAll(m.keySet()),"Invalid member fields");
                String id=key(m.get("id")),name=cleanName(m.get("name")),login=m.containsKey("login")?login(m.get("login")):"";
                need(ids.add(id)&& (login.isEmpty()||logins.add(login.toLowerCase(Locale.ROOT))),"Duplicate member");members.add(new Member(id,name,login));
            }
            var inactive=new ArrayList<String>();Object inactiveRaw=value.get("inactive");
            if(inactiveRaw!=null){need(inactiveRaw instanceof List<?>,"Invalid inactive list");var list=(List<?>)inactiveRaw;need(list.size()<=100,"Too many inactive members");var seen=new HashSet<String>();for(Object item:list){String id=key(item);need(ids.contains(id)&&seen.add(id),"Invalid inactive member");inactive.add(id);}}
            return new Roster(List.copyOf(members),List.copyOf(inactive),inactiveRaw!=null);
        }catch(IOException e){throw new Rejected("Invalid roster payload");}
    }
    private static Request request(RecordInstance row){
        need(row!=null&&RECORD.equals(row.getRecordDefinitionName()),"Invalid configuration request");
        String id=commandKey(field(row,KEY)),type=field(row,TYPE),team=key(field(row,TEAM)),profile=key(field(row,PROFILE));
        need(LABEL.equals(field(row,8))&&LABEL.equals(field(row,NAME))&&"CONFIG".equals(field(row,CAT))&&team.equals(field(row,SCOPE))&&id.equals(field(row,REV))&&"1".equals(field(row,VERSION))&&"Y".equals(field(row,ENABLED))&&"pending".equals(field(row,REQUEST_STATUS))&&TYPES.contains(type),"Invalid configuration request");
        String name=field(row,TEXT),list=field(row,LIST);
        need(type.equals("create-profile")?!name.isBlank()&&list.isEmpty():type.equals("replace-roster")?name.isEmpty()&&!list.isEmpty():name.isEmpty()&&list.isEmpty(),"Unexpected configuration arguments");
        return new Request(id,login(field(row,2)),type,team,profile,key(field(row,EXPECTED_TEAM)),key(field(row,EXPECTED_PROFILE)),type.equals("create-profile")?cleanName(name):"",type.equals("replace-roster")?roster(list):null);
    }
    private static Context context(PilotStore store,Request r){
        var reader=new MembershipReader(store);var grant=reader.teamReaders(r.team());
        need(grant.readers().contains(r.actor())&&r.teamRevision().equals(grant.teamRevision())&&r.profileRevision().equals(grant.profileRevisions().get(r.profile())),"Membership or configuration changed");
        var team=reader.parent("Team",r.team(),"TEAM");var profile=reader.parent("Profile",r.profile(),"PROFILE");var profiles=reader.profiles(r.team());
        need(team!=null&&profile!=null&&r.team().equals(field(profile,SCOPE))&&r.teamRevision().equals(field(team,REV))&&r.profileRevision().equals(field(profile,REV)),"Team or meeting unavailable");
        // No roster or retirement change while any meeting in the team is active.
        for(var p:profiles)new NativeMeetingEventReader(store).history(r.team(),key(field(p,KEY))).startPredecessor();
        if(r.type().equals("create-profile")){
            need(profiles.size()<100&&profiles.stream().noneMatch(p->r.name().equalsIgnoreCase(field(p,NAME))),"Meeting name already exists or meeting limit reached");
        }else if(r.type().equals("replace-roster")||r.type().equals("retire-profile")){
            boolean remaining=r.roster()!=null&&r.roster().members().stream().anyMatch(m->!m.login().isEmpty());
            for(var p:profiles)if(!r.profile().equals(field(p,KEY))&&!reader.roster(r.team(),p,team).isEmpty())remaining=true;
            need(remaining,"Last team member");
        }
        need(grant.equals(reader.teamReaders(r.team())),"Membership changed during configuration validation");
        return new Context(team,profile,profiles,grant);
    }
    @Action(name="Admit Standup Configuration Command")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public String admit(@ActionParameter(name="Command") RecordInstance row){
        var r=request(row);need(r.actor().equals(actor())&&field(row,ADMITTED_ACTOR).isEmpty(),"Invalid command identity");context(new PilotStore(),r);return r.actor();
    }
    private static RecordInstance ownPending(String key){
        var rows=new PilotStore().queryName(RECORD,eq(KEY,commandKey(key)),2,0,ID,true);need(rows.size()==1,"Configuration command unavailable");var row=rows.get(0);var r=request(row);
        need(r.actor().equals(actor()),"Configuration command unavailable");fresh(row);context(new PilotStore(),r);return row;
    }
    private static void fresh(RecordInstance row){long at=NativeMeetingEventReader.timestamp(field(row,3)),now=System.currentTimeMillis();need(at>0&&at<=now+5000&&now-at<=120000,"Configuration command expired");}
    @Action(name="Verify Own Standup Configuration Command")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public String verify(@ActionParameter(name="Command Key") String commandKey){return ownPending(commandKey).getId();}
    private static RecordInstance child(String kind,String key,String scope,String rev,int pos){
        var row=ServiceLocator.getRecordService().buildRecordInstance(NS+kind);
        put(row,8,kind,KEY,key,NAME,kind,CAT,"NATIVE",SCOPE,scope,VERSION,1,ENABLED,"Y",REV,rev,POS,pos);return row;
    }
    private static void stageMembers(PilotStore store,Request r,String profile,List<Member> members){
        int pos=0;var svc=ServiceLocator.getRecordService();for(var m:members){var row=child("Team Member",r.id()+"-M-"+pos,profile,r.id(),pos++);put(row,TEAM,r.team(),PROFILE,profile,MID,m.id(),MNAME,m.name(),MLOGIN,m.login());svc.createRecordInstance(row);}
        var rows=staged(store,"Team Member",profile,r.id(),members.size());
        for(int i=0;i<rows.size();i++){var m=members.get(i);var row=rows.get(i);need(r.team().equals(field(row,TEAM))&&profile.equals(field(row,PROFILE))&&m.id().equals(field(row,MID))&&m.name().equals(field(row,MNAME))&&m.login().equals(field(row,MLOGIN)),"Staged member mismatch");}
    }
    private static List<RecordInstance> staged(PilotStore store,String kind,String profile,String rev,int count){
        var rows=store.queryName(NS+kind,eq(SCOPE,profile)+" AND "+eq(REV,rev),count+1,0,POS,true);
        need(rows.size()==count,"Incomplete configuration children");
        for(int i=0;i<rows.size();i++){var row=rows.get(i);need("NATIVE".equals(field(row,CAT))&&"Y".equals(field(row,ENABLED))&&profile.equals(field(row,SCOPE))&&rev.equals(field(row,REV))&&integer(row,POS)==i,"Invalid configuration child");}
        return rows;
    }
    private static void stageInactive(PilotStore store,Request r){int pos=0;for(String id:r.roster().inactive()){var row=child("Profile Inactive Member",r.id()+"-I-"+pos,r.profile(),r.id(),pos++);put(row,PROFILE,r.profile(),MID,id);ServiceLocator.getRecordService().createRecordInstance(row);}
        var rows=staged(store,"Profile Inactive Member",r.profile(),r.id(),r.roster().inactive().size());for(int i=0;i<rows.size();i++)need(r.profile().equals(field(rows.get(i),PROFILE))&&r.roster().inactive().get(i).equals(field(rows.get(i),MID)),"Staged inactive member mismatch");
    }
    /** Preserve any pre-existing legacy question rows; current text field remains unchanged. */
    private static void stageQuestions(PilotStore store,Request r,RecordInstance p){
        int count=integer(p,C1);need(count>=0&&count<=15,"Invalid question count");
        var rows=store.queryName(NS+"Profile Question",eq(SCOPE,r.profile())+" AND "+eq(REV,r.profileRevision()),16,0,POS,true);need(rows.size()==count,"Incomplete questions");
        int pos=0;for(var q:rows){need("NATIVE".equals(field(q,CAT))&&"Y".equals(field(q,ENABLED))&&r.profile().equals(field(q,PROFILE))&&integer(q,POS)==pos,"Invalid question row");String text=text(field(q,QUESTION),250,true);var row=child("Profile Question",r.id()+"-Q-"+pos,r.profile(),r.id(),pos++);put(row,PROFILE,r.profile(),QUESTION,text);ServiceLocator.getRecordService().createRecordInstance(row);}
        var copied=staged(store,"Profile Question",r.profile(),r.id(),count);for(int i=0;i<count;i++)need(r.profile().equals(field(copied.get(i),PROFILE))&&field(rows.get(i),QUESTION).equals(field(copied.get(i),QUESTION)),"Staged question mismatch");
    }
    private static String fullName(String login){var u=ServiceLocator.getUserService().getUser(login);need(u!=null&&login.equals(u.getLoginName()),"Unknown creator");String full=u.getFullName();return cleanName(full==null||full.isBlank()?login:full);}
    /** Fixed protected worker. Input is the output of the Current User guard,
     * never a client-provided record definition or list of field updates. */
    @Action(name="Apply Admitted Standup Configuration")
    @AccessControlledMethod(authorization=AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public String apply(@ActionParameter(name="Command ID") String recordId){
        AccessResource.admin();var svc=ServiceLocator.getRecordService();var store=new PilotStore();
        var row=svc.getRecordInstance(RECORD,key(recordId));var r=request(row);need(recordId.equals(row.getId())&&r.actor().equals(field(row,ADMITTED_ACTOR)),"Configuration request not admitted");fresh(row);
        var current=context(store,r);
        // The native rules own membership-derived ACL and public directory writes.
        // No ACL values are accepted from the command or authored in the client.
        if(r.type().equals("create-profile")){
            need(store.queryName(NS+"Profile",eq(KEY,r.id()),2,0,ID,true).isEmpty(),"Configuration already published");
            new NativeMeetingStartSnapshot(store).validateTemplate("STANDARD");
            stageMembers(store,r,r.id(),List.of(new Member(r.id()+"-MEMBER",fullName(r.actor()),r.actor())));
            context(store,r);var p=svc.buildRecordInstance(NS+"Profile");
            put(p,8,r.name(),KEY,r.id(),NAME,r.name(),CAT,"PROFILE",SCOPE,r.team(),TEAM,r.team(),VERSION,1,ENABLED,"Y",REV,r.id(),C1,0,C2,0,C3,1,536871004,"STANDARD",536871005,0,536871006,"up",536871007,120,536871008,90,536871009,1,536871010,1,HAS_INACTIVE,0);
            svc.createRecordInstance(p);
        }else if(r.type().equals("replace-roster")){
            stageQuestions(store,r,current.profile());stageMembers(store,r,r.profile(),r.roster().members());stageInactive(store,r);
            var latest=context(store,r).profile();
            put(latest,REV,r.id(),VERSION,integer(latest,VERSION)+1,C2,r.roster().inactive().size(),C3,r.roster().members().size(),HAS_INACTIVE,r.roster().hasInactive()?1:0);
            svc.updateRecordInstance(latest);
        }else{
            var p=r.type().equals("retire-team")?current.team():current.profile();put(p,ENABLED,"N");svc.updateRecordInstance(p);
        }
        // Never acknowledge a failed/incomplete parent write. Read back the fixed target.
        String kind=r.type().equals("retire-team")?"Team":"Profile",target=r.type().equals("create-profile")?r.id():kind.equals("Team")?r.team():r.profile();
        var results=store.queryName(NS+kind,eq(KEY,target),2,0,ID,true);need(results.size()==1,"Configuration publication not visible");var saved=results.get(0);
        if(r.type().startsWith("retire-"))need("N".equals(field(saved,ENABLED)),"Removal not published");
        else need(r.id().equals(field(saved,REV))&&"Y".equals(field(saved,ENABLED)),"Configuration revision not published");
        // Native rules must also have published the membership-derived ACL and
        // directory projection before acknowledging the request.
        String acl;
        if(kind.equals("Team"))acl="";else acl=String.join(",",new TreeSet<>(new MembershipReader(store).teamReaders(r.team()).readers()));
        need(acl.equals(field(saved,ACL)),"Configuration ACL not reconciled");
        if(!kind.equals("Team")){var parent=new MembershipReader(store).parent("Team",r.team(),"TEAM");need(parent!=null&&acl.equals(field(parent,ACL)),"Team ACL not reconciled");}
        String catalog=eq(CAT,kind.toUpperCase(Locale.ROOT))+" AND "+eq(KEY,target)+" AND "+eq(ENABLED,"Y");
        var directory=store.queryName(NS+"Directory",catalog,2,0,ID,true);
        if(r.type().startsWith("retire-")){
            need(directory.isEmpty(),"Removal still published in directory");
            if(kind.equals("Team"))need(store.queryName(NS+"Directory",eq(CAT,"PROFILE")+" AND "+eq(SCOPE,r.team())+" AND "+eq(ENABLED,"Y"),1,0,ID,true).isEmpty(),"Retired team still has public meetings");
        }else need(directory.size()==1&&field(saved,NAME).equals(field(directory.get(0),NAME)),"Meeting directory not published");
        put(row,REQUEST_STATUS,"done");svc.updateRecordInstance(row);return "OK";
    }
}
