package com.hlx.standup.server;

import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.MeetingMachine.key;

/** Read current native team/meeting rosters under the caller's existing permissions.
 * No elevation. All enabled profiles contribute; legacy JSON-only rosters fail closed.
 * Not a write authorization transaction or a replacement for native RLS. */
final class MembershipReader {
    private static final String NS="com.hlx.standup:Helix Standup ";
    private final PilotStore store;
    MembershipReader(PilotStore store){this.store=store;}
    private RecordInstance parent(String kind,String k,String cat){
        var rows=store.queryName(NS+kind,eq(KEY,k),2,0,ID,true);
        if(rows.size()!=1)return null;
        var r=rows.get(0);
        return k.equals(field(r,KEY))&&cat.equals(field(r,CAT))&&"Y".equals(field(r,ENABLED))&&!field(r,REV).isEmpty()?r:null;
    }
    private List<RecordInstance> profiles(String team){
        List<RecordInstance> result=new ArrayList<>();Set<String> seen=new HashSet<>();
        for(int offset=0;offset<10000;offset+=100){
            var rows=store.queryName(NS+"Profile",eq(SCOPE,team)+" AND "+eq(ENABLED,"Y"),100,offset,ID,true);
            for(var p:rows){String pk=key(field(p,KEY));
                if(!team.equals(field(p,SCOPE))||!"PROFILE".equals(field(p,CAT))||!"Y".equals(field(p,ENABLED))||!seen.add(pk)||field(p,REV).isEmpty()||(!field(p,536871016).isEmpty()&&!team.equals(field(p,536871016))))throw new IllegalStateException("Invalid team profile");
                result.add(p);
            }
            if(rows.size()<100)return result;
        }
        throw new IllegalStateException("Too many team profiles");
    }
    Set<String> roster(String team,RecordInstance p,RecordInstance t){
        String profile=key(field(p,KEY));boolean explicit=!field(p,C3).isEmpty();var header=explicit?p:t;String scope=explicit?profile:team,rev=key(field(header,REV));
        String rawCount=field(header,explicit?C3:C1);if(rawCount.isEmpty())throw new IllegalStateException("Missing roster count");
        int count=Integer.parseInt(rawCount);if(count<0||count>1000)throw new IllegalStateException("Invalid roster count");
        List<RosterAccess.Member> members=new ArrayList<>();
        for(int offset=0;;offset+=100){
            var rows=store.queryName(NS+"Team Member",eq(SCOPE,scope)+" AND "+eq(REV,rev)+" AND "+eq(ENABLED,"Y"),100,offset,POS,true);
            for(var r:rows){if(!"NATIVE".equals(field(r,CAT))||!"Y".equals(field(r,ENABLED)))throw new IllegalStateException("Invalid roster child");members.add(new RosterAccess.Member(integer(r,POS),field(r,MID),field(r,MLOGIN),field(r,SCOPE),field(r,REV),field(r,536871016),field(r,536871017)));}
            if(members.size()>count)throw new IllegalStateException("Unexpected roster children");if(rows.size()<100)break;
        }
        return RosterAccess.readers(team,explicit?profile:"",scope,rev,count,members).orElseThrow(()->new IllegalStateException("Invalid roster"));
    }
    private Map<String,String> versions(List<RecordInstance> rows){Map<String,String> m=new TreeMap<>();for(var r:rows)m.put(field(r,KEY),field(r,REV));return m;}
    record TeamReaders(Set<String> readers, String teamRevision, Map<String,String> profileRevisions) {
        Set<String> profiles() { return profileRevisions.keySet(); }
    }

    TeamReaders teamReaders(String team){
        key(team);var t=parent("Team",team,"TEAM");if(t==null)throw new IllegalStateException("Team unavailable");
        var ps=profiles(team);Set<String> logins=new TreeSet<>();
        // Profiles without an explicit roster share the same team revision.
        // Reuse only within this call; never cache membership between requests.
        Set<String> inherited=null;
        for(var p:ps){
            if(field(p,C3).isEmpty()){
                if(inherited==null)inherited=roster(team,p,t);
                logins.addAll(inherited);
            }else logins.addAll(roster(team,p,t));
        }
        var profileRevisions=versions(ps);
        var t2=parent("Team",team,"TEAM");
        if(t2==null||!field(t,REV).equals(field(t2,REV))||!profileRevisions.equals(versions(profiles(team))))
            throw new IllegalStateException("Team membership changed");
        return new TeamReaders(Set.copyOf(logins),field(t,REV),Map.copyOf(profileRevisions));
    }

    record MeetingAccess(String team, String teamRevision, String profileRevision) {}

    Optional<MeetingAccess> meetingAccess(String actor,String profile){
        key(profile);
        var p=parent("Profile",profile,"PROFILE");
        if(p==null)return Optional.empty();
        String team=key(field(p,SCOPE));
        var readers=teamReaders(team);
        if(!readers.readers().contains(actor))return Optional.empty();
        String revision=readers.profileRevisions().get(profile);
        if(!field(p,REV).equals(revision))
            throw new IllegalStateException("Meeting profile changed during membership check");
        return Optional.of(new MeetingAccess(team,readers.teamRevision(),revision));
    }
}
