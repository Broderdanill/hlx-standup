package com.hlx.standup.server;

import com.bmc.arsys.rx.application.common.ServiceLocator;
import com.bmc.arsys.rx.services.common.*;
import com.bmc.arsys.rx.services.record.RecordService;
import com.bmc.arsys.rx.services.record.domain.RecordInstance;
import java.util.*;
import static com.hlx.standup.server.MeetingMachine.*;

/** Typed native snapshot storage. Header insert claims (scope,version) and command ID.
 * All writes must run inside the resource's RxInstanceTransactional method.
 * Readback rejects incomplete children and inconsistent parent counts. No raw SQL.
 * No existing application records are touched. */
public final class PilotStore {
    static final String PREFIX="com.hlx.standup:Helix Standup Server Pilot ";
    static final int ID=379, KEY=536870913, NAME=536870914, CAT=536870915, SCOPE=536870916, VERSION=536870918, ENABLED=536870919, REV=536871000;
    static final int C1=536871001,C2=536871002,C3=536871003, REORDER=536871010, MEETING=536871019, TYPE=536871021, BASE=536871022, TITLE=536871023, SID=536871026, TEXT=536871027, KIND=536871028, SPEAKER=536871029, QUICK=536871030, PEOPLE=536871031, DONE=536871034, MID=536871037,MNAME=536871038,MLOGIN=536871039,POS=536871040, QUESTION=536871041, STATUS=536871044, LEADER=536871045, START=536871046, END=536871047, READY=536871048, PSTATUS=536871050, SECONDS=536871051, HELP=536871052, TOPIC=536871053, INLINE=536871054, SINCE=536871059, PAUSED=536871060, DIGEST=536871061, MS=536871062;
    private final RecordService records;
    public PilotStore(){this(ServiceLocator.getRecordService());}
    PilotStore(RecordService records){this.records=Objects.requireNonNull(records);}
    static String eq(int field,String value){return "'"+field+"' = \""+key(value)+"\"";}
    static String field(RecordInstance r,int f){return Objects.toString(r.getFieldValue(f),"");}
    static int integer(RecordInstance r,int f){return Integer.parseInt(field(r,f));}
    static Long millis(RecordInstance r,int f){String s=field(r,f);return s.isEmpty()?null:Long.valueOf(s);}
    static boolean flag(RecordInstance r,int f){String v=field(r,f);if(!v.equals("0")&&!v.equals("1"))throw new IllegalStateException("Invalid persisted boolean");return v.equals("1");}
    private static String id(Object raw){
        if(raw instanceof RecordInstance r)return r.getId();
        if(raw instanceof Map<?,?> m){Object value=m.get(Integer.toString(ID));if(value==null)value=m.get(ID);if(value==null)value=m.get("id");if(value instanceof Map<?,?> v)value=v.get("value");return value instanceof String s?s:null;}
        return null;
    }
    /** Query explicit fixed record names and ID only; load typed instances through RecordService. */
    private List<RecordInstance> query(String kind,String qualification,int size,int offset,int sort,boolean asc){
        return queryName(PREFIX+kind,qualification,size,offset,sort,asc);
    }
    List<RecordInstance> queryName(String name,String qualification,int size,int offset,int sort,boolean asc){
        // Use the record-specific DataPage interface from BMC's AccessRecordInstances example.
        // Numeric field IDs are valid for this query type; preserve server-side sort and pagination.
        DataPage page;
        try {
            Map<String,List<String>> params=new HashMap<>();
            params.put("dataPageType",List.of("com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery"));
            params.put("recorddefinition",List.of(name));
            params.put("queryExpression",List.of(qualification));
            params.put("pageSize",List.of(Integer.toString(size)));
            params.put("startIndex",List.of(Integer.toString(offset)));
            params.put("propertySelection",List.of(Integer.toString(ID)));
            params.put("sortBy",List.of((asc?"":"-")+sort));
            page=records.getRecordInstancesByIdDataPage(new DataPageQueryParameters(params));
        } catch (IndexOutOfBoundsException e) {
            throw new IllegalStateException("HS_QUERY_DATAPAGE: invalid native query parameter indexing",e);
        }
        if(page==null||page.getData()==null||page.getData().size()>size)throw new IllegalStateException("Invalid native page");
        List<RecordInstance> out=new ArrayList<>();Set<String> ids=new HashSet<>();
        for(Object raw:page.getData()){String id=id(raw);if(id==null||id.isBlank()||!ids.add(id))throw new IllegalStateException("Missing or repeated native ID");RecordInstance row=records.getRecordInstance(name,id);if(row==null||!id.equals(row.getId())||!name.equals(row.getRecordDefinitionName()))throw new IllegalStateException("Invalid native record");out.add(row);}
        return out;
    }
    RecordInstance latest(String scope){
        scope(scope);List<RecordInstance> rows=query("State",eq(SCOPE,scope),2,0,VERSION,false);
        for(RecordInstance r:rows)if(!scope.equals(field(r,SCOPE))||integer(r,VERSION)<1)throw new IllegalStateException("Invalid scope response");
        if(rows.size()==2&&integer(rows.get(0),VERSION)<=integer(rows.get(1),VERSION))throw new IllegalStateException("Latest revision sorting failed");
        return rows.isEmpty()?null:rows.get(0);
    }
    RecordInstance receipt(String id){List<RecordInstance> rows=query("State",eq(KEY,id),2,0,VERSION,false);if(rows.size()>1||rows.stream().anyMatch(r->!id.equals(field(r,KEY))))throw new IllegalStateException("Duplicate command receipt");return rows.isEmpty()?null:rows.get(0);}
    private List<RecordInstance> children(String kind,String rev,int count,int maximum){
        if(count<0||count>maximum)throw new IllegalStateException("Invalid child count");List<RecordInstance> result=new ArrayList<>();
        for(int offset=0;;offset+=100){List<RecordInstance> page=query(kind,eq(SCOPE,rev),100,offset,POS,true);for(RecordInstance row:page){if(!rev.equals(field(row,SCOPE))||!rev.equals(field(row,REV))||!"Y".equals(field(row,ENABLED))||integer(row,POS)!=result.size())throw new IllegalStateException("Invalid child revision or position");result.add(row);}if(result.size()>count)throw new IllegalStateException("Unexpected children");if(page.size()<100)break;}
        if(result.size()!=count)throw new IllegalStateException("Incomplete native snapshot");return result;
    }
    State read(RecordInstance header){
        if(header==null)return null;
        String scope=scope(field(header,SCOPE)),revision=key(field(header,KEY));if(!revision.equals(field(header,REV))||!"SERVER_PILOT".equals(field(header,CAT))||!"Y".equals(field(header,ENABLED)))throw new IllegalStateException("Invalid native state");
        List<Speaker> speakers=new ArrayList<>();for(RecordInstance r:children("Speaker",revision,integer(header,C1),100))speakers.add(new Speaker(field(r,MID),field(r,MNAME),field(r,MLOGIN),field(r,PSTATUS),integer(r,MS),flag(r,HELP)));
        List<Topic> topics=new ArrayList<>();for(RecordInstance r:children("Topic",revision,integer(header,C2),1000))topics.add(new Topic(field(r,TOPIC),field(r,KIND),field(r,TEXT),field(r,SID),field(r,SPEAKER),field(r,PEOPLE),flag(r,DONE),flag(r,QUICK),flag(r,INLINE)));
        List<String> questions=new ArrayList<>();for(RecordInstance r:children("Question",revision,integer(header,C3),15))questions.add(field(r,QUESTION));
        Long started=millis(header,START),ended=millis(header,END);if(started==null||started<=0||!field(header,STATUS).equals(ended==null?"Open":"Ended")||speakers.isEmpty()||questions.isEmpty())throw new IllegalStateException("Invalid meeting state");
        return checked(new State(scope,integer(header,VERSION),revision,key(field(header,MEETING)),field(header,TITLE),field(header,LEADER),started,ended,millis(header,READY),millis(header,SINCE),flag(header,PAUSED),flag(header,REORDER),speakers,topics,questions));
    }
    private RecordInstance row(String kind,String key,String scope,String rev,int version){RecordInstance r=records.buildRecordInstance(PREFIX+kind);put(r,KEY,key,NAME,kind,CAT,"SERVER_PILOT",SCOPE,scope,REV,rev,VERSION,version,ENABLED,"Y",8,"Isolated server pilot");return r;}
    static void put(RecordInstance r,Object... fields){for(int i=0;i<fields.length;i+=2){Object v=fields[i+1];r.setFieldValue((int)fields[i],v==null?"":v instanceof Boolean b?b?"1":"0":String.valueOf(v));}}
    /** Never catch an exception after the first write: SDK transaction aspect must roll back. */
    void append(State s,String type,String previous,String digest){
        RecordInstance r=row("State",s.revision(),s.scope(),s.revision(),s.version());
        put(r,C1,s.speakers().size(),C2,s.topics().size(),C3,s.questions().size(),TYPE,type,BASE,previous,DIGEST,digest,MEETING,s.meeting(),LEADER,s.leader(),STATUS,s.ended()==null?"Open":"Ended",TITLE,s.name(),START,s.started(),END,s.ended(),READY,s.readyAt(),SINCE,s.activeSince(),PAUSED,s.paused(),REORDER,s.reorder());
        // DB unique index arbitrates concurrent claims across nodes. No JVM locks.
        records.createRecordInstance(r);
        int i=0;for(Speaker sp:s.speakers()){RecordInstance c=row("Speaker",UUID.randomUUID().toString(),s.revision(),s.revision(),1);put(c,POS,i++,MID,sp.id(),MNAME,sp.name(),MLOGIN,sp.login(),PSTATUS,sp.status(),MS,sp.elapsedMs(),SECONDS,sp.elapsedMs()/1000,HELP,sp.help());records.createRecordInstance(c);}
        i=0;for(Topic t:s.topics()){RecordInstance c=row("Topic",UUID.randomUUID().toString(),s.revision(),s.revision(),1);put(c,POS,i++,TOPIC,t.id(),KIND,t.kind(),TEXT,t.text(),SID,t.speakerId(),SPEAKER,t.speaker(),PEOPLE,t.people(),DONE,t.done(),QUICK,t.quick(),INLINE,t.inline());records.createRecordInstance(c);}
        i=0;for(String q:s.questions()){RecordInstance c=row("Question",UUID.randomUUID().toString(),s.revision(),s.revision(),1);put(c,POS,i++,QUESTION,q);records.createRecordInstance(c);}
    }
}
