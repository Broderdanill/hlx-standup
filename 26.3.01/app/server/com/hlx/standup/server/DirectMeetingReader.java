package com.hlx.standup.server;

import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.time.OffsetDateTime;
import java.util.*;
import static com.hlx.standup.server.DirectMeetingRows.*;
import static com.hlx.standup.server.MeetingMachine.*;
import static com.hlx.standup.server.PilotStore.eq;
import static com.hlx.standup.server.PilotStore.field;
import static com.hlx.standup.server.PilotStore.ID;

/** Read-only native snapshot repository. No endpoint, no writes, no elevation.
 * SDK field normalization must still be verified with actual persisted records.
 * Double-read detects a changed header/configuration; it is not a write lock. */
final class DirectMeetingReader {
    private static final String NS=RlsResource.NS;
    private static final int[] BASE_FIELDS={KEY,NAME,CAT,SCOPE,TEAM,PROFILE,MEETING,REV,VERSION,ENABLED};
    private static final int[] HEADER_FIELDS={TITLE,LEADER,STATUS,PAUSED,REORDER,PCOUNT,QCOUNT,HCOUNT,START,START_MS,END,END_MS,READY,READY_MS,SINCE,SINCE_MS};
    private static final int[] PARTICIPANT_FIELDS={POS,MID,MNAME,MLOGIN,PSTATUS,ELAPSED,SECONDS,HELP};
    private static final int[] QUESTION_FIELDS={POS,QUESTION};
    private static final int[] HELP_FIELDS={POS,TOPIC,KIND,TEXT,SID,SPEAKER,PEOPLE,DONE,QUICK,INLINE};
    private static final Set<Integer> BOOLEANS=Set.of(PAUSED,REORDER,HELP,DONE,QUICK,INLINE);
    private static final Set<Integer> DATES=Set.of(START,END,READY,SINCE);
    private final PilotStore store;
    private final boolean directStart;
    DirectMeetingReader(PilotStore store){this(store,false);}
    DirectMeetingReader(PilotStore store,boolean directStart){this.store=Objects.requireNonNull(store);this.directStart=directStart;}
    static String normalize(int id,String value){
        if(BOOLEANS.contains(id))return switch(value){case "true","1"->"1";case "false","0"->"0";default->throw new Rejected("Invalid native Boolean");};
        if(DATES.contains(id)&&!value.isEmpty()){
            try {
                long seconds;
                if(value.matches("[0-9]{1,10}"))seconds=Long.parseLong(value);
                else {var instant=OffsetDateTime.parse(value).toInstant();if(instant.getNano()!=0)throw new Rejected("Non-second native timestamp");seconds=instant.getEpochSecond();}
                if(seconds<0)throw new Rejected("Negative native timestamp");return Long.toString(seconds);
            }catch(java.time.DateTimeException|NumberFormatException e){throw new Rejected("Invalid native timestamp");}
        }
        return value;
    }
    static String nativeField(RecordInstance row,int id){
        Object raw=row.getFieldValue(id);
        if(DATES.contains(id)){
            java.time.Instant instant=null;
            if(raw instanceof java.util.Date d)instant=java.time.Instant.ofEpochMilli(d.getTime());
            else if(raw instanceof java.time.Instant i)instant=i;
            else if(raw instanceof OffsetDateTime t)instant=t.toInstant();
            if(instant!=null){if(instant.getNano()!=0||instant.getEpochSecond()<0)throw new Rejected("Invalid native timestamp field "+id);return Long.toString(instant.getEpochSecond());}
        }
        return normalize(id,Objects.toString(raw,""));
    }
    private static Map<Integer,String> fields(RecordInstance row,int[] extra){
        var result=new LinkedHashMap<Integer,String>();
        for(int[] ids:List.of(BASE_FIELDS,extra))for(int id:ids)result.put(id,nativeField(row,id));
        return Map.copyOf(result);
    }
    private Optional<RecordInstance> header(DirectMeetingState.Identity target){
        var rows=store.queryName(NS+(directStart?"Direct Meeting":"Meeting"),eq(KEY,meetingKey(target))+" AND "+eq(CAT,HEADER)+" AND "+eq(PROFILE,target.profile())+" AND "+eq(TEAM,target.team()),2,0,ID,true);
        if(rows.size()>1)throw new Rejected("Duplicate native meeting header");
        return rows.stream().findFirst();
    }
    private List<Map<Integer,String>> children(String kind,String scope,String revision,int count,int maximum,int[] extra){
        if(count<0||count>maximum)throw new Rejected("Invalid native child count");
        var result=new ArrayList<Map<Integer,String>>();var ids=new HashSet<String>();
        String q=eq(SCOPE,scope)+" AND "+eq(REV,revision)+" AND "+eq(CAT,CHILD);
        for(int offset=0;;offset+=100){
            var page=store.queryName(NS+kind,q,100,offset,ID,true);
            for(var row:page){
                if(!ids.add(row.getId())||!row.getRecordDefinitionName().equals(NS+kind))throw new Rejected("Duplicate or wrong native child");
                result.add(fields(row,extra));
                if(result.size()>count)throw new Rejected("Unexpected native child");
            }
            if(page.size()<100)break;
        }
        if(result.size()!=count)throw new Rejected("Incomplete native children");
        return List.copyOf(result);
    }
    Optional<DirectMeetingState.Snapshot> load(String actor,DirectMeetingState.Identity target){return load(actor,target,false);}
    Optional<DirectMeetingState.Snapshot> loadPreparing(String actor,DirectMeetingState.Identity target){
        if(!directStart)throw new Rejected("Not a direct-start candidate");return load(actor,target,true);
    }
    private Optional<DirectMeetingState.Snapshot> load(String actor,DirectMeetingState.Identity target,boolean preparing){
        text(actor,150,true);Objects.requireNonNull(target);
        var membership=new MembershipReader(store);var grant=membership.meetingAccess(actor,target.profile());
        if(grant.isEmpty()||!grant.get().team().equals(target.team()))return Optional.empty();
        var row=header(target);if(row.isEmpty())return Optional.empty();
        if(directStart&&!preparing&&"Preparing".equals(field(row.get(),STATUS)))throw new Conflict("Direct meeting is still preparing");
        var before=fields(row.get(),HEADER_FIELDS);String scope=before.get(KEY),rev=key(before.get(REV));
        var projected=new LinkedHashMap<>(before);
        if(preparing){if(!"Preparing".equals(before.get(STATUS))||!actor.equals(before.get(LEADER)))throw new Rejected("Direct meeting not preparing");projected.put(STATUS,"Running");}
        if(directStart&&Integer.parseInt(before.get(HCOUNT))!=0)throw new Rejected("Help not enabled in direct-start candidate");
        var rows=new Rows(projected,
            children(directStart?"Direct Participant":"Meeting Participant Result",scope,rev,Integer.parseInt(before.get(PCOUNT)),100,PARTICIPANT_FIELDS),
            children(directStart?"Direct Question":"Meeting Question",scope,rev,Integer.parseInt(before.get(QCOUNT)),15,QUESTION_FIELDS),
            directStart?List.of():children("Help",scope,rev,Integer.parseInt(before.get(HCOUNT)),1000,HELP_FIELDS));
        var state=decodeRows(rows);
        if(!state.header().identity().equals(target))throw new Rejected("Wrong native meeting identity");
        var after=header(target);
        if(after.isEmpty()||!row.get().getId().equals(after.get().getId())||!before.equals(fields(after.get(),HEADER_FIELDS)))throw new Conflict("Native meeting changed during read");
        if(!membership.meetingAccess(actor,target.profile()).equals(grant))throw new Conflict("Meeting membership changed during read");
        return Optional.of(state);
    }
}
