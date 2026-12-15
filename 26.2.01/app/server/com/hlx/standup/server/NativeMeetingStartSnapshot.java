package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static com.hlx.standup.server.MeetingMachine.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.TEAM;

/** Resolves the selected attendance and meeting settings from trusted native records. */
final class NativeMeetingStartSnapshot {
    private static final String NS = "com.hlx.standup:Helix Standup ";
    private static final int TEMPLATE = 536871004, CUSTOM = 536871005, RANDOM = 536871009,
            LAYOUT = 536871011, INACTIVE_PRESENT = 536871013;
    static final int CUSTOM_QUESTIONS = 536871092;

    private final PilotStore store;

    NativeMeetingStartSnapshot(PilotStore store) {
        this.store = store;
    }

    /** Linked guests use the native account's name. They gain no team role. */
    record Selection(String id, String guestName, String guestLogin) {
        Selection {
            key(id);
            if (guestName != null) text(guestName, 150, true);
            if (guestLogin != null) text(guestLogin, 150, true);
        }
    }

    NativeMeetingCommands.StartSnapshot load(NativeMeetingCommands.Request request, List<Selection> selected) {
        if (selected.isEmpty() || selected.size() > 100) throw new Rejected("Invalid attendance count");
        var expected = request.expected();
        var profile = parent("Profile", request.profile(), expected.profileRevision());
        var team = parent("Team", expected.team(), expected.teamRevision());
        if (!expected.team().equals(field(profile, SCOPE))) throw new Conflict("Meeting moved to another team");

        var roster = roster(profile, team);
        var attendees = new ArrayList<MeetingEventRows.Participant>();
        Set<String> ids = new HashSet<>();
        for (Selection selection : selected) {
            if (!ids.add(selection.id())) throw new Rejected("Duplicate attendance selection");
            var member = roster.get(selection.id());
            if (member != null) {
                if (selection.guestName() != null || selection.guestLogin() != null) {
                    throw new Rejected("Roster participant cannot be replaced by a guest");
                }
            } else {
                if (selection.guestName() == null && selection.guestLogin() == null) {
                    throw new Conflict("Selected participant is no longer on the roster");
                }
                String name = selection.guestName();
                if (selection.guestLogin() != null) name = accountName(selection.guestLogin());
                member = new MeetingEventRows.Participant(selection.id(), name, selection.guestLogin());
            }
            attendees.add(member);
        }
        boolean random = NativeMeetingEventReader.flag(profile, RANDOM);
        // Repeatable for the same admitted request: Rules independently rebuild the plan.
        if (random) Collections.shuffle(attendees, new java.util.Random(java.util.UUID.nameUUIDFromBytes(request.id().getBytes(java.nio.charset.StandardCharsets.UTF_8)).getMostSignificantBits()));
        String template = field(profile, TEMPLATE);
        boolean custom = NativeMeetingEventReader.flag(profile, CUSTOM);
        String customText = field(profile, CUSTOM_QUESTIONS);
        if (!customText.isEmpty() && (!custom || !template.isEmpty())) throw new Rejected("Conflicting question configuration");
        List<String> questions = custom
                ? (!customText.isEmpty() ? customQuestions(customText) : children("Profile Question", profile, C1, 15).stream().map(row -> field(row, QUESTION)).toList())
                : templateQuestions(template);
        if (custom) template = "";
        boolean hasInactive = NativeMeetingEventReader.flag(profile, INACTIVE_PRESENT);
        List<String> inactive = children("Profile Inactive Member", profile, C2, 100)
                .stream().map(row -> field(row, MID)).toList();
        String leader = roster.values().stream().filter(member -> request.actor().equals(member.login()))
                .map(MeetingEventRows.Participant::name).findFirst().orElse(request.actor());
        var settings = new MeetingEventRows.Settings(field(team, NAME), field(profile, NAME), leader,
                template, custom, "up", 120, 90, random, NativeMeetingEventReader.flag(profile, REORDER), field(profile, LAYOUT),
                false, inactive, hasInactive);
        return new NativeMeetingCommands.StartSnapshot(settings, attendees, questions);
    }

    /** Read-only preview of the full configured roster; no client-supplied names,
     * attendance, or identities. Intended solely to validate the direct model. */
    NativeMeetingCommands.StartSnapshot preview(NativeMeetingCommands.Request request) {
        var expected = request.expected();
        var profile = parent("Profile", request.profile(), expected.profileRevision());
        var team = parent("Team", expected.team(), expected.teamRevision());
        if (!expected.team().equals(field(profile, SCOPE))) throw new Conflict("Meeting moved to another team");
        var ids = new ArrayList<>(roster(profile, team).keySet());
        Collections.sort(ids);
        var selections = ids.stream().map(id -> new Selection(id, null, null)).toList();
        return load(request, selections);
    }

    private Map<String,MeetingEventRows.Participant> roster(RecordInstance profile, RecordInstance team) {
        boolean explicit = !field(profile, C3).isEmpty();
        var rows = children("Team Member", explicit ? profile : team, explicit ? C3 : C1, 100);
        var result = new HashMap<String,MeetingEventRows.Participant>();
        for (var member : rows) {
            if (!field(team, KEY).equals(field(member, TEAM))
                    || !(explicit ? field(profile, KEY) : "").equals(field(member, PROFILE))) {
                throw new IllegalStateException("Roster participant has the wrong native relationship");
            }
            String id = field(member, MID);
            var prior = result.put(id, new MeetingEventRows.Participant(id, field(member, MNAME), field(member, MLOGIN)));
            if (prior != null) throw new IllegalStateException("Duplicate native roster ID");
        }
        return result;
    }

    /** Plain native text, exactly one question per LF-separated line. */
    static List<String> customQuestions(String raw) {
        if (raw == null || raw.length()>3764) throw new Rejected("Invalid custom question list");
        var questions=List.of(raw.split("\\n",-1));
        if (questions.isEmpty() || questions.size()>15) throw new Rejected("Invalid custom question count");
        for (String question:questions) {
            text(question,250,true);
            if (!question.equals(question.strip()) || question.chars().anyMatch(c->c<32 || c==127)) throw new Rejected("Invalid custom question line");
        }
        return questions;
    }

    /** Unlike legacy start fallback, selection requires one exact enabled template. */
    void validateTemplate(String template) {
        var rows = parents("Template", key(template));
        if (rows.size() != 1 || !"TEMPLATE".equals(field(rows.get(0), CAT))
                || !template.equals(field(rows.get(0), KEY)) || field(rows.get(0), REV).isBlank())
            throw new Rejected("Question template unavailable");
        var questions = templatePrompts(rows.get(0));
        if (questions.isEmpty()) throw new Rejected("Question template is empty");
        for (var question : questions) text(question, 250, true);
    }

    private List<String> templateQuestions(String template) {
        var match = template.isEmpty() ? List.<RecordInstance>of() : parents("Template", template);
        if (match.isEmpty()) match = parents("Template", "STANDARD");
        if (match.size() != 1) throw new IllegalStateException("Meeting question template unavailable");
        return templatePrompts(match.get(0));
    }

    private List<String> templatePrompts(RecordInstance template) {
        String raw=field(template,CUSTOM_QUESTIONS);
        return raw.isEmpty()?children("Template Question",template,C1,15).stream().map(row->field(row,QUESTION)).toList():customQuestions(raw);
    }

    private String accountName(String login) {
        var user = ServiceLocator.getUserService().getUser(login);
        if (user == null || !login.equals(user.getLoginName())) throw new Rejected("Unknown linked guest");
        String name = user.getFullName();
        return name == null || name.isBlank() ? login : text(name, 150, true);
    }

    private RecordInstance parent(String kind, String id, String revision) {
        var rows = parents(kind,id);
        if (rows.size() != 1 || !revision.equals(field(rows.get(0), REV))) {
            throw new Conflict("Native meeting configuration changed");
        }
        return rows.get(0);
    }

    private List<RecordInstance> parents(String kind, String id) {
        return store.queryName(NS + kind,eq(KEY,id)+" AND "+eq(ENABLED,"Y"),2,0,ID,true);
    }

    private List<RecordInstance> children(String kind, RecordInstance parent, int countField, int limit) {
        String scope = field(parent, KEY), revision = field(parent, REV);
        int count = integer(parent, countField);
        if (count < 0 || count > limit) throw new IllegalStateException("Invalid configuration child count");
        var rows = store.queryName(NS + kind,eq(SCOPE,scope)+" AND "+eq(REV,revision),limit+1,0,POS,true);
        if (rows.size() != count) throw new Conflict("Native meeting configuration is incomplete");
        for (int i = 0; i < rows.size(); i++) {
            var row = rows.get(i);
            if (integer(row,POS)!=i || !"NATIVE".equals(field(row,CAT)) || !"Y".equals(field(row,ENABLED))
                    || !scope.equals(field(row,SCOPE)) || !revision.equals(field(row,REV))) {
                throw new IllegalStateException("Invalid native configuration child");
            }
        }
        return rows;
    }
}
