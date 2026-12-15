package com.hlx.standup.server;

import java.util.*;
import java.time.Clock;
import static com.hlx.standup.server.DirectMeetingState.*;
import static com.hlx.standup.server.DirectMeetingRows.*;
import static com.hlx.standup.server.MeetingMachine.*;

/** Internal transaction contract; not a Helix service, action, endpoint or record writer.
 * The future native adapter MUST enforce this transaction contract at the database
 * boundary under the authenticated caller's existing permissions. It must not be
 * implemented using unguarded CRUD, elevated credentials or a JVM-local lock.
 */
final class DirectMeetingWrite {
    record Profile(String team,String profile) {
        Profile {key(team);key(profile);}
        boolean owns(Identity i){return team.equals(i.team())&&profile.equals(i.profile());}
    }
    record Revision(int version,String value) {
        Revision {if(version<1)throw new Rejected("Invalid version");key(value);}
        static Revision of(Snapshot s){return new Revision(s.header().version(),s.header().revision());}
    }
    /** Derived from native configuration only; never deserialized from client input. */
    record Attendee(String id,String name,String login) {
        Attendee {key(id);text(name,150,true);text(login,150,false);}
        Map<String,Object> fields(){return Map.of("id",id,"name",name,"login",login);}
    }
    record StartData(String name,List<Attendee> attendees,List<String> questions,boolean reorder) {
        StartData {text(name,150,true);attendees=List.copyOf(attendees);questions=List.copyOf(questions);}
        Map<String,Object> fields(){return Map.of("name",name,"members",attendees.stream().map(Attendee::fields).toList(),"questions",questions,"reorder",reorder);}
    }
    interface Work<T>{T run(Transaction tx);}
    interface Store {
        /** Serialize transactions for a profile across all server nodes, including
         * membership/configuration publication, or enforce equivalent conflict checks
         * at commit. Abort on any error; return only after durable atomic commit. */
        <T> T atomic(Profile profile,Work<T> work);
    }
    interface Transaction {
        boolean currentMember(String actor,Profile profile);
        StartData configuredStart(Profile profile,String actor);
        Optional<Identity> openMeeting(Profile profile);
        Optional<Rows> load(Identity target);
        /** Native storage enforces uniqueness of meeting identity and open profile. */
        void insert(Identity target,Rows rows);
        /** Compare persisted revision and replace ALL rows atomically. No partial
         * state, stale child records or mixed revisions may become visible. */
        void replace(Identity target,Revision expected,Rows rows);
    }
    private final Store store;
    private final Clock clock;
    DirectMeetingWrite(Store store,Clock clock){this.store=Objects.requireNonNull(store);this.clock=Objects.requireNonNull(clock);}
    private static void member(Transaction tx,String actor,Profile p){text(actor,150,true);if(!tx.currentMember(actor,p))throw new Rejected("Meeting membership required");}
    private static Membership members(Transaction tx,Profile p){return (a,t,pr)->p.team().equals(t)&&p.profile().equals(pr)&&tx.currentMember(a,p);}
    private static Snapshot exact(Transaction tx,Identity target){
        var snapshot=decodeRows(tx.load(target).orElseThrow(()->new Rejected("Meeting unavailable")));
        if(!snapshot.header().identity().equals(target))throw new Rejected("Wrong meeting identity");return snapshot;
    }
    /** Called only by trusted server orchestration with server-resolved actor. */
    Snapshot create(String actor,Profile p){
        return store.atomic(p,tx->{
            member(tx,actor,p);
            if(tx.openMeeting(p).isPresent())throw new Conflict("Meeting already open");
            var target=new Identity(p.team(),p.profile(),UUID.randomUUID().toString());
            var initial=start(target,actor,tx.configuredStart(p,actor).fields(),clock.millis(),members(tx,p));
            tx.insert(target,encodeRows(initial));
            if(!exact(tx,target).equals(initial)||!tx.openMeeting(p).filter(target::equals).isPresent())throw new Conflict("Native meeting creation inconsistent");
            member(tx,actor,p);
            return initial;
        });
    }
    /** No state or actor accepted from an untrusted client. Only requested operation,
     * target and expected version; existing engine validates the operation payload. */
    Snapshot change(String actor,Identity target,Revision expected,String type,Map<String,Object> input){
        var p=new Profile(target.team(),target.profile());Objects.requireNonNull(expected);
        return store.atomic(p,tx->{
            member(tx,actor,p);
            var old=exact(tx,target);
            if(!Revision.of(old).equals(expected))throw new Conflict("Stale native meeting");
            if(old.header().ended()==null&&!tx.openMeeting(p).filter(target::equals).isPresent())throw new Conflict("Native open meeting inconsistent");
            var next=transition(old,target,actor,expected.value(),expected.version(),UUID.randomUUID().toString(),type,input,clock.millis(),members(tx,p));
            tx.replace(target,expected,encodeRows(next));
            if(!exact(tx,target).equals(next))throw new Conflict("Native meeting update inconsistent");
            if(next.header().ended()==null&&!tx.openMeeting(p).filter(target::equals).isPresent())throw new Conflict("Native open meeting inconsistent");
            if(next.header().ended()!=null&&tx.openMeeting(p).filter(target::equals).isPresent())throw new Conflict("Native meeting close inconsistent");
            member(tx,actor,p);
            if("transfer".equals(type))member(tx,next.header().leader(),p);
            return next;
        });
    }
}
