/** Admin-only pilot transport contract. No production event fallback or token handling. */
export interface PilotSpeaker { id:string; name:string; status:string; elapsedMs:number; help:boolean }
export interface PilotState { scope:string; version:number; revision:string; name:string; leader:string; started:number; ended:number|null; speakers:PilotSpeaker[]; questions:string[]; }
export interface PilotReply { version:number; state?:PilotState; replayed?:boolean }
export interface PilotCommand { commandId:string; expectedVersion:number; type:string; payload:Record<string,unknown> }
export function pilotPath(scope:string):string {
    if(!/^PILOT-[A-Za-z0-9_-]{1,60}$/.test(scope)) throw Error('Invalid pilot scope');
    return '/api/com.hlx.standup/server-pilot/'+encodeURIComponent(scope);
}
export function pilotReply(raw:unknown,scope:string):PilotReply {
    if(!raw||typeof raw!=='object') throw Error('Invalid pilot response');
    const r=raw as PilotReply;
    if(!Number.isSafeInteger(r.version)||r.version<0) throw Error('Invalid pilot version');
    if(r.version===0){if(r.state)throw Error('Unexpected pilot state');return {version:0};}
    const s=r.state;
    if(!s||s.scope!==scope||s.version!==r.version||typeof s.revision!=='string'||typeof s.name!=='string'||typeof s.leader!=='string'||!Number.isFinite(s.started)||!(s.ended===null||Number.isFinite(s.ended))||!Array.isArray(s.speakers)||!Array.isArray(s.questions)||!s.speakers.length||s.speakers.length>100||s.speakers.some(p=>!p||typeof p.id!=='string'||typeof p.name!=='string'||!['active','done','waiting','absent'].includes(p.status)||!Number.isFinite(p.elapsedMs)||p.elapsedMs<0)||s.questions.some(q=>typeof q!=='string'))throw Error('Invalid pilot state');
    return r;
}
