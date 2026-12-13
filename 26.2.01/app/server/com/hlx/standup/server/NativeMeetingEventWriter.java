package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.common.annotation.RxInstanceTransactional;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;

import java.util.ConcurrentModificationException;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.ACL;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.TEAM;

/** Persists only typed, already admitted meeting events. Callers must also
 * arbitrate command ordering and verify the current meeting role. */
final class NativeMeetingEventWriter {
    private static final String PREFIX = "com.hlx.standup:Helix Standup ";
    private static final int ACTOR = 536871020;
    @RxInstanceTransactional(readOnly = false, rollbackFor = Exception.class)
    public void append(MeetingEventRows.Batch batch, MembershipReader.MeetingAccess expected) {
        var event = batch.event().fields();
        String team = event.get(TEAM);
        String profile = event.get(PROFILE);
        String actor = event.get(2);
        requireEventRecords(batch);
        if (!expected.team().equals(team) || actor == null || !actor.equals(event.get(ACTOR))) {
            throw new IllegalStateException("Meeting authorization does not match the event");
        }
        var store = new PilotStore();
        var membership = new MembershipReader(store);
        var readers = readers(membership, expected, profile, actor);
        String acl = String.join(",", new TreeSet<>(readers));
        var verifiedDefinitions = new HashSet<String>();
        for (var child : batch.children()) {
            requireDefinition(child, verifiedDefinitions);
        }
        requireDefinition(batch.event(), verifiedDefinitions);
        if (!store.queryName(batch.event().definition(), eq(KEY, event.get(KEY)), 1, 0, ID, true).isEmpty()) {
            throw new ConcurrentModificationException("Native meeting predecessor already claimed");
        }

        var recordService = ServiceLocator.getRecordService();
        for (var child : batch.children()) {
            recordService.createRecordInstance(nativeRow(child, acl));
            verify(store, child, acl);
        }
        if (!readers.equals(readers(membership, expected, profile, actor))) {
            throw new IllegalStateException("Standup readers changed before event publication");
        }
        recordService.createRecordInstance(nativeRow(batch.event(), acl));
        verify(store, batch.event(), acl);
    }

    private static void requireEventRecords(MeetingEventRows.Batch batch) {
        var event = batch.event().fields();
        if (!(PREFIX + "Event").equals(batch.event().definition()) || !"EVENT".equals(event.get(CAT))) {
            throw new IllegalStateException("Expected a native meeting event");
        }
        Set<String> kinds = switch (event.get(TYPE)) {
            case "start" -> Set.of(PREFIX + "Meeting Participant", PREFIX + "Meeting Question",
                    PREFIX + "Meeting Inactive Member");
            case "reorder" -> Set.of(PREFIX + "Meeting Reorder Item");
            default -> Set.of();
        };
        for (var child : batch.children()) {
            var fields = child.fields();
            if (!kinds.contains(child.definition()) || !"NATIVE".equals(fields.get(CAT))
                    || !event.get(KEY).equals(fields.get(SCOPE)) || !event.get(REV).equals(fields.get(REV))
                    || !event.get(PROFILE).equals(fields.get(PROFILE)) || !event.get(MEETING).equals(fields.get(MEETING))) {
                throw new IllegalStateException("Unexpected native meeting child");
            }
        }
    }

    private static Set<String> readers(MembershipReader source, MembershipReader.MeetingAccess expected,
                                       String profile, String actor) {
        var current = source.teamReaders(expected.team());
        if (!expected.teamRevision().equals(current.teamRevision())
                || !expected.profileRevision().equals(current.profileRevisions().get(profile))
                || !current.readers().contains(actor)) {
            throw new IllegalStateException("Meeting access or revision changed");
        }
        return current.readers();
    }

    private static void requireDefinition(MeetingEventRows.Row row, Set<String> checked) {
        if (checked.add(row.definition()) && !RlsResource.strict(row.definition(), true)) {
            throw new IllegalStateException("Meeting record permissions do not match the native policy");
        }
    }

    private static RecordInstance nativeRow(MeetingEventRows.Row row, String acl) {
        var target = ServiceLocator.getRecordService().buildRecordInstance(row.definition());
        row.fields().forEach(target::setFieldValue);
        target.setFieldValue(ACL, acl);
        return target;
    }

    private static void verify(PilotStore store, MeetingEventRows.Row row, String acl) {
        List<RecordInstance> saved = store.queryName(row.definition(), eq(KEY, row.fields().get(KEY)), 2, 0, ID, true);
        if (saved.size() != 1 || !acl.equals(field(saved.get(0), ACL))) {
            throw new IllegalStateException("Meeting record or ACL readback failed");
        }
        RecordInstance actual = saved.get(0);
        for (Map.Entry<Integer,String> cell : row.fields().entrySet()) {
            if (!cell.getValue().equals(field(actual, cell.getKey()))) {
                throw new IllegalStateException("Meeting record field readback failed: " + cell.getKey());
            }
        }
    }
}
