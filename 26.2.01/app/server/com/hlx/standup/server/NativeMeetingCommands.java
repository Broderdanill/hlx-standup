package com.hlx.standup.server;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static com.hlx.standup.server.MeetingMachine.*;

/** Applies a verified command to the native stream. The queue must pass the
 * authenticated submitter and revisions and construct the start snapshot
 * from trusted configuration and the selected attendance. */
final class NativeMeetingCommands {
    private static final Set<String> HISTORICAL = Set.of("resolve");

    private final PilotStore store;

    NativeMeetingCommands(PilotStore store) {
        this.store = store;
    }

    record Request(String id, String profile, String actor, String meeting, String type, String base,
                   MembershipReader.MeetingAccess expected) {
        Request {
            key(id);
            key(profile);
            text(actor, 150, true);
            key(meeting);
            if(meeting.startsWith("STATE-")) throw new Rejected("Reserved meeting key namespace");
        }
    }

    record StartSnapshot(MeetingEventRows.Settings settings, List<MeetingEventRows.Participant> attendees,
                         List<String> questions) {
        StartSnapshot {
            attendees = List.copyOf(attendees);
            questions = List.copyOf(questions);
        }
    }

    /** Rule admission under the authenticated caller; no record writes.
     * Execution repeats validation against the committed state. */
    void validateAdmission(Request request, Map<String,Object> input) {
        var history = current(request);
        if ("start".equals(request.type())) {
            history.startPredecessor();
            // Attendance syntax is checked by the intake service; full snapshot is
            // resolved by the processor under its existing protected context.
            return;
        }
        prepareControl(request, input, history);
    }

    MeetingEventRows.Batch planStart(Request request, List<NativeMeetingStartSnapshot.Selection> attendance) {
        if (!"start".equals(request.type())) throw new Rejected("Invalid start command");
        var history = current(request);
        var event = row(request, history.startPredecessor());
        var snapshot = new NativeMeetingStartSnapshot(store).load(request, attendance);
        var members = new ArrayList<Map<String,Object>>();
        for (var member : snapshot.attendees()) {
            members.add(Map.of("id", member.id(), "name", member.name(), "login", member.login() == null ? "" : member.login()));
        }
        var values = Map.<String,Object>of("name", snapshot.settings().meetingName(), "members", members,
                "questions", snapshot.questions(), "reorder", snapshot.settings().reorder());
        history.admit(admission(event, values));
        return stage(MeetingEventRows.start(event, snapshot.settings(), snapshot.attendees(), snapshot.questions()), request);
    }

    MeetingEventRows.Batch planControl(Request request, Map<String,Object> input) {
        if ("start".equals(request.type())) throw new Rejected("Start snapshot is required");
        var history = current(request);
        var values = prepareControl(request, input, history);
        var event = row(request, request.base());
        return stage(MeetingEventRows.action(event, values), request);
    }

    /** A competing command can share the same unique Event claim, but must never
     * share child revisions. Only the winning header references its own children. */
    private static MeetingEventRows.Batch stage(MeetingEventRows.Batch batch, Request request) {
        var event = new LinkedHashMap<>(batch.event().fields());
        event.put(PilotStore.REV, request.id());
        var children = new ArrayList<MeetingEventRows.Row>();
        for (var child : batch.children()) {
            var fields = new LinkedHashMap<>(child.fields());
            fields.put(PilotStore.REV, request.id());
            fields.put(2, request.actor());
            fields.put(PilotStore.KEY, java.util.UUID.nameUUIDFromBytes((request.id()+":"+child.definition()+":"+fields.get(PilotStore.POS)).getBytes(java.nio.charset.StandardCharsets.UTF_8)).toString());
            children.add(new MeetingEventRows.Row(child.definition(), fields));
        }
        return new MeetingEventRows.Batch(new MeetingEventRows.Row(batch.event().definition(), event), children);
    }

    private Map<String,Object> prepareControl(Request request, Map<String,Object> input, NativeMeetingHistory history) {
        if (Set.of("pause", "resume").contains(request.type())) throw new Rejected("Meeting pause is not supported");
        var target = history.target(request.meeting());
        if (target.state().ended() != null && !HISTORICAL.contains(request.type())) {
            throw new Conflict("Meeting has ended");
        }
        var event = row(request, request.base());
        var values = new LinkedHashMap<>(input);
        // Speaker display name can be derived from the admitted native queue.
        if ("topic".equals(request.type())) values.remove("speaker");
        history.admit(admission(event, values));
        if ("topic".equals(request.type())) {
            var id = values.get("speakerId");
            var name = target.state().speakers().stream().filter(member -> member.id().equals(id))
                    .map(Speaker::name).findFirst().orElse("");
            values.put("speaker", name);
        }
        if ("add".equals(request.type())) {
            var member = (Map<?,?>) values.get("member");
            values.put("member", new MeetingEventRows.Participant((String) member.get("id"),
                    (String) member.get("name"), (String) member.get("login")));
        }
        return values;
    }

    private NativeMeetingHistory current(Request request) {
        var access = new MembershipReader(store).meetingAccess(request.actor(), request.profile());
        if (access.isEmpty() || !access.get().equals(request.expected())) {
            throw new Conflict("Meeting membership or configuration changed");
        }
        return new NativeMeetingEventReader(store).history(access.get().team(), request.profile());
    }

    private static MeetingEventRows.Event row(Request request, String base) {
        return new MeetingEventRows.Event(request.id(), request.profile(), request.expected().team(),
                request.meeting(), request.actor(), request.type(), base);
    }

    private static NativeMeetingHistory.Event admission(MeetingEventRows.Event event, Map<String,Object> input) {
        return new NativeMeetingHistory.Event(event.id(), event.meeting(), event.actor(), event.type(),
                event.base(), input, System.currentTimeMillis());
    }
}
