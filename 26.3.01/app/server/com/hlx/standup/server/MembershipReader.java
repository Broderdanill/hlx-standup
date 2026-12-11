package com.hlx.standup.server;

import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.util.*;
import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.MeetingMachine.key;

/** Read-only server membership evaluation against the current native Profile/Team revision.
 * No elevation; direct native API rights still apply. Legacy JSON-only rosters fail closed.
 * This is a diagnostic/authorization building block, not production RLS. */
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
    boolean allowed(String actor,String profile){
        key(profile);var p=parent("Profile",profile,"PROFILE");if(p==null)return false;
        String team=key(field(p,SCOPE));if(!field(p,536871016).isEmpty()&&!team.equals(field(p,536871016)))return false;
        var t=parent("Team",team,"TEAM");if(t==null)return false;
        boolean explicit=!field(p,C3).isEmpty();var header=explicit?p:t;String scope=explicit?profile:team,rev=key(field(header,REV));
        String rawCount=field(header,explicit?C3:C1);if(rawCount.isEmpty())return false;
        int count=Integer.parseInt(rawCount);if(count<0||count>1000)return false;
        List<RosterAccess.Member> members=new ArrayList<>();
        for(int offset=0;;offset+=100){
            var rows=store.queryName(NS+"Team Member",eq(SCOPE,scope)+" AND "+eq(REV,rev)+" AND "+eq(ENABLED,"Y"),100,offset,POS,true);
            for(var r:rows){if(!"NATIVE".equals(field(r,CAT))||!"Y".equals(field(r,ENABLED)))return false;members.add(new RosterAccess.Member(integer(r,POS),field(r,MID),field(r,MLOGIN),field(r,SCOPE),field(r,REV),field(r,536871016),field(r,536871017)));}
            if(members.size()>count)return false;if(rows.size()<100)break;
        }
        // Re-read the parent revisions after paging: do not authorize a roster that was superseded mid-read.
        var p2=parent("Profile",profile,"PROFILE");var t2=parent("Team",team,"TEAM");
        if(p2==null||t2==null||!field(p,REV).equals(field(p2,REV))||!field(t,REV).equals(field(t2,REV))||!team.equals(field(p2,SCOPE))||!field(p,C3).equals(field(p2,C3)))return false;
        return RosterAccess.allows(actor,team,explicit?profile:"",scope,rev,count,members);
    }
}
