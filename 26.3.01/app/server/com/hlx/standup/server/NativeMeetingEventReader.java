package com.hlx.standup.server;

import com.bmc.arsys.rx.services.record.domain.RecordInstance;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.TEAM;

/** Reads the same typed event and child records as the dashboard. */
final class NativeMeetingEventReader {
    private static final String NS = "com.hlx.standup:Helix Standup ";
    private static final int DISPLAY_ID = 1, CREATED_BY = 2, CREATED_AT = 3, ACTOR = 536871020;
    private static final int PREVIOUS_ID = 536871032, PREVIOUS_TEXT = 536871033,
            TARGET_ID = 536871035, TARGET_ACTOR = 536871036;

    private final PilotStore store;

    NativeMeetingEventReader(PilotStore store) {
        this.store = store;
    }

    NativeMeetingHistory history(String team, String profile) {
        var events = new ArrayList<NativeMeetingHistory.Event>();
        Set<String> seen = new HashSet<>();
        String previousDisplay = "";
        String qualifier = eq(SCOPE, profile) + " AND " + eq(CAT, "EVENT") + " AND " + eq(ENABLED, "Y");
        for (int offset = 0;; offset += 100) {
            var rows = store.queryName(NS + "Event", qualifier, 100, offset, DISPLAY_ID, true);
            for (var row : rows) {
                String display = field(row, DISPLAY_ID);
                if (!display.matches("[0-9]{15}") || display.compareTo(previousDisplay) <= 0
                        || !seen.add(field(row, KEY))) {
                    throw new IllegalStateException("Native meeting event order is invalid");
                }
                previousDisplay = display;
                events.add(read(row, team, profile));
            }
            if (rows.size() < 100) return new NativeMeetingHistory(events);
        }
    }

    private NativeMeetingHistory.Event read(RecordInstance row, String team, String profile) {
        if (!"EVENT".equals(field(row, CAT)) || !"Y".equals(field(row, ENABLED))
                || !profile.equals(field(row, SCOPE)) || !link(row, PROFILE, profile)
                || !link(row, TEAM, team) || !field(row, CREATED_BY).equals(field(row, ACTOR))) {
            throw new IllegalStateException("Native meeting event links or actor are invalid");
        }
        var values = new LinkedHashMap<String,Object>();
        String type = field(row, TYPE), meeting = field(row, MEETING);
        switch (type) {
            case "start" -> {
                values.put("name", field(row, TITLE));
                values.put("reorder", flag(row, REORDER));
                values.put("members", children(row, "Meeting Participant", C1, profile, meeting, 100)
                        .stream().map(NativeMeetingEventReader::member).toList());
                values.put("questions", children(row, "Meeting Question", C2, profile, meeting, 15)
                        .stream().map(child -> field(child, QUESTION)).toList());
                // Inactive IDs do not affect replay, but their native links still
                // have to match to qualify the start as fully published.
                children(row, "Meeting Inactive Member", C3, profile, meeting, 100);
            }
            case "reorder" -> values.put("ids", children(row, "Meeting Reorder Item", C1, profile, meeting, 100)
                    .stream().map(child -> field(child, MID)).toList());
            case "add" -> values.put("member", member(row));
            case "topic" -> {
                values.put("kind", field(row, KIND));
                values.put("text", field(row, TEXT));
                values.put("speakerId", field(row, SID));
                values.put("people", field(row, PEOPLE));
                values.put("quick", flag(row, QUICK));
            }
            case "speakerHelp" -> {
                values.put("speakerId", field(row, SID));
                values.put("previousId", field(row, PREVIOUS_ID));
                values.put("previousText", field(row, PREVIOUS_TEXT));
                values.put("text", field(row, TEXT));
            }
            case "resolve" -> {
                values.put("id", field(row, TARGET_ID));
                values.put("done", flag(row, DONE));
            }
            case "absent", "return" -> values.put("id", field(row, TARGET_ID));
            case "transfer" -> values.put("actor", field(row, TARGET_ACTOR));
            case "next", "previous", "skip", "pause", "resume", "takeover", "end" -> { }
            default -> throw new IllegalStateException("Unknown native meeting event type");
        }
        return new NativeMeetingHistory.Event(field(row, KEY), meeting, field(row, ACTOR), type,
                field(row, BASE), values, timestamp(field(row, CREATED_AT)));
    }

    private List<RecordInstance> children(RecordInstance header, String kind, int countField, String profile,
                                           String meeting, int limit) {
        int count = integer(header, countField);
        if (count < 0 || count > limit) throw new IllegalStateException("Invalid native meeting child count");
        String parent = field(header, KEY), revision = field(header, REV);
        var rows = store.queryName(NS + kind, eq(SCOPE, parent) + " AND " + eq(REV, revision), limit + 1, 0, POS, true);
        if (rows.size() != count) throw new IllegalStateException("Incomplete native meeting event");
        for (int i = 0; i < rows.size(); i++) {
            var row = rows.get(i);
            if (!"NATIVE".equals(field(row, CAT)) || !"Y".equals(field(row, ENABLED))
                    || integer(row, POS) != i || !parent.equals(field(row, SCOPE))
                    || !revision.equals(field(row, REV)) || !meeting.equals(field(row, MEETING))
                    || !profile.equals(field(row, PROFILE))) {
                throw new IllegalStateException("Invalid native meeting child link or position");
            }
        }
        return rows;
    }

    private static Map<String,Object> member(RecordInstance row) {
        return Map.of("id", field(row, MID), "name", field(row, MNAME), "login", field(row, MLOGIN));
    }

    private static boolean link(RecordInstance row, int field, String expected) {
        String actual = field(row, field);
        return actual.isEmpty() || actual.equals(expected);
    }

    static boolean flag(RecordInstance row, int id) {
        String value = field(row, id);
        return "1".equals(value) || "true".equalsIgnoreCase(value);
    }

    private static long timestamp(String value) {
        if (value.matches("[0-9]{1,15}")) {
            long result = Long.parseLong(value);
            return result < 1_000_000_000_000L ? result * 1000 : result;
        }
        Instant instant = OffsetDateTime.parse(value).toInstant();
        return instant.toEpochMilli();
    }
}
