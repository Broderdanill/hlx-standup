package com.hlx.standup.server;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Transient process data, not persisted as a JSON payload. All record operations are native
 * fixed-target workflow activities. No record service, no ACL field, no authorization elevation. */
public final class NativeMeetingWorkflowPlan {
    private final String eventKey, eventRow;
    private final List<String> participants, questions, inactive, reorder;
    private static final String NS = "com.hlx.standup:Helix Standup ";
    NativeMeetingWorkflowPlan(MeetingEventRows.Batch batch) {
        if (!(NS + "Event").equals(batch.event().definition())) throw new IllegalArgumentException("Expected event");
        eventKey = batch.event().fields().get(PilotStore.KEY);
        eventRow = encode(batch.event());
        var p = new ArrayList<String>(); var q = new ArrayList<String>(); var i = new ArrayList<String>(); var r = new ArrayList<String>();
        for (var row : batch.children()) {
            String value = encode(row);
            switch (row.definition()) {
                case NS + "Meeting Participant" -> p.add(value);
                case NS + "Meeting Question" -> q.add(value);
                case NS + "Meeting Inactive Member" -> i.add(value);
                case NS + "Meeting Reorder Item" -> r.add(value);
                default -> throw new IllegalArgumentException("Unexpected plan record");
            }
        }
        participants=List.copyOf(p); questions=List.copyOf(q); inactive=List.copyOf(i); reorder=List.copyOf(r);
    }
    public String getEventKey() { return eventKey; }
    public String getEventRow() { return eventRow; }
    public List<String> getParticipants() { return participants; }
    public List<String> getQuestions() { return questions; }
    public List<String> getInactive() { return inactive; }
    public List<String> getReorder() { return reorder; }
    private static final Set<Integer> FIELDS = Set.of(2,8,536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871001,536871002,536871003,536871004,536871005,536871006,536871007,536871008,536871009,536871010,536871011,536871012,536871013,536871016,536871017,536871019,536871020,536871021,536871022,536871023,536871024,536871025,536871026,536871027,536871028,536871029,536871030,536871031,536871032,536871033,536871034,536871035,536871036,536871037,536871038,536871039,536871040,536871041);
    private static String encode(MeetingEventRows.Row row) {
        var out = new StringBuilder();
        row.fields().entrySet().stream().sorted(Map.Entry.comparingByKey()).forEach(cell -> {
            if (!FIELDS.contains(cell.getKey())) throw new IllegalArgumentException("Unexpected plan field");
            out.append(cell.getKey()).append(':').append(Base64.getUrlEncoder().withoutPadding().encodeToString(cell.getValue().getBytes(StandardCharsets.UTF_8))).append(';');
        });
        return out.toString();
    }
    static Cells decode(String encoded) {
        if (encoded == null || encoded.isEmpty() || encoded.length() > 131072) throw new IllegalArgumentException("Invalid plan row");
        var fields = new HashMap<Integer,String>();
        for (String item : encoded.split(";")) {
            String[] parts = item.split(":", 2);
            if (parts.length != 2) throw new IllegalArgumentException("Invalid plan field");
            int id = Integer.parseInt(parts[0]);
            if (!FIELDS.contains(id) || fields.putIfAbsent(id,new String(Base64.getUrlDecoder().decode(parts[1]),StandardCharsets.UTF_8)) != null)
                throw new IllegalArgumentException("Unexpected plan field");
        }
        return new Cells(fields);
    }
    public static final class Cells {
        private final Map<Integer,String> fields;
        Cells(Map<Integer,String> fields) { this.fields=Map.copyOf(fields); }
        private String value(int id) { return fields.get(id); }
        private Integer number(int id) { String value=fields.get(id); return value==null?null:Integer.valueOf(value); }
        Map<Integer,String> fields() { return fields; }
        public String getFieldRlsReadersInput() { return value(536871090); }
        public String getFieldCreatedBy() { return value(2); }
        public String getFieldDescription() { return value(8); }
        public String getFieldKey() { return value(536870913); }
        public String getFieldName() { return value(536870914); }
        public String getFieldCategory() { return value(536870915); }
        public String getFieldScopeKey() { return value(536870916); }
        public Integer getFieldVersion() { return number(536870918); }
        public String getFieldEnabled() { return value(536870919); }
        public String getFieldNativeRevision() { return value(536871000); }
        public Integer getFieldParticipantOrReorderCount() { return number(536871001); }
        public Integer getFieldQuestionCount() { return number(536871002); }
        public Integer getFieldInactiveMemberCount() { return number(536871003); }
        public String getFieldTemplateId() { return value(536871004); }
        public Integer getFieldUseCustomQuestions() { return number(536871005); }
        public String getFieldLegacyTimerMode() { return value(536871006); }
        public Integer getFieldLegacyTimerLimit() { return number(536871007); }
        public Integer getFieldLegacyTimerWarning() { return number(536871008); }
        public Integer getFieldRandomizeSpeakers() { return number(536871009); }
        public Integer getFieldAllowReordering() { return number(536871010); }
        public String getFieldLegacyLayout() { return value(536871011); }
        public Integer getFieldLegacySound() { return number(536871012); }
        public Integer getFieldHasInactiveList() { return number(536871013); }
        public String getFieldTeamId() { return value(536871016); }
        public String getFieldProfileId() { return value(536871017); }
        public String getFieldMeetingId() { return value(536871019); }
        public String getFieldActorLogin() { return value(536871020); }
        public String getFieldEventType() { return value(536871021); }
        public String getFieldBaseRevision() { return value(536871022); }
        public String getFieldStandupName() { return value(536871023); }
        public String getFieldTeamName() { return value(536871024); }
        public String getFieldMeetingLeaderName() { return value(536871025); }
        public String getFieldSpeakerId() { return value(536871026); }
        public String getFieldHelpText() { return value(536871027); }
        public String getFieldHelpType() { return value(536871028); }
        public String getFieldSpeakerName() { return value(536871029); }
        public Integer getFieldQuickFlag() { return number(536871030); }
        public String getFieldPeople() { return value(536871031); }
        public String getFieldPreviousHelpId() { return value(536871032); }
        public String getFieldPreviousHelpText() { return value(536871033); }
        public Integer getFieldResolved() { return number(536871034); }
        public String getFieldTargetId() { return value(536871035); }
        public String getFieldTargetLogin() { return value(536871036); }
        public String getFieldMemberId() { return value(536871037); }
        public String getFieldFullName() { return value(536871038); }
        public String getFieldMemberLogin() { return value(536871039); }
        public Integer getFieldPosition() { return number(536871040); }
        public String getFieldQuestion() { return value(536871041); }
    }
}
