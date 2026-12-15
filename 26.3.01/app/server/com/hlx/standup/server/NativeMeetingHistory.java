package com.hlx.standup.server;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static com.hlx.standup.server.MeetingMachine.*;

/** Interprets native meeting events for server-side admission. The calling
 * record reader must supply a complete stream in native Display ID order. */
final class NativeMeetingHistory {
    private static final String ENGINE_SCOPE = "PILOT-native-events";
    private static final Set<String> INDEPENDENT = Set.of("topic", "speakerHelp", "resolve");

    record Event(String id, String meeting, String actor, String type, String base,
                 Map<String,Object> payload, long createdAt) {
        Event {
            key(id);
            key(meeting);
            text(actor, 150, true);
            payload = Map.copyOf(payload);
        }
    }

    record Meeting(State state, String controlRevision) {}

    private final Map<String,Meeting> meetings = new HashMap<>();
    private final Set<String> accepted = new HashSet<>();
    private String open = "";
    private String latestEnd = "";

    NativeMeetingHistory(List<Event> events) {
        for (Event event : events) {
            if (accepted.contains(event.id())) continue;
            try {
                accept(event);
            } catch (Rejected | Conflict ignored) {
                // Older clients could persist actions that their own projection
                // ignored because a different request won the same revision.
            }
        }
    }

    boolean acceptedEvent(String eventId) { return accepted.contains(eventId); }

    String startPredecessor() {
        if (!open.isEmpty()) throw new Conflict("Meeting already open");
        return latestEnd;
    }

    Meeting target(String meeting) {
        var current = meetings.get(meeting);
        if (current == null) throw new Rejected("Unknown native meeting");
        return current;
    }

    /** Verify a command against the current projection without committing it. */
    State admit(Event event) {
        if (accepted.contains(event.id())) throw new Conflict("Event was already accepted");
        boolean starting = "start".equals(event.type());
        if (starting) {
            if (!open.isEmpty() || meetings.containsKey(event.meeting())) throw new Conflict("Meeting already open");
            return engine(null, event);
        }
        var meeting = target(event.meeting());
        if (!INDEPENDENT.contains(event.type()) && !meeting.controlRevision().equals(event.base())) {
            throw new Conflict("Stale meeting revision");
        }
        return engine(meeting.state(), event);
    }

    private void accept(Event event) {
        State state = admit(event);
        boolean independent = INDEPENDENT.contains(event.type());
        String control = independent ? target(event.meeting()).controlRevision() : event.id();
        meetings.put(event.meeting(), new Meeting(state, control));
        accepted.add(event.id());
        if ("start".equals(event.type())) open = event.meeting();
        if ("end".equals(event.type())) {
            open = "";
            latestEnd = event.id();
        }
    }

    private State engine(State prior, Event event) {
        long time = event.createdAt();
        if (prior != null) {
            // Existing client projection clamps control times when multiple
            // server events have the same timestamp or clocks move backwards.
            time = Math.max(time, prior.started());
            for (Long previous : new Long[]{prior.activeSince(), prior.readyAt(), prior.ended()}) {
                if (previous != null) time = Math.max(time, previous);
            }
        }
        return apply(prior, ENGINE_SCOPE, event.actor(), event.id(), prior == null ? 0 : prior.version(),
                event.type(), event.payload(), time);
    }
}
