package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.action.domain.Action;
import com.bmc.arsys.rx.services.action.domain.ActionParameter;
import com.bmc.arsys.rx.services.common.Service;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.logging.Logger;

import static com.hlx.standup.server.MeetingMachine.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.ACL;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.TEAM;

/** Native command intake and read-only workflow planning. The requester can submit a command
 * record, while only native workflow can stamp admission and publish events. */
public class MeetingCommandService implements Service {
    static final String RECORD = "com.hlx.standup:Helix Standup Meeting Command";
    static final int STATUS = 536871018, PROFILE_REVISION = 536871055, TEAM_REVISION = 536871058;
    private static final Set<String> TYPES = Set.of("start", "next", "previous", "skip",
            "takeover", "transfer", "end", "reorder", "absent", "return", "add", "topic", "speakerHelp", "resolve");
    private static final Logger LOG = Logger.getLogger(MeetingCommandService.class.getName());
    private static final ObjectMapper JSON = new ObjectMapper(JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION).build());

    @Action(name = "Validate Standup Meeting Command")
    @AccessControlledMethod(authorization = AuthorizationLevel.ValidUser)
    public String validate(@ActionParameter(name = "Command") RecordInstance row) {
        LOG.info("HS_MEETING_COMMAND_VALIDATE phase=entered");
        var request = request(row);
        String actor = AccessResource.nativeLogin(null);
        if (!request.actor().equals(actor) || !field(row, ACL).isEmpty()) {
            throw new Rejected("Invalid meeting command identity");
        }
        var access = new MembershipReader(new PilotStore()).meetingAccess(actor, request.profile());
        if (access.isEmpty() || !access.get().equals(request.expected())) {
            throw new Rejected("Meeting membership or configuration changed");
        }
        var values = payload(row);
        if ("start".equals(request.type())) selection(values);
        // Reject stale or unauthorized commands during native ON_CREATE, before
        // admission is stamped. The planner rechecks everything.
        new NativeMeetingCommands(new PilotStore()).validateAdmission(request, values);
        LOG.info("HS_MEETING_COMMAND_VALIDATE phase=accepted");
        return actor;
    }

    /** Current User step: read only the caller's own native receipt. The admission
     * stamp remains administrator-only and is checked by the native rule.
     * This action performs no writes and returns only the verified record ID. */
    @Action(name = "Verify Own Standup Meeting Command")
    @AccessControlledMethod(authorization = AuthorizationLevel.ValidUser)
    public String verifyOwnAdmitted(@ActionParameter(name = "Command ID") String recordId) {
        var saved = ownPending(recordId);
        var request = request(saved);
        var values = payload(saved);
        if ("start".equals(request.type())) selection(values);
        new NativeMeetingCommands(new PilotStore()).validateAdmission(request, values);
        LOG.info("HS_MEETING_COMMAND_PROCESS phase=owner-verified");
        return saved.getId();
    }

    private static RecordInstance ownPending(String recordId) { return ownPending(recordId, 15000L); }

    private static RecordInstance ownPending(String recordId, long maxAge) {
        String id = key(recordId);
        var saved = ServiceLocator.getRecordService().getRecordInstance(RECORD, id);
        if (saved == null || !RECORD.equals(saved.getRecordDefinitionName()) || !id.equals(saved.getId())) {
            throw new Rejected("Meeting command unavailable");
        }
        var request = request(saved);
        String actor = AccessResource.nativeLogin(null);
        if (!request.actor().equals(actor)) throw new Rejected("Meeting command unavailable");
        long now = System.currentTimeMillis();
        long created = NativeMeetingEventReader.timestamp(field(saved, 3));
        if (created <= 0 || created > now + 5000L || now - created > maxAge) {
            throw new Rejected("Meeting command expired");
        }
        return saved;
    }

    /** Plan only: no elevated Java action, no record writes. Fixed native tasks consume this plan. */
    @Action(name = "Plan Native Standup Meeting Command")
    @AccessControlledMethod(authorization = AuthorizationLevel.ValidUser)
    public NativeMeetingWorkflowPlan planNative(@ActionParameter(name = "Command ID") String recordId) {
        var saved = ownPending(recordId);
        var request = request(saved);
        var values = payload(saved);
        var commands = new NativeMeetingCommands(new PilotStore());
        var batch = "start".equals(request.type()) ? commands.planStart(request, selection(values)) : commands.planControl(request, values);
        return new NativeMeetingWorkflowPlan(batch);
    }

    /** Decode a transient plan row. This action has no record access or write capability. */
    @Action(name = "Read Native Standup Plan Row")
    @AccessControlledMethod(authorization = AuthorizationLevel.ValidUser)
    public NativeMeetingWorkflowPlan.Cells readPlanRow(@ActionParameter(name = "Plan Row") String encoded) {
        return NativeMeetingWorkflowPlan.decode(encoded);
    }

    /** Verify that the native publication is visible and was admitted by the same state machine.
     * Only the subsequent native Update Record activity writes the receipt. */
    @Action(name = "Confirm Native Standup Publication")
    @AccessControlledMethod(authorization = AuthorizationLevel.ValidUser)
    public String confirmNative(@ActionParameter(name = "Command ID") String recordId,
                                @ActionParameter(name = "Event Key") String eventKey) {
        var saved = ownPending(recordId);
        var request = request(saved);
        var store = new PilotStore();
        var access = new MembershipReader(store).meetingAccess(request.actor(), request.profile());
        if (access.isEmpty() || !access.get().equals(request.expected())) throw new Rejected("Meeting membership or configuration changed");
        var rows = store.queryName(RlsResource.NS + "Event", eq(KEY, key(eventKey)), 2, 0, ID, true);
        if (rows.size() != 1) throw new Rejected("Native publication not visible");
        var row = rows.get(0);
        if (!request.id().equals(field(row, REV)) || !request.actor().equals(field(row, 2)) || !request.actor().equals(field(row, 536871020))
                || !request.profile().equals(field(row, PROFILE)) || !request.expected().team().equals(field(row, TEAM))
                || !request.meeting().equals(field(row, MEETING)) || !request.type().equals(field(row, TYPE))) {
            throw new Rejected("Native publication does not match the admitted command");
        }
        if (!new NativeMeetingEventReader(store).history(request.expected().team(), request.profile()).acceptedEvent(eventKey))
            throw new Rejected("Native publication was not accepted");
        return "ok-" + eventKey;
    }

    private static final String PUBLICATION_DESCRIPTION = "Native meeting publication";
    private static final String EVENT = RlsResource.NS + "Event";
    private static final List<String> CHILDREN = List.of("Meeting Participant", "Meeting Question", "Meeting Inactive Member", "Meeting Reorder Item");
    // These are the only fields the native publication Rule can derive. The ordinary
    // submit surface is only actor, marker, command key (or scope and position).
    private static final Set<Integer> EVENT_FIELDS = Set.of(8, KEY, NAME, CAT, SCOPE, VERSION, ENABLED, REV, C1, C2, C3,
            536871004, 536871005, 536871006, 536871007, 536871008, 536871009, 536871010, 536871011, 536871012, 536871013,
            TEAM, PROFILE, MEETING, 536871020, TYPE, BASE, TITLE, 536871024, 536871025, SID, TEXT, KIND, 536871029, QUICK,
            PEOPLE, 536871032, 536871033, DONE, 536871035, 536871036, MID, MNAME, MLOGIN, ACL);
    private static Set<Integer> publicationFields(String kind) {
        if (EVENT.equals(kind)) return EVENT_FIELDS;
        var fields = new java.util.HashSet<>(Set.of(8, KEY, NAME, CAT, SCOPE, VERSION, ENABLED, REV, PROFILE, MEETING, POS, ACL));
        if ((RlsResource.NS+"Meeting Question").equals(kind)) fields.add(QUESTION);
        else if ((RlsResource.NS+"Meeting Participant").equals(kind)) fields.addAll(Set.of(MID,MNAME,MLOGIN));
        else fields.add(MID);
        return fields;
    }
    private static RecordInstance ownCommandKey(PilotStore store, String commandKey) {
        var rows=store.queryName(RECORD, eq(KEY,key(commandKey)), 2,0,ID,true);
        if(rows.size()!=1 || !commandKey.equals(field(rows.get(0),KEY))) throw new Rejected("Meeting command unavailable");
        return ownPending(rows.get(0).getId(),120000L);
    }
    private static MeetingEventRows.Batch batch(PilotStore store, NativeMeetingCommands.Request request, RecordInstance saved) {
        var values=payload(saved);var commands=new NativeMeetingCommands(store);
        return "start".equals(request.type()) ? commands.planStart(request,selection(values)) : commands.planControl(request,values);
    }
    /** Only opaque positions cross the process boundary; the ON_CREATE rules independently
     * derive every row from a persisted admitted command in the caller's own context. */
    public static final class PublicationPlan {
        private final String actor; private final List<String> participants,questions,inactive,reorder;
        PublicationPlan(String actor,MeetingEventRows.Batch batch){
            this.actor=actor;participants=positions(batch,"Meeting Participant");questions=positions(batch,"Meeting Question");
            inactive=positions(batch,"Meeting Inactive Member");reorder=positions(batch,"Meeting Reorder Item");
        }
        private static List<String> positions(MeetingEventRows.Batch batch,String kind){return batch.children().stream().filter(r->r.definition().equals(RlsResource.NS+kind)).map(r->r.fields().get(POS)).toList();}
        public String getActor(){return actor;}
        public List<String> getParticipants(){return participants;}
        public List<String> getQuestions(){return questions;}
        public List<String> getInactive(){return inactive;}
        public List<String> getReorder(){return reorder;}
    }
    @Action(name="Plan Own Meeting Publication")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public PublicationPlan planPublication(@ActionParameter(name="Command Key") String commandKey){
        var store=new PilotStore();var saved=ownCommandKey(store,commandKey);var request=request(saved);
        return new PublicationPlan(request.actor(),batch(store,request,saved));
    }
    /** Native ON_CREATE computes protected fields. This action never writes a record.
     * Admin maintenance/diagnostic rows are allowed only after a native admin check. */
    @Action(name="Prepare Own Meeting Publication Row")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public NativeMeetingWorkflowPlan.Cells preparePublication(@ActionParameter(name="Publication Record") RecordInstance row){
        if(row==null)throw new Rejected("Missing publication record");
        String kind=row.getRecordDefinitionName();boolean header=EVENT.equals(kind);
        if(!header && CHILDREN.stream().noneMatch(k->kind.equals(RlsResource.NS+k)))throw new Rejected("Invalid publication record");
        if(!PUBLICATION_DESCRIPTION.equals(field(row,8))){
            AccessResource.admin();
            var original=new java.util.HashMap<Integer,String>();
            for(int f:publicationFields(kind)){String value=field(row,f);if(!value.isEmpty())original.put(f,value);}
            return new NativeMeetingWorkflowPlan.Cells(original);
        }
        String actor=text(AccessResource.nativeLogin(null),150,true);
        if(!actor.equals(field(row,2))||!field(row,ACL).isEmpty())throw new Rejected("Invalid publication identity");
        var store=new PilotStore();var saved=ownCommandKey(store,field(row,header?KEY:SCOPE));var request=request(saved);
        var plan=batch(store,request,saved);
        var members=new MembershipReader(store).teamReaders(request.expected().team());
        if(!members.readers().contains(actor)||!members.teamRevision().equals(request.expected().teamRevision())||!request.expected().profileRevision().equals(members.profileRevisions().get(request.profile())))throw new Conflict("Meeting membership changed");
        if(members.readers().size()>200)throw new Rejected("Too many readers");
        var folded=new java.util.HashSet<String>();
        for(String login:members.readers())if(login.isBlank()||!login.equals(login.strip())||login.length()>150||login.contains(",")||login.chars().anyMatch(c->c<32)||!folded.add(login.toLowerCase(java.util.Locale.ROOT)))throw new Rejected("Invalid team reader");
        MeetingEventRows.Row derived;
        if(header){
            // Publish only after every expected child of THIS command revision exists
            // and matches exactly. Rival staged revisions cannot contaminate the header.
            verifyChildren(store,plan,request.id());derived=plan.event();
        }else{
            int position;try{position=Integer.parseInt(field(row,POS));}catch(NumberFormatException e){throw new Rejected("Invalid publication position");}
            var matching=plan.children().stream().filter(r->kind.equals(r.definition())&&Integer.toString(position).equals(r.fields().get(POS))).toList();
            if(matching.size()!=1)throw new Rejected("Invalid publication position or record kind");derived=matching.get(0);
        }
        var result=new java.util.HashMap<>(derived.fields());result.put(ACL,String.join(",",new java.util.TreeSet<>(members.readers())));
        return new NativeMeetingWorkflowPlan.Cells(result);
    }
    private static void verifyChildren(PilotStore store,MeetingEventRows.Batch plan,String revision){
        String eventKey=plan.event().fields().get(KEY);
        for(String kind:CHILDREN){
            String name=RlsResource.NS+kind;
            var expected=plan.children().stream().filter(r->name.equals(r.definition())).toList();
            var actual=store.queryName(name,eq(SCOPE,eventKey)+" AND "+eq(REV,revision),expected.size()+1,0,POS,true);
            if(actual.size()!=expected.size())throw new Conflict("Incomplete publication children");
            for(int i=0;i<actual.size();i++)for(var f:expected.get(i).fields().entrySet())
                if(!f.getValue().equals(field(actual.get(i),f.getKey())))throw new Conflict("Publication child differs from current admitted plan");
        }
    }

    private static NativeMeetingCommands.Request request(RecordInstance row) {
        if (row == null || !RECORD.equals(row.getRecordDefinitionName())
                || !"COMMAND".equals(field(row, CAT)) || !"pending".equals(field(row, STATUS))
                || !"Y".equals(field(row, ENABLED)) || !"1".equals(field(row, VERSION))
                || !"Meeting command".equals(field(row, NAME)) || !"Meeting command".equals(field(row, 8))
                || !TYPES.contains(field(row, TYPE))) {
            throw new Rejected("Invalid native meeting command");
        }
        String id = key(field(row, KEY)), profile = key(field(row, PROFILE));
        if (!id.equals(field(row, REV)) || !profile.equals(field(row, SCOPE))) {
            throw new Rejected("Invalid meeting command scope");
        }
        String base = field(row, BASE);
        if (!base.isEmpty()) key(base);
        var expected = new MembershipReader.MeetingAccess(key(field(row, TEAM)),
                key(field(row, TEAM_REVISION)), key(field(row, PROFILE_REVISION)));
        return new NativeMeetingCommands.Request(id, profile, text(field(row, 2), 150, true),
                field(row, MEETING), field(row, TYPE), base, expected);
    }

    static final int LIST_PAYLOAD = 536871091;
    private static final int PREVIOUS_ID = 536871032, PREVIOUS_TEXT = 536871033,
            TARGET_ID = 536871035, TARGET_ACTOR = 536871036;
    private static final Set<Integer> ARGUMENT_FIELDS = Set.of(TEXT, LIST_PAYLOAD, SID, KIND, QUICK, PEOPLE,
            PREVIOUS_ID, PREVIOUS_TEXT, DONE, TARGET_ID, TARGET_ACTOR, MID, MNAME, MLOGIN);

    /** Native fields, rather than a client-created event DTO, are the command input.
     * Reject extra fields so an action cannot carry unrelated hidden arguments. */
    static Map<String,Object> payload(RecordInstance row) {
        String type = field(row, TYPE);
        Set<Integer> allowed = switch (type) {
            case "start", "reorder" -> Set.of(LIST_PAYLOAD);
            case "next", "previous", "skip", "takeover", "end" -> Set.of();
            case "absent", "return" -> Set.of(TARGET_ID);
            case "transfer" -> Set.of(TARGET_ACTOR);
            case "resolve" -> Set.of(TARGET_ID, DONE);
            case "add" -> Set.of(MID, MNAME, MLOGIN);
            case "topic" -> Set.of(KIND, TEXT, SID, PEOPLE, QUICK);
            case "speakerHelp" -> Set.of(SID, PREVIOUS_ID, PREVIOUS_TEXT, TEXT);
            default -> throw new Rejected("Unknown meeting command");
        };
        for (int id : ARGUMENT_FIELDS) {
            if (!allowed.contains(id) && !field(row, id).isEmpty()) throw new Rejected("Unexpected native command argument");
        }
        return switch (type) {
            case "start", "reorder" -> listPayload(row);
            case "absent", "return" -> Map.of("id", key(field(row, TARGET_ID)));
            case "transfer" -> Map.of("actor", text(field(row, TARGET_ACTOR),150,true));
            case "resolve" -> Map.of("id",key(field(row,TARGET_ID)),"done",commandFlag(row,DONE));
            case "add" -> Map.of("member",Map.of("id",key(field(row,MID)),"name",text(field(row,MNAME),150,true),"login",field(row,MLOGIN)));
            case "topic" -> Map.of("kind",field(row,KIND),"text",field(row,TEXT),"speakerId",field(row,SID),"people",field(row,PEOPLE),"quick",commandFlag(row,QUICK));
            case "speakerHelp" -> Map.of("speakerId",field(row,SID),"previousId",field(row,PREVIOUS_ID),"previousText",field(row,PREVIOUS_TEXT),"text",field(row,TEXT));
            default -> Map.of();
        };
    }
    private static boolean commandFlag(RecordInstance row,int id) {
        return switch (field(row,id)) {
            case "1", "true" -> true;
            case "0", "false" -> false;
            default -> throw new Rejected("Invalid native command flag");
        };
    }
    private static Map<String,Object> listPayload(RecordInstance row) {
        try {
            String input = field(row, LIST_PAYLOAD);
            if (input.isBlank() || input.length() > 32767) throw new Rejected("Invalid command payload size");
            var value = JSON.readValue(input, new TypeReference<Map<String,Object>>() {});
            if (value == null || !value.keySet().equals(Set.of("start".equals(field(row,TYPE))?"attendance":"ids")) || value.containsValue(null)) throw new Rejected("Invalid command list payload");
            return value;
        } catch (IOException error) {
            throw new Rejected("Invalid command payload");
        }
    }

    private static List<NativeMeetingStartSnapshot.Selection> selection(Map<String,Object> payload) {
        if (!payload.keySet().equals(Set.of("attendance")) || !(payload.get("attendance") instanceof List<?> rows)
                || rows.isEmpty() || rows.size() > 100) throw new Rejected("Invalid start attendance");
        var result = new ArrayList<NativeMeetingStartSnapshot.Selection>();
        for (Object value : rows) {
            if (!(value instanceof Map<?,?> fields) || !Set.of("id", "guestName", "guestLogin").containsAll(fields.keySet())) {
                throw new Rejected("Invalid attendance selection");
            }
            result.add(new NativeMeetingStartSnapshot.Selection(key(fields.get("id")),
                    optional(fields, "guestName"), optional(fields, "guestLogin")));
        }
        return result;
    }

    private static String optional(Map<?,?> values, String field) {
        return values.containsKey(field) ? text(values.get(field), 150, true) : null;
    }

}
