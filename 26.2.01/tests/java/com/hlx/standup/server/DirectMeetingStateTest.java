package com.hlx.standup.server;

import java.util.*;
import static com.hlx.standup.server.DirectMeetingState.*;
import static com.hlx.standup.server.MeetingMachine.*;

public final class DirectMeetingStateTest {
    static int checks;
    static final Identity I = new Identity("NOVA","NOVA-DAILY","MEETING-1");
    static final Membership M = (actor,team,profile)->Set.of("test_user","test_user2").contains(actor)&&team.equals("NOVA")&&profile.equals("NOVA-DAILY");
    static final Map<String,Object> START = Map.of("name","Morgonstandup","members",List.of(
            Map.of("id","P1","name","Karin","login","test_user"), Map.of("id","P2","name","Martin","login","test_user2"),Map.of("id","P3","name","Guest","login","")),"questions",List.of("Igår?","Idag?"),"reorder",true);
    static void yes(boolean condition) { if(!condition) throw new AssertionError("check "+(checks+1)); checks++; }
    static void denies(Runnable r) { try {r.run();}catch(Rejected|Conflict|IllegalStateException e){checks++;return;}throw new AssertionError("expected rejection"); }
    static Snapshot change(Snapshot s,String actor,String rev,String type,Map<String,Object> p,long now){
        return transition(s,I,actor,s.header().revision(),s.header().version(),rev,type,p,now,M);
    }
    public static void main(String[] args) {
        long n=1000000; var s=start(I,"test_user",START,n,M);
        yes(s.header().version()==1);yes(s.header().leader().equals("test_user"));yes(s.participants().size()==3);yes(decode(s).speakers().get(0).status().equals("active"));yes(encode(I,decode(s)).equals(s));
        denies(()->start(I,"outsider",START,n,M));
        denies(()->change(s,"outsider","R1","topic",Map.of("kind","help","text","x"),n+10));
        denies(()->change(s,"test_user2","R1","next",Map.of(),n+10));
        denies(()->transition(s,new Identity("ATLAS","ATLAS-DAILY","MEETING-1"),"test_user",s.header().revision(),1,"R1","next",Map.of(),n+10,M));
        denies(()->transition(s,I,"test_user","stale",1,"R1","next",Map.of(),n+10,M));
        denies(()->transition(s,I,"test_user",s.header().revision(),0,"R1","next",Map.of(),n+10,M));
        denies(()->change(s,"test_user",s.header().revision(),"next",Map.of(),n+10));
        denies(()->transition(s,I,"test_user",s.header().revision(),1,"R1","next",Map.of(),n+10,(a,b,c)->false));
        var reversed=new ArrayList<>(s.participants());Collections.reverse(reversed);yes(decode(new Snapshot(s.header(),reversed,s.questions(),s.help())).equals(decode(s)));
        denies(()->decode(new Snapshot(s.header(),s.participants().subList(0,2),s.questions(),s.help())));
        denies(()->decode(new Snapshot(s.header(),List.of(s.participants().get(0),s.participants().get(0),s.participants().get(2)),s.questions(),s.help())));
        var wrong=new Participant(new Link(new Identity("OTHER","OTHER-DAILY","MEETING-1"),s.header().revision(),0),s.participants().get(0).speaker());
        denies(()->decode(new Snapshot(s.header(),List.of(wrong,s.participants().get(1),s.participants().get(2)),s.questions(),s.help())));
        var old=new Participant(new Link(I,"STALE",0),s.participants().get(0).speaker());
        denies(()->decode(new Snapshot(s.header(),List.of(old,s.participants().get(1),s.participants().get(2)),s.questions(),s.help())));
        var paused=change(s,"test_user","R1","pause",Map.of(),n+1234);yes(paused.header().paused());yes(decode(paused).speakers().get(0).elapsedMs()==1234);yes(paused.header().activeSince()==null);
        var resumed=change(paused,"test_user","R2","resume",Map.of(),n+5000);yes(!resumed.header().paused());yes(resumed.header().activeSince()==n+5000);
        var next=change(resumed,"test_user","R3","next",Map.of(),n+7345);yes(decode(next).speakers().get(0).elapsedMs()==3579);yes(decode(next).speakers().get(1).status().equals("active"));
        var previous=change(next,"test_user","R4","previous",Map.of(),n+8000);yes(decode(previous).speakers().get(0).status().equals("active"));
        var reordered=change(previous,"test_user","R5","reorder",Map.of("ids",List.of("P3","P2")),n+9000);yes(decode(reordered).speakers().get(1).id().equals("P3"));
        var absent=change(reordered,"test_user","R6","absent",Map.of("id","P3"),n+9010);yes(decode(absent).speakers().get(1).status().equals("absent"));
        var returned=change(absent,"test_user","R7","return",Map.of("id","P3"),n+9020);yes(decode(returned).speakers().get(1).status().equals("waiting"));
        var added=change(returned,"test_user","R8","add",Map.of("member",Map.of("id","P4","name","New guest")),n+9030);yes(added.participants().size()==4);
        var help=change(added,"test_user2","R9","topic",Map.of("kind","help","text","Need assistance","speakerId","P2"),n+9040);yes(help.help().size()==1);yes(decode(help).speakers().stream().filter(p->p.id().equals("P2")).findFirst().orElseThrow().help());
        var resolved=change(help,"test_user2","R10","resolve",Map.of("id","R9","done",true),n+9050);yes(resolved.help().get(0).topic().done());
        var transfer=change(resolved,"test_user","R11","transfer",Map.of("actor","test_user2"),n+9060);yes(transfer.header().leader().equals("test_user2"));
        denies(()->change(transfer,"test_user","BAD","end",Map.of(),n+9070));
        var takeover=change(transfer,"test_user","R12","takeover",Map.of(),n+9070);yes(takeover.header().leader().equals("test_user"));
        var ended=change(takeover,"test_user","R13","end",Map.of(),n+9080);yes(ended.header().ended()==n+9080);yes(ended.header().activeSince()==null);yes(encode(I,decode(ended)).equals(ended));
        denies(()->change(ended,"test_user","BAD","next",Map.of(),n+9090));
        yes(s.header().version()==1&&s.help().isEmpty());
        var skipped=change(s,"test_user","SKIP","skip",Map.of(),n+100);yes(decode(skipped).speakers().get(0).id().equals("P2"));yes(decode(skipped).speakers().get(2).id().equals("P1"));
        var inline=change(s,"test_user","INLINE","speakerHelp",Map.of("speakerId","P1","previousId","","previousText","","text","Help"),n+100);yes(inline.help().get(0).topic().inline());
        var cleared=change(inline,"test_user","CLEAR","speakerHelp",Map.of("speakerId","P1","previousId","INLINE","previousText","Help","text",""),n+200);yes(cleared.help().isEmpty());
        var d1=change(s,"test_user","D1","next",Map.of(),n+100);var d2=change(d1,"test_user","D2","next",Map.of(),n+200);var ready=change(d2,"test_user","D3","next",Map.of(),n+300);yes(ready.header().readyAt()==n+300);yes(ready.header().activeSince()==null);yes(decode(ready).speakers().stream().allMatch(p->p.status().equals("done")));
        var reopened=change(ready,"test_user","D4","previous",Map.of(),n+400);yes(reopened.header().readyAt()==null);yes(reopened.header().activeSince()==n+400);
        var postEnd=change(ended,"test_user2","POST","resolve",Map.of("id","R9","done",false),n+9090);yes(!postEnd.help().get(0).topic().done());yes(postEnd.header().ended().equals(ended.header().ended()));
        denies(()->transition(s,I,"test_user",s.header().revision(),1,"TRANSFER","transfer",Map.of("actor","test_user2"),n+100,(a,b,c)->a.equals("test_user")));
        denies(()->new Header(I,Integer.MAX_VALUE,"R","Name","test_user",n,null,null,n,false,true,3,2,0));
        System.out.println("PASS: "+checks+" direct-state checks (no Helix or database calls)");
    }
}
