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
    private final NativeMeetingEventWriter writer;

    NativeMeetingCommands(PilotStore store) {
        this.store = store;
        writer = new NativeMeetingEventWriter();
    }

    record Request(String id, String profile, String actor, String meeting, String type, String base,
                   MembershipReader.MeetingAccess expected) {
        Request {
            key(id);
            key(profile);
            text(actor, 150, true);
            key(meeting);
        }
    }

    record StartSnapshot(MeetingEventRows.Settings settings, List<MeetingEventRows.Participant> attendees,
                         List<String> questions) {
        StartSnapshot {
            attendees = List.copyOf(attendees);
            questions = List.copyOf(questions);
        }
    }

    String start(Request request, List<NativeMeetingStartSnapshot.Selection> attendance) {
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
        writer.append(MeetingEventRows.start(event, snapshot.settings(), snapshot.attendees(), snapshot.questions()),
                request.expected());
        return event.id();
    }

    String applyControl(Request request, Map<String,Object> input) {
        if ("start".equals(request.type())) throw new Rejected("Start snapshot is required");
        var history = current(request);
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
        writer.append(MeetingEventRows.action(event, values), request.expected());
        return event.id();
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
