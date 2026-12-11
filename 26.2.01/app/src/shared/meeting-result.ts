import { Meeting, meetingSeconds } from './standup-core';
/** Completed meeting reporting snapshot. Never used as live state or an authorization source. */
export interface MeetingResult {
    meeting: string;
    team: string;
    profile: string;
    meetingName: string;
    teamName: string;
    leaderLogin: string;
    leaderName: string;
    meetingStatus: 'Ended';
    startTime: number;
    endTime: number;
    readyTime: number | null;
    duration: number;
    sourceRevision: string;
    sourceCount: number;
    participants: {
        memberId: string;
        memberName: string;
        memberLogin: string;
        participantStatus: string;
        speakingSeconds: number;
        helpFlag: number;
    }[];
    help: {
        topicId: string;
        kind: string;
        text: string;
        speaker: string;
        speakerId: string;
        people: string;
        done: number;
        quick: number;
        inlineFlag: number;
    }[];
}
export function completedResult(m: Meeting, team: string, profile: string): MeetingResult {
    if (m.ended === null)
        throw Error('Cannot materialize a running meeting');
    const sec = (n: number) => Math.floor(n / 1000);
    return { meeting: m.id, team, profile, meetingName: m.snapshot.name, teamName: m.snapshot.team, leaderLogin: m.leader, leaderName: m.leaderName || m.queue.find(x => x.login === m.leader)?.name || m.leader, meetingStatus: 'Ended', startTime: sec(m.started), endTime: sec(m.ended), readyTime: m.readyAt === null ? null : sec(m.readyAt), duration: meetingSeconds(m, m.ended), sourceRevision: m.revision, sourceCount: m.accepted.length, participants: m.queue.map(x => ({ memberId: x.id, memberName: x.name, memberLogin: x.login || '', participantStatus: x.status, speakingSeconds: x.seconds, helpFlag: x.help ? 1 : 0 })), help: m.topics.map(x => ({ topicId: x.id, kind: x.kind, text: x.text, speaker: x.speaker || '', speakerId: x.speakerId || '', people: x.people || '', done: x.done ? 1 : 0, quick: x.quick ? 1 : 0, inlineFlag: x.inline ? 1 : 0 })) };
}
