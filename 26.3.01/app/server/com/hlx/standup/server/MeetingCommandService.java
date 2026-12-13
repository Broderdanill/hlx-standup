package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.action.domain.Action;
import com.bmc.arsys.rx.services.action.domain.ActionParameter;
import com.bmc.arsys.rx.services.common.Service;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.common.annotation.RxInstanceTransactional;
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

import static com.hlx.standup.server.MeetingMachine.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.ACL;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.TEAM;

/** Native command intake and timer action. The requester can submit a command
 * record, while only native workflow can stamp admission and publish events. */
public class MeetingCommandService implements Service {
    static final String RECORD = "com.hlx.standup:Helix Standup Meeting Command";
    static final int STATUS = 536871018, PROFILE_REVISION = 536871055, TEAM_REVISION = 536871058;
    private static final Set<String> TYPES = Set.of("start", "next", "previous", "skip", "pause", "resume",
            "takeover", "transfer", "end", "reorder", "absent", "return", "add", "topic", "speakerHelp", "resolve");
    private static final ObjectMapper JSON = new ObjectMapper(JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION).build());

    @Action(name = "Validate Standup Meeting Command")
    @AccessControlledMethod(authorization = AuthorizationLevel.ValidUser)
    public String validate(@ActionParameter(name = "Command") RecordInstance row) {
        var request = request(row);
        String actor = AccessResource.nativeLogin(null);
        if (!request.actor().equals(actor) || !field(row, ACL).isEmpty()) {
            throw new Rejected("Invalid meeting command identity");
        }
        checkLicense(actor);
        var access = new MembershipReader(new PilotStore()).meetingAccess(actor, request.profile());
        if (access.isEmpty() || !access.get().equals(request.expected())) {
            throw new Rejected("Meeting membership or configuration changed");
        }
        payload(row); // Reject malformed syntax while native submit can still be rolled back.
        return actor;
    }

    @Action(name = "Execute Standup Meeting Command")
    @AccessControlledMethod(authorization = AuthorizationLevel.Administrator)
    @RxInstanceTransactional(readOnly = false, rollbackFor = Exception.class)
    public String execute(@ActionParameter(name = "Command") RecordInstance trigger) {
        if (trigger == null || !RECORD.equals(trigger.getRecordDefinitionName()) || trigger.getId() == null) {
            throw new Rejected("Missing native command record");
        }
        var records = ServiceLocator.getRecordService();
        var row = records.getRecordInstance(RECORD, key(trigger.getId()));
        var request = request(row);
        if (!request.actor().equals(field(row, ACL))) throw new Rejected("Unverified meeting command");
        var commands = new NativeMeetingCommands(new PilotStore());
        try {
            checkLicense(request.actor());
            var values = payload(row);
            String eventId = "start".equals(request.type())
                    ? commands.start(request, selection(values))
                    : commands.applyControl(request, values);
            return "ok-" + eventId;
        } catch (Rejected | Conflict exception) {
            // Business rejections happen before the writer starts. Native write
            // failures must escape to roll back the event and its child records.
            return "rejected";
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

    private static Map<String,Object> payload(RecordInstance row) {
        try {
            String input = field(row, TEXT);
            if (input.isBlank() || input.length() > 32767) throw new Rejected("Invalid command payload size");
            var value = JSON.readValue(input, new TypeReference<Map<String,Object>>() {});
            if (value == null || value.size() > 20 || value.containsValue(null)) throw new Rejected("Invalid command payload");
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

    private static void checkLicense(String login) {
        var user = ServiceLocator.getUserService().getUser(login);
        if (user == null || !login.equals(user.getLoginName())
                || !("1".equals(user.getLicenseType()) || "Fixed".equalsIgnoreCase(user.getLicenseType()))) {
            throw new Rejected("A native write license is required");
        }
    }
}
