package com.hlx.standup.server;

import java.time.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import static com.hlx.standup.server.DirectMeetingWrite.*;
import static com.hlx.standup.server.DirectMeetingState.*;
import static com.hlx.standup.server.DirectMeetingRows.*;
import static com.hlx.standup.server.MeetingMachine.*;

/** Deliberately local transaction fake, not evidence of Helix runtime behavior. */
public final class DirectMeetingWriteTest {
    static final Profile P=new Profile("NOVA","NOVA-DAILY");
    static final Profile OTHER=new Profile("ATLAS","ATLAS-DAILY");
    static final StartData CONFIG=new StartData("Standup",List.of(new Attendee("P1","Karin","test_user"),new Attendee("P2","Martin","test_user2")),List.of("Igår?","Idag?"),true);
    static final Clock NOW=Clock.fixed(Instant.ofEpochMilli(1797213600123L),ZoneOffset.UTC);
    static int checks;
    static void yes(boolean condition){if(!condition)throw new AssertionError("check "+(checks+1));checks++;}
    static void denies(Runnable r){try{r.run();}catch(Rejected|Conflict|IllegalStateException e){checks++;return;}throw new AssertionError("expected rejection");}
    static final class Fake implements Store {
        Map<Identity,Rows> saved=new HashMap<>();
        Set<String> members=new HashSet<>(Set.of("test_user","test_user2"));
        boolean failWrite,corruptRead,revokeDuringWrite;
        @Override public synchronized <T>T atomic(Profile p,Work<T> work){
            var staged=new HashMap<>(saved);
            Transaction tx=new Transaction(){
                public boolean currentMember(String actor,Profile profile){return profile.equals(p)&&profile.equals(P)&&members.contains(actor);}
                public StartData configuredStart(Profile profile,String actor){if(!currentMember(actor,profile))throw new Rejected("Denied");return CONFIG;}
                public Optional<Identity> openMeeting(Profile profile){
                    var found=staged.entrySet().stream().filter(e->profile.owns(e.getKey())&&decodeRows(e.getValue()).header().ended()==null).map(Map.Entry::getKey).toList();
                    if(found.size()>1)throw new Conflict("Duplicate open meeting");return found.stream().findFirst();
                }
                public Optional<Rows> load(Identity target){return Optional.ofNullable(staged.get(target));}
                private void write(Identity target,Rows rows){
                    var s=decodeRows(rows);if(!p.owns(target)||!s.header().identity().equals(target))throw new Rejected("Wrong scope");
                    staged.put(target,rows);
                    if(failWrite)throw new IllegalStateException("Synthetic child write failure");
                    if(corruptRead)staged.put(target,new Rows(rows.header(),List.of(),rows.questions(),rows.help()));
                    if(revokeDuringWrite)members.remove("test_user");
                }
                public void insert(Identity target,Rows rows){if(staged.containsKey(target)||openMeeting(p).isPresent())throw new Conflict("Duplicate");write(target,rows);}
                public void replace(Identity target,Revision expected,Rows rows){if(!expected.equals(Revision.of(decodeRows(staged.get(target)))))throw new Conflict("Stale");write(target,rows);}
            };
            T result=work.run(tx);saved=staged;return result;
        }
        Snapshot get(Identity i){return decodeRows(saved.get(i));}
    }
    static Snapshot change(DirectMeetingWrite w,Snapshot s,String actor,String type,Map<String,Object> args){return w.change(actor,s.header().identity(),Revision.of(s),type,args);}
    static int race(Callable<?> a,Callable<?> b)throws Exception{
        var go=new CountDownLatch(1);var ex=Executors.newFixedThreadPool(2);var wins=new AtomicInteger();
        try{List<Future<?>> fs=new ArrayList<>();for(var op:List.of(a,b))fs.add(ex.submit(()->{try{go.await();op.call();wins.incrementAndGet();}catch(Conflict expected){}catch(Exception e){throw new CompletionException(e);}}));go.countDown();for(var f:fs)f.get(5,TimeUnit.SECONDS);return wins.get();}finally{ex.shutdownNow();}
    }
    public static void main(String[] args)throws Exception {
        var store=new Fake();var w=new DirectMeetingWrite(store,NOW);
        denies(()->w.create("outsider",P));denies(()->w.create("test_user",OTHER));yes(store.saved.isEmpty());
        store.failWrite=true;denies(()->w.create("test_user",P));yes(store.saved.isEmpty());store.failWrite=false;
        store.corruptRead=true;denies(()->w.create("test_user",P));yes(store.saved.isEmpty());store.corruptRead=false;
        store.revokeDuringWrite=true;denies(()->w.create("test_user",P));yes(store.saved.isEmpty());store.revokeDuringWrite=false;store.members.add("test_user");
        yes(race(()->w.create("test_user",P),()->w.create("test_user2",P))==1);yes(store.saved.size()==1);
        var initial=decodeRows(store.saved.values().iterator().next());var target=initial.header().identity();var leader=initial.header().leader();String other=leader.equals("test_user")?"test_user2":"test_user";
        yes(initial.participants().size()==2&&initial.questions().size()==2);yes(store.get(target).equals(initial));yes(initial.header().version()==1);
        denies(()->w.create(other,P));denies(()->change(w,initial,"outsider","next",Map.of()));denies(()->change(w,initial,other,"next",Map.of()));yes(store.get(target).equals(initial));
        store.failWrite=true;denies(()->change(w,initial,leader,"next",Map.of()));yes(store.get(target).equals(initial));store.failWrite=false;
        store.corruptRead=true;denies(()->change(w,initial,leader,"next",Map.of()));yes(store.get(target).equals(initial));store.corruptRead=false;
        yes(race(()->change(w,initial,leader,"next",Map.of()),()->change(w,initial,leader,"pause",Map.of()))==1);var current=store.get(target);yes(current.header().version()==2);denies(()->change(w,initial,leader,"end",Map.of()));
        store.members.remove(leader);denies(()->change(w,current,leader,"end",Map.of()));yes(store.get(target).equals(current));store.members.add(leader);
        store.members.remove(other);denies(()->change(w,current,leader,"transfer",Map.of("actor",other)));yes(store.get(target).equals(current));store.members.add(other);
        var help=change(w,current,other,"topic",Map.of("kind","help","text","Need help","speakerId","P2"));yes(help.help().size()==1);yes(help.header().version()==3);
        var closed=change(w,help,leader,"end",Map.of());yes(closed.header().ended()!=null);yes(store.get(target).equals(closed));
        var newMeeting=w.create(other,P);yes(!newMeeting.header().identity().equals(target));yes(store.saved.size()==2);yes(store.get(target).equals(closed));
        var resolved=change(w,closed,other,"resolve",Map.of("id",closed.help().get(0).topic().id(),"done",true));yes(resolved.help().get(0).topic().done());yes(store.get(newMeeting.header().identity()).equals(newMeeting));
        denies(()->change(w,resolved,other,"next",Map.of()));
        System.out.println("PASS: "+checks+" direct-write contract checks (synthetic transaction store only)");
    }
}
