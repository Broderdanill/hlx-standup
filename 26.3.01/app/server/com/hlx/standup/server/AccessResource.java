package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.common.RestfulResource;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.common.annotation.RxInstanceTransactional;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;

/** Isolated native security-label proof plus read-only membership diagnostic.
 * Never writes a production record. No client-supplied identity for membership checks. */
@Path("server-access") @Produces(MediaType.APPLICATION_JSON)
public class AccessResource implements RestfulResource {
    static final String RECORD=PREFIX+"Security", LABEL="Standup Pilot Readers";
    static String actor(SecurityContext ctx){
        if(ctx==null||ctx.getUserPrincipal()==null)throw new WebApplicationException(403);
        String s=ctx.getUserPrincipal().getName();if(s==null||s.isBlank()||s.length()>150)throw new WebApplicationException(403);return s;
    }
    /** Native admin check independent of JAX-RS Principal. Never grants privileges. */
    static void admin(){if(!ServiceLocator.getUserService().isCurrentUserAdmin())throw new WebApplicationException(403);}
    /** No record access or identity disclosure; diagnostic for the authenticated caller only. */
    @GET @Path("/context") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Map<String,Object> context(@Context SecurityContext context){
        boolean principalPresent=context!=null&&context.getUserPrincipal()!=null;
        return Map.of("release","0.10.21","nativeAdmin",ServiceLocator.getUserService().isCurrentUserAdmin(),"securityContextPresent",context!=null,"principalPresent",principalPresent);
    }
    static String probe(String k){if(k==null||!k.matches("RLS-[a-f0-9]{32}"))throw new WebApplicationException(400);return k;}
    @GET @Path("/membership/{profile}") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> membership(@Context SecurityContext context,@PathParam("profile") String profile){
        String login=actor(context);boolean allowed;
        try{allowed=new MembershipReader(new PilotStore()).allowed(login,profile);}catch(RuntimeException e){throw new WebApplicationException(503);}
        return Map.of("member",allowed,"note","Current native membership only; not a direct API/RLS guarantee");
    }
    /** Read-only admin preflight: same query path as create/cleanup, no writes. */
    @GET @Path("/probe-query/{key}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> queryProbe(@Context SecurityContext context,@PathParam("key") String k){
        admin();probe(k);var rows=new PilotStore().queryName(RECORD,eq(KEY,k),2,0,ID,true);
        return Map.of("key",k,"count",rows.size());
    }
    @POST @Path("/probe/{key}") @Consumes(MediaType.APPLICATION_JSON) @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> create(@Context SecurityContext context,@PathParam("key") String k,Map<String,Object> body){
        admin();probe(k);if(body==null||!body.keySet().equals(Set.of("reader"))||!(body.get("reader") instanceof String login)||login.isBlank()||login.length()>150||login.chars().anyMatch(c->c<32))throw new WebApplicationException(400);
        // Must be an actual account. Never grant a group, role, or user-provided record name.
        var user=ServiceLocator.getUserService().getUser(login);if(user==null||!login.equals(user.getLoginName()))throw new WebApplicationException(400);
        var service=ServiceLocator.getRecordService();var store=new PilotStore();if(!store.queryName(RECORD,eq(KEY,k),2,0,ID,true).isEmpty())throw new WebApplicationException(409);
        var row=service.buildRecordInstance(RECORD);put(row,KEY,k,NAME,"Synthetic RLS probe",CAT,"RLS_PROBE",SCOPE,k,REV,k,VERSION,1,ENABLED,"Y",8,"Synthetic data only");
        row.setPermittedUsersBySecurityLabels(new HashMap<>(Map.of(LABEL,new ArrayList<>(List.of(login)))));
        row.setPermittedGroupsBySecurityLabels(new HashMap<>());row.setPermittedRolesBySecurityLabels(new HashMap<>());
        try { service.createRecordInstance(row); } catch(IndexOutOfBoundsException e) { throw new IllegalStateException("HS_PROBE_CREATE: invalid native record or label indexing",e); }
        var saved=store.queryName(RECORD,eq(KEY,k),2,0,ID,true);if(saved.size()!=1)throw new IllegalStateException("Probe readback missing");
        return Map.of("id",saved.get(0).getId(),"key",k,"record",RECORD);
    }
    @GET @Path("/probe/{key}") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> read(@Context SecurityContext context,@PathParam("key") String k){
        probe(k);var rows=new PilotStore().queryName(RECORD,eq(KEY,k),2,0,ID,true);
        if(rows.size()!=1||!k.equals(field(rows.get(0),KEY))||!"RLS_PROBE".equals(field(rows.get(0),CAT)))throw new WebApplicationException(404);
        return Map.of("key",k,"id",rows.get(0).getId());
    }
    /** Revoke the synthetic user's read label without deleting the synthetic row. */
    @POST @Path("/probe/{key}/revoke") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> revoke(@Context SecurityContext context,@PathParam("key") String k){
        admin();probe(k);var store=new PilotStore();var rows=store.queryName(RECORD,eq(KEY,k),2,0,ID,true);
        if(rows.size()!=1||!k.equals(field(rows.get(0),KEY))||!"RLS_PROBE".equals(field(rows.get(0),CAT)))throw new WebApplicationException(404);
        var row=rows.get(0);row.setPermittedUsersBySecurityLabels(new HashMap<>(Map.of(LABEL,new ArrayList<String>())));
        row.setPermittedGroupsBySecurityLabels(new HashMap<>());row.setPermittedRolesBySecurityLabels(new HashMap<>());
        ServiceLocator.getRecordService().updateRecordInstance(row);
        var verified=store.queryName(RECORD,eq(KEY,k),2,0,ID,true);if(verified.size()!=1||!row.getId().equals(verified.get(0).getId()))throw new IllegalStateException("Probe disappeared during revocation");
        return Map.of("key",k,"id",row.getId());
    }
    @DELETE @Path("/probe/{key}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public void cleanup(@Context SecurityContext context,@PathParam("key") String k){
        admin();probe(k);var rows=new PilotStore().queryName(RECORD,eq(KEY,k),2,0,ID,true);
        if(rows.isEmpty())return;if(rows.size()!=1||!k.equals(field(rows.get(0),KEY))||!"RLS_PROBE".equals(field(rows.get(0),CAT)))throw new WebApplicationException(409);
        ServiceLocator.getRecordService().deleteRecordInstance(RECORD,rows.get(0).getId());
    }
}
