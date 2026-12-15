package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

import static com.hlx.standup.server.PilotStore.*;
import static com.hlx.standup.server.TeamAclService.ACL;
import static com.hlx.standup.server.TeamAclService.PROFILE;
import static com.hlx.standup.server.TeamAclService.TEAM;

/** Offline fixture for historical projection rows; never packaged in the runtime.
 * Event remains authoritative. Never use this projection to grant access or admit commands.
 * A distinct key/category prevents collision with the existing completed-report writer. */
final class MeetingProjectionFixture {
    static final String RECORD = "com.hlx.standup:Helix Standup Meeting";
    static final String CATEGORY = "MEETING_STATE";
    private static final String EVENTS = "com.hlx.standup:Helix Standup Event";
    static final int MEETING_NAME=536871023, TEAM_NAME=536871024, LEADER_NAME=536871025,
            STATUS=536871044, LEADER_LOGIN=536871045, START=536871046, END=536871047,
            READY=536871048, DURATION=536871049, SOURCE_REV=536871055, SOURCE_COUNT=536871056;
    private final PilotStore store;
    MeetingProjectionFixture(PilotStore store) { this.store=store; }

    static String stateKey(String profile, String meeting) {
        try {
            var bytes=(MeetingMachine.key(profile)+":"+MeetingMachine.key(meeting)).getBytes(StandardCharsets.UTF_8);
            return "STATE-"+HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch(NoSuchAlgorithmException e) { throw new IllegalStateException("SHA-256 unavailable",e); }
    }

    static String status(MeetingMachine.State s) {
        if(s.ended()!=null) return "Ended";
        if(s.paused()) return "Paused";
        if(s.readyAt()!=null) return "Ready";
        return "Running";
    }

    /** Read actual server timestamps from the persisted stream, rather than a client clock.
     * Fail the encompassing transaction on projection failure; do not emit a false success receipt. */
    void publish(NativeMeetingCommands.Request request, String eventId) {
        if (!RlsResource.strict(RECORD,true)) throw new IllegalStateException("Unsafe meeting projection metadata");
        String profile=request.profile(), team=request.expected().team(), meeting=request.meeting();
        String key=stateKey(profile,meeting);
        var history=new NativeMeetingEventReader(store).history(team,profile);
        if(!history.acceptedEvent(eventId)) throw new IllegalStateException("Projection event was not accepted");
        var target=history.target(meeting); var s=target.state();
        var startRows=store.queryName(EVENTS,eq(SCOPE,profile)+" AND "+eq(MEETING,meeting)+" AND "+eq(TYPE,"start"),2,0,ID,true);
        if(startRows.size()!=1) throw new IllegalStateException("Missing or duplicate meeting start");
        var start=startRows.get(0);
        if(!team.equals(field(start,TEAM))||!profile.equals(field(start,PROFILE))||!"EVENT".equals(field(start,CAT)))
            throw new IllegalStateException("Unexpected start record scope");
        String leaderName=s.speakers().stream().filter(x->x.login().equals(s.leader())).map(MeetingMachine.Speaker::name)
                .findFirst().orElse(s.leader().equals(field(start,2))?field(start,LEADER_NAME):s.leader());
        if(leaderName.isBlank()) leaderName=s.leader();
        var current=store.queryName(RECORD,eq(KEY,key),2,0,ID,true);
        if(current.size()>1) throw new IllegalStateException("Duplicate meeting state");
        var records=ServiceLocator.getRecordService();
        var row=current.isEmpty()?records.buildRecordInstance(RECORD):current.get(0);
        if(!current.isEmpty()) {
            if(!CATEGORY.equals(field(row,CAT))||!profile.equals(field(row,SCOPE))||!profile.equals(field(row,PROFILE))
                    ||!team.equals(field(row,TEAM))||!meeting.equals(field(row,MEETING)))
                throw new IllegalStateException("Meeting state key collision");
            int previous=integer(row,SOURCE_COUNT);
            if(previous>s.version()||(previous==s.version()&&!s.revision().equals(field(row,REV))))
                throw new IllegalStateException("Meeting projection revision conflict");
        }
        var readers=readers(request);
        var cells=new LinkedHashMap<Integer,String>();
        cells.put(KEY,key);cells.put(NAME,s.name());cells.put(8,"Meeting state");cells.put(CAT,CATEGORY);
        cells.put(SCOPE,profile);cells.put(TEAM,team);cells.put(PROFILE,profile);cells.put(MEETING,meeting);
        cells.put(ENABLED,"Y");cells.put(VERSION,Integer.toString(s.version()));cells.put(REV,s.revision());
        cells.put(MEETING_NAME,s.name());cells.put(TEAM_NAME,field(start,TEAM_NAME));cells.put(LEADER_LOGIN,s.leader());
        cells.put(LEADER_NAME,leaderName);cells.put(STATUS,status(s));cells.put(SOURCE_REV,target.controlRevision());
        cells.put(SOURCE_COUNT,Integer.toString(s.version()));
        cells.put(C1,Integer.toString(s.speakers().size()));cells.put(C2,Integer.toString(s.topics().size()));
        publishChildren(request,key,s,readers);
        // Duration is final only after Ended; readyAt can be cleared on return/add/previous.
        Long stop=s.readyAt()!=null?s.readyAt():s.ended();
        if(stop!=null) cells.put(DURATION,Long.toString(Math.max(0,(stop-s.started())/1000)));
        else if(!field(row,DURATION).isEmpty()) row.setFieldValue(DURATION,(String)null);
        cells.put(ACL,readers);
        if(current.isEmpty()) row.setFieldValue(2,request.actor());
        cells.forEach(row::setFieldValue);
        setTime(row,START,s.started());setTime(row,END,s.ended());setTime(row,READY,s.readyAt());
        if(!readers.equals(readers(request))) throw new IllegalStateException("Meeting readers changed before projection");
        if(current.isEmpty()) records.createRecordInstance(row); else records.updateRecordInstance(row);
        var saved=store.queryName(RECORD,eq(KEY,key),2,0,ID,true);
        if(saved.size()!=1) throw new IllegalStateException("Meeting state readback failed");
        for(var cell:cells.entrySet()) if(!cell.getValue().equals(field(saved.get(0),cell.getKey())))
            throw new IllegalStateException("Meeting state readback failed: "+cell.getKey());
        if(stop==null&&!field(saved.get(0),DURATION).isEmpty()) throw new IllegalStateException("Meeting state duration was not cleared");
        checkTime(saved.get(0),START,s.started());checkTime(saved.get(0),END,s.ended());checkTime(saved.get(0),READY,s.readyAt());
    }

    private static String flag(boolean value) { return value?"1":"0"; }
    private void publishChildren(NativeMeetingCommands.Request request,String parent,MeetingMachine.State state,String readers) {
        var participants=new ArrayList<Map<Integer,String>>(); int position=0;
        for(var sp:state.speakers()) {
            var cells=new LinkedHashMap<Integer,String>();
            cells.put(KEY,stateKey(parent,sp.id()));cells.put(POS,Integer.toString(position++));
            cells.put(MID,sp.id());cells.put(MNAME,sp.name());cells.put(MLOGIN,sp.login());
            cells.put(536871050,sp.status());cells.put(536871051,Long.toString(sp.elapsedMs()/1000));cells.put(536871052,flag(sp.help()));
            participants.add(cells);
        }
        var topics=new ArrayList<Map<Integer,String>>();position=0;
        for(var t:state.topics()) {
            var cells=new LinkedHashMap<Integer,String>();
            cells.put(KEY,stateKey(parent,t.id()));cells.put(POS,Integer.toString(position++));
            cells.put(536871053,t.id());cells.put(KIND,t.kind());cells.put(TEXT,t.text());cells.put(SID,t.speakerId());
            cells.put(536871029,t.speaker());cells.put(PEOPLE,t.people());cells.put(DONE,flag(t.done()));
            cells.put(QUICK,flag(t.quick()));cells.put(536871054,flag(t.inline()));topics.add(cells);
        }
        publishChildSet(request,parent,state.revision(),readers,"Meeting Participant Result",MID,participants);
        publishChildSet(request,parent,state.revision(),readers,"Help",536871053,topics);
    }
    private void publishChildSet(NativeMeetingCommands.Request request,String parent,String revision,String readers,
                                 String kind,int identityField,List<Map<Integer,String>> desired) {
        String definition="com.hlx.standup:Helix Standup "+kind;
        if(!RlsResource.strict(definition,true)) throw new IllegalStateException("Unsafe state child metadata");
        var existing=new LinkedHashMap<String,RecordInstance>();var ids=new HashSet<String>();
        for(int offset=0;;offset+=100) {
            var rows=store.queryName(definition,eq(SCOPE,parent),100,offset,ID,true);
            for(var row:rows) {
                String k=field(row,KEY);
                if(!ids.add(row.getId())||!"NATIVE".equals(field(row,CAT))||!parent.equals(field(row,SCOPE))
                        ||!request.expected().team().equals(field(row,TEAM))||!request.profile().equals(field(row,PROFILE))
                        ||!request.meeting().equals(field(row,MEETING))||!k.equals(stateKey(parent,field(row,identityField)))
                        ||existing.put(k,row)!=null) throw new IllegalStateException("Invalid native state child relation");
            }
            if(existing.size()>5000) throw new IllegalStateException("Native state child limit");
            if(rows.size()<100)break;
        }
        var records=ServiceLocator.getRecordService();
        for(var cells:desired) {
            String key=cells.get(KEY);var old=existing.remove(key);
            var row=old==null?records.buildRecordInstance(definition):old;
            cells.put(NAME,kind);cells.put(8,kind);cells.put(CAT,"NATIVE");cells.put(SCOPE,parent);
            cells.put(VERSION,"1");cells.put(ENABLED,"Y");cells.put(REV,revision);cells.put(ACL,readers);
            cells.put(TEAM,request.expected().team());cells.put(PROFILE,request.profile());cells.put(MEETING,request.meeting());
            cells.forEach(row::setFieldValue);
            if(old==null)records.createRecordInstance(row);else records.updateRecordInstance(row);
            var saved=store.queryName(definition,eq(KEY,key),2,0,ID,true);
            if(saved.size()!=1)throw new IllegalStateException("Native state child readback failed");
            for(var cell:cells.entrySet())if(!cell.getValue().equals(field(saved.get(0),cell.getKey())))
                throw new IllegalStateException("Native state child field readback failed: "+cell.getKey());
        }
        // Retired projections must not retain access. The source Event is unchanged.
        for(var row:existing.values()) {
            if("N".equals(field(row,ENABLED))&&field(row,ACL).isEmpty())continue;
            row.setFieldValue(ENABLED,"N");row.setFieldValue(ACL,"");records.updateRecordInstance(row);
            var saved=store.queryName(definition,eq(KEY,field(row,KEY)),2,0,ID,true);
            if(saved.size()!=1||!"N".equals(field(saved.get(0),ENABLED))||!field(saved.get(0),ACL).isEmpty())
                throw new IllegalStateException("Retired state child readback failed");
        }
    }

    private String readers(NativeMeetingCommands.Request request) {
        var current=new MembershipReader(store).teamReaders(request.expected().team());
        if(!request.expected().teamRevision().equals(current.teamRevision())
                ||!request.expected().profileRevision().equals(current.profileRevisions().get(request.profile()))
                ||!current.readers().contains(request.actor())) throw new IllegalStateException("Meeting access changed");
        return String.join(",",new TreeSet<>(current.readers()));
    }
    private static void setTime(RecordInstance row,int field,Long ms) {
        if(ms!=null) row.setFieldValue(field,Long.toString(ms/1000));
        else if(!PilotStore.field(row,field).isEmpty()) row.setFieldValue(field,(String)null);
    }
    private static void checkTime(RecordInstance row,int id,Long ms) {
        String value=field(row,id);
        if(ms==null ? !value.isEmpty() : value.isEmpty()||NativeMeetingEventReader.timestamp(value)/1000!=ms/1000)
            throw new IllegalStateException("Meeting state timestamp readback failed: "+id);
    }
}
