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

/** Server-side native rule actions. Directory records are an explicit allowlist
 * of display metadata, not copies of protected record instances. The publish
 * actions never run with elevated privileges; only an administrator may publish.
 * Ordinary request validation reads only the public catalog and caller-visible
 * requests, and does not change records or grant privileges. */
public class DirectoryService implements Service {
    static final String NS="com.hlx.standup:Helix Standup ", DIR=NS+"Directory", REQUEST=NS+"Membership Request";
    static final int LOGIN=536871014, TEAM=536871016, PROFILE=536871017, STATUS=536871018, FULLNAME=536871038, ACL=536871090;
    private static void need(boolean ok,String message){if(!ok)throw new IllegalStateException("HS_DIRECTORY: "+message);}
    private static String kind(RecordInstance r){need(r!=null&&Set.of(NS+"Team",NS+"Profile").contains(r.getRecordDefinitionName()),"unsupported source record");return r.getRecordDefinitionName().substring(NS.length());}
    private static String category(String kind){return kind.toUpperCase(Locale.ROOT);}
    private static boolean active(RecordInstance r){return "Y".equals(field(r,ENABLED));}
    private static String name(RecordInstance r){String n=field(r,NAME);need(!n.isBlank()&&n.length()<=150&&n.chars().noneMatch(c->c<32),"invalid display name");return n;}
    private static String scope(RecordInstance r,String kind){String s=field(r,SCOPE);need(kind.equals("Team")?s.equals("GLOBAL"):s.equals(field(r,TEAM))||field(r,TEAM).isEmpty(),"invalid source scope");return key(s);}
    private static void header(RecordInstance r,String kind){need(kind(r).equals(kind)&&category(kind).equals(field(r,CAT))&&Set.of("Y","N").contains(field(r,ENABLED)),"invalid source header");key(field(r,KEY));scope(r,kind);name(r);}
    private static List<RecordInstance> all(PilotStore store,String record,String q){
        List<RecordInstance> out=new ArrayList<>();Set<String> ids=new HashSet<>();
        for(int offset=0;offset<=2000;offset+=100){var rows=store.queryName(record,q,100,offset,ID,true);for(var r:rows){need(record.equals(r.getRecordDefinitionName())&&ids.add(r.getId()),"invalid query result");out.add(r);}need(out.size()<=2000,"directory row limit");if(rows.size()<100)return out;}
        throw new IllegalStateException("HS_DIRECTORY: row limit");
    }
    private static RecordInstance one(PilotStore store,String record,String q){var rows=store.queryName(record,q,2,0,ID,true);need(rows.size()<=1,"duplicate key");return rows.isEmpty()?null:rows.get(0);}
    private static String catKey(String cat,String k){return eq(CAT,cat)+" AND "+eq(KEY,k);}
    private static RecordInstance directory(PilotStore store,String cat,String k){var row=one(store,DIR,catKey(cat,k));if(row!=null)need(cat.equals(field(row,CAT))&&k.equals(field(row,KEY))&&active(row),"invalid directory row");return row;}
    private static void delete(RecordInstance r){if(r!=null)ServiceLocator.getRecordService().deleteRecordInstance(DIR,r.getId());}
    private static void upsert(PilotStore store,RecordInstance entry,String kind){
        String k=field(entry,KEY),cat=category(kind),s=scope(entry,kind),n=name(entry);
        var row=directory(store,cat,k);if(row!=null&&s.equals(field(row,SCOPE))&&n.equals(field(row,NAME)))return;
        var service=ServiceLocator.getRecordService();boolean create=row==null;
        if(create)row=service.buildRecordInstance(DIR);
        // Explicit projection. In particular never write Created By, member count,
        // private description, avatar, security labels, revisions or ACL input.
        put(row,KEY,k,NAME,n,CAT,cat,SCOPE,s,ENABLED,"Y",8,"Directory entry");
        if(create)service.createRecordInstance(row);else service.updateRecordInstance(row);
        var saved=directory(store,cat,k);need(saved!=null&&s.equals(field(saved,SCOPE))&&n.equals(field(saved,NAME)),"projection readback mismatch");
    }
    @Action(name="Publish Standup Directory")
    @AccessControlledMethod(authorization=AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public String publish(@ActionParameter(name="Parent Record") RecordInstance entry){
        AccessResource.admin();String kind=kind(entry);var store=new PilotStore();
        if(entry.getId()!=null&&!entry.getId().isBlank()){
            var stored=one(store,NS+kind,eq(ID,entry.getId()));
            if(stored!=null){var change=entry;entry=new RecordInstance(change);
                for(int f:List.of(KEY,CAT,SCOPE,TEAM,NAME,ENABLED)){
                    if(!change.getFieldInstances().containsKey(f))entry.setFieldValue(f,stored.getFieldValue(f));
                    else if(f==KEY||f==CAT||f==SCOPE)need(field(change,f).equals(field(stored,f)),"source identity changed");
                }
            }
        }
        header(entry,kind);String k=field(entry,KEY);
        if(kind.equals("Team")){
            // Team creation/rename/disable/reenable. Directory children have only
            // public names and keys. No private contents are ever projected.
            if(!active(entry)){removeTeam(store,k);return "OK";}
            upsert(store,entry,kind);
            Set<String> live=new HashSet<>();for(var p:all(store,NS+"Profile",eq(SCOPE,k))){header(p,"Profile");need(k.equals(field(p,SCOPE)),"wrong profile scope");if(active(p)){need(live.add(field(p,KEY)),"duplicate meeting");upsert(store,p,"Profile");}}
            for(var p:all(store,DIR,eq(CAT,"PROFILE")+" AND "+eq(SCOPE,k)))if(!live.contains(field(p,KEY)))delete(p);
        }else{
            String team=scope(entry,kind);var t=one(store,NS+"Team",eq(KEY,team));need(t!=null,"unknown team");header(t,"Team");need(team.equals(field(t,KEY)),"wrong team");
            if(active(t)&&active(entry)){upsert(store,t,"Team");upsert(store,entry,kind);}else delete(directory(store,"PROFILE",k));
        }
        return "OK";
    }
    private static void removeTeam(PilotStore store,String k){for(var p:all(store,DIR,eq(CAT,"PROFILE")+" AND "+eq(SCOPE,k)))delete(p);delete(directory(store,"TEAM",k));}
    @Action(name="Remove Standup Directory")
    @AccessControlledMethod(authorization=AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public String remove(@ActionParameter(name="Parent Record") RecordInstance entry){AccessResource.admin();String kind=kind(entry);String k=key(field(entry,KEY));var store=new PilotStore();if(kind.equals("Team"))removeTeam(store,k);else delete(directory(store,"PROFILE",k));return "OK";}
    @Action(name="Validate Standup Membership Request")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    @RxInstanceTransactional(readOnly=true,rollbackFor=Exception.class)
    public String validate(@ActionParameter(name="Request Record") RecordInstance entry){
        String actor=AccessResource.nativeLogin(null);need(actor!=null&&!actor.isBlank()&&actor.length()<=150&&!actor.contains(","),"unresolved identity");
        need(entry!=null&&REQUEST.equals(entry.getRecordDefinitionName()),"wrong request record");
        String team=key(field(entry,TEAM)),profile=key(field(entry,PROFILE));key(field(entry,KEY));key(field(entry,REV));need(profile.length()<=83,"meeting key too long");
        // No client-provided authority. Created By is the native audit identity;
        // the login and displayed requester must match it and the session.
        need(actor.equals(field(entry,2))&&actor.equals(field(entry,LOGIN))&&actor.equals(field(entry,FULLNAME)),"request identity mismatch");
        need("JOIN".equals(field(entry,CAT))&&"Membership request".equals(field(entry,NAME))&&"Membership request".equals(field(entry,8))&&"pending".equals(field(entry,STATUS))&&active(entry)&&"1".equals(field(entry,VERSION))&&("JOIN-P-"+profile).equals(field(entry,SCOPE))&&field(entry,ACL).isEmpty(),"invalid initial request");
        var store=new PilotStore();var t=directory(store,"TEAM",team);var p=directory(store,"PROFILE",profile);
        need(t!=null&&p!=null&&"GLOBAL".equals(field(t,SCOPE))&&team.equals(field(p,SCOPE)),"meeting unavailable");
        // Read only records visible to the caller. Submitter RLS makes own pending
        // applications visible; never query another person's private data here.
        var existing=all(store,REQUEST,eq(SCOPE,"JOIN-P-"+profile)+" AND "+eq(CAT,"JOIN"));
        need(existing.stream().noneMatch(r->actor.equals(field(r,2))&&actor.equals(field(r,LOGIN))&&"pending".equals(field(r,STATUS))&&active(r)),"request already pending");
        return "OK";
    }
}
