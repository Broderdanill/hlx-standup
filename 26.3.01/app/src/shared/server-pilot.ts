/** Admin-only pilot transport contract. No production event fallback or token handling. */
export interface PilotSpeaker { id:string; name:string; login:string; status:string; elapsedMs:number; help:boolean }
export interface PilotTopic {id:string; kind:string; text:string; speakerId:string; speaker:string; people:string; done:boolean; quick:boolean; inline:boolean}
export interface PilotState { scope:string; version:number; revision:string; meeting:string; name:string; leader:string; started:number; ended:number|null; readyAt:number|null; activeSince:number|null; paused:boolean; reorder:boolean; speakers:PilotSpeaker[]; topics:PilotTopic[]; questions:string[]; }
export interface PilotReply { version:number; state?:PilotState; replayed?:boolean }
export interface PilotCommand { commandId:string; expectedVersion:number; type:string; payload:Record<string,unknown> }
export function pilotPath(scope:string):string {
    if(!/^PILOT-[A-Za-z0-9_-]{1,60}$/.test(scope)) throw Error('Invalid pilot scope');
    return '/api/com.hlx.standup/server-pilot/'+encodeURIComponent(scope);
}
const key=(v:unknown):v is string=>typeof v==='string'&&/^[A-Za-z0-9_-]{1,90}$/.test(v);
const text=(v:unknown,max:number,required=false):v is string=>typeof v==='string'&&v.length<=max&&(!required||!!v.trim());
const time=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>0;
export function pilotReply(raw:unknown,scope:string):PilotReply {
    if(!raw||typeof raw!=='object') throw Error('Invalid pilot response');
    const r=raw as PilotReply;
    if(!Number.isSafeInteger(r.version)||r.version<0||(r.replayed!==undefined&&typeof r.replayed!=='boolean')) throw Error('Invalid pilot version');
    if(r.version===0){if(r.state||r.replayed)throw Error('Unexpected pilot state');return {version:0};}
    const s=r.state;
    if(!s||s.scope!==scope||s.version!==r.version||!key(s.revision)||!key(s.meeting)||!text(s.name,150,true)||!text(s.leader,150,true)||!time(s.started)||typeof s.paused!=='boolean'||typeof s.reorder!=='boolean'||![s.ended,s.readyAt,s.activeSince].every(v=>v===null||time(v)&&v>=s.started&&(s.ended===null||v<=s.ended))||!Array.isArray(s.speakers)||!Array.isArray(s.questions)||!Array.isArray(s.topics)||!s.speakers.length||s.speakers.length>100||!s.questions.length||s.questions.length>15||s.topics.length>1000||s.speakers.some(p=>!p||!key(p.id)||!text(p.name,150,true)||!text(p.login,150)||!['active','done','waiting','absent'].includes(p.status)||!Number.isSafeInteger(p.elapsedMs)||p.elapsedMs<0||p.elapsedMs>86400000||typeof p.help!=='boolean')||s.questions.some(q=>!text(q,250,true)))throw Error('Invalid pilot state');
    const ids=new Set(s.speakers.map(p=>p.id)),logins=s.speakers.map(p=>p.login).filter(Boolean);
    if(ids.size!==s.speakers.length||new Set(logins).size!==logins.length||s.topics.some(t=>!t||!key(t.id)||!['help','blocker','followup'].includes(t.kind)||!text(t.text,500,true)||!text(t.speakerId,90)||!!t.speakerId&&!ids.has(t.speakerId)||!text(t.speaker,150)||!text(t.people,500)||typeof t.done!=='boolean'||typeof t.quick!=='boolean'||typeof t.inline!=='boolean'||t.quick&&!t.speakerId)||new Set(s.topics.map(t=>t.id)).size!==s.topics.length)throw Error('Invalid pilot relations');
    if(s.speakers.some(p=>p.help!==s.topics.some(t=>!t.done&&t.speakerId===p.id&&['help','blocker'].includes(t.kind))))throw Error('Invalid help projection');
    const active=s.speakers.filter(p=>p.status==='active').length,waiting=s.speakers.some(p=>p.status==='waiting');
    if(active>1||s.ended!==null&&(active!==0||s.paused||s.activeSince!==null)||s.ended===null&&(active===0&&(waiting||s.readyAt===null||s.paused)||active===1&&s.readyAt!==null)||(s.activeSince!==null)!==(active===1&&!s.paused&&s.ended===null))throw Error('Invalid pilot timing');
    return r;
}
