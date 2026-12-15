package com.hlx.standup.server;

import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import static com.hlx.standup.server.DirectMeetingState.*;
import static com.hlx.standup.server.MeetingMachine.*;

/** Offline mapping to native field IDs. No SDK registration, record writes or ACL input.
 * Dates use the native AR epoch-second representation and a separate millisecond remainder.
 * The future SDK adapter must normalize DateTime/selection values before calling decode. */
final class DirectMeetingRows {
    static final int KEY=536870913, NAME=536870914, CAT=536870915, SCOPE=536870916, TEAM=536871016,
        PROFILE=536871017, VERSION=536870918, ENABLED=536870919, REV=536871000, PCOUNT=536871001,
        HCOUNT=536871002,QCOUNT=536871003,REORDER=536871010,MEETING=536871019,TITLE=536871023,
        SID=536871026,TEXT=536871027,KIND=536871028,SPEAKER=536871029,QUICK=536871030,PEOPLE=536871031,
        DONE=536871034,MID=536871037,MNAME=536871038,MLOGIN=536871039,POS=536871040,QUESTION=536871041,
        STATUS=536871044,LEADER=536871045,START=536871046,END=536871047,READY=536871048,
        PSTATUS=536871050,SECONDS=536871051,HELP=536871052,TOPIC=536871053,INLINE=536871054,
        PAUSED=536871060,ELAPSED=536871062,SINCE=536871063,START_MS=536871064,END_MS=536871065,
        READY_MS=536871066,SINCE_MS=536871067;
    static final String HEADER="DIRECT_MEETING", CHILD="DIRECT_MEETING_CHILD";
    record Rows(Map<Integer,String> header,List<Map<Integer,String>> participants,List<Map<Integer,String>> questions,List<Map<Integer,String>> help) {
        Rows {header=Map.copyOf(header);participants=freeze(participants);questions=freeze(questions);help=freeze(help);}
        private static List<Map<Integer,String>> freeze(List<Map<Integer,String>> x){return x.stream().map(Map::copyOf).toList();}
    }
    private static String stable(String... parts){
        try{return "DM-"+HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(String.join("\0",parts).getBytes(StandardCharsets.UTF_8)));}
        catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}
    }
    static String meetingKey(Identity i){return stable(i.team(),i.profile(),i.meeting());}
    static String childKey(Identity i,String kind,String item){return stable(meetingKey(i),kind,item);}
    private static void put(Map<Integer,String> r,Object... values){for(int i=0;i<values.length;i+=2){Object v=values[i+1];r.put((Integer)values[i],v==null?"":v instanceof Boolean b?b?"1":"0":v.toString());}}
    private static void date(Map<Integer,String> r,int seconds,int rem,Long ms){put(r,seconds,ms==null?null:ms/1000,rem,ms==null?null:ms%1000);}
    private static String val(Map<Integer,String> r,int f){if(!r.containsKey(f)||r.get(f)==null)throw new Rejected("Missing native field "+f);return r.get(f);}
    private static int number(Map<Integer,String> r,int f){try{return Integer.parseInt(val(r,f));}catch(NumberFormatException e){throw new Rejected("Invalid integer field "+f);}}
    private static boolean flag(Map<Integer,String> r,int f){return switch(val(r,f)){case "1"->true;case "0"->false;default->throw new Rejected("Invalid Boolean field "+f);};}
    private static Long date(Map<Integer,String> r,int seconds,int rem){String t=val(r,seconds),m=val(r,rem);if(t.isEmpty()&&m.isEmpty())return null;
        try{long s=Long.parseLong(t);int remainder=Integer.parseInt(m);if(s<0||remainder<0||remainder>999)throw new ArithmeticException();return Math.addExact(Math.multiplyExact(s,1000),remainder);}catch(NumberFormatException|ArithmeticException e){throw new Rejected("Invalid native DateTime/remainder pair");}}
    private static Identity identity(Map<Integer,String> r){return new Identity(val(r,TEAM),val(r,PROFILE),val(r,MEETING));}
    private static String status(Header h){return h.ended()!=null?"Ended":h.paused()?"Paused":h.readyAt()!=null?"Ready":"Running";}
    private static Map<Integer,String> base(Identity i,String revision,String key,String category,String name,String scope,int version){var r=new LinkedHashMap<Integer,String>();put(r,KEY,key,CAT,category,NAME,name,SCOPE,scope,TEAM,i.team(),PROFILE,i.profile(),MEETING,i.meeting(),REV,revision,VERSION,version,ENABLED,"Y");return r;}
    private static Map<Integer,String> child(Link l,String kind,String item){var r=base(l.identity(),l.revision(),childKey(l.identity(),kind,item),CHILD,kind,meetingKey(l.identity()),1);put(r,POS,l.position());return r;}
    static Rows encodeRows(Snapshot s){
        DirectMeetingState.decode(s);Header h=s.header();Identity i=h.identity();var row=base(i,h.revision(),meetingKey(i),HEADER,h.name(),i.profile(),h.version());
        put(row,TITLE,h.name(),LEADER,h.leader(),STATUS,status(h),PAUSED,h.paused(),REORDER,h.reorder(),PCOUNT,h.participants(),QCOUNT,h.questions(),HCOUNT,h.topics());
        date(row,START,START_MS,h.started());date(row,END,END_MS,h.ended());date(row,READY,READY_MS,h.readyAt());date(row,SINCE,SINCE_MS,h.activeSince());
        var p=new ArrayList<Map<Integer,String>>();var q=new ArrayList<Map<Integer,String>>();var t=new ArrayList<Map<Integer,String>>();
        for(var x:s.participants()){var a=x.speaker();var r=child(x.link(),"Participant",a.id());put(r,MID,a.id(),MNAME,a.name(),MLOGIN,a.login(),PSTATUS,a.status(),ELAPSED,a.elapsedMs(),SECONDS,a.elapsedMs()/1000,HELP,a.help());p.add(r);}
        for(var x:s.questions()){var r=child(x.link(),"Question",Integer.toString(x.link().position()));put(r,QUESTION,x.text());q.add(r);}
        for(var x:s.help()){var a=x.topic();var r=child(x.link(),"Help",a.id());put(r,TOPIC,a.id(),KIND,a.kind(),TEXT,a.text(),SID,a.speakerId(),SPEAKER,a.speaker(),PEOPLE,a.people(),DONE,a.done(),QUICK,a.quick(),INLINE,a.inline());t.add(r);}
        return new Rows(row,p,q,t);
    }
    private static Link link(Map<Integer,String> r,Header h,String kind,String item){Identity i=identity(r);if(!CHILD.equals(val(r,CAT))||!"Y".equals(val(r,ENABLED))||!meetingKey(h.identity()).equals(val(r,SCOPE))||!childKey(i,kind,item).equals(val(r,KEY))||number(r,VERSION)!=1)throw new Rejected("Wrong native child identity");return new Link(i,val(r,REV),number(r,POS));}
    static Snapshot decodeRows(Rows rows){var r=rows.header();Identity i=identity(r);if(!HEADER.equals(val(r,CAT))||!"Y".equals(val(r,ENABLED))||!meetingKey(i).equals(val(r,KEY))||!i.profile().equals(val(r,SCOPE)))throw new Rejected("Wrong native header identity");
        Long started=date(r,START,START_MS);if(started==null)throw new Rejected("Missing start date");
        var h=new Header(i,number(r,VERSION),val(r,REV),val(r,TITLE),val(r,LEADER),started,date(r,END,END_MS),date(r,READY,READY_MS),date(r,SINCE,SINCE_MS),flag(r,PAUSED),flag(r,REORDER),number(r,PCOUNT),number(r,QCOUNT),number(r,HCOUNT));
        if(!status(h).equals(val(r,STATUS))||!h.name().equals(val(r,NAME)))throw new Rejected("Header projection inconsistent");
        var p=new ArrayList<Participant>();var q=new ArrayList<Question>();var t=new ArrayList<Help>();
        for(var a:rows.participants()){String id=val(a,MID);long elapsed=number(a,ELAPSED);if(number(a,SECONDS)!=elapsed/1000)throw new Rejected("Duration projection inconsistent");p.add(new Participant(link(a,h,"Participant",id),new Speaker(id,val(a,MNAME),val(a,MLOGIN),val(a,PSTATUS),elapsed,flag(a,HELP))));}
        for(var a:rows.questions())q.add(new Question(link(a,h,"Question",Integer.toString(number(a,POS))),val(a,QUESTION)));
        for(var a:rows.help()){String id=val(a,TOPIC);t.add(new Help(link(a,h,"Help",id),new Topic(id,val(a,KIND),val(a,TEXT),val(a,SID),val(a,SPEAKER),val(a,PEOPLE),flag(a,DONE),flag(a,QUICK),flag(a,INLINE))));}
        var snapshot=new Snapshot(h,p,q,t);return DirectMeetingState.encode(i,DirectMeetingState.decode(snapshot));
    }
}
