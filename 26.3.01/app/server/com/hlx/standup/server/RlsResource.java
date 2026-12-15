package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.common.RestfulResource;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.common.annotation.RxInstanceTransactional;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;

/** Administrator-only migration surface for the strict, read-only native RLS trial.
 * No ordinary-user elevation, no client-provided record definition names or qualifications.
 * Use only during maintenance; no concurrent writers or ACL migrations. */
@Path("server-rls") @Produces(MediaType.APPLICATION_JSON)
public class RlsResource implements RestfulResource {
    static final String NS="com.hlx.standup:Helix Standup ", LABEL="Standup Readers";
    static final Set<String> KINDS=Set.of("Event","Help","Meeting","Meeting Inactive Member","Meeting Participant","Meeting Participant Result","Meeting Question","Meeting Reorder Item","Membership Request","Personal Selection","Profile","Profile Inactive Member","Profile Question","Replay Checkpoint","Team","Team Member","Template","Template Question","Text","Text Value","User Profile");
    static String name(String kind){if(!KINDS.contains(kind))throw new WebApplicationException(404);return NS+kind;}
    static String valid(Object value,int max,boolean empty){if(!(value instanceof String s)||s.length()>max||(!empty&&s.isBlank())||s.chars().anyMatch(c->c<32))throw new WebApplicationException(400);return s;}
    /** Reject permissive or missing field metadata before performing label writes. */
    static boolean strict(String record){return strict(record,false);}
    static boolean strict(String record,boolean workflow){
        var d=ServiceLocator.getRecordService().getRecordDefinition(record);
        if(d==null||d.getSecurityLabels()==null)return false;
        Set<Integer> editFields=record.equals(NS+"Team")?Set.of(536870919,536870914,536871057,536871015):record.equals(NS+"Profile")?Set.of(536870919,536870914,536871004,536871005,536871009,536871010,536871092):record.equals(NS+"Profile Question")?Set.of(536871041):Set.of();
        Set<String> labels=new HashSet<>();for(var l:d.getSecurityLabels())labels.add(l.getName());
        boolean edit=workflow&&!editFields.isEmpty()&&labels.equals(Set.of(LABEL,"Standup Edit"));
        if(workflow&&!editFields.isEmpty()&&!edit)return false;
        if(!edit&&!labels.equals(Set.of(LABEL)))return false;
        if(d.getSecurityLabels().size()!=labels.size())return false;
        boolean id=false,input=false;
        // Fresh native UI text values are global, non-private presentation data.
        // Global templates and their questions also have explicit read-only presentation allowlists.
        Set<Integer> publicTextFields=workflow&&record.equals(NS+"Text Value")?Set.of(1,379,536870915,536870916,536870919,536871042,536871043):workflow&&record.equals(NS+"Template")?Set.of(1,379,536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871001,536871092):workflow&&record.equals(NS+"Template Question")?Set.of(1,379,536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871004,536871040,536871041):Set.of();
        Set<Integer> publicSeen=new HashSet<>();
        for(var f:d.getFieldDefinitions()){
            if(f.getPermissions()==null)return false;
            boolean reader=false,admin=false,editor=false,submitter=false;
            boolean aclInput=f.getId()==536871090;
            if(aclInput){if(!workflow)return false;input=true;}
            for(var p:f.getPermissions()){
                var owner=p.getOwnerId();if(owner==null||!"GROUP".equals(String.valueOf(owner.getType())))return false;
                if(Integer.valueOf(1).equals(owner.getValue())){if(aclInput&&!"CHANGE".equals(String.valueOf(p.getType())))return false;admin=true;}
                else if(Integer.valueOf(60020).equals(owner.getValue())&&(workflow&&record.equals(NS+"Direct Meeting")&&f.getId()==DirectMeetingStartService.PUBLISH?"CHANGE":"VIEW").equals(String.valueOf(p.getType())))reader=true;
                else if(workflow&&record.equals(NS+"Membership Request")&&f.getId()!=536871090&&Integer.valueOf(3).equals(owner.getValue())&&"VIEW".equals(String.valueOf(p.getType())))submitter=true;
                else if(edit&&editFields.contains(f.getId())&&Integer.valueOf(60021).equals(owner.getValue())&&"CHANGE".equals(String.valueOf(p.getType())))editor=true;
                else if(publicTextFields.contains(f.getId())&&Integer.valueOf(0).equals(owner.getValue())&&"VIEW".equals(String.valueOf(p.getType()))){if(!publicSeen.add(f.getId()))return false;}
                else return false;
            }
            if(editor!=(edit&&editFields.contains(f.getId())))return false;
            if(submitter!=(workflow&&record.equals(NS+"Membership Request")&&!aclInput))return false;
            if(!admin||(aclInput?reader:!reader))return false;
            if(f.getId()==ID)id=true;
        }
        return id&&input==workflow&&(publicSeen.isEmpty()||publicSeen.equals(publicTextFields));
    }
    @GET @Path("/status") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> status(@Context SecurityContext context){
        AccessResource.admin();Map<String,Boolean> kinds=new TreeMap<>();for(String k:KINDS)kinds.put(k,strict(name(k)));
        Map<String,Boolean> workflow=new TreeMap<>();for(String k:KINDS)workflow.put(k,strict(name(k),true));
        return Map.of("definitions",kinds,"strictMetadata",!kinds.containsValue(false),"nativeDefinitions",workflow,"nativeWorkflowMetadata",!workflow.containsValue(false),"note","Metadata only; native API tests required; selected Team/Profile fields may have Change; administrator membership reconciliation candidate; ordinary meeting publication uses narrow native submit with ON_CREATE validation; general writes not enabled");
    }
    @GET @Path("/inventory/{kind}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> inventory(@Context SecurityContext context,@PathParam("kind") String kind,@QueryParam("offset") @DefaultValue("0") int offset){
        AccessResource.admin();String record=name(kind);if(offset<0||offset>10000000)throw new WebApplicationException(400);
        var rows=new PilotStore().queryName(record,"'379' != $NULL$",100,offset,ID,true);List<Map<String,String>> result=new ArrayList<>();
        for(var r:rows)result.add(Map.of("id",r.getId(),"key",field(r,KEY),"scope",field(r,SCOPE),"revision",field(r,REV),"category",field(r,CAT),"modified",field(r,6)));
        return Map.of("rows",result,"nextOffset",offset+result.size(),"complete",result.size()<100);
    }
    /** Fixed-field inventory for offline ACL review. Never returns meeting text or avatar data. */
    @GET @Path("/policy-inventory/{kind}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> policyInventory(@Context SecurityContext context,@PathParam("kind") String kind,@QueryParam("offset") @DefaultValue("0") int offset){
        AccessResource.admin();String record=name(kind);if(offset<0||offset>10000000)throw new WebApplicationException(400);
        var rows=new PilotStore().queryName(record,"'379' != $NULL$",100,offset,ID,true);List<Map<String,String>> result=new ArrayList<>();
        for(var r:rows){
            Map<String,String> m=new LinkedHashMap<>();m.put("id",r.getId());m.put("key",field(r,KEY));m.put("scope",field(r,SCOPE));m.put("revision",field(r,REV));m.put("category",field(r,CAT));m.put("modified",field(r,6));m.put("enabled",field(r,ENABLED));m.put("submitter",field(r,2));
            if(Set.of("Profile","Team Member","Membership Request","Meeting","Meeting Participant Result","Help","Event","Personal Selection").contains(kind))m.put("team",field(r,536871016));
            if(Set.of("Team Member","Membership Request","Meeting","Meeting Participant Result","Help","Event","Personal Selection","Profile Question","Profile Inactive Member","Meeting Participant","Meeting Question","Meeting Inactive Member","Meeting Reorder Item").contains(kind))m.put("profile",field(r,536871017));
            if(Set.of("Membership Request","User Profile","Personal Selection","Event").contains(kind))m.put("login",field(r,536871014));
            result.add(m);
        }
        return Map.of("rows",result,"nextOffset",offset+result.size(),"complete",result.size()<100);
    }
    /** Read-only migration preview of the team-wide reader union. Admin only. */
    @GET @Path("/team-readers/{team}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> teamReaders(@Context SecurityContext context,@PathParam("team") String team){
        AccessResource.admin();
        try { var result=new MembershipReader(new PilotStore()).teamReaders(team);
            return Map.of("team",team,"readers",new TreeSet<>(result.readers()),"profiles",new TreeSet<>(result.profiles()),"previewOnly",true);
        } catch(RuntimeException ex) {
            String reason=Objects.toString(ex.getMessage(),"");
            if(!Set.of("Team unavailable","Invalid team profile","Missing roster count","Invalid roster count","Invalid roster child","Unexpected roster children","Invalid roster","Team membership changed","Too many team profiles").contains(reason))reason="Native query or record conversion failed ("+ex.getClass().getSimpleName()+")";
            return Map.of("team",team,"previewOnly",true,"error",reason);
        }
    }
    @POST @Path("/apply") @Consumes(MediaType.APPLICATION_JSON) @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> apply(@Context SecurityContext context,Map<String,Object> body){
        AccessResource.admin();
        boolean workflow=body!=null&&Boolean.TRUE.equals(body.get("nativeWorkflow"));
        if(body==null||!body.keySet().equals(workflow?Set.of("rows","nativeWorkflow"):Set.of("rows"))||!(body.get("rows") instanceof List<?> rows)||rows.isEmpty()||rows.size()>100)throw new WebApplicationException(400);
        // Prevalidate every row and login before first mutation. Empty ACL intentionally means admin only.
        var service=ServiceLocator.getRecordService();Set<String> seen=new HashSet<>(),users=new HashSet<>(),checked=new HashSet<>();List<RecordInstance> records=new ArrayList<>();List<List<String>> grants=new ArrayList<>();
        for(Object obj:rows){
            if(!(obj instanceof Map<?,?> m)||!m.keySet().equals(Set.of("kind","id","key","scope","revision","category","modified","readers")))throw new WebApplicationException(400);
            String record=name(valid(m.get("kind"),80,false)),id=valid(m.get("id"),90,false);
            if(!id.matches("[A-Za-z0-9_-]+")||!seen.add(record+"/"+id))throw new WebApplicationException(400);
            if(checked.add(record)&&!strict(record,workflow))throw new WebApplicationException(409);
            var r=service.getRecordInstance(record,id);if(r==null||!id.equals(r.getId())||!record.equals(r.getRecordDefinitionName()))throw new WebApplicationException(404);
            for(var e:Map.of("key",KEY,"scope",SCOPE,"revision",REV,"category",CAT,"modified",6).entrySet())if(!field(r,e.getValue()).equals(valid(m.get(e.getKey()),254,true)))throw new WebApplicationException(409);
            if(!(m.get("readers") instanceof List<?> readers)||readers.size()>200)throw new WebApplicationException(400);
            List<String> logins=new ArrayList<>();Set<String> unique=new HashSet<>();
            for(Object v:readers){String login=valid(v,150,false);if((workflow&&(login.contains(",")||!login.equals(login.strip())))||!unique.add(login.toLowerCase(Locale.ROOT)))throw new WebApplicationException(400);
                if(users.add(login)){var u=ServiceLocator.getUserService().getUser(login);if(u==null||!login.equals(u.getLoginName()))throw new WebApplicationException(400);}logins.add(login);}
            records.add(r);grants.add(logins);
        }
        for(int i=0;i<records.size();i++){
            var r=records.get(i);
            if(workflow){
                // Only change the protected native workflow input. Rules own the actual Security Label.
                put(r,536871090,String.join(",",grants.get(i)));
            }else{
                r.setPermittedUsersBySecurityLabels(new HashMap<>(Map.of(LABEL,new ArrayList<>(grants.get(i)))));
                r.setPermittedGroupsBySecurityLabels(new HashMap<>());r.setPermittedRolesBySecurityLabels(new HashMap<>());
            }
            service.updateRecordInstance(r);
            if(workflow){var saved=service.getRecordInstance(r.getRecordDefinitionName(),r.getId());if(saved==null||!String.join(",",grants.get(i)).equals(field(saved,536871090)))throw new IllegalStateException("Native ACL input readback mismatch");}
        }
        return Map.of("updated",records.size(),"nativeWorkflow",workflow,"note","Verify actual permissions with separate accounts; input readback is not ACL proof");
    }
}
