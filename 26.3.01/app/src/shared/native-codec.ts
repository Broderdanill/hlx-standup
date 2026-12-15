import { F, val, dateMs } from './record-port';
import { N, NativeKey, nativeFields } from './native-schema';
export type Cells = Partial<Record<NativeKey, any>>;
export interface ChildSet {
    kind: string;
    count: NativeKey;
    rows: Cells[];
}
export interface NativeWrite {
    cells: Cells;
    children: ChildSet[];
}
export const bool = (v: any) => v === true || v === 1 || v === '1';
const text = (v: any) => String(v ?? '');
const b = (v: any) => v == null ? null : v ? 1 : 0;
const member = (m: any): Cells => ({ memberId: m.id, memberName: m.name, memberLogin: m.login ?? null });
function decodeMember(get: (k: NativeKey) => any) {
    const m: any = { id: text(get('memberId')), name: text(get('memberName')) };
    const l = text(get('memberLogin'));
    if (l)
        m.login = l;
    return m;
}
function rules(p: any): Cells { return { template: p.template ?? null, custom: b(p.customPrompts !== null), timer: p.timer, limit: p.limit, warning: p.warning, random: b(p.random), reorder: b(p.reorder), layout: p.layout ?? null, sound: b(p.sound), inactivePresent: b(p.inactiveMemberIds !== undefined) }; }
function readRules(get: (k: NativeKey) => any, questions: any[], inactive: any[]) {
    const p: any = { template: text(get('template')), customPrompts: bool(get('custom')) ? questions : null, timer: text(get('timer')), limit: Number(get('limit')), warning: Number(get('warning')), random: bool(get('random')), reorder: bool(get('reorder')) };
    if (get('layout'))
        p.layout = text(get('layout'));
    if (get('sound') != null && get('sound') !== '')
        p.sound = bool(get('sound'));
    if (bool(get('inactivePresent')))
        p.inactiveMemberIds = inactive;
    return p;
}
const question = (s: string): Cells => ({ question: s });
const idCell = (s: string): Cells => ({ memberId: s });
/** Convert UI DTOs into typed parent cells and revision-scoped child sets. No JSON is persisted. */
export function encodeNative(category: string, p: any): NativeWrite {
    let cells: Cells = {}, children: ChildSet[] = [];
    const add = (kind: string, count: NativeKey, rows: Cells[]) => { cells[count] = rows.length; children.push({ kind, count, rows }); };
    switch (category) {
        case 'REPLAY_CHECKPOINT':
            if (!/^\d{15}$/.test(p.replayCutoff)) throw Error('Invalid replay checkpoint');
            cells = { replayCutoff: p.replayCutoff };
            break;
        case 'MEETING_RESULT': {
            const { participants, help, ...header } = p;
            cells = header;
            add('Meeting Participant Result', 'c1', participants);
            add('Help', 'c2', help);
            break;
        }
        case 'TEAM':
            cells = { description: text(p.description), avatar: text(p.avatar) };
            add('Team Member', 'c1', p.members.map(member));
            break;
        case 'TEMPLATE':
            cells={customQuestions:p.prompts.join('\n')};
            add('Template Question', 'c1', p.prompts.map(question));
            break;
        case 'PROFILE':
            cells = {...rules(p), template:p.customPrompts!==null?null:p.template, customQuestions:p.customPrompts!==null?p.customPrompts.join('\n'):null};
            // Legacy question rows remain readable; new configuration is a single native field.
            add('Profile Question', 'c1', []);
            add('Profile Inactive Member', 'c2', (p.inactiveMemberIds || []).map(idCell));
            if (p.members !== undefined) add('Team Member', 'c3', p.members.map(member));
            break;
        case 'AVATAR':
            cells = { login: p.login, avatar: p.avatar };
            break;
        case 'PREFERENCE':
            cells = { team: p.team, profile: p.profile };
            break;
        case 'JOIN':
            cells = { login: p.login, memberName: p.name, status: p.status, ...(p.profile ? {profile:p.profile, team:p.team} : {}) };
            break;
        case 'TEXT':
            add('Text Value', 'c1', Object.entries(p.texts).map(([textKey, textValue]) => ({ textKey, textValue })));
            break;
        case 'EVENT': {
            const v = p.payload || {};
            cells = { meeting: p.meeting, actor: p.actor, type: p.type, base: p.base };
            switch (p.type) {
                case 'start':
                    Object.assign(cells, rules(v.rules), { meetingName: v.name, teamName: v.team, leaderName: v.leaderName ?? null });
                    add('Meeting Participant', 'c1', v.members.map(member));
                    add('Meeting Question', 'c2', v.prompts.map(question));
                    add('Meeting Inactive Member', 'c3', (v.rules.inactiveMemberIds || []).map(idCell));
                    break;
                case 'topic':
                    Object.assign(cells, { kind: v.kind, text: v.text, speaker: v.speaker ?? '', speakerId: v.speakerId ?? '', people: v.people ?? '', quick: b(v.quick ?? false) });
                    break;
                case 'speakerHelp':
                    Object.assign(cells, { text: v.text, speakerId: v.speakerId, previousId: v.previousId, previousText: v.previousText });
                    break;
                case 'resolve':
                    Object.assign(cells, { targetId: v.id, done: b(v.done) });
                    break;
                case 'reorder':
                    add('Meeting Reorder Item', 'c1', v.ids.map(idCell));
                    break;
                case 'absent':
                case 'return':
                    cells.targetId = v.id;
                    break;
                case 'add':
                    Object.assign(cells, member(v.member));
                    break;
                case 'transfer':
                    cells.targetActor = v.actor;
                    break;
                case 'next':
                case 'previous':
                case 'skip':
                case 'pause':
                case 'resume':
                case 'takeover':
                case 'end': break;
                default: throw Error('Unsupported native event ' + p.type);
            }
            break;
        }
        default: throw Error('Unsupported native category ' + category);
    }
    return { cells, children };
}
/** Exact child counts are part of the parent commit contract. */
export function requiredChildren(category: string, type: string, explicitRoster = false): [
    string,
    NativeKey
][] {
    switch (category) {
        case 'MEETING_RESULT': return [['Meeting Participant Result', 'c1'], ['Help', 'c2']];
        case 'TEAM': return [['Team Member', 'c1']];
        case 'TEMPLATE': return [['Template Question', 'c1']];
        case 'PROFILE': return [['Profile Question', 'c1'], ['Profile Inactive Member', 'c2'], ...(explicitRoster ? [['Team Member','c3'] as [string,NativeKey]] : [])];
        case 'TEXT': return [['Text Value', 'c1']];
        case 'EVENT': return type === 'start' ? [['Meeting Participant', 'c1'], ['Meeting Question', 'c2'], ['Meeting Inactive Member', 'c3']] : type === 'reorder' ? [['Meeting Reorder Item', 'c1']] : [];
        default: return [];
    }
}
/** Reject missing, duplicate or out-of-order child positions before constructing a UI DTO. */
export function decodeNative(r: any, childRows: Map<string, any[]>): any {
    const get = (k: NativeKey) => val(r, N[k]);
    const cat = text(val(r, F.category)), type = text(get('type'));
    const explicitRoster = cat==='PROFILE' && get('c3') != null && get('c3') !== '';
    const rows = (kind: string) => {
        const expected = requiredChildren(cat, type, explicitRoster).find(x => x[0] === kind);
        if (!expected)
            throw Error('Unexpected child kind ' + kind);
        const c = get(expected[1]);
        if (c == null || c === '' || !Number.isInteger(Number(c)) || Number(c) < 0 || Number(c) > 1000)
            throw Error('Invalid child count for ' + kind);
        const a = (childRows.get(kind) || []).slice().sort((x, y) => Number(val(x, N.position)) - Number(val(y, N.position)));
        if (a.length !== Number(c) || a.some((x, i) => val(x, N.position) == null || Number(val(x, N.position)) !== i))
            throw Error('Incomplete or duplicate native children: ' + kind);
        return a;
    };
    const map = (kind: string, key: NativeKey) => rows(kind).map(x => text(val(x, N[key])));
    const members = (kind: string) => rows(kind).map(x => decodeMember(k => val(x, N[k])));
    switch (cat) {
        case 'REPLAY_CHECKPOINT': {
            const replayCutoff=text(get('replayCutoff'));
            if (!/^\d{15}$/.test(replayCutoff)) throw Error('Invalid replay checkpoint');
            return {replayCutoff};
        }
        case 'MEETING_RESULT': {
            const timestamp = (k: NativeKey) => {
                const v = get(k);
                if (v == null || v === '')
                    return null;
                const n = dateMs(v);
                if (!Number.isFinite(n))
                    throw Error('Invalid meeting result timestamp');
                return Math.floor(n / 1000);
            };
            const p: any = {};
            for (const k of ['meeting', 'team', 'profile', 'meetingName', 'teamName', 'leaderLogin', 'leaderName', 'meetingStatus', 'sourceRevision'] as NativeKey[])
                p[k] = text(get(k));
            for (const k of ['startTime', 'endTime', 'readyTime'] as NativeKey[])
                p[k] = timestamp(k);
            p.duration = Number(get('duration'));
            p.sourceCount = Number(get('sourceCount'));
            p.participants = rows('Meeting Participant Result').map(x => ({ memberId: text(val(x, N.memberId)), memberName: text(val(x, N.memberName)), memberLogin: text(val(x, N.memberLogin)), participantStatus: text(val(x, N.participantStatus)), speakingSeconds: Number(val(x, N.speakingSeconds)), helpFlag: Number(val(x, N.helpFlag)) }));
            p.help = rows('Help').map(x => ({ topicId: text(val(x, N.topicId)), kind: text(val(x, N.kind)), text: text(val(x, N.text)), speaker: text(val(x, N.speaker)), speakerId: text(val(x, N.speakerId)), people: text(val(x, N.people)), done: Number(val(x, N.done)), quick: Number(val(x, N.quick)), inlineFlag: Number(val(x, N.inlineFlag)) }));
            return p;
        }
        case 'TEAM': return { members: members('Team Member'), ...(get('description') ? { description: text(get('description')) } : {}), ...(get('avatar') ? { avatar: text(get('avatar')) } : {}) };
        case 'TEMPLATE': {
            const raw=text(get('customQuestions'));if(!raw)return {prompts:map('Template Question','question')};
            const prompts=raw.split('\n');if(prompts.length>15||prompts.some(q=>!q.trim()||q!==q.trim()||q.length>250||/[\u0000-\u001f\u007f]/.test(q)))throw Error('Invalid template questions');return {prompts};
        }
        case 'PROFILE': {
            const oldQuestions=map('Profile Question','question'), raw=text(get('customQuestions'));
            const questions=raw?raw.split('\n'):oldQuestions;
            if(raw&&(!bool(get('custom'))||text(get('template'))||questions.length>15||questions.some(q=>!q.trim()||q!==q.trim()||q.length>250||/[\u0000-\u001f\u007f]/.test(q))))throw Error('Invalid custom question configuration');
            const result=readRules(get,questions,map('Profile Inactive Member','memberId'));
            if(result.customPrompts!==null)result.template='';
            return {...result,...(explicitRoster?{members:members('Team Member')}:{})};
        }
        case 'AVATAR': return { login: text(get('login')), avatar: text(get('avatar')) };
        case 'PREFERENCE': return { team: text(get('team')), profile: text(get('profile')) };
        case 'JOIN': return { login: text(get('login')), name: text(get('memberName')), status: text(get('status')), ...(get('profile') ? {profile:text(get('profile')),team:text(get('team'))} : {}) };
        case 'TEXT': return { texts: Object.fromEntries(rows('Text Value').map(x => [text(val(x, N.textKey)), text(val(x, N.textValue))])) };
        case 'EVENT': {
            let p: any = {};
            switch (type) {
                case 'start':
                    p = { name: text(get('meetingName')), team: text(get('teamName')), members: members('Meeting Participant'), prompts: map('Meeting Question', 'question'), rules: readRules(get, [], map('Meeting Inactive Member', 'memberId')) };
                    if (get('leaderName'))
                        p.leaderName = text(get('leaderName'));
                    if (p.rules.customPrompts !== null)
                        p.rules.customPrompts = p.prompts.slice();
                    break;
                case 'topic':
                    p = { kind: text(get('kind')), text: text(get('text')), speaker: text(get('speaker')), speakerId: text(get('speakerId')), people: text(get('people')), quick: bool(get('quick')) };
                    break;
                case 'speakerHelp':
                    p = { text: text(get('text')), speakerId: text(get('speakerId')), previousId: text(get('previousId')), previousText: text(get('previousText')) };
                    break;
                case 'resolve':
                    p = { id: text(get('targetId')), done: bool(get('done')) };
                    break;
                case 'reorder':
                    p = { ids: map('Meeting Reorder Item', 'memberId') };
                    break;
                case 'absent':
                case 'return':
                    p = { id: text(get('targetId')) };
                    break;
                case 'add':
                    p = { member: decodeMember(get) };
                    break;
                case 'transfer':
                    p = { actor: text(get('targetActor')) };
                    break;
                case 'next':
                case 'previous':
                case 'skip':
                case 'pause':
                case 'resume':
                case 'takeover':
                case 'end': break;
                default: throw Error('Unsupported native event ' + type);
            }
            return { meeting: text(get('meeting')), actor: text(get('actor')), type, base: text(get('base')), payload: p };
        }
        default: throw Error('Unsupported native category ' + cat);
    }
}
// Only fields defined on the physical record are sent to the data-page service.
export function nativeSelection(kind: string, legacy: boolean) { return [...Object.values(F).filter(x => legacy || x !== F.json), ...(nativeFields[kind] || []).map(k => N[k])]; }
// Equality of normalized persisted fields, not JSON at rest.
export function sameNative(category: string, a: any, b: any) {
    const stable = (x: any): any => Array.isArray(x) ? x.map(stable) : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map(k => [k, stable(x[k])])) : x == null ? '' : x;
    return JSON.stringify(stable(encodeNative(category, a))) === JSON.stringify(stable(encodeNative(category, b)));
}
