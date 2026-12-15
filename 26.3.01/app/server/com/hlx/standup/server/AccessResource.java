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
    /** Resolve the caller from the server expression context, never a request parameter. */
    static String nativeLogin(SecurityContext ctx){
        String principal=ctx!=null&&ctx.getUserPrincipal()!=null?ctx.getUserPrincipal().getName():null;
        String expanded=ServiceLocator.getExpressionService().expandKeywordsInString("$USER$");
        return NativeIdentity.validated(expanded,principal);
    }
    static String actor(SecurityContext ctx){
        final String login;
        try { login=nativeLogin(ctx); } catch(RuntimeException e) { throw new WebApplicationException(503); }
        if(login==null)throw new WebApplicationException(403);
        return login;
    }
    /** Native admin check independent of JAX-RS Principal. Never grants privileges. */
    static void admin(){if(!ServiceLocator.getUserService().isCurrentUserAdmin())throw new WebApplicationException(403);}
    /** No record access; diagnostic returns only the authenticated caller’s candidate identity. */
    @GET @Path("/context") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Map<String,Object> context(@Context SecurityContext context){
        boolean principalPresent=context!=null&&context.getUserPrincipal()!=null;
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("release","0.10.67");result.put("nativeAdmin",ServiceLocator.getUserService().isCurrentUserAdmin());
        result.put("securityContextPresent",context!=null);result.put("principalPresent",principalPresent);
        try {
            String login=nativeLogin(context);
            result.put("identityResolved",login!=null);result.put("nativeLogin",login==null?"":login);
            result.put("identitySource","ExpressionService:$USER$");
        } catch(RuntimeException e) {
            result.put("identityResolved",false);result.put("nativeLogin","");result.put("identitySource","unavailable");
        }
        return result;
    }
    /** Native direct-start readback. The endpoint only reads the complete
     * candidate record set under the caller's current native access. */
    @GET @Path("/direct-meeting-state/{profile}/{meeting}") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser) @RxInstanceTransactional(readOnly=true)
    public Response directState(@Context SecurityContext context,@PathParam("profile") String profile,@PathParam("meeting") String meeting){
        // Return JAX-RS responses directly: Helix wraps thrown HTTP exceptions
        // as ARERR 8790 / HTTP 500 in this runtime. No change to native RLS.
        final String login;
        try { login=nativeLogin(context); }
        catch(RuntimeException e) { return Response.status(503).build(); }
        if(login==null)return Response.status(403).build();
        if(meeting==null||!meeting.matches("HSQA-[a-f0-9]{32}"))return Response.status(404).build();
        try { MeetingMachine.key(profile); }
        catch(MeetingMachine.Rejected e) { return Response.status(404).build(); }
        try{
            var store=new PilotStore();
            var access=new MembershipReader(store).meetingAccess(login,profile);
            if(access.isEmpty())return Response.status(404).build();
            var identity=new DirectMeetingState.Identity(access.get().team(),profile,meeting);
            var snapshot=new DirectMeetingReader(store,true).load(login,identity);
            if(snapshot.isEmpty())return Response.status(404).build();
            var state=snapshot.get();
            return Response.ok(Map.of("persisted",true,"eventReplay",false,"profile",profile,"meeting",meeting,"status",state.header().ended()!=null?"Ended":"Running","participants",state.participants().size(),"questions",state.questions().size(),"version",state.header().version())).build();
        }catch(MeetingMachine.Rejected|MeetingMachine.Conflict ex){return Response.status(409).build();}
        catch(RuntimeException ex){java.util.logging.Logger.getLogger(AccessResource.class.getName()).warning("HS_DIRECT_START phase=snapshot-failed type="+ex.getClass().getSimpleName());return Response.status(503).build();}
    }
    static String probe(String k){if(k==null||!k.matches("RLS-[a-f0-9]{32}"))throw new WebApplicationException(400);return k;}
    @GET @Path("/membership/{profile}") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> membership(@Context SecurityContext context,@PathParam("profile") String profile){
        String login=actor(context);
        Optional<MembershipReader.MeetingAccess> access;
        try{access=new MembershipReader(new PilotStore()).meetingAccess(login,profile);}
        catch(RuntimeException e){throw new WebApplicationException(503);}
        String note="Current native membership only; not a direct API/RLS guarantee";
        if(access.isEmpty())return Map.of("member",false,"note",note);
        var current=access.get();
        return Map.of("member",true,"note",note,"team",current.team(),
                "teamRevision",current.teamRevision(),"profileRevision",current.profileRevision());
    }
    /** Testable read-only integration of the direct state model. A denial is not
     * an indication that any particular private profile exists. No record is created. */
    @GET @Path("/direct-meeting-preview/{profile}") @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser) @RxInstanceTransactional(readOnly=true)
    public Map<String,Object> directMeetingPreview(@Context SecurityContext context,@PathParam("profile") String profile){
        String login=actor(context);
        try { MeetingMachine.key(profile); } catch(MeetingMachine.Rejected e) { throw new WebApplicationException(400); }
        Optional<Map<String,Object>> result;
        try { result=new DirectMeetingPreview(new PilotStore()).preview(login,profile); }
        catch(MeetingMachine.Conflict e){throw new WebApplicationException(409);}
        catch(RuntimeException e){throw new WebApplicationException(503);}
        if(result.isEmpty())throw new WebApplicationException(404);
        return result.get();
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
    public Response read(@Context SecurityContext context,@PathParam("key") String k){
        probe(k);var rows=new PilotStore().queryName(RECORD,eq(KEY,k),2,0,ID,true);
        if(rows.size()!=1||!k.equals(field(rows.get(0),KEY))||!"RLS_PROBE".equals(field(rows.get(0),CAT)))return Response.status(404).build();
        return Response.ok(Map.of("key",k,"id",rows.get(0).getId())).build();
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
    /** Test transport ONLY: never sets or removes ACLs. Native record-event Rules do that.
     * Restricted to synthetic records and administrators; no production writes. */
    private static final String WORKFLOW_CATEGORY="NATIVE_RULE_PROBE";
    private static String workflowReader(Map<String,Object> body){
        if(body==null||!body.keySet().equals(Set.of("reader","enabled"))||!(body.get("reader") instanceof String login)||login.isBlank()||login.length()>150||login.chars().anyMatch(c->c<32)||!(body.get("enabled") instanceof Boolean))throw new WebApplicationException(400);
        var user=ServiceLocator.getUserService().getUser(login);if(user==null||!login.equals(user.getLoginName()))throw new WebApplicationException(400);
        return login;
    }
    private static List<com.bmc.arsys.rx.services.record.domain.RecordInstance> workflowRows(String k){
        probe(k);var rows=new PilotStore().queryName(RECORD,eq(KEY,k),2,0,ID,true);
        if(rows.size()>1||rows.stream().anyMatch(row->!k.equals(field(row,KEY))||!WORKFLOW_CATEGORY.equals(field(row,CAT))))throw new WebApplicationException(409);
        return rows;
    }
    @POST @Path("/workflow-probe/{key}") @Consumes(MediaType.APPLICATION_JSON) @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> createWorkflowProbe(@PathParam("key") String k,Map<String,Object> body){
        admin();String login=workflowReader(body);if(!Boolean.TRUE.equals(body.get("enabled")))throw new WebApplicationException(400);
        if(!workflowRows(k).isEmpty())throw new WebApplicationException(409);
        var service=ServiceLocator.getRecordService();var row=service.buildRecordInstance(RECORD);
        put(row,KEY,k,NAME,login,CAT,WORKFLOW_CATEGORY,SCOPE,k,REV,k,VERSION,1,ENABLED,"Y",8,"Synthetic native Rule test only");
        // No permitted-user/group/role setters. The ON_CREATE Rule must grant access.
        service.createRecordInstance(row);
        var saved=workflowRows(k);if(saved.size()!=1)throw new IllegalStateException("Workflow probe readback missing");
        return Map.of("id",saved.get(0).getId(),"key",k,"record",RECORD);
    }
    @PUT @Path("/workflow-probe/{key}") @Consumes(MediaType.APPLICATION_JSON) @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public Map<String,Object> updateWorkflowProbe(@PathParam("key") String k,Map<String,Object> body){
        admin();String login=workflowReader(body);var rows=workflowRows(k);if(rows.size()!=1)throw new WebApplicationException(404);
        var row=rows.get(0);put(row,NAME,login,ENABLED,Boolean.TRUE.equals(body.get("enabled"))?"Y":"N");
        // Preserve the retrieved record; update business fields only. ON_UPDATE Rule owns ACLs.
        ServiceLocator.getRecordService().updateRecordInstance(row);
        var saved=workflowRows(k);if(saved.size()!=1||!row.getId().equals(saved.get(0).getId()))throw new IllegalStateException("Workflow probe readback missing");
        return Map.of("id",row.getId(),"key",k);
    }
    @DELETE @Path("/workflow-probe/{key}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=false,rollbackFor=Exception.class)
    public void cleanupWorkflowProbe(@PathParam("key") String k){
        admin();var rows=workflowRows(k);if(rows.isEmpty())return;
        ServiceLocator.getRecordService().deleteRecordInstance(RECORD,rows.get(0).getId());
    }
}
