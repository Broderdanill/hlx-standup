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
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import static com.hlx.standup.server.MeetingMachine.*;

/** Isolated Administrator-only trial, not the production command endpoint.
 * Never trusts actor, timestamps, state or record definition names from the request.
 * No data from normal meetings is read or changed. */
@Path("server-pilot")
@Produces(MediaType.APPLICATION_JSON)
public class PilotResource implements RestfulResource {
    private static String requireAdmin(SecurityContext ctx){
        AccessResource.admin();
        return AccessResource.actor(ctx);
    }
    @GET @Path("/{scope}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> get(@Context SecurityContext context,@PathParam("scope") String scope){
        AccessResource.admin();try{MeetingMachine.scope(scope);}catch(Rejected e){throw new WebApplicationException(400);}
        PilotStore store=new PilotStore();State s=store.read(store.latest(scope));return s==null?Map.of("version",0):Map.of("version",s.version(),"state",s);
    }
    @POST @Path("/{scope}/command") @Consumes(MediaType.APPLICATION_JSON)
    @AccessControlledMethod(authorization=AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> post(@Context SecurityContext context,@PathParam("scope") String scope,Map<String,Object> request) throws Exception {
        String actor=requireAdmin(context);String id,type,digest;int expected;Map<String,Object> payload;
        try{
            MeetingMachine.scope(scope);if(request==null||!request.keySet().equals(Set.of("commandId","expectedVersion","type","payload")))throw new Rejected("Invalid envelope");
            id=key(request.get("commandId"));expected=version(request.get("expectedVersion"));type=text(request.get("type"),30,true);if(Set.of("pause","resume").contains(type))throw new Rejected("Meeting pause is not supported");
            if(!(request.get("payload") instanceof Map<?,?> data))throw new Rejected("Invalid payload");payload=new HashMap<>();for(var e:data.entrySet()){if(!(e.getKey() instanceof String k))throw new Rejected("Invalid key");payload.put(k,e.getValue());}
            String canonical=canonical(List.of(scope,actor,request),0);if(canonical.length()>100000)throw new Rejected("Payload too large");digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(canonical.getBytes(StandardCharsets.UTF_8)));
        }catch(Rejected e){throw new WebApplicationException(400);}
        PilotStore store=new PilotStore();RecordInstance receipt=store.receipt(id);
        if(receipt!=null){if(!scope.equals(PilotStore.field(receipt,PilotStore.SCOPE))||!digest.equals(PilotStore.field(receipt,PilotStore.DIGEST)))throw new WebApplicationException(409);State old=store.read(receipt);return Map.of("version",old.version(),"state",old,"replayed",true);}
        State current=store.read(store.latest(scope));State next;
        try{next=apply(current,scope,actor,id,expected,type,payload,System.currentTimeMillis());}catch(Conflict e){throw new WebApplicationException(409);}catch(Rejected e){throw new WebApplicationException(400);}
        // If another node wins the unique insert, allow the exception to escape so every staged write rolls back.
        store.append(next,type,current==null?"":current.revision(),digest);
        State verified=store.read(store.receipt(id));if(!next.equals(verified))throw new IllegalStateException("Native readback mismatch");
        return Map.of("version",next.version(),"state",next,"replayed",false);
    }
    /** Synthetic transaction rollback probe. Isolated scope, no existing data modified. */
    @POST @Path("/{scope}/rollback-probe")
    @AccessControlledMethod(authorization=AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> rollbackProbe(@Context SecurityContext context,@PathParam("scope") String scope) {
        String actor=requireAdmin(context);
        if(scope==null||!scope.matches("PILOT-rollback-[A-Za-z0-9_-]{1,40}"))throw new WebApplicationException(400);
        PilotStore store=new PilotStore();if(store.latest(scope)!=null)throw new WebApplicationException(400);
        String id=key(scope+"-receipt");if(store.receipt(id)!=null)throw new WebApplicationException(400);
        State next=apply(null,scope,actor,id,0,"start",Map.of("name","Rollback probe","members",List.of(Map.of("id","synthetic","name","Synthetic")),"questions",List.of("Rollback?"),"reorder",false),System.currentTimeMillis());
        next=checked(new State(next.scope(),next.version(),next.revision(),next.meeting(),next.name(),next.leader(),next.started(),next.ended(),next.readyAt(),next.activeSince(),next.paused(),next.reorder(),next.speakers(),List.of(new Topic(id,"followup","Synthetic rollback topic","","","",false,false,false)),next.questions()));
        store.append(next,"start","","ROLLBACK_PROBE");
        if(!next.equals(store.read(store.receipt(id))))throw new IllegalStateException("Probe readback mismatch");
        // Explicit exception after successful write/readback; transaction must roll back.
        throw new WebApplicationException(Response.status(409).entity(Map.of("rollbackProbe",true,"commandId",id)).build());
    }
    /** Read-only metadata inspection; not an effective-permissions or RLS proof. */
    @GET @Path("/security-audit") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> securityAudit(@Context SecurityContext context) {
        AccessResource.admin();var records=ServiceLocator.getRecordService();List<Map<String,Object>> result=new ArrayList<>();
        for(String name:records.getRecordDefinitionNames()){
            if(!name.startsWith("com.hlx.standup:Helix Standup "))continue;
            var def=records.getRecordDefinition(name);if(def==null)throw new IllegalStateException("Missing definition");
            List<String> labels=new ArrayList<>();if(def.getSecurityLabels()!=null)for(var label:def.getSecurityLabels())labels.add(label.getName());
            List<Integer> publicFields=new ArrayList<>();List<Integer> publicChange=new ArrayList<>();
            for(var f:def.getFieldDefinitions())if(f.getPermissions()!=null)for(var perm:f.getPermissions()){
                var owner=perm.getOwnerId();if(owner!=null&&Integer.valueOf(0).equals(owner.getValue())&&"GROUP".equals(String.valueOf(owner.getType()))){publicFields.add(f.getId());if("CHANGE".equals(String.valueOf(perm.getType())))publicChange.add(f.getId());}
            }
            result.add(Map.of("record",name,"labels",labels,"publicFields",publicFields.stream().distinct().toList(),"publicChangeFields",publicChange.stream().distinct().toList()));
        }
        result.sort(Comparator.comparing(x->String.valueOf(x.get("record"))));return Map.of("records",result,"note","Metadata only; direct API acceptance tests required");
    }
    /** Deterministic length-prefixed canonicalization; stores only SHA-256, never JSON payload. */
    static String canonical(Object v,int depth){
        if(depth>8)throw new Rejected("Payload too deeply nested");if(v==null)return "n;";if(v instanceof Boolean b)return b?"t;":"f;";
        if(v instanceof String s){if(s.length()>16000)throw new Rejected("Oversized value");return "s"+s.length()+":"+s;}
        if(v instanceof Number n){double d=n.doubleValue();if(!Double.isFinite(d)||d!=n.longValue())throw new Rejected("Invalid number");return "i"+n.longValue()+";";}
        if(v instanceof List<?> l){if(l.size()>1000)throw new Rejected("Oversized list");StringBuilder b=new StringBuilder("l"+l.size()+":");for(Object item:l)b.append(canonical(item,depth+1));return b.toString();}
        if(v instanceof Map<?,?> m){if(m.size()>50)throw new Rejected("Oversized object");TreeMap<String,Object> sorted=new TreeMap<>();for(var e:m.entrySet()){if(!(e.getKey() instanceof String s))throw new Rejected("Invalid key");sorted.put(s,e.getValue());}StringBuilder b=new StringBuilder("m"+m.size()+":");for(var e:sorted.entrySet())b.append(canonical(e.getKey(),depth+1)).append(canonical(e.getValue(),depth+1));return b.toString();}
        throw new Rejected("Invalid payload value");
    }
}
