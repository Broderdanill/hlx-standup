package com.hlx.standup.server;

import java.util.*;
import static com.hlx.standup.server.MeetingMachine.*;

/** Read-only bridge from actual native configuration to the direct meeting model.
 * Not a command handler or persistence adapter. No record writes, no elevation,
 * no client-provided roster, actor, state, time, ACL, or arbitrary record name. */
final class DirectMeetingPreview {
    private final PilotStore store;
    DirectMeetingPreview(PilotStore store) { this.store=Objects.requireNonNull(store); }
    Optional<Map<String,Object>> preview(String actor,String profile) {
        text(actor,150,true); key(profile);
        var membership=new MembershipReader(store);
        var access=membership.meetingAccess(actor,profile);
        if(access.isEmpty())return Optional.empty();
        var expected=access.get();
        var id="PREVIEW-"+UUID.randomUUID();
        var request=new NativeMeetingCommands.Request(id,profile,actor,id,"start","",expected);
        var configured=new NativeMeetingStartSnapshot(store).preview(request);
        var members=new ArrayList<Map<String,Object>>();
        for(var member:configured.attendees()) {
            members.add(Map.of("id",member.id(),"name",member.name(),"login",Objects.toString(member.login(),"")));
        }
        var input=Map.<String,Object>of("name",configured.settings().meetingName(),"members",members,
            "questions",configured.questions(),"reorder",configured.settings().reorder());
        var identity=new DirectMeetingState.Identity(expected.team(),profile,id);
        var snapshot=DirectMeetingState.start(identity,actor,input,System.currentTimeMillis(),
            (login,team,selected)->login.equals(actor)&&team.equals(expected.team())&&selected.equals(profile)
                &&membership.meetingAccess(login,selected).filter(expected::equals).isPresent());
        var rows=DirectMeetingRows.encodeRows(snapshot);
        if(!snapshot.equals(DirectMeetingRows.decodeRows(rows)))throw new IllegalStateException("Direct row mapping mismatch");
        // Confirm that both parent revisions still match before returning even aggregate counts.
        if(!membership.meetingAccess(actor,profile).filter(expected::equals).isPresent())
            throw new Conflict("Meeting configuration changed");
        return Optional.of(Map.of("previewOnly",true,"persisted",false,"eventReplay",false,"roundTrip",true,
            "participants",rows.participants().size(),"questions",rows.questions().size(),"help",rows.help().size(),
            "profile",profile,"status",rows.header().get(DirectMeetingRows.STATUS)));
    }
}
