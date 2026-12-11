package com.hlx.standup.server;
import java.util.*;
import static com.hlx.standup.server.MeetingMachine.*;
public class MeetingMachineTest {
    static int checks=0;
    static void check(boolean b,String label){if(!b)throw new AssertionError(label);checks++;}
    static void reject(Runnable r,Class<? extends RuntimeException> cls){try{r.run();throw new AssertionError("Expected rejection");}catch(RuntimeException e){check(cls.isInstance(e),"wrong exception "+e);}}
    static Map<String,Object> member(String id,String login){return Map.of("id",id,"name",id,"login",login);}
    static State start(){return apply(null,"PILOT-test","a","start",0,"start",Map.of("name","Test","members",List.of(member("A","a"),member("B","b"),member("C","c")),"questions",List.of("Today?"),"reorder",true),1000);}
    static State go(State s,String id,String type,Map<String,Object> p,long now){return apply(s,s.scope(),"a",id,s.version(),type,p,now);}
    public static void main(String[] args){
        State s=start();check(s.version()==1&&s.speakers().get(0).status().equals("active"),"start");
        reject(()->apply(s,s.scope(),"a","race",0,"next",Map.of(),2000),Conflict.class);
        reject(()->apply(s,s.scope(),"b","forged",1,"next",Map.of(),2000),Rejected.class);
        reject(()->apply(s,s.scope(),"a","dup",1,"start",Map.of(),2000),Conflict.class);
        reject(()->apply(s,"production","a","no",1,"next",Map.of(),2000),Rejected.class);
        State pause=go(s,"p","pause",Map.of(),3500);check(pause.paused()&&pause.speakers().get(0).elapsedMs()==2500,"pause time");
        State resume=go(pause,"r","resume",Map.of(),8000);check(!resume.paused()&&resume.activeSince()==8000,"resume");
        State n=go(resume,"n","next",Map.of(),9000);check(n.speakers().get(0).elapsedMs()==3500&&n.speakers().get(1).status().equals("active"),"elapsed excludes pause");
        check(s.speakers().get(0).elapsedMs()==0,"immutable");
        State prev=go(n,"prev","previous",Map.of(),10000);check(prev.speakers().get(0).status().equals("active")&&prev.speakers().get(1).elapsedMs()==1000,"previous");
        State reorder=go(prev,"order","reorder",Map.of("ids",List.of("C","B")),11000);check(reorder.speakers().get(1).id().equals("C"),"reorder");
        reject(()->go(prev,"badorder","reorder",Map.of("ids",List.of("B","B")),11000),Rejected.class);
        State absent=go(reorder,"abs","absent",Map.of("id","C"),12000);check(absent.speakers().get(1).status().equals("absent"),"absent");
        State returned=go(absent,"ret","return",Map.of("id","C"),13000);check(returned.speakers().get(1).status().equals("waiting"),"return");
        State skipped=go(returned,"sk","skip",Map.of(),14000);check(skipped.speakers().get(0).id().equals("C")&&skipped.speakers().get(0).status().equals("active"),"skip");
        State added=go(skipped,"add","add",Map.of("member",member("D","")),15000);check(added.speakers().size()==4,"add guest");
        reject(()->go(added,"dupGuest","add",Map.of("member",member("D","")),16000),Rejected.class);
        State help=go(added,"h","speakerHelp",Map.of("speakerId","C","previousId","","previousText","","text","Need help"),16000);check(help.topics().size()==1&&help.speakers().get(0).help(),"help");
        reject(()->go(help,"stale","speakerHelp",Map.of("speakerId","C","previousId","","previousText","","text","overwrite"),17000),Conflict.class);
        State edited=go(help,"h2","speakerHelp",Map.of("speakerId","C","previousId","h","previousText","Need help","text","Updated"),17000);check(edited.topics().get(0).id().equals("h")&&edited.topics().get(0).text().equals("Updated"),"edit help identity");
        State topic=go(edited,"t","topic",Map.of("kind","blocker","text","Test","speakerId","B","quick",true),18000);check(topic.topics().size()==2,"topic");
        State duplicate=go(topic,"t2","topic",Map.of("kind","blocker","text","Test","speakerId","B","quick",true),19000);check(duplicate.topics().size()==2,"quick dedup");
        State transfer=go(duplicate,"tr","transfer",Map.of("actor","b"),20000);check(transfer.leader().equals("b"),"transfer");
        reject(()->go(transfer,"noLeader","next",Map.of(),21000),Rejected.class);
        State takeover=apply(transfer,transfer.scope(),"c","take",transfer.version(),"takeover",Map.of(),21000);check(takeover.leader().equals("c"),"takeover");
        State end=apply(takeover,takeover.scope(),"c","end",takeover.version(),"end",Map.of(),22000);check(end.ended()==22000&&end.activeSince()==null,"end");
        reject(()->apply(end,end.scope(),"c","afterEnd",end.version(),"next",Map.of(),23000),Rejected.class);
        State resolved=go(end,"resolve","resolve",Map.of("id","h","done",true),23000);check(resolved.topics().stream().anyMatch(t->t.id().equals("h")&&t.done()),"resolve after end");
        State restart=go(resolved,"restart","start",Map.of("name","Another","members",List.of(member("A","a")),"questions",List.of("Today?"),"reorder",false),24000);check(restart.meeting().equals("restart")&&restart.version()==resolved.version()+1,"restart");
        reject(()->go(restart,"backwards","next",Map.of(),23000),Conflict.class);
        reject(()->go(s,"unknown","next",Map.of("actor","forged"),2000),Rejected.class);
        reject(()->go(s,"unknownMember","add",Map.of("member",Map.of("id","X","name","X","status","active")),2000),Rejected.class);
        reject(()->go(end,"clock","start",Map.of("name","Again","members",List.of(member("A","a")),"questions",List.of("Q"),"reorder",true),21000),Conflict.class);
        State done=go(go(go(s,"one","next",Map.of(),2000),"two","next",Map.of(),3000),"three","next",Map.of(),4000);
        check(done.readyAt()==4000&&done.activeSince()==null,"round ready");
        reject(()->go(done,"late","add",Map.of("member",member("D","")),3500),Conflict.class);
        State reopened=go(done,"late2","add",Map.of("member",member("D","")),5000);check(reopened.readyAt()==null&&reopened.activeSince()==5000,"round reopened");
        State corrupt=new State(s.scope(),s.version(),s.revision(),s.meeting(),s.name(),s.leader(),s.started(),null,null,null,false,true,s.speakers(),s.topics(),s.questions());
        reject(()->checked(corrupt),IllegalStateException.class);
        System.out.println("PASS Java authoritative pilot: "+checks+" checks");
    }
}
