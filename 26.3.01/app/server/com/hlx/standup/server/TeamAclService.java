package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.common.Service;
import com.bmc.arsys.rx.services.action.domain.Action;
import com.bmc.arsys.rx.services.action.domain.ActionParameter;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.common.annotation.RxInstanceTransactional;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.MeetingMachine.key;

/** Native Rule action: calculate the prospective team union at publication of a
 * parent revision. Native Rules own all Security Label operations. No run-as,
 * no client-supplied ACL, no direct native Security Label setter. Sandbox only;
 * cross-record rollback and multi-server concurrency must be verified in Helix. */
public class TeamAclService implements Service {
    private static final String NS=RlsResource.NS;
    static final int ACL=536871090, TEAM=536871016, PROFILE=536871017, LOGIN=536871014;
    private static final int LIMIT=5000;
    private final PilotStore store;
    public TeamAclService(){this.store=null;}
    private TeamAclService(PilotStore store){this.store=store;}
    private static IllegalStateException bad(String why){return new IllegalStateException("HS_TEAM_ACL: "+why);}
    private static void require(boolean ok,String why){if(!ok)throw bad(why);}
    private static String kind(RecordInstance r){return r.getRecordDefinitionName().substring(NS.length());}
    private static boolean active(RecordInstance r){return "Y".equals(field(r,ENABLED));}
    private static boolean link(String value,String expected){return value.isEmpty()||value.equals(expected);}
    private static String csv(Set<String> names){return String.join(",",new TreeSet<>(names));}
    private static boolean validLogin(String x){return !x.isBlank()&&x.equals(x.strip())&&x.length()<=150&&!x.contains(",")&&x.chars().noneMatch(c->c<32);}
    private List<RecordInstance> all(String kind,String q){
        List<RecordInstance> out=new ArrayList<>();Set<String> ids=new HashSet<>();
        for(int offset=0;offset<=LIMIT;offset+=100){
            var rows=store.queryName(NS+kind,q,100,offset,ID,true);
            for(var r:rows){require((NS+kind).equals(r.getRecordDefinitionName())&&ids.add(r.getId()),"duplicate or wrong record");out.add(r);}
            require(out.size()<=LIMIT,"team row limit exceeded");
            if(rows.size()<100)return out;
        }throw bad("team row limit exceeded");
    }
    private RecordInstance one(String kind,String k,boolean required){
        var rows=store.queryName(NS+kind,eq(KEY,k),2,0,ID,true);
        require(rows.size()<=1&&(!required||rows.size()==1),"missing or duplicate "+kind);
        return rows.isEmpty()?null:rows.get(0);
    }
    private static void header(RecordInstance r,String kind,String k,String team){
        require(r!=null&&(NS+kind).equals(r.getRecordDefinitionName())&&k.equals(field(r,KEY))&&kind.toUpperCase(Locale.ROOT).equals(field(r,CAT))&&Set.of("Y","N").contains(field(r,ENABLED)),"invalid "+kind+" header");
        key(field(r,REV));
        if(kind.equals("Profile"))require(team.equals(field(r,SCOPE))&&link(field(r,TEAM),team),"wrong profile team");
        else require("GLOBAL".equals(field(r,SCOPE)),"wrong team scope");
    }
    private static String any(int f,Collection<String> values){
        require(!values.isEmpty(),"empty qualification");return "("+String.join(" OR ",values.stream().map(v->eq(f,v)).toList())+")";
    }
    private static String or(String a,String b){return "("+a+" OR "+b+")";}
    private static Map<String,String> snapshot(Collection<RecordInstance> rows){
        Map<String,String> m=new TreeMap<>();for(var r:rows)m.put(field(r,KEY),String.join("|",r.getId(),field(r,REV),field(r,ENABLED),field(r,C1),kind(r).equals("Profile")?field(r,C3):"",field(r,VERSION),field(r,6)));return m;
    }
    // The prospective header is passed by the native ON_UPDATE/ON_CREATE rule.
    // Other records are read as administrator, including disabled profile headers
    // needed to revoke access to history. The action never elevates a normal user.
    @Action(name="Recalculate Standup Team Access")
    @AccessControlledMethod(authorization=AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public String recalculate(@ActionParameter(name="Parent Record") RecordInstance entry){
        AccessResource.admin();
        require(entry!=null&&Set.of(NS+"Team",NS+"Profile").contains(entry.getRecordDefinitionName()),"unsupported transaction record");
        var store=new PilotStore();
        var matches=entry.getId()==null||entry.getId().isBlank()?List.<RecordInstance>of():
                store.queryName(entry.getRecordDefinitionName(),eq(ID,entry.getId()),2,0,ID,true);
        require(matches.size()<=1,"duplicate transaction record");
        var stored=matches.isEmpty()?null:matches.get(0);
        String acl=new TeamAclService(store).apply(prospective(entry,stored),stored);
        put(entry,ACL,acl);
        return acl;
    }
    // A native update may supply only changed fields. A submitted null still
    // represents a change, notably when a Profile reverts to the Team roster.
    private static RecordInstance prospective(RecordInstance change,RecordInstance stored){
        if(stored==null)return change;
        require(Objects.equals(change.getId(),stored.getId())&&kind(change).equals(kind(stored)),
                "parent identity changed");
        var entry=new RecordInstance(change);
        for(int f:List.of(KEY,SCOPE,CAT,TEAM,NAME,REV,ENABLED,C1,C3)){
            if(!change.getFieldInstances().containsKey(f)){
                entry.setFieldValue(f,stored.getFieldValue(f));
            }else if(f==KEY||f==SCOPE||f==CAT){
                require(field(change,f).equals(field(stored,f)),"parent link changed");
            }
        }
        return entry;
    }
    private String apply(RecordInstance entry,RecordInstance prior){
        String k=kind(entry),pk=key(field(entry,KEY)),team=k.equals("Team")?pk:key(field(entry,SCOPE));
        header(entry,k,pk,team);
        var storedTeam=one("Team",team,true);header(storedTeam,"Team",team,team);
        var existing=all("Profile",eq(SCOPE,team));require(existing.size()<=100,"too many profiles for synchronous update");
        Map<String,RecordInstance> profiles=new TreeMap<>();for(var p:existing){String pkey=key(field(p,KEY));require(!team.equals(pkey),"ambiguous team/profile key");header(p,"Profile",pkey,team);require(profiles.put(pkey,p)==null,"duplicate profile key");}
        var beforeTeam=snapshot(List.of(storedTeam));var beforeProfiles=snapshot(existing);
        if(prior!=null){
            var current=k.equals("Team")?storedTeam:profiles.get(pk);
            require(current!=null&&snapshot(List.of(prior)).equals(snapshot(List.of(current))),
                    "parent changed before calculation");
        }
        if(k.equals("Team"))require(Objects.equals(entry.getId(),storedTeam.getId()),"team identity changed");
        else {require(!team.equals(pk),"ambiguous team/profile key");var old=profiles.get(pk);if(old!=null)require(Objects.equals(old.getId(),entry.getId()),"profile identity changed");profiles.put(pk,entry);}
        require(profiles.size()<=100,"too many profiles for synchronous update");
        var currentTeam=k.equals("Team")?entry:storedTeam;
        Set<String> readers=new TreeSet<>();var reader=new MembershipReader(store);
        if(active(currentTeam))for(var p:profiles.values())if(active(p))readers.addAll(reader.roster(team,p,currentTeam));
        require(readers.size()<=200,"too many team readers");
        Set<String> folded=new HashSet<>();for(String login:readers){require(validLogin(login)&&folded.add(login.toLowerCase(Locale.ROOT)),"invalid or ambiguous login");var u=ServiceLocator.getUserService().getUser(login);require(u!=null&&login.equals(u.getLoginName()),"unknown team account");}
        String acl=csv(readers);
        // Construct the complete plan before making a write. Revisions not selected
        // by a current parent are admin-only, but completed meeting history follows
        // the current team union even for disabled meetings.
        Map<String,Change> plan=new LinkedHashMap<>();
        if(!k.equals("Team"))add(plan,storedTeam,acl);
        for(var p:profiles.values())if(p!=entry)add(plan,p,acl);
        Set<String> pkeys=profiles.keySet();Set<String> scopes=new TreeSet<>(pkeys);scopes.add(team);
        for(var r:all("Team Member",or(eq(TEAM,team),any(SCOPE,scopes)))){
            String p=field(r,PROFILE),scope=field(r,SCOPE);require(team.equals(field(r,TEAM))&&"NATIVE".equals(field(r,CAT)),"invalid member relation");
            var parent=p.isEmpty()?currentTeam:profiles.get(p);require(parent!=null&&scope.equals(field(parent,KEY)),"invalid member scope");
            boolean current=active(currentTeam)&&active(parent)&&active(r)&&field(parent,REV).equals(field(r,REV));
            // Explicit null roster means the profile inherits the team's roster.
            if(!p.isEmpty()&&field(parent,C3).isEmpty())current=false;
            add(plan,r,current?acl:"");
        }
        if(!pkeys.isEmpty()){
            for(String child:List.of("Profile Question","Profile Inactive Member"))for(var r:all(child,or(any(PROFILE,pkeys),any(SCOPE,pkeys)))){
                String p=field(r,PROFILE);var parent=profiles.get(p);require(parent!=null&&p.equals(field(r,SCOPE))&&"NATIVE".equals(field(r,CAT)),"invalid profile child relation");
                add(plan,r,active(currentTeam)&&active(parent)&&active(r)&&field(parent,REV).equals(field(r,REV))?acl:"");
            }
            Map<String,RecordInstance> events=new TreeMap<>(),meetings=new TreeMap<>();
            for(String parentKind:List.of("Event","Meeting","Replay Checkpoint")){
                String q=any(SCOPE,pkeys);
                if(parentKind.equals("Meeting"))q=or(q,eq(TEAM,team));
                for(var r:all(parentKind,q)){
                    String p=field(r,SCOPE);require(profiles.containsKey(p),"unknown history profile");
                    String cat=parentKind.equals("Event")?"EVENT":parentKind.equals("Meeting")?"MEETING_RESULT":"REPLAY_CHECKPOINT";
                    boolean state=parentKind.equals("Meeting")&&NativeMeetingStateProjection.CATEGORY.equals(field(r,CAT));
                    boolean direct=parentKind.equals("Meeting")&&DirectMeetingRows.HEADER.equals(field(r,CAT));
                    require(cat.equals(field(r,CAT))||state||direct,"invalid history category");
                    if(direct)require(DirectMeetingRows.meetingKey(new DirectMeetingState.Identity(team,p,key(field(r,DirectMeetingRows.MEETING)))).equals(field(r,KEY))
                            &&p.equals(field(r,PROFILE))&&team.equals(field(r,TEAM)),"invalid direct meeting identity or relation");
                    if(state)require(NativeMeetingStateProjection.stateKey(p,key(field(r,536871019))).equals(field(r,KEY))
                            &&p.equals(field(r,PROFILE))&&team.equals(field(r,TEAM)),"invalid state identity or relation");
                    if(!parentKind.equals("Replay Checkpoint"))require(link(field(r,PROFILE),p)&&link(field(r,TEAM),team),"invalid history relation");
                    if(parentKind.equals("Event"))require(events.put(key(field(r,KEY)),r)==null,"duplicate event");
                    if(parentKind.equals("Meeting"))require(meetings.put(key(field(r,KEY)),r)==null,"duplicate meeting header");
                    add(plan,r,acl);
                }
            }
            for(String child:List.of("Meeting Participant","Meeting Question","Meeting Inactive Member","Meeting Reorder Item","Meeting Participant Result","Help")){
                boolean result=child.equals("Meeting Participant Result")||child.equals("Help");var parents=result?meetings:events;
                String q=any(PROFILE,pkeys);if(result)q=or(q,eq(TEAM,team));
                for(var r:all(child,q)){
                    String p=field(r,PROFILE);boolean direct=DirectMeetingRows.CHILD.equals(field(r,CAT));
                    require(profiles.containsKey(p)&&("NATIVE".equals(field(r,CAT))||direct),"invalid history child");
                    if(direct){
                        require(Set.of("Meeting Participant Result","Meeting Question","Help").contains(child)&&team.equals(field(r,TEAM)),"wrong direct child record or team");
                        var identity=new DirectMeetingState.Identity(team,p,key(field(r,DirectMeetingRows.MEETING)));
                        String item=switch(child){case "Meeting Participant Result"->key(field(r,MID));case "Meeting Question"->Integer.toString(integer(r,POS));case "Help"->key(field(r,DirectMeetingRows.TOPIC));default->throw bad("unknown direct child");};
                        String itemKind=switch(child){case "Meeting Participant Result"->"Participant";case "Meeting Question"->"Question";case "Help"->"Help";default->throw bad("unknown direct child");};
                        require(DirectMeetingRows.meetingKey(identity).equals(field(r,SCOPE))&&DirectMeetingRows.childKey(identity,itemKind,item).equals(field(r,KEY)),"wrong direct child identity");
                        var parent=meetings.get(field(r,SCOPE));
                        if(parent!=null)require(DirectMeetingRows.HEADER.equals(field(parent,CAT))&&p.equals(field(parent,SCOPE))&&field(r,DirectMeetingRows.MEETING).equals(field(parent,DirectMeetingRows.MEETING)),"wrong direct history parent");
                        add(plan,r,parent!=null&&active(parent)&&active(r)&&field(parent,REV).equals(field(r,REV))?acl:"");
                    }else{
                        if(result)require(link(field(r,TEAM),team),"wrong history team");
                        var parent=parents.get(field(r,SCOPE));
                        if(parent!=null)require(p.equals(field(parent,SCOPE))&&!DirectMeetingRows.HEADER.equals(field(parent,CAT)),"wrong history parent");
                        // Orphaned/staged children are never granted access by reconciliation.
                        add(plan,r,parent!=null&&active(r)&&field(parent,REV).equals(field(r,REV))?acl:"");
                    }
                }
            }
        }
        // Candidate direct-start records use the same team reader union, but are
        // isolated from the old Event records until the complete lifecycle is ready.
        if(!pkeys.isEmpty()&&directStartInstalled()){
            Map<String,RecordInstance> directHeaders=new TreeMap<>();
            for(var r:all("Direct Meeting",or(eq(TEAM,team),any(PROFILE,pkeys)))){
                String p=field(r,PROFILE);require(profiles.containsKey(p)&&team.equals(field(r,TEAM))&&p.equals(field(r,SCOPE))&&DirectMeetingRows.HEADER.equals(field(r,CAT)),"invalid direct start header");
                var identity=new DirectMeetingState.Identity(team,p,key(field(r,DirectMeetingRows.MEETING)));
                require(DirectMeetingRows.meetingKey(identity).equals(field(r,KEY))&&directHeaders.put(field(r,KEY),r)==null,"invalid direct start identity");
                add(plan,r,active(r)?acl:"");
            }
            for(String child:List.of("Direct Participant","Direct Question"))for(var r:all(child,or(eq(TEAM,team),any(PROFILE,pkeys)))){
                String p=field(r,PROFILE);require(profiles.containsKey(p)&&team.equals(field(r,TEAM))&&DirectMeetingRows.CHILD.equals(field(r,CAT)),"invalid direct start child");
                var identity=new DirectMeetingState.Identity(team,p,key(field(r,DirectMeetingRows.MEETING)));
                String kind=child.equals("Direct Participant")?"Participant":"Question";
                String item=child.equals("Direct Participant")?key(field(r,MID)):Integer.toString(integer(r,POS));
                require(DirectMeetingRows.meetingKey(identity).equals(field(r,SCOPE))&&DirectMeetingRows.childKey(identity,kind,item).equals(field(r,KEY)),"invalid direct start child identity");
                var parent=directHeaders.get(field(r,SCOPE));
                if(parent!=null)require(p.equals(field(parent,PROFILE))&&field(r,DirectMeetingRows.MEETING).equals(field(parent,DirectMeetingRows.MEETING)),"invalid direct start parent relation");
                add(plan,r,parent!=null&&active(parent)&&active(r)&&field(parent,REV).equals(field(r,REV))?acl:"");
            }
        }
        Set<String> joins=new TreeSet<>();joins.add("JOIN-"+team);for(String p:pkeys)joins.add("JOIN-P-"+p);
        String rq=or(eq(TEAM,team),any(SCOPE,joins));if(!pkeys.isEmpty())rq=or(rq,any(PROFILE,pkeys));
        for(var r:all("Membership Request",rq)){
            String p=field(r,PROFILE),scope=field(r,SCOPE);require("JOIN".equals(field(r,CAT))&&link(field(r,TEAM),team)&&(p.isEmpty()?scope.equals("JOIN-"+team):pkeys.contains(p)&&scope.equals("JOIN-P-"+p)),"invalid membership request relation");
            Set<String> grant=new TreeSet<>(readers);String applicant=field(r,LOGIN);
            if(validLogin(applicant)&&applicant.equals(field(r,2)))grant.add(applicant);
            add(plan,r,csv(grant));
        }
        require(plan.size()<=LIMIT,"too many related records for synchronous update");
        // Check the persisted parents again before the first write. This is not a
        // distributed lock: concurrent membership writers remain a sandbox test.
        require(beforeTeam.equals(snapshot(List.of(one("Team",team,true))))&&beforeProfiles.equals(snapshot(all("Profile",eq(SCOPE,team)))),"parent revision changed during calculation");
        var service=ServiceLocator.getRecordService();Set<String> checked=new HashSet<>();
        for(var change:plan.values())if(checked.add(change.row.getRecordDefinitionName()))require(RlsResource.strict(change.row.getRecordDefinitionName(),true),"unsafe target metadata");
        require(RlsResource.strict(entry.getRecordDefinitionName(),true),"unsafe parent metadata");
        for(var change:plan.values()){
            if(field(change.row,ACL).equals(change.acl))continue;
            put(change.row,ACL,change.acl);service.updateRecordInstance(change.row);
            var saved=service.getRecordInstance(change.row.getRecordDefinitionName(),change.row.getId());require(saved!=null&&change.acl.equals(field(saved,ACL)),"ACL input readback failed");
        }
        // Sandbox-only fault injection: never matches ordinary generated keys or
        // names. Allows the real native Rule transaction to prove cross-record rollback.
        if(pk.matches("HSQA-[a-f0-9]{32}")&&"HSQA rollback probe".equals(field(entry,NAME)))throw bad("synthetic rollback after related writes");
        // Rule outputMap assigns this result to the transaction record; the shared
        // View/Edit Rules at orders 500/520 then perform native label operations.
        return acl;
    }
    private static boolean directStartInstalled(){
        for(String name:ServiceLocator.getRecordService().getRecordDefinitionNames())if(DirectMeetingStartService.H.equals(name))return true;
        return false;
    }
    private record Change(RecordInstance row,String acl){}
    private static void add(Map<String,Change> plan,RecordInstance r,String acl){
        String id=r.getRecordDefinitionName()+"/"+r.getId();require(r.getId()!=null&&!r.getId().isBlank()&&!plan.containsKey(id),"duplicate planned row");plan.put(id,new Change(r,acl));
    }
}
