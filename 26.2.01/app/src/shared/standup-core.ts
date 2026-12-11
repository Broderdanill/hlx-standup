export type TimerMode = 'up' | 'down' | 'off' | 'color';
export interface Member {
    id: string;
    name: string;
    login?: string;
    avatar?: string;
}
export interface Profile {
    template: string;
    customPrompts: string[] | null;
    timer: TimerMode;
    limit: number;
    warning: number;
    random: boolean;
    reorder: boolean;
    layout?: 'focus' | 'overview';
    sound?: boolean;
    inactiveMemberIds?: string[];
    /** Undefined inherits legacy team roster; an empty list grants no access. */
    members?: Member[];
}
export interface Snapshot {
    name: string;
    team: string;
    leaderName?: string;
    members: Member[];
    prompts: string[];
    rules: Profile;
}
export interface Speaker extends Member {
    status: 'waiting' | 'active' | 'done' | 'absent';
    seconds: number;
    elapsedMs?: number;
    help: boolean;
}
export interface Topic {
    id: string;
    kind: 'help' | 'blocker' | 'followup';
    text: string;
    speaker: string;
    speakerId?: string;
    quick?: boolean;
    inline?: boolean;
    people: string;
    done: boolean;
}
export interface Event {
    id: string;
    meeting: string;
    actor: string;
    type: string;
    base: string;
    payload: any;
    at: number;
    order: string;
}
export interface Meeting {
    id: string;
    snapshot: Snapshot;
    queue: Speaker[];
    leader: string;
    leaderName?: string;
    started: number;
    ended: number | null;
    readyAt: number | null;
    activeSince: number | null;
    paused: boolean;
    topics: Topic[];
    revision: string;
    accepted: string[];
    /** Exact persisted duration for a completed reporting snapshot. Never set on live replay. */
    reportedDuration?: number;
}
export const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v));
export function validateProfile(p: Profile) {
    if (p.inactiveMemberIds !== undefined && (!Array.isArray(p.inactiveMemberIds) || p.inactiveMemberIds.length > 100 || p.inactiveMemberIds.some(x => typeof x !== 'string' || !x || x.length > 150) || new Set(p.inactiveMemberIds).size !== p.inactiveMemberIds.length))
        throw Error('Invalid inactive members');
    if (!['up', 'down', 'off', 'color'].includes(p.timer) || !Number.isInteger(p.limit) || !Number.isInteger(p.warning) || p.limit < 0 || p.limit > 3600 || p.warning < 0 || p.warning > p.limit || (p.timer !== 'off' && p.limit < 1) || typeof p.random !== 'boolean' || typeof p.reorder !== 'boolean')
        throw Error('Invalid timer configuration');
    if (p.layout !== undefined && !['focus', 'overview'].includes(p.layout))
        throw Error('Invalid meeting layout');
    if (p.sound !== undefined && typeof p.sound !== 'boolean')
        throw Error('Invalid sound setting');
    if (p.customPrompts !== null)
        validatePrompts(p.customPrompts);
}
export function validatePrompts(p: string[]) {
    if (!Array.isArray(p) || p.length < 1 || p.length > 15 || p.some(x => typeof x !== 'string' || !x.trim() || x.length > 250))
        throw Error('Enter 1–15 questions, max 250 characters each');
}
export const validAvatar = (v: unknown): v is string => typeof v === 'string' && v.length <= 16384 && /^data:image\/jpeg;base64,[A-Za-z0-9+/]+={0,2}$/.test(v);
export function validateMembers(m: Member[]) {
    if (!Array.isArray(m) || !m.length || m.length > 100 || m.some(x => !x.id || (x.avatar !== undefined && !validAvatar(x.avatar)) || !x.name.trim() || x.name.length > 150) || new Set(m.map(x => x.id)).size !== m.length || m.some(x => x.login !== undefined && (typeof x.login !== 'string' || !x.login.trim() || x.login.length > 150 || /[\u0000-\u001f]/.test(x.login))) || new Set(m.filter(x => x.login).map(x => x.login)).size !== m.filter(x => x.login).length)
        throw Error('Enter 1–100 unique participants');
}
export function shuffle<T>(input: T[], rng = Math.random): T[] {
    const a = input.slice();
    for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(rng() * (i + 1));
        [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
}
export function speakerHelp(m: Meeting, id: string) { return m.topics.find(t => t.inline && t.speakerId === id) || m.topics.slice().reverse().find(t => t.kind === 'help' && !t.quick && t.speakerId === id); }
export function active(m: Meeting) { return m.queue.find(x => x.status === 'active'); }
// Time is a projection of persisted server events. Never accrue time after a pause or an end.
function elapsedMilliseconds(m: Meeting, now: number) { const a = active(m); return a ? Math.max(0, (a.elapsedMs ?? a.seconds * 1000) + (m.activeSince === null || m.paused || m.ended !== null ? 0 : Math.max(0, now - m.activeSince))) : 0; }
export function elapsed(m: Meeting, now: number) { return Math.floor(elapsedMilliseconds(m, now) / 1000); }
// Standup duration is wall-clock time through the last speaker (or an early end).
// The actual end timestamp remains independent: parking-lot discussion may continue.
export function meetingSeconds(m: Meeting, now: number) { if (m.ended !== null && m.reportedDuration !== undefined) return m.reportedDuration; const stop = m.readyAt ?? m.ended ?? now; return Math.max(0, Math.floor((stop - m.started) / 1000)); }
export function clock(m: Meeting, now: number) { const sec = elapsed(m, now), r = m.snapshot.rules; return { sec, remaining: r.limit - sec, tone: r.timer === 'off' ? 'neutral' : sec >= r.limit ? 'red' : sec >= r.warning ? 'amber' : 'green', progress: r.limit ? Math.min(1, sec / r.limit) : 0 }; }
export function fmt(s: number) { return `${Math.floor(Math.abs(s) / 60).toString().padStart(2, '0')}:${(Math.abs(s) % 60).toString().padStart(2, '0')}`; }
function freeze(m: Meeting, t: number) {
    const a = active(m);
    if (a) {
        a.elapsedMs = elapsedMilliseconds(m, t);
        a.seconds = Math.floor(a.elapsedMs / 1000);
    }
    m.activeSince = null;
}
function next(m: Meeting, t: number, status: 'done' | 'waiting' | 'absent' = 'done') {
    const a = active(m);
    freeze(m, t);
    if (a) {
        a.status = status;
        if (status === 'waiting') {
            m.queue = m.queue.filter(x => x !== a);
            m.queue.push(a);
        }
    }
    const n = m.queue.find(x => x.status === 'waiting');
    if (n) {
        n.status = 'active';
        m.readyAt = null;
        m.activeSince = m.paused ? null : t;
    }
    else {
        m.paused = false;
        m.readyAt = t;
    }
}
/** Deterministic reconstruction from server-ordered events; no browser clock or I/O in replay. */
export function replay(events: Event[]): Meeting[] {
    const meetings: Meeting[] = [];
    const byId = new Map<string, Meeting>();
    let open: Meeting | undefined;
    const lastControl = new Map<string, number>();
    const seen = new Set<string>();
    for (const e of events.slice().sort((a, b) => a.order.localeCompare(b.order) || a.id.localeCompare(b.id))) {
        if (seen.has(e.id) || !Number.isFinite(e.at) || e.at < 0 || typeof e.actor !== 'string' || !e.actor.trim())
            continue;
        seen.add(e.id);
        try {
            if (e.type === 'start') {
                if (open || byId.has(e.meeting))
                    continue;
                const s: Snapshot = clone(e.payload);
                validateProfile(s.rules);
                validatePrompts(s.prompts);
                validateMembers(s.members);
                const m: Meeting = { id: e.meeting, snapshot: s, queue: s.members.map(x => ({ ...x, status: 'waiting', seconds: 0, help: false })), leader: e.actor, leaderName: typeof s.leaderName === 'string' && s.leaderName.length <= 150 ? s.leaderName : undefined, started: e.at, ended: null, readyAt: null, activeSince: null, paused: false, topics: [], revision: e.id, accepted: [e.id] };
                next(m, e.at);
                lastControl.set(m.id, e.at);
                meetings.push(m);
                byId.set(m.id, m);
                open = m;
                continue;
            }
            const m = byId.get(e.meeting);
            if (!m)
                continue;
            const p = e.payload || {};
            const t = Math.max(m.started, e.at, m.activeSince ?? 0, lastControl.get(m.id) ?? m.started);
            if (e.type === 'topic') {
                if (m.ended !== null || !['help', 'blocker', 'followup'].includes(p.kind) || typeof p.text !== 'string' || !p.text.trim() || p.text.length > 500)
                    continue;
                if (p.quick === true) {
                    if (!m.queue.some(x => x.id === p.speakerId))
                        continue;
                    if (m.topics.some(x => x.quick && x.kind === p.kind && x.speakerId === p.speakerId && !x.done)) {
                        m.accepted.push(e.id);
                        continue;
                    }
                }
                m.topics.push({ id: e.id, kind: p.kind, text: p.text, speaker: String(p.speaker || ''), speakerId: String(p.speakerId || ''), quick: p.quick === true, people: String(p.people || '').slice(0, 500), done: false });
                if (p.kind === 'help' || p.kind === 'blocker') {
                    const a = m.queue.find(x => x.id === p.speakerId);
                    if (a)
                        a.help = true;
                }
                m.accepted.push(e.id);
                continue;
            }
            if (e.type === 'speakerHelp') {
                if (m.ended !== null || typeof p.text !== 'string' || p.text.length > 500 || !m.queue.some(x => x.id === p.speakerId))
                    continue;
                const speaker = m.queue.find(x => x.id === p.speakerId)!;
                const existing = speakerHelp(m, speaker.id);
                // Compare both identity and previous value so simultaneous edits cannot silently overwrite one another.
                if ((existing?.id || '') !== p.previousId || (existing?.text || '') !== p.previousText)
                    continue;
                if (!p.text.trim()) {
                    if (!existing)
                        continue;
                    m.topics = m.topics.filter(x => x.id !== existing.id);
                    speaker.help = m.topics.some(x => !x.done && (x.kind === 'help' || x.kind === 'blocker') && x.speakerId === speaker.id);
                    m.accepted.push(e.id);
                    continue;
                }
                if (existing) {
                    existing.text = p.text;
                    existing.inline = true;
                    existing.done = false;
                }
                else
                    m.topics.push({ id: e.id, kind: 'help', text: p.text, speaker: speaker.name, speakerId: speaker.id, inline: true, people: '', done: false });
                speaker.help = true;
                m.accepted.push(e.id);
                continue;
            }
            if (e.type === 'resolve') {
                const item = m.topics.find(x => x.id === p.id);
                if (!item)
                    continue;
                if (typeof p.done !== 'boolean')
                    continue;
                item.done = p.done;
                for (const s of m.queue)
                    s.help = m.topics.some(x => !x.done && (x.kind === 'help' || x.kind === 'blocker') && x.speakerId === s.id);
                m.accepted.push(e.id);
                continue;
            }
            if (m.ended !== null || e.base !== m.revision)
                continue;
            if (e.type === 'takeover') {
                if (e.actor === m.leader || !m.queue.some(x => x.login === e.actor && x.status !== 'absent'))
                    continue;
                m.leader = e.actor;
                m.leaderName = m.queue.find(x => x.login === e.actor)?.name;
                lastControl.set(m.id, t);
                m.revision = e.id;
                m.accepted.push(e.id);
                continue;
            }
            if (e.actor !== m.leader)
                continue;
            switch (e.type) {
                case 'next':
                    if (!active(m))
                        continue;
                    next(m, t);
                    break;
                case 'previous': {
                    const a = active(m);
                    const i = a ? m.queue.indexOf(a) : m.queue.length;
                    const previous = m.queue.slice(0, i).reverse().find(x => x.status === 'done');
                    if (!previous)
                        continue;
                    freeze(m, t);
                    if (a)
                        a.status = 'waiting';
                    previous.status = 'active';
                    m.readyAt = null;
                    m.paused = false;
                    m.activeSince = t;
                    break;
                }
                case 'skip':
                    if (!active(m) || !m.queue.some(x => x.status === 'waiting'))
                        continue;
                    next(m, t, 'waiting');
                    break;
                case 'pause':
                    if (m.paused || !active(m))
                        continue;
                    freeze(m, t);
                    m.paused = true;
                    break;
                case 'resume':
                    if (!m.paused || !active(m))
                        continue;
                    m.paused = false;
                    m.activeSince = t;
                    break;
                case 'reorder': {
                    if (!m.snapshot.rules.reorder || !Array.isArray(p.ids))
                        continue;
                    const waiting = m.queue.filter(x => x.status === 'waiting');
                    if (p.ids.length !== waiting.length || new Set(p.ids).size !== waiting.length || p.ids.some((id: string) => !waiting.some(x => x.id === id)))
                        continue;
                    let i = 0;
                    const sorted = p.ids.map((id: string) => waiting.find(x => x.id === id)!);
                    m.queue = m.queue.map(x => x.status === 'waiting' ? sorted[i++] : x);
                    break;
                }
                case 'absent': {
                    const a = m.queue.find(x => x.id === p.id);
                    if (!a || a.status !== 'waiting')
                        continue;
                    a.status = 'absent';
                    break;
                }
                case 'return': {
                    const a = m.queue.find(x => x.id === p.id);
                    if (!a || a.status !== 'absent')
                        continue;
                    a.status = 'waiting';
                    if (!active(m))
                        next(m, t);
                    break;
                }
                case 'add': {
                    const a = p.member as Member;
                    validateMembers([a]);
                    if (m.queue.some(x => x.id === a.id || !!a.login && x.login === a.login) || m.queue.length >= 100)
                        continue;
                    m.queue.push({ ...a, status: 'waiting', seconds: 0, help: false });
                    if (!active(m))
                        next(m, t);
                    break;
                }
                case 'transfer':
                    if (typeof p.actor !== 'string' || !p.actor.trim())
                        continue;
                    m.leader = p.actor;
                    m.leaderName = m.queue.find(x => x.login === p.actor)?.name;
                    break;
                case 'end':
                    freeze(m, t);
                    if (active(m))
                        active(m)!.status = 'waiting';
                    m.ended = t;
                    m.paused = false;
                    open = undefined;
                    break;
                default: continue;
            }
            lastControl.set(m.id, t);
            m.revision = e.id;
            m.accepted.push(e.id);
        }
        catch {
            continue;
        }
    }
    return meetings;
}
