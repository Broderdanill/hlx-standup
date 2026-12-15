package com.hlx.standup.server;

import java.util.*;
import static com.hlx.standup.server.MeetingMachine.*;

/** Offline candidate for native record state, not an installed service or workflow.
 * Callers must acquire the authenticated actor and current membership on the server.
 * A real persistence adapter must atomically compare the header revision and commit
 * the header and children together. This class has no record service or writes. */
final class DirectMeetingState {
    private static final String ENGINE_SCOPE = "PILOT-native-state";
    record Identity(String team, String profile, String meeting) {
        Identity { key(team); key(profile); key(meeting); }
    }
    record Header(Identity identity, int version, String revision, String name, String leader,
                  long started, Long ended, Long readyAt, Long activeSince, boolean paused,
                  boolean reorder, int participants, int questions, int topics) {
        Header { Objects.requireNonNull(identity); key(revision); if(version<1 || version==Integer.MAX_VALUE) throw new Rejected("Invalid version"); }
    }
    record Link(Identity identity, String revision, int position) {
        Link { Objects.requireNonNull(identity); key(revision); if(position < 0) throw new Rejected("Invalid position"); }
    }
    record Participant(Link link, Speaker speaker) { Participant { Objects.requireNonNull(link); Objects.requireNonNull(speaker); } }
    record Question(Link link, String text) { Question { Objects.requireNonNull(link); MeetingMachine.text(text,250,true); } }
    record Help(Link link, Topic topic) { Help { Objects.requireNonNull(link); Objects.requireNonNull(topic); } }
    record Snapshot(Header header, List<Participant> participants, List<Question> questions, List<Help> help) {
        Snapshot { Objects.requireNonNull(header); participants=List.copyOf(participants); questions=List.copyOf(questions); help=List.copyOf(help); }
    }
    private static <T> List<T> ordered(List<T> rows, Header h, int expected, int max,
                                        java.util.function.Function<T, Link> link) {
        if(expected<0 || expected>max || rows.size()!=expected) throw new Rejected("Incomplete native snapshot");
        var sorted = new ArrayList<>(rows);
        sorted.sort(Comparator.comparingInt(r->link.apply(r).position()));
        for(int i=0;i<sorted.size();i++) {
            var l=link.apply(sorted.get(i));
            if(!h.identity().equals(l.identity()) || !h.revision().equals(l.revision()) || l.position()!=i)
                throw new Rejected("Wrong relation, stale child or duplicate position");
        }
        return sorted;
    }
    static State decode(Snapshot row) {
        Header h=row.header();
        var p=ordered(row.participants(),h,h.participants(),100,Participant::link).stream().map(Participant::speaker).toList();
        var q=ordered(row.questions(),h,h.questions(),15,Question::link).stream().map(Question::text).toList();
        var t=ordered(row.help(),h,h.topics(),1000,Help::link).stream().map(Help::topic).toList();
        return checked(new State(ENGINE_SCOPE,h.version(),h.revision(),h.identity().meeting(),h.name(),h.leader(),
                h.started(),h.ended(),h.readyAt(),h.activeSince(),h.paused(),h.reorder(),p,t,q));
    }
    static Snapshot encode(Identity identity, State s) {
        checked(Objects.requireNonNull(s));
        if(!ENGINE_SCOPE.equals(s.scope()) || !identity.meeting().equals(s.meeting())) throw new Rejected("Wrong state identity");
        var h=new Header(identity,s.version(),s.revision(),s.name(),s.leader(),s.started(),s.ended(),s.readyAt(),s.activeSince(),
                s.paused(),s.reorder(),s.speakers().size(),s.questions().size(),s.topics().size());
        var p=new ArrayList<Participant>(); var q=new ArrayList<Question>(); var t=new ArrayList<Help>();
        for(var sp:s.speakers()) p.add(new Participant(new Link(identity,s.revision(),p.size()),sp));
        for(var question:s.questions()) q.add(new Question(new Link(identity,s.revision(),q.size()),question));
        for(var topic:s.topics()) t.add(new Help(new Link(identity,s.revision(),t.size()),topic));
        return new Snapshot(h,p,q,t);
    }
    /** Boundary contract for future workflow: membership is resolved from current
     * native records by trusted server code, not supplied by an API caller. */
    interface Membership { boolean isCurrentMember(String actor, String team, String profile); }
    private static void member(Membership membership, String actor, Identity i) {
        text(actor,150,true);
        if(!membership.isCurrentMember(actor,i.team(),i.profile())) throw new Rejected("Meeting membership required");
    }
    /** Start needs a server-built roster and question snapshot plus an atomic
     * one-open-meeting constraint on the profile. It does not write or reserve rows. */
    static Snapshot start(Identity i, String actor, Map<String,Object> serverSnapshot, long now, Membership membership) {
        member(membership,actor,i);
        return encode(i,apply(null,ENGINE_SCOPE,actor,i.meeting(),0,"start",serverSnapshot,now));
    }
    /** No Event history. All commands are computed from the current native snapshot.
     * Revision and version must also be compared by the atomic persistence adapter. */
    static Snapshot transition(Snapshot current, Identity target, String actor, String revision, int version,
                               String nextRevision, String type, Map<String,Object> input, long now, Membership membership) {
        if(!current.header().identity().equals(target)) throw new Rejected("Wrong meeting relation");
        member(membership,actor,target);
        if(!current.header().revision().equals(revision) || current.header().version()!=version) throw new Conflict("Stale native meeting");
        if("start".equals(type)) throw new Rejected("Use meeting creation");
        if(revision.equals(nextRevision)) throw new Rejected("Revision must advance");
        if("transfer".equals(type)) member(membership,text(input.get("actor"),150,true),target);
        return encode(target,apply(decode(current),ENGINE_SCOPE,actor,nextRevision,version,type,input,now));
    }
}
