package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.action.domain.Action;
import com.bmc.arsys.rx.services.action.domain.ActionParameter;
import com.bmc.arsys.rx.services.common.Service;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod;
import com.bmc.arsys.rx.services.common.annotation.AccessControlledMethod.AuthorizationLevel;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import static com.hlx.standup.server.DirectMeetingRows.*;
import static com.hlx.standup.server.MeetingMachine.*;
import static com.hlx.standup.server.PilotStore.eq;
import static com.hlx.standup.server.PilotStore.field;
import static com.hlx.standup.server.PilotStore.ID;

/** Sandbox direct-start candidate. All data is derived under the caller's own native
 * access. The only writes are native Rules and Process record actions. No general
 * create/update operation or user-supplied ACL, field map, timestamp or identity.
 * Separate records avoid changing the existing event workflow before native acceptance.
 */
public class DirectMeetingStartService implements Service {
    static final String NS=RlsResource.NS, H=NS+"Direct Meeting", P=NS+"Direct Participant", Q=NS+"Direct Question";
    static final int ACL=536871090, PUBLISH=536871068, DIGEST=536871061, TEAM_REV=536871058, PROFILE_REV=536871055;
    private static final java.util.logging.Logger LOG=java.util.logging.Logger.getLogger(DirectMeetingStartService.class.getName());
    private static void phase(String step){LOG.info("HS_DIRECT_START phase="+step);}
    private static <T> T traced(String step,java.util.function.Supplier<T> action){
        phase(step+"-entered");
        try{T result=action.get();phase(step+"-accepted");return result;}
        catch(RuntimeException e){LOG.warning("HS_DIRECT_START phase="+step+"-failed type="+e.getClass().getSimpleName());throw e;}
    }
    static final String DESCRIPTION="Direct meeting sandbox";
    private static String actor(){return text(AccessResource.nativeLogin(null),150,true);}
    private static String testMeeting(String s){if(s==null||!s.matches("HSQA-[a-f0-9]{32}"))throw new Rejected("Sandbox direct meeting key required");return s;}
    private static void require(boolean value,String reason){if(!value)throw new Rejected(reason);}
    private static String sha(String s){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8)));}catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}}
    private static String digest(Rows rows){
        var b=new StringBuilder();
        var all=new ArrayList<Map<Integer,String>>();all.add(rows.header());all.addAll(rows.participants());all.addAll(rows.questions());all.addAll(rows.help());
        for(var row:all){b.append('{');new TreeMap<>(row).forEach((id,value)->b.append(id).append(':').append(value.length()).append(':').append(value).append(';'));b.append('}');}
        return sha(b.toString());
    }
    private record Plan(DirectMeetingState.Snapshot state,Rows rows,MembershipReader.MeetingAccess grant,String readers,String digest) {}
    private static Plan plan(PilotStore store,String user,String profile,String meeting,long now){
        key(profile);testMeeting(meeting);
        var members=new MembershipReader(store);
        var grant=members.meetingAccess(user,profile).orElseThrow(()->new Rejected("Meeting membership required"));
        var request=new NativeMeetingCommands.Request(meeting,profile,user,meeting,"start","",grant);
        var config=new NativeMeetingStartSnapshot(store).preview(request);
        // Stable random order for a given server-validated meeting identity. Never
        // accept names, the queue, questions or timing from submitted child rows.
        var attendees=new ArrayList<>(config.attendees());
        if(config.settings().random())attendees.sort(Comparator.comparing(a->sha(meeting+"\0"+a.id())));
        else attendees.sort(Comparator.comparing(MeetingEventRows.Participant::id));
        var people=attendees.stream().map(a->Map.of("id",a.id(),"name",a.name(),"login",Objects.toString(a.login(),""))).toList();
        var state=DirectMeetingState.start(new DirectMeetingState.Identity(grant.team(),profile,meeting),user,
            Map.of("name",config.settings().meetingName(),"members",people,"questions",config.questions(),"reorder",config.settings().reorder()),now,
            (login,team,p)->user.equals(login)&&grant.team().equals(team)&&profile.equals(p)&&members.meetingAccess(login,p).filter(grant::equals).isPresent());
        var group=members.teamReaders(grant.team());
        require(group.readers().contains(user)&&group.teamRevision().equals(grant.teamRevision())&&grant.profileRevision().equals(group.profileRevisions().get(profile)),"Meeting membership changed");
        require(group.readers().size()<=200,"Too many readers");
        var folded=new HashSet<String>();
        for(String login:group.readers())require(!login.isBlank()&&login.equals(login.strip())&&login.length()<=150&&!login.contains(",")&&login.chars().noneMatch(c->c<32)&&folded.add(login.toLowerCase(Locale.ROOT)),"Invalid team reader");
        var rows=encodeRows(state);return new Plan(state,rows,grant,String.join(",",new TreeSet<>(group.readers())),digest(rows));
    }
    private static void basic(RecordInstance row,String user,Set<String> kinds){
        require(row!=null&&kinds.contains(row.getRecordDefinitionName())&&user.equals(field(row,2))&&DESCRIPTION.equals(field(row,8))&&field(row,ACL).isEmpty(),"Invalid direct transaction input");
    }
    private static Map<Integer,String> headerFields(Plan p){
        var f=new TreeMap<>(p.rows.header());f.put(STATUS,"Preparing");f.put(PUBLISH,"0");f.put(DIGEST,p.digest);f.put(TEAM_REV,p.grant.teamRevision());f.put(PROFILE_REV,p.grant.profileRevision());f.put(ACL,p.readers);return f;
    }
    @Action(name="Prepare Direct Meeting Start")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Fields prepare(@ActionParameter(name="Meeting Record") RecordInstance row){
        return traced("validate-header",()->prepareInternal(row));
    }
    private Fields prepareInternal(RecordInstance row){
        String user=actor();basic(row,user,Set.of(H));
        var store=new PilotStore();String meeting=testMeeting(field(row,MEETING)),profile=key(field(row,PROFILE));
        // The database also has a unique scope index: never create two sandbox
        // direct headers for the same profile. No automatic retry or cleanup.
        require(store.queryName(H,eq(SCOPE,profile),2,0,ID,true).isEmpty(),"Direct meeting already exists for profile");
        var p=plan(store,user,profile,meeting,System.currentTimeMillis()/1000*1000);
        return new Fields(headerFields(p));
    }
    private static long startTime(RecordInstance row){
        String s=DirectMeetingReader.nativeField(row,START);
        try{return Math.multiplyExact(Long.parseLong(s),1000L)+Integer.parseInt(field(row,START_MS));}catch(ArithmeticException|NumberFormatException e){throw new Rejected("Invalid native start time");}
    }
    private static Plan existing(PilotStore store,String user,RecordInstance row){
        require(row!=null&&H.equals(row.getRecordDefinitionName())&&user.equals(field(row,2))&&user.equals(field(row,LEADER))&&HEADER.equals(field(row,CAT))&&"Preparing".equals(field(row,STATUS)),"Direct meeting is not owned and preparing");
        var p=plan(store,user,field(row,PROFILE),field(row,MEETING),startTime(row));
        // Verify all derived fields (except the ACL input, which is not readable
        // by the user, and the publication request, which is the only mutable field).
        for(var f:headerFields(p).entrySet())if(f.getKey()!=ACL&&f.getKey()!=PUBLISH)
            if(!f.getValue().equals(DirectMeetingReader.nativeField(row,f.getKey()))){
                LOG.warning("HS_DIRECT_START phase=header-mismatch field="+f.getKey());
                throw new Rejected("Direct meeting configuration or header changed");
            }
        return p;
    }
    private static RecordInstance byKey(PilotStore store,String k){
        var rows=store.queryName(H,eq(KEY,key(k)),2,0,ID,true);
        require(rows.size()==1,"Direct meeting unavailable");return rows.get(0);
    }
    /** Direct process admission; the ON_CREATE rule independently rechecks it. */
    @Action(name="Validate Direct Meeting Input")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public StartInput validateInput(@ActionParameter(name="Profile ID") String profile,
                                    @ActionParameter(name="Meeting ID") String meeting){
        return traced("validate-process-input",()->{
            String user=actor();key(profile);testMeeting(meeting);var store=new PilotStore();
            require(store.queryName(H,eq(SCOPE,profile),2,0,ID,true).isEmpty(),"Direct meeting already exists for profile");
            plan(store,user,profile,meeting,System.currentTimeMillis()/1000*1000);
            return new StartInput(user);
        });
    }
    public static final class StartInput {
        private final String actor;
        StartInput(String actor){this.actor=actor;}
        public String getActor(){return actor;}
    }
    /** Resolve the freshly created header under native RLS, without depending on
     * undocumented Create Record output-map representation. Validate exact identity. */
    @Action(name="Read Direct Meeting By Identity")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Children readByIdentity(@ActionParameter(name="Profile ID") String profile,
                                   @ActionParameter(name="Meeting ID") String meeting){
        return traced("read-by-identity",()->{
            String user=actor();key(profile);testMeeting(meeting);var store=new PilotStore();
            var rows=store.queryName(H,eq(SCOPE,profile),2,0,ID,true);
            require(rows.size()==1,"Direct meeting unavailable");var row=rows.get(0);
            require(profile.equals(field(row,PROFILE))&&meeting.equals(field(row,MEETING)),"Direct meeting identity mismatch");
            var p=existing(store,user,row);
            return new Children(p.rows.header().get(KEY),user,row.getId(),p.rows.participants().size(),p.rows.questions().size());
        });
    }
    @Action(name="Read Prepared Direct Meeting")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Children readPrepared(@ActionParameter(name="Meeting Record ID") String id){
        return traced("read-prepared",()->readPreparedInternal(id));
    }
    private Children readPreparedInternal(String id){
        String user=actor();id=key(id);var row=ServiceLocator.getRecordService().getRecordInstance(H,id);
        require(row!=null&&id.equals(row.getId()),"Direct meeting unavailable");var p=existing(new PilotStore(),user,row);
        return new Children(p.rows.header().get(KEY),user,row.getId(),p.rows.participants().size(),p.rows.questions().size());
    }
    @Action(name="Prepare Direct Meeting Child")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public Fields child(@ActionParameter(name="Child Record") RecordInstance row){
        return traced("validate-child",()->childInternal(row));
    }
    private Fields childInternal(RecordInstance row){
        String user=actor();basic(row,user,Set.of(P,Q));var store=new PilotStore();var parent=byKey(store,field(row,SCOPE));var p=existing(store,user,parent);
        int pos;
        try{pos=Integer.parseInt(field(row,POS));}catch(NumberFormatException e){throw new Rejected("Invalid child position");}
        var list=P.equals(row.getRecordDefinitionName())?p.rows.participants():p.rows.questions();
        require(pos>=0&&pos<list.size(),"Invalid child position");
        var result=new TreeMap<>(list.get(pos));result.put(ACL,p.readers);return new Fields(result);
    }
    @Action(name="Confirm Direct Meeting Publication")
    @AccessControlledMethod(authorization=AuthorizationLevel.ValidUser)
    public String publish(@ActionParameter(name="Meeting Record") RecordInstance change){
        return traced("publish",()->publishInternal(change));
    }
    private String publishInternal(RecordInstance change){
        String user=actor();require(change!=null&&H.equals(change.getRecordDefinitionName())&&"1".equals(DirectMeetingReader.normalize(PUBLISH,field(change,PUBLISH))),"Invalid publication request");
        var row=ServiceLocator.getRecordService().getRecordInstance(H,key(change.getId()));var store=new PilotStore();var p=existing(store,user,row);
        var stored=new DirectMeetingReader(store,true).loadPreparing(user,p.state.header().identity()).orElseThrow(()->new Rejected("Direct meeting children unavailable"));
        require(stored.equals(p.state),"Direct meeting children differ from the expected native snapshot");
        require(new MembershipReader(store).meetingAccess(user,p.state.header().identity().profile()).filter(p.grant::equals).isPresent(),"Membership changed before publication");
        return "Running";
    }
    public static final class Children {
        private final String key,actor,recordId;private final List<String> participants,questions;
        Children(String key,String actor,String recordId,int p,int q){this.key=key;this.actor=actor;this.recordId=recordId;participants=positions(p);questions=positions(q);}
        private static List<String> positions(int n){return java.util.stream.IntStream.range(0,n).mapToObj(Integer::toString).toList();}
        public String getKey(){return key;} public String getActor(){return actor;} public String getRecordId(){return recordId;} public List<String> getParticipants(){return participants;} public List<String> getQuestions(){return questions;}
    }
    public static final class Fields {
        private final Map<Integer,String> values;
        Fields(Map<Integer,String> f){values=Map.copyOf(f);}
        Map<Integer,String> fields(){return values;}
        private String s(int f){return values.get(f);}
        private Integer i(int f){String v=s(f);return v==null||v.isEmpty()?null:Integer.valueOf(v);}
        private Long l(int f){String v=s(f);return v==null||v.isEmpty()?null:Long.valueOf(v);}
        private Boolean b(int f){String v=s(f);return v==null||v.isEmpty()?null:"1".equals(v);}
        public Integer getF536870918(){return i(536870918);}
        public Integer getF536871001(){return i(536871001);}
        public Integer getF536871002(){return i(536871002);}
        public Integer getF536871003(){return i(536871003);}
        public Integer getF536871040(){return i(536871040);}
        public Integer getF536871051(){return i(536871051);}
        public Integer getF536871062(){return i(536871062);}
        public Integer getF536871064(){return i(536871064);}
        public Integer getF536871065(){return i(536871065);}
        public Integer getF536871066(){return i(536871066);}
        public Integer getF536871067(){return i(536871067);}
        public Integer getF536871068(){return i(536871068);}
        public Long getF536871046(){return l(536871046);}
        public Long getF536871047(){return l(536871047);}
        public Long getF536871048(){return l(536871048);}
        public Long getF536871063(){return l(536871063);}
        public Boolean getF536871010(){return b(536871010);}
        public Boolean getF536871052(){return b(536871052);}
        public Boolean getF536871060(){return b(536871060);}
        public String getF536870913(){return s(536870913);}
        public String getF536870914(){return s(536870914);}
        public String getF536870915(){return s(536870915);}
        public String getF536870916(){return s(536870916);}
        public String getF536870919(){return s(536870919);}
        public String getF536871000(){return s(536871000);}
        public String getF536871016(){return s(536871016);}
        public String getF536871017(){return s(536871017);}
        public String getF536871019(){return s(536871019);}
        public String getF536871023(){return s(536871023);}
        public String getF536871037(){return s(536871037);}
        public String getF536871038(){return s(536871038);}
        public String getF536871039(){return s(536871039);}
        public String getF536871041(){return s(536871041);}
        public String getF536871044(){return s(536871044);}
        public String getF536871045(){return s(536871045);}
        public String getF536871050(){return s(536871050);}
        public String getF536871055(){return s(536871055);}
        public String getF536871058(){return s(536871058);}
        public String getF536871061(){return s(536871061);}
        public String getF536871090(){return s(536871090);}
    }
}
