package com.hlx.standup.server;

import java.util.*;

/** Server-side roster resolution. An empty explicit roster never inherits team membership.
 * Inactive attendance is not an access revocation; Created By is never a grant.
 * The caller must read only the current native revision using trusted server storage. */
public final class RosterAccess {
    private RosterAccess() {}
    public record Member(int position,String id,String login,String scope,String revision,String team,String profile) {}
    public static boolean allows(String actor,String team,String profile,String scope,String rev,int count,List<Member> rows){
        if(actor==null||actor.isBlank()||team==null||team.isBlank()||scope==null||scope.isBlank()||rev==null||rev.isBlank()||count<0||count>1000||rows==null||rows.size()!=count) return false;
        Set<String> ids=new HashSet<>(),logins=new HashSet<>();Set<Integer> positions=new HashSet<>();boolean member=false;
        for(Member m:rows){
            if(m==null||m.position()<0||m.position()>=count||!positions.add(m.position())||m.id()==null||m.id().isBlank()||!ids.add(m.id())||!scope.equals(m.scope())||!rev.equals(m.revision())||!team.equals(m.team())||!Objects.equals(profile,m.profile()))return false;
            if(m.login()!=null&&!m.login().isEmpty()){
                if(!logins.add(m.login()))return false;
                if(actor.equals(m.login()))member=true;
            }
        }
        return member;
    }
}
