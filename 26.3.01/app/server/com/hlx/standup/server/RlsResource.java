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
    static boolean strict(String record){
        var d=ServiceLocator.getRecordService().getRecordDefinition(record);
        if(d==null||d.getSecurityLabels()==null||d.getSecurityLabels().size()!=1)return false;
        if(!LABEL.equals(d.getSecurityLabels().iterator().next().getName()))return false;
        boolean id=false;
        for(var f:d.getFieldDefinitions()){
            if(f.getPermissions()==null)return false;
            boolean reader=false,admin=false;
            for(var p:f.getPermissions()){
                var owner=p.getOwnerId();if(owner==null||!"GROUP".equals(String.valueOf(owner.getType())))return false;
                if(Integer.valueOf(1).equals(owner.getValue()))admin=true;
                else if(Integer.valueOf(60020).equals(owner.getValue())&&"VIEW".equals(String.valueOf(p.getType())))reader=true;
                else return false;
            }
            if(!reader||!admin)return false;
            if(f.getId()==ID)id=true;
        }
        return id;
    }
    @GET @Path("/status") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> status(@Context SecurityContext context){
        AccessResource.admin();Map<String,Boolean> kinds=new TreeMap<>();for(String k:KINDS)kinds.put(k,strict(name(k)));
        return Map.of("definitions",kinds,"strictMetadata",!kinds.containsValue(false),"note","Metadata only; native API tests required; ordinary writes not supported in strict mode");
    }
    @GET @Path("/inventory/{kind}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> inventory(@Context SecurityContext context,@PathParam("kind") String kind,@QueryParam("offset") @DefaultValue("0") int offset){
        AccessResource.admin();String record=name(kind);if(offset<0||offset>10000000)throw new WebApplicationException(400);
        var rows=new PilotStore().queryName(record,"'379' != $NULL$",100,offset,ID,true);List<Map<String,String>> result=new ArrayList<>();
        for(var r:rows)result.add(Map.of("id",r.getId(),"key",field(r,KEY),"scope",field(r,SCOPE),"revision",field(r,REV),"category",field(r,CAT),"modified",field(r,6)));
        return Map.of("rows",result,"nextOffset",offset+result.size(),"complete",result.size()<100);
    }
    @POST @Path("/apply") @Consumes(MediaType.APPLICATION_JSON) @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> apply(@Context SecurityContext context,Map<String,Object> body){
        AccessResource.admin();
        if(body==null||!body.keySet().equals(Set.of("rows"))||!(body.get("rows") instanceof List<?> rows)||rows.isEmpty()||rows.size()>100)throw new WebApplicationException(400);
        // Prevalidate every row and login before first mutation. Empty ACL intentionally means admin only.
        var service=ServiceLocator.getRecordService();Set<String> seen=new HashSet<>(),users=new HashSet<>(),checked=new HashSet<>();List<RecordInstance> records=new ArrayList<>();List<List<String>> grants=new ArrayList<>();
        for(Object obj:rows){
            if(!(obj instanceof Map<?,?> m)||!m.keySet().equals(Set.of("kind","id","key","scope","revision","category","modified","readers")))throw new WebApplicationException(400);
            String record=name(valid(m.get("kind"),80,false)),id=valid(m.get("id"),90,false);
            if(!id.matches("[A-Za-z0-9_-]+")||!seen.add(record+"/"+id))throw new WebApplicationException(400);
            if(checked.add(record)&&!strict(record))throw new WebApplicationException(409);
            var r=service.getRecordInstance(record,id);if(r==null||!id.equals(r.getId())||!record.equals(r.getRecordDefinitionName()))throw new WebApplicationException(404);
            for(var e:Map.of("key",KEY,"scope",SCOPE,"revision",REV,"category",CAT,"modified",6).entrySet())if(!field(r,e.getValue()).equals(valid(m.get(e.getKey()),254,true)))throw new WebApplicationException(409);
            if(!(m.get("readers") instanceof List<?> readers)||readers.size()>200)throw new WebApplicationException(400);
            List<String> logins=new ArrayList<>();Set<String> unique=new HashSet<>();
            for(Object v:readers){String login=valid(v,150,false);if(!unique.add(login.toLowerCase(Locale.ROOT)))throw new WebApplicationException(400);
                if(users.add(login)){var u=ServiceLocator.getUserService().getUser(login);if(u==null||!login.equals(u.getLoginName()))throw new WebApplicationException(400);}logins.add(login);}
            records.add(r);grants.add(logins);
        }
        for(int i=0;i<records.size();i++){
            var r=records.get(i);r.setPermittedUsersBySecurityLabels(new HashMap<>(Map.of(LABEL,new ArrayList<>(grants.get(i)))));
            r.setPermittedGroupsBySecurityLabels(new HashMap<>());r.setPermittedRolesBySecurityLabels(new HashMap<>());service.updateRecordInstance(r);
        }
        return Map.of("updated",records.size(),"note","Label writes requested; verify actual permissions with separate accounts");
    }
}
