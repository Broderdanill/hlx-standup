/** Presentation-only deep links. Preserve Helix shell route, query parameters and history state.
 * IDs never confer permission; callers must resolve them against native API results. */
export type StandupRoute = { page: 'home'; home: 'own'|'catalog' } |
    { page: 'meeting'|'settings'|'team-stats'; profile: string; meeting?: string } |
    { page: 'history'; profile: string; history?: string };
const id = (v: string|undefined|null): v is string => !!v && /^[A-Za-z0-9_-]{1,90}$/.test(v);
export const homeRoute = (): StandupRoute => ({page:'home',home:'own'});
export function readStandupRoute(href: string): StandupRoute {
    const u=new URL(href), q=u.searchParams, page=q.get('hsPage'), profile=q.get('hsProfile');
    if(page==='home') return {page,home:q.get('hsHome')==='catalog'?'catalog':'own'};
    if(!id(profile)) return homeRoute();
    if(page==='meeting') {const m=q.get('hsMeeting');return {page,profile,...(id(m)?{meeting:m}:{})};}
    if(page==='settings'||page==='team-stats') return {page,profile};
    if(page==='history') {const h=q.get('hsHistory');return {page,profile,...(id(h)?{history:h}:{})};}
    return homeRoute();
}
export function writeStandupRoute(href:string, r:StandupRoute):string {
    const u=new URL(href), q=u.searchParams;
    for(const k of ['hsPage','hsProfile','hsHome','hsMeeting','hsHistory']) q.delete(k);
    q.set('hsPage',r.page);
    if(r.page==='home') {if(r.home==='catalog') q.set('hsHome','catalog');}
    else if(id(r.profile)) {
        q.set('hsProfile',r.profile);
        if(r.page==='meeting'&&id(r.meeting)) q.set('hsMeeting',r.meeting);
        if(r.page==='history'&&id(r.history)) q.set('hsHistory',r.history);
    } else q.set('hsPage','home');
    return u.href;
}
export function shellRouteKey(href:string):string {
    const u=new URL(href);
    for(const k of ['hsPage','hsProfile','hsHome','hsMeeting','hsHistory'])u.searchParams.delete(k);
    return u.href;
}
export function sameStandupPage(a:StandupRoute,b:StandupRoute):boolean {
    return a.page===b.page && a.page==='meeting' && b.page==='meeting' && a.profile===b.profile;
}
