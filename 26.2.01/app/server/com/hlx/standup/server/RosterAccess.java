package com.hlx.standup.server;

import java.util.*;

/** Server-side roster resolution. An empty explicit roster never inherits team membership.
 * Inactive attendance is not an access revocation; Created By is never a grant.
 * The caller must read only the current native revision using trusted server storage. */
public final class RosterAccess {
    private RosterAccess() {}
    public record Member(int position,String id,String login,String scope,String revision,String team,String profile) {}
    public static boolean allows(String actor,String team,String profile,String scope,String rev,int count,List<Member> rows){
        if(actor==null||actor.isBlank()) return false;
        return readers(team,profile,scope,rev,count,rows).map(x->x.contains(actor)).orElse(false);
    }
    /** Distinguish an empty valid roster from a corrupt one. */
    public static Optional<Set<String>> readers(String team,String profile,String scope,String rev,int count,List<Member> rows){
        if(team==null||team.isBlank()||scope==null||scope.isBlank()||rev==null||rev.isBlank()||count<0||count>1000||rows==null||rows.size()!=count) return Optional.empty();
        Set<String> ids=new HashSet<>(),logins=new HashSet<>();Set<Integer> positions=new HashSet<>();
        for(Member m:rows){
            if(m==null||m.position()<0||m.position()>=count||!positions.add(m.position())||m.id()==null||m.id().isBlank()||!ids.add(m.id())||!scope.equals(m.scope())||!rev.equals(m.revision())||!team.equals(m.team())||!Objects.equals(profile,m.profile()))return Optional.empty();
            if(m.login()!=null&&!m.login().isEmpty()){
                if(m.login().isBlank()||m.login().length()>150||m.login().chars().anyMatch(c->c<32)||!logins.add(m.login()))return Optional.empty();
            }
        }
        return Optional.of(Set.copyOf(logins));
    }
}
