import { Meeting, Speaker, Topic } from './standup-core';
import { MeetingResult } from './meeting-result';
import { stableValue } from './record-port';

/** An archived report is a read-only projection, never a command/event authority. */
export function reportMeeting(r: MeetingResult): Meeting {
    const integer = (v: unknown) => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
    if (!r.meeting || !r.team || !r.profile || !r.sourceRevision || r.meetingStatus !== 'Ended' ||
        !integer(r.startTime) || !integer(r.endTime) || r.endTime < r.startTime || !integer(r.duration) ||
        r.duration > r.endTime-r.startTime+1 || !integer(r.sourceCount) || r.sourceCount < 1 ||
        (r.readyTime !== null && (!integer(r.readyTime) || r.readyTime < r.startTime || r.readyTime > r.endTime)))
        throw Error('Invalid meeting result');
    const ids = new Set<string>();
    const queue: Speaker[] = r.participants.map(p => {
        if (!p.memberId || !p.memberName || ids.has(p.memberId) || !integer(p.speakingSeconds) ||
            !['waiting','done','absent'].includes(p.participantStatus) || ![0,1].includes(p.helpFlag))
            throw Error('Invalid meeting participant result');
        ids.add(p.memberId);
        return {id:p.memberId,name:p.memberName,...(p.memberLogin?{login:p.memberLogin}:{}),status:p.participantStatus as Speaker['status'],seconds:p.speakingSeconds,help:p.helpFlag===1};
    });
    const topicIds = new Set<string>();
    const topics: Topic[] = r.help.map(t => {
        if (!t.topicId || topicIds.has(t.topicId) || !['help','blocker','followup'].includes(t.kind) ||
            ![t.done,t.quick,t.inlineFlag].every(v=>v===0||v===1)) throw Error('Invalid meeting help result');
        topicIds.add(t.topicId);
        return {id:t.topicId,kind:t.kind as Topic['kind'],text:t.text,speaker:t.speaker,speakerId:t.speakerId,people:t.people,done:t.done===1,quick:t.quick===1,inline:t.inlineFlag===1};
    });
    return {id:r.meeting,snapshot:{name:r.meetingName,team:r.teamName,leaderName:r.leaderName,members:queue.map(p=>({id:p.id,name:p.name,login:p.login})),prompts:[],rules:{template:'',customPrompts:null,timer:'off',limit:0,warning:0,random:false,reorder:false}},queue,leader:r.leaderLogin,leaderName:r.leaderName,started:r.startTime*1000,ended:r.endTime*1000,readyAt:r.readyTime===null?null:r.readyTime*1000,activeSince:null,paused:false,topics,revision:r.sourceRevision,accepted:[],reportedDuration:r.duration};
}
/** Duplicate copies may exist during migration or archival. Conflicting copies are NOT. */
export function mergeReports(active: MeetingResult[], archive: MeetingResult[]): MeetingResult[] {
    const byId = new Map<string,MeetingResult>();
    for (const r of [...active,...archive]) {
        reportMeeting(r); // validate both copies, including children
        const old=byId.get(r.meeting);
        if(old && stableValue(old)!==stableValue(r)) throw Error('Conflicting meeting results');
        byId.set(r.meeting,r);
    }
    return Array.from(byId.values());
}
/** Date qualifications use AR timestamps in integer seconds, no client-provided expression text. */
export function periodStart(period: string, now=Date.now()): number {
    if(period==='all') return 0;
    if(!['7','30','90','365'].includes(period)) throw Error('Invalid reporting period');
    return Math.max(0,Math.floor(now/1000)-Number(period)*86400);
}
