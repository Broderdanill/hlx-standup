package com.hlx.standup.server;

import java.util.*;

/** Deterministic authoritative state transition. The caller supplies only the command;
 * time and identity come from the server. No I/O, mutable globals or client state merge.
 * Pilot intentionally supports a bounded synthetic roster and no production data. */
public final class MeetingMachine {
    private MeetingMachine() {}
    public record Speaker(String id, String name, String login, String status, long elapsedMs, boolean help) {}
    public record Topic(String id, String kind, String text, String speakerId, String speaker,
                        String people, boolean done, boolean quick, boolean inline) {}
    public record State(String scope, int version, String revision, String meeting, String name,
                        String leader, long started, Long ended, Long readyAt, Long activeSince,
                        boolean paused, boolean reorder, List<Speaker> speakers, List<Topic> topics,
                        List<String> questions) {
        public State { speakers=List.copyOf(speakers); topics=List.copyOf(topics); questions=List.copyOf(questions); }
    }
    public static final class Conflict extends RuntimeException { public Conflict(String message){super(message);} }
    public static final class Rejected extends RuntimeException { public Rejected(String message){super(message);} }
    public static String text(Object value, int max, boolean required) {
        if (value==null && !required) return "";
        if (!(value instanceof String s) || s.length()>max || (required&&s.isBlank()) || s.chars().anyMatch(c->c<32 && c!=10 && c!=13 && c!=9)) throw new Rejected("Invalid text");
        return s;
    }
    public static String key(Object value) {String s=text(value,90,true);if(!s.matches("[A-Za-z0-9_-]{1,90}"))throw new Rejected("Invalid key");return s;}
    public static String scope(String s) {if(s==null||!s.matches("PILOT-[A-Za-z0-9_-]{1,60}"))throw new Rejected("Only PILOT- scopes are allowed");return s;}
    public static int version(Object value){if(!(value instanceof Number n)||n.doubleValue()!=n.intValue()||n.intValue()<0||n.intValue()==Integer.MAX_VALUE)throw new Rejected("Invalid expectedVersion");return n.intValue();}
    private static boolean bool(Object value){if(!(value instanceof Boolean b))throw new Rejected("Expected boolean");return b;}
    private static List<?> list(Object value,int max){if(!(value instanceof List<?> l)||l.size()>max)throw new Rejected("Invalid list");return l;}
    private static Map<?,?> object(Object value){if(!(value instanceof Map<?,?> m))throw new Rejected("Invalid object");return m;}
    private static Speaker member(Object value){Map<?,?> m=object(value);if(!Set.of("id","name","login").containsAll(m.keySet())||!m.keySet().containsAll(Set.of("id","name")))throw new Rejected("Invalid member fields");return new Speaker(key(m.get("id")),text(m.get("name"),150,true),text(m.get("login"),150,false),"waiting",0,false);}
    private static Speaker status(Speaker s,String status){return new Speaker(s.id(),s.name(),s.login(),status,s.elapsedMs(),s.help());}
    private static int active(List<Speaker> q){for(int i=0;i<q.size();i++)if(q.get(i).status().equals("active"))return i;return -1;}
    private static int speaker(List<Speaker> q,String id){for(int i=0;i<q.size();i++)if(q.get(i).id().equals(id))return i;throw new Rejected("Unknown speaker");}
    private static int topic(List<Topic> q,String id){for(int i=0;i<q.size();i++)if(q.get(i).id().equals(id))return i;throw new Rejected("Unknown topic");}
    private static void distinct(List<Speaker> q, Speaker s){if(q.size()>=100||q.stream().anyMatch(x->x.id().equals(s.id())||!s.login().isEmpty()&&x.login().equals(s.login())))throw new Rejected("Duplicate or too many speakers");}
    private static void flags(List<Speaker> q,List<Topic> topics){for(int i=0;i<q.size();i++){Speaker s=q.get(i);boolean h=topics.stream().anyMatch(t->!t.done()&&t.speakerId().equals(s.id())&&Set.of("help","blocker").contains(t.kind()));q.set(i,new Speaker(s.id(),s.name(),s.login(),s.status(),s.elapsedMs(),h));}}
    /** Mutable local work copy; persisted State is never modified. */
    private static final class Work {
        final List<Speaker> q; final List<Topic> topics; Long ended, ready, since; boolean paused; String leader;
        Work(State s){q=new ArrayList<>(s.speakers());topics=new ArrayList<>(s.topics());ended=s.ended();ready=s.readyAt();since=s.activeSince();paused=s.paused();leader=s.leader();}
        void freeze(long now){int i=active(q);if(i>=0){Speaker s=q.get(i);long elapsed=s.elapsedMs()+(since==null||paused?0:Math.max(0,now-since));if(elapsed>86_400_000L)throw new Rejected("Pilot speaking duration limit");q.set(i,new Speaker(s.id(),s.name(),s.login(),s.status(),elapsed,s.help()));}since=null;}
        void activate(long now){for(int i=0;i<q.size();i++)if(q.get(i).status().equals("waiting")){q.set(i,status(q.get(i),"active"));ready=null;since=paused?null:now;return;}paused=false;ready=now;since=null;}
        void advance(long now,boolean skip){int i=active(q);if(i<0)throw new Rejected("No active speaker");if(skip&&q.stream().noneMatch(s->s.status().equals("waiting")))throw new Rejected("No waiting speaker");freeze(now);Speaker s=q.get(i);if(skip){q.remove(i);q.add(status(s,"waiting"));}else q.set(i,status(s,"done"));activate(now);}
    }
    /** Reject unknown fields rather than silently accepting a mismatched client contract. */
    private static void payloadFields(String type,Map<String,Object> p){
        if(p==null)throw new Rejected("Missing payload");
        Set<String> allowed=switch(type){
            case "start" -> Set.of("name","members","questions","reorder");
            case "next","skip","previous","pause","resume","end","takeover" -> Set.of();
            case "absent","return" -> Set.of("id");
            case "reorder" -> Set.of("ids");
            case "add" -> Set.of("member");
            case "transfer" -> Set.of("actor");
            case "topic" -> Set.of("kind","text","speakerId","people","quick");
            case "speakerHelp" -> Set.of("speakerId","previousId","previousText","text");
            case "resolve" -> Set.of("id","done");
            default -> throw new Rejected("Unknown command");
        };
        if(!allowed.containsAll(p.keySet()))throw new Rejected("Unexpected payload field");
    }
    /** Validate persisted snapshots before accepting another command. Fail closed on partial/corrupt state. */
    static State checked(State s){
        if(s==null)return null;
        scope(s.scope());key(s.revision());key(s.meeting());text(s.name(),150,true);text(s.leader(),150,true);
        if(s.version()<1||s.started()<=0||s.speakers().isEmpty()||s.speakers().size()>100||s.questions().isEmpty()||s.questions().size()>15||s.topics().size()>1000)throw new IllegalStateException("Invalid snapshot bounds");
        Set<String> ids=new HashSet<>(),logins=new HashSet<>(),topicIds=new HashSet<>();int active=0,waiting=0;
        for(Speaker sp:s.speakers()){
            if(!ids.add(key(sp.id()))||(!sp.login().isEmpty()&&!logins.add(sp.login()))||!Set.of("active","waiting","done","absent").contains(sp.status())||sp.elapsedMs()<0||sp.elapsedMs()>86_400_000L)throw new IllegalStateException("Invalid speaker snapshot");
            text(sp.name(),150,true);text(sp.login(),150,false);
            if(sp.status().equals("active"))active++;if(sp.status().equals("waiting"))waiting++;
            boolean help=s.topics().stream().anyMatch(t->!t.done()&&sp.id().equals(t.speakerId())&&Set.of("help","blocker").contains(t.kind()));
            if(help!=sp.help())throw new IllegalStateException("Invalid speaker help projection");
        }
        for(Topic t:s.topics()){
            if(!topicIds.add(key(t.id()))||!Set.of("help","blocker","followup").contains(t.kind())||(!t.speakerId().isEmpty()&&!ids.contains(t.speakerId()))||(t.quick()&&t.speakerId().isEmpty()))throw new IllegalStateException("Invalid topic snapshot");
            text(t.text(),500,true);text(t.people(),500,false);
        }
        for(String q:s.questions())text(q,250,true);
        if(active>1||s.ended()!=null&&(active!=0||s.paused()||s.activeSince()!=null)||s.ended()==null&&(active==0&&(waiting!=0||s.readyAt()==null||s.paused())||active==1&&s.readyAt()!=null)||((s.activeSince()!=null)!=(active==1&&!s.paused()&&s.ended()==null)))throw new IllegalStateException("Invalid timing snapshot");
        for(Long time:Arrays.asList(s.activeSince(),s.readyAt(),s.ended()))if(time!=null&&(time<s.started()||s.ended()!=null&&time>s.ended()))throw new IllegalStateException("Invalid snapshot timestamp");
        return s;
    }
    /** Every successful command advances the CAS version, including non-control help actions. */
    public static State apply(State prior,String scope,String actor,String commandId,int expected,String type,Map<String,Object> p,long now){
        scope(scope);key(commandId);text(actor,150,true);payloadFields(type,p);checked(prior);if(now<=0)throw new Rejected("Invalid clock");
        if((prior==null?0:prior.version())!=expected)throw new Conflict("Stale version; reload");
        if(prior!=null&&!prior.scope().equals(scope))throw new Rejected("Wrong scope");
        if(prior!=null&&(now<prior.started()||prior.activeSince()!=null&&now<prior.activeSince()||prior.readyAt()!=null&&now<prior.readyAt()||prior.ended()!=null&&now<prior.ended()))throw new Conflict("Server clock moved backwards");
        if(type.equals("start")){
            if(prior!=null&&prior.ended()==null)throw new Conflict("Meeting already open");
            List<Speaker> q=new ArrayList<>();for(Object o:list(p.get("members"),100)){Speaker s=member(o);distinct(q,s);q.add(s);}if(q.isEmpty())throw new Rejected("No speakers");
            List<String> questions=new ArrayList<>();for(Object o:list(p.get("questions"),15))questions.add(text(o,250,true));if(questions.isEmpty())throw new Rejected("No questions");
            q.set(0,status(q.get(0),"active"));return checked(new State(scope,expected+1,commandId,commandId,text(p.get("name"),150,true),actor,now,null,null,now,false,bool(p.get("reorder")),q,List.of(),questions));
        }
        if(prior==null)throw new Rejected("No meeting");
        if(prior.ended()!=null&&!type.equals("resolve"))throw new Rejected("Meeting ended");
        if(now<prior.started()||(prior.activeSince()!=null&&now<prior.activeSince()))throw new Conflict("Server clock moved backwards");
        Work w=new Work(prior);List<Speaker> q=w.q;List<Topic> topics=w.topics;
        // Identity is server-derived. Synthetic roster logins never grant platform privileges.
        if(!Set.of("topic","speakerHelp","resolve","takeover").contains(type)&&!actor.equals(w.leader))throw new Rejected("Leader required");
        switch(type){
            case "next" -> w.advance(now,false);
            case "skip" -> w.advance(now,true);
            case "previous" -> {int a=active(q),prev=-1;for(int i=(a<0?q.size():a)-1;i>=0;i--)if(q.get(i).status().equals("done")){prev=i;break;}if(prev<0)throw new Rejected("No previous speaker");w.freeze(now);if(a>=0)q.set(a,status(q.get(a),"waiting"));q.set(prev,status(q.get(prev),"active"));w.ready=null;w.paused=false;w.since=now;}
            case "pause" -> {if(w.paused||active(q)<0)throw new Rejected("Cannot pause");w.freeze(now);w.paused=true;}
            case "resume" -> {if(!w.paused||active(q)<0)throw new Rejected("Cannot resume");w.paused=false;w.since=now;}
            case "absent" -> {int i=speaker(q,key(p.get("id")));if(!q.get(i).status().equals("waiting"))throw new Rejected("Not waiting");q.set(i,status(q.get(i),"absent"));}
            case "return" -> {int i=speaker(q,key(p.get("id")));if(!q.get(i).status().equals("absent"))throw new Rejected("Not absent");q.set(i,status(q.get(i),"waiting"));if(active(q)<0)w.activate(now);}
            case "reorder" -> {if(!prior.reorder())throw new Rejected("Reordering disabled");List<?> ids=list(p.get("ids"),100);Map<String,Speaker> waiting=new HashMap<>();q.stream().filter(s->s.status().equals("waiting")).forEach(s->waiting.put(s.id(),s));if(ids.size()!=waiting.size())throw new Rejected("Wrong waiting set");List<Speaker> ordered=new ArrayList<>();for(Object id:ids){Speaker s=waiting.remove(key(id));if(s==null)throw new Rejected("Wrong waiting set");ordered.add(s);}int j=0;for(int i=0;i<q.size();i++)if(q.get(i).status().equals("waiting"))q.set(i,ordered.get(j++));}
            case "add" -> {Speaker s=member(p.get("member"));distinct(q,s);q.add(s);if(active(q)<0)w.activate(now);}
            case "takeover" -> {if(actor.equals(w.leader)||q.stream().noneMatch(s->s.login().equals(actor)&&!s.status().equals("absent")))throw new Rejected("Invalid takeover");w.leader=actor;}
            case "transfer" -> {String target=text(p.get("actor"),150,true);if(q.stream().noneMatch(s->s.login().equals(target)&&!s.status().equals("absent")))throw new Rejected("Invalid transfer target");w.leader=target;}
            case "topic" -> {String kind=text(p.get("kind"),20,true);if(!Set.of("help","blocker","followup").contains(kind)||topics.size()>=1000)throw new Rejected("Invalid topic");String id=text(p.get("speakerId"),90,false);String name=id.isEmpty()?"":q.get(speaker(q,id)).name();boolean quick=p.get("quick")!=null&&bool(p.get("quick"));if(quick&&id.isEmpty())throw new Rejected("Missing speaker");if(!quick||topics.stream().noneMatch(t->t.quick()&&!t.done()&&t.kind().equals(kind)&&t.speakerId().equals(id)))topics.add(new Topic(commandId,kind,text(p.get("text"),500,true),id,name,text(p.get("people"),500,false),false,quick,false));}
            case "speakerHelp" -> {String id=key(p.get("speakerId"));Speaker s=q.get(speaker(q,id));Topic existing=null;for(Topic t:topics)if(t.speakerId().equals(id)&&t.inline()){existing=t;break;}if(existing==null)for(int i=topics.size()-1;i>=0;i--){Topic t=topics.get(i);if(t.speakerId().equals(id)&&t.kind().equals("help")&&!t.quick()){existing=t;break;}}
                if(!Objects.equals(existing==null?"":existing.id(),text(p.get("previousId"),90,false))||!Objects.equals(existing==null?"":existing.text(),text(p.get("previousText"),500,false)))throw new Conflict("Help changed");String t=text(p.get("text"),500,false);if(existing!=null)topics.remove(existing);if(!t.isBlank()){if(topics.size()>=1000)throw new Rejected("Too many topics");topics.add(new Topic(existing==null?commandId:existing.id(),"help",t,id,s.name(),"",false,false,true));}else if(existing==null)throw new Rejected("No help to remove");}
            case "resolve" -> {int i=topic(topics,key(p.get("id")));Topic t=topics.get(i);topics.set(i,new Topic(t.id(),t.kind(),t.text(),t.speakerId(),t.speaker(),t.people(),bool(p.get("done")),t.quick(),t.inline()));}
            case "end" -> {w.freeze(now);int a=active(q);if(a>=0)q.set(a,status(q.get(a),"waiting"));w.ended=now;w.paused=false;}
            default -> throw new Rejected("Unknown command");
        }
        flags(q,topics);
        return checked(new State(scope,expected+1,commandId,prior.meeting(),prior.name(),w.leader,prior.started(),w.ended,w.ready,w.since,w.paused,prior.reorder(),q,topics,prior.questions()));
    }
}
