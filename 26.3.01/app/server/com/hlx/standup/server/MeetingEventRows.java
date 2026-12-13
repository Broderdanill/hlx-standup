package com.hlx.standup.server;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static com.hlx.standup.server.MeetingMachine.key;
import static com.hlx.standup.server.MeetingMachine.text;

/** Native representation of an event already admitted by the server.
 * Record names, relation fields, and the audit actor come from the writer. */
final class MeetingEventRows {
    private static final String PREFIX = "com.hlx.standup:Helix Standup ";
    private static final int KEY = 536870913, NAME = 536870914, CATEGORY = 536870915,
            SCOPE = 536870916, VERSION = 536870918, ENABLED = 536870919, REVISION = 536871000,
            COUNT_1 = 536871001, COUNT_2 = 536871002, COUNT_3 = 536871003, TEMPLATE = 536871004,
            CUSTOM = 536871005, TIMER = 536871006, LIMIT = 536871007, WARNING = 536871008,
            RANDOM = 536871009, REORDER = 536871010, LAYOUT = 536871011, SOUND = 536871012,
            INACTIVE_PRESENT = 536871013, TEAM = 536871016, PROFILE = 536871017,
            MEETING = 536871019, ACTOR = 536871020, TYPE = 536871021, BASE = 536871022,
            MEETING_NAME = 536871023, TEAM_NAME = 536871024, LEADER_NAME = 536871025,
            SPEAKER_ID = 536871026, TEXT = 536871027, KIND = 536871028, SPEAKER = 536871029,
            QUICK = 536871030, PEOPLE = 536871031, PREVIOUS_ID = 536871032, PREVIOUS_TEXT = 536871033,
            DONE = 536871034, TARGET_ID = 536871035, TARGET_ACTOR = 536871036,
            MEMBER_ID = 536871037, MEMBER_NAME = 536871038, MEMBER_LOGIN = 536871039,
            POSITION = 536871040, QUESTION = 536871041;

    record Row(String definition, Map<Integer,String> fields) {
        Row { fields = Map.copyOf(fields); }
    }

    record Batch(Row event, List<Row> children) {
        Batch { children = List.copyOf(children); }
    }

    record Event(String id, String profile, String team, String meeting, String actor,
                 String type, String base) {
        Event {
            key(id);
            key(profile);
            key(team);
            key(meeting);
            text(actor, 150, true);
            if (!base.isEmpty()) key(base);
            // Base is the server-admitted predecessor. Starts following the same
            // closed meeting and controls following the same revision share a
            // native unique key, even when submitted with different request IDs.
            switch (type) {
                case "start" -> id = claim("start", profile, base);
                case "next", "previous", "skip", "pause", "resume", "takeover",
                        "end", "reorder", "absent", "return", "add", "transfer" ->
                        id = claim("control", profile, meeting, key(base));
                default -> { }
            }
        }
    }

    record Participant(String id, String name, String login) {
        Participant {
            text(id, 150, true);
            text(name, 150, true);
            text(login, 150, false);
        }
    }

    record Settings(String teamName, String meetingName, String leaderName,
                    String template, boolean custom, String timer, int limit, int warning,
                    boolean random, boolean reorder, String layout, Boolean sound,
                    List<String> inactive, boolean hasInactiveList) {
        Settings { inactive = List.copyOf(inactive); }
    }

    private MeetingEventRows() {}

    private static String claim(String... parts) {
        try {
            var bytes = String.join(":", parts).getBytes(StandardCharsets.UTF_8);
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException("SHA-256 is required for native command keys", error);
        }
    }

    static Batch start(Event event, Settings settings, List<Participant> members, List<String> questions) {
        if (!"start".equals(event.type()) || members.isEmpty() || members.size() > 100
                || questions.isEmpty() || questions.size() > 15 || settings.inactive().size() > 100) {
            throw new IllegalArgumentException("Invalid admitted start event");
        }
        var header = header(event);
        put(header, TEAM_NAME, settings.teamName(), MEETING_NAME, settings.meetingName(),
                LEADER_NAME, settings.leaderName(), TEMPLATE, settings.template(), CUSTOM, settings.custom(),
                TIMER, settings.timer(), LIMIT, settings.limit(), WARNING, settings.warning(),
                RANDOM, settings.random(), REORDER, settings.reorder(), LAYOUT, settings.layout(),
                SOUND, settings.sound(), INACTIVE_PRESENT, settings.hasInactiveList(), COUNT_1, members.size(),
                COUNT_2, questions.size(), COUNT_3, settings.inactive().size());
        var children = new ArrayList<Row>();
        for (int i = 0; i < members.size(); i++) {
            var fields = child(event, "Meeting Participant", i);
            participant(fields, members.get(i));
            children.add(new Row(PREFIX + "Meeting Participant", fields));
        }
        appendTextChildren(children, event, "Meeting Question", QUESTION, questions);
        appendTextChildren(children, event, "Meeting Inactive Member", MEMBER_ID, settings.inactive());
        return new Batch(new Row(PREFIX + "Event", header), children);
    }

    static Batch action(Event event, Map<String,?> approved) {
        var header = header(event);
        var children = new ArrayList<Row>();
        switch (event.type()) {
            case "topic" -> put(header, KIND, approved.get("kind"), TEXT, approved.get("text"),
                    SPEAKER, approved.get("speaker"), SPEAKER_ID, approved.get("speakerId"),
                    PEOPLE, approved.get("people"), QUICK, approved.get("quick"));
            case "speakerHelp" -> put(header, TEXT, approved.get("text"), SPEAKER_ID, approved.get("speakerId"),
                    PREVIOUS_ID, approved.get("previousId"), PREVIOUS_TEXT, approved.get("previousText"));
            case "resolve" -> put(header, TARGET_ID, approved.get("id"), DONE, approved.get("done"));
            case "absent", "return" -> put(header, TARGET_ID, approved.get("id"));
            case "transfer" -> put(header, TARGET_ACTOR, approved.get("actor"));
            case "add" -> participant(header, (Participant) approved.get("member"));
            case "reorder" -> {
                var ids = ((List<?>) approved.get("ids")).stream().map(MeetingMachine::key).toList();
                put(header, COUNT_1, ids.size());
                appendTextChildren(children, event, "Meeting Reorder Item", MEMBER_ID, ids);
            }
            case "next", "previous", "skip", "pause", "resume", "takeover", "end" -> { }
            default -> throw new IllegalArgumentException("Unsupported native meeting event");
        }
        return new Batch(new Row(PREFIX + "Event", header), children);
    }

    private static void appendTextChildren(List<Row> rows, Event event, String kind, int field,
                                           List<String> values) {
        for (int i = 0; i < values.size(); i++) {
            var cells = child(event, kind, i);
            put(cells, field, values.get(i));
            rows.add(new Row(PREFIX + kind, cells));
        }
    }

    private static Map<Integer,String> header(Event event) {
        var fields = row(event.id(), event.type(), "EVENT", event.profile(), event.id());
        put(fields, 2, event.actor(), TEAM, event.team(), PROFILE, event.profile(),
                MEETING, event.meeting(), ACTOR, event.actor(), TYPE, event.type(), BASE, event.base());
        return fields;
    }

    private static Map<Integer,String> child(Event event, String kind, int position) {
        var fields = row(UUID.randomUUID().toString(), kind, "NATIVE", event.id(), event.id());
        put(fields, PROFILE, event.profile(), MEETING, event.meeting(), POSITION, position);
        return fields;
    }

    private static Map<Integer,String> row(String key, String name, String category,
                                           String scope, String revision) {
        var fields = new LinkedHashMap<Integer,String>();
        put(fields, KEY, key, NAME, name, 8, name, CATEGORY, category, SCOPE, scope,
                VERSION, 1, ENABLED, "Y", REVISION, revision);
        return fields;
    }

    private static void participant(Map<Integer,String> fields, Participant member) {
        put(fields, MEMBER_ID, member.id(), MEMBER_NAME, member.name(), MEMBER_LOGIN, member.login());
    }

    private static void put(Map<Integer,String> fields, Object... pairs) {
        for (int i = 0; i < pairs.length; i += 2) {
            Object value = pairs[i + 1];
            if (value != null) {
                fields.put((Integer) pairs[i], value instanceof Boolean b ? (b ? "1" : "0") : value.toString());
            }
        }
    }
}
