package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.common.Service;
import com.bmc.arsys.rx.services.action.domain.Action;
import com.bmc.arsys.rx.services.action.domain.ActionParameter;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;

/** Derive initial rows only, in the authenticated current user's native context.
 * No record writes, elevation, caller-supplied ACL, or arbitrary roster changes.
 * A failed multi-row creation can leave a private incomplete team; it must not
 * be published to the public directory before its initial roster/profile exist. */
public class TeamBootstrapService implements Service {
    static final String NS="com.hlx.standup:Helix Standup ", MARKER="Native team bootstrap";
    static final int ACL=536871090, TEAM=536871016, PROFILE=536871017, DESC=536871057;
    static final Set<Integer> COMMON=Set.of(8,KEY,NAME,CAT,SCOPE,ENABLED);
    static Set<Integer> fields(String kind){
        var result=new HashSet<>(COMMON);
        if(kind.equals("Directory"))return result;
        result.addAll(Set.of(VERSION,REV,ACL));
        switch(kind){
            case "Team" -> result.addAll(Set.of(C1,DESC));
            case "Team Member" -> result.addAll(Set.of(TEAM,PROFILE,MID,MNAME,MLOGIN,POS));
            case "Profile" -> result.addAll(Set.of(TEAM,C1,C2,C3,536871004,536871005,536871006,536871007,536871008,536871009,536871010,536871013));
            default -> throw bad("Unsupported record");
        }
        return result;
    }
    private static IllegalStateException bad(String why){return new IllegalStateException("HS_TEAM_BOOTSTRAP: "+why);}
    private static void need(boolean condition,String why){if(!condition)throw bad(why);}
    private static String teamKey(String key){need(key.matches("HSBOOT-[a-z0-9]{16,50}"),"Invalid initial team key");return key;}
    private static String name(String n){need(!n.isBlank()&&n.equals(n.strip())&&n.length()<=150&&n.chars().noneMatch(c->c<32||c=='"'||c=='\\'),"Invalid team name");return n;}
    private static String revision(String team){return team+"-REV";}
    private static RecordInstance one(PilotStore store,String kind,String k){
        var rows=store.queryName(NS+kind,eq(KEY,k),2,0,ID,true);
        need(rows.size()==1&&k.equals(field(rows.get(0),KEY)),"Initial parent unavailable");return rows.get(0);
    }
    private static RecordInstance ownTeam(PilotStore store,String team,String actor){
        var t=one(store,"Team",teamKey(team));
        need(actor.equals(field(t,2))&&MARKER.equals(field(t,8))&&"TEAM".equals(field(t,CAT))&&"GLOBAL".equals(field(t,SCOPE))&&"Y".equals(field(t,ENABLED))&&revision(team).equals(field(t,REV))&&"1".equals(field(t,C1))&&"1".equals(field(t,VERSION)),"Team is not the caller's initial team");return t;
    }
    private static void roster(PilotStore store,String team,String actor){
        var m=one(store,"Team Member",team+"-MEMBER");
        need(actor.equals(field(m,2))&&actor.equals(field(m,MLOGIN))&&MARKER.equals(field(m,8))&&team.equals(field(m,TEAM))&&team.equals(field(m,SCOPE))&&revision(team).equals(field(m,REV))&&"NATIVE".equals(field(m,CAT))&&"Y".equals(field(m,ENABLED))&&"0".equals(field(m,POS))&&field(m,PROFILE).isEmpty(),"Initial roster unavailable");
    }
    private static RecordInstance profile(PilotStore store,String team,String actor){
        var p=one(store,"Profile",team+"-DAILY");
        need(actor.equals(field(p,2))&&MARKER.equals(field(p,8))&&team.equals(field(p,SCOPE))&&team.equals(field(p,TEAM))&&"PROFILE".equals(field(p,CAT))&&"Y".equals(field(p,ENABLED))&&field(p,C3).isEmpty()&&(team+"-PROFILE-REV").equals(field(p,REV)),"Initial meeting unavailable");return p;
    }
    private static Map<Integer,String> common(String key,String name,String cat,String scope){
        var r=new HashMap<Integer,String>();r.put(8,MARKER);r.put(KEY,key);r.put(NAME,name);r.put(CAT,cat);r.put(SCOPE,scope);r.put(ENABLED,"Y");return r;
    }
    private static void privateFields(Map<Integer,String> m,String revision,String actor){m.put(VERSION,"1");m.put(REV,revision);m.put(ACL,actor);}
    @Action(name="Prepare Own Standup Team Bootstrap Row")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Cells prepare(@ActionParameter(name="Bootstrap Record") RecordInstance row){
        need(row!=null&&row.getRecordDefinitionName().startsWith(NS),"Invalid record");
        String kind=row.getRecordDefinitionName().substring(NS.length());var allowed=fields(kind);
        if(!MARKER.equals(field(row,8))){
            // Preserve the established admin create/import path; ordinary users cannot use it.
            AccessResource.admin();var original=new HashMap<Integer,String>();for(int f:allowed){String v=field(row,f);if(!v.isEmpty())original.put(f,v);}return new Cells(original);
        }
        String actor=AccessResource.nativeLogin(null);need(actor!=null&&!actor.isBlank()&&actor.length()<=150&&!actor.contains(",")&&actor.chars().noneMatch(c->c<32)&&actor.equals(field(row,2))&&(kind.equals("Directory")||field(row,ACL).isEmpty()),"Invalid native creator");
        // A caller cannot choose membership, revision, category, or label input.
        Set<Integer> submit=switch(kind){case "Team"->Set.of(KEY,NAME,DESC);case "Team Member"->Set.of(SCOPE);case "Profile"->Set.of(SCOPE,NAME);case "Directory"->Set.of(KEY);default->throw bad("Unsupported record");};
        for(int f:row.getFieldInstances().keySet())if(f>=536870912&&!submit.contains(f))need(field(row,f).isEmpty(),"Unexpected initial field");
        var store=new PilotStore();Map<Integer,String> result;
        switch(kind){
            case "Team" -> {
                String team=teamKey(field(row,KEY)), n=name(field(row,NAME)), desc=field(row,DESC);
                need(desc.length()<=500,"Team description too long");
                // No qualification metacharacters from the caller are allowed in name().
                var duplicates=store.queryName(NS+"Directory",eq(CAT,"TEAM")+" AND "+eq(ENABLED,"Y")+" AND '"+NAME+"' = \""+n+"\"",2,0,ID,true);
                need(duplicates.isEmpty(),"Team name already exists");
                result=common(team,n,"TEAM","GLOBAL");privateFields(result,revision(team),actor);result.put(C1,"1");if(!desc.isEmpty())result.put(DESC,desc);
            }
            case "Team Member" -> {
                String team=teamKey(field(row,SCOPE));ownTeam(store,team,actor);
                var u=ServiceLocator.getUserService().getUser(actor);need(u!=null&&actor.equals(u.getLoginName()),"Unknown creator");String full=u.getFullName();if(full==null||full.isBlank())full=actor;
                need(full.length()<=150&&full.chars().noneMatch(c->c<32),"Invalid creator name");
                result=common(team+"-MEMBER","Team Member","NATIVE",team);privateFields(result,revision(team),actor);result.putAll(Map.of(TEAM,team,MID,team+"-MEMBER",MNAME,full,MLOGIN,actor,POS,"0"));
            }
            case "Profile" -> {
                String team=teamKey(field(row,SCOPE));ownTeam(store,team,actor);roster(store,team,actor);
                String n=name(field(row,NAME));result=common(team+"-DAILY",n,"PROFILE",team);privateFields(result,team+"-PROFILE-REV",actor);
                result.putAll(Map.ofEntries(Map.entry(TEAM,team),Map.entry(C1,"0"),Map.entry(C2,"0"),Map.entry(536871004,"STANDARD"),Map.entry(536871005,"0"),Map.entry(536871006,"up"),Map.entry(536871007,"120"),Map.entry(536871008,"90"),Map.entry(536871009,"1"),Map.entry(536871010,"1"),Map.entry(536871013,"0")));
            }
            case "Directory" -> {
                String k=field(row,KEY);boolean p=k.endsWith("-DAILY");String team=teamKey(p?k.substring(0,k.length()-6):k);
                var t=ownTeam(store,team,actor);roster(store,team,actor);var pr=profile(store,team,actor);
                result=common(k,field(p?pr:t,NAME),p?"PROFILE":"TEAM",p?team:"GLOBAL");
            }
            default -> throw bad("Unsupported record");
        }
        return new Cells(result);
    }
    public static final class Cells {
        final Map<Integer,String> values;
        Cells(Map<Integer,String> values){this.values=Map.copyOf(values);}
        String v(int id){return values.get(id);} Integer i(int id){String v=v(id);return v==null?null:Integer.valueOf(v);}
        public String getFieldDescription(){return v(8);} public String getFieldKey(){return v(KEY);} public String getFieldName(){return v(NAME);} public String getFieldCategory(){return v(CAT);} public String getFieldScope(){return v(SCOPE);} public String getFieldEnabled(){return v(ENABLED);}
        public Integer getFieldVersion(){return i(VERSION);} public String getFieldRevision(){return v(REV);} public String getFieldReaders(){return v(ACL);} public Integer getFieldCount1(){return i(C1);} public Integer getFieldCount2(){return i(C2);} public Integer getFieldCount3(){return i(C3);} public String getFieldTeamDescription(){return v(DESC);} public String getFieldTeam(){return v(TEAM);} public String getFieldProfile(){return v(PROFILE);} public String getFieldMemberId(){return v(MID);} public String getFieldFullName(){return v(MNAME);} public String getFieldMemberLogin(){return v(MLOGIN);} public Integer getFieldPosition(){return i(POS);} public String getFieldTemplate(){return v(536871004);} public Integer getFieldCustom(){return i(536871005);} public String getFieldTimer(){return v(536871006);} public Integer getFieldLimit(){return i(536871007);} public Integer getFieldWarning(){return i(536871008);} public Integer getFieldRandom(){return i(536871009);} public Integer getFieldReorder(){return i(536871010);} public Integer getFieldHasInactive(){return i(536871013);}
    }
}
