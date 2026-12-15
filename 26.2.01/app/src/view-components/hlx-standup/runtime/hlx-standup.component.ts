import { RxLaunchProcessViewActionService } from '@helix/platform/view/actions';
import { HttpClient } from '@angular/common/http';
import { PilotReply, PilotCommand, pilotPath, pilotReply } from '../../../shared/server-pilot';
import { UI_TEXTS, UI_TEXT_KEYS } from '../../../shared/ui-texts';
import { reportMeeting, mergeReports, periodStart } from '../../../shared/reporting';
import { completedResult, MeetingResult } from '../../../shared/meeting-result';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ChangeDetectionStrategy, ChangeDetectorRef, Component, ElementRef, Input, OnInit, OnDestroy } from '@angular/core';
import { RxRecordInstanceDataPageService, RxRecordInstanceService } from '@helix/platform/record/api';
import { IDataPageParams, RxCurrentUserService } from '@helix/platform/shared/api';
import { RxViewComponent } from '@helix/platform/view/api';
import { BaseViewComponent, IViewComponent } from '@helix/platform/view/runtime';
import { Observable, firstValueFrom } from 'rxjs';
import { takeUntil, timeout } from 'rxjs/operators';
import { IHlxStandupProperties, ThemeColorKey, validThemeColor } from '../hlx-standup.types';
import { Member, Profile, Meeting, Event, Snapshot, clone, validateProfile, validateMembers, validatePrompts, shuffle, replay, active, fmt, meetingSeconds, speakerHelp, validAvatar } from '../../../shared/standup-core';
import { F, Row, parseRow, dateMs, scopeQuery, preferenceScope, loginValue, val, stableValue } from '../../../shared/record-port';
import { StandupRoute, homeRoute, readStandupRoute, writeStandupRoute, shellRouteKey, sameStandupPage } from '../../../shared/standup-route';
import { N, NativeKey, nativeFields } from '../../../shared/native-schema';
import { encodeNative, decodeNative, requiredChildren, nativeSelection, sameNative } from '../../../shared/native-codec';
interface CatalogEntry {
    key: string;
    name: string;
    category: 'TEAM' | 'PROFILE';
    scope: string;
}
interface CatalogGroup {key:string; name:string; profiles:CatalogEntry[];}
type JoinTarget = Pick<Row, 'key' | 'scope'>;
interface EventCache {
    record: string;
    key: string;
    rows: Row[];
    meetings: Meeting[];
    headers: Map<string, string>;
    verifiedAt: number;
}
@Component({ providers: [RxLaunchProcessViewActionService], standalone: true, selector: 'com-hlx-standup-app-meeting', imports: [CommonModule, FormsModule], templateUrl: './hlx-standup.component.html', styleUrls: ['./hlx-standup.component.scss'], changeDetection: ChangeDetectionStrategy.OnPush })
@RxViewComponent({ name: 'com-hlx-standup-app-meeting' })
export class HlxStandupComponent extends BaseViewComponent implements OnInit, OnDestroy, IViewComponent {
    @Input()
    config!: Observable<IHlxStandupProperties>;
    cfg!: IHlxStandupProperties;
    teams: Row[] = [];
    templates: Row[] = [];
    profiles: Row[] = [];
    teamKey = '';
    profileKey = '';
    meetings: Meeting[] = [];
    historyId = '';
    historyFromSettings = false;
    private _tab = 'meeting';
    get tab() { return this._tab; }
    set tab(value: string) {
        if (value === this._tab)
            return;
        if(this._tab==='history' && value!=='history') this.clearHistoryReports();
        this.historyFromSettings = value === 'history' && this._tab === 'settings';
        this._tab = value;
        this.closeMenu();
        this.resetPageScroll();
        this.scheduleBrowserRoute();
    }
    // Browser routing is UI state only. The Helix session and RLS still govern every read/write.
    private routeHost = '';
    private routeRestoring = false;
    private routeCommitted = '';
    private routeScheduled = false;
    private routeEnabled() {
        return !this.adminView && this.cfg?.eventRecord === 'com.hlx.standup:Helix Standup Event' &&
            String(this.cfg?.fullPage ?? 'true') !== 'false' && typeof globalThis.location?.href === 'string' && !!globalThis.history;
    }
    private currentBrowserRoute(): StandupRoute {
        if(this.tab==='home'||!this.profileKey) return {page:'home',home:this.homeTab};
        if(this.tab==='meeting') return {page:'meeting',profile:this.profileKey,...(this.live?{meeting:this.live.id}:{})};
        if(this.tab==='settings'||this.tab==='team-stats') return {page:this.tab,profile:this.profileKey};
        if(this.tab==='history') return {page:'history',profile:this.profileKey,...(!this.historyList&&this.historyId?{history:this.historyId}:{})};
        return homeRoute();
    }
    private syncBrowserRoute(replace=false) {
        if(!this.routeHost||!this.routeEnabled()||this.dead||this.routeRestoring||this.loading||this.busy||!this.connected||this.actor!==this.readLogin())return;
        if(this.tab==='settings'&&!this.settingsLocked&&(!this.draft||this.draftProfile?.key!==this.profileKey||this.draftTeam?.key!==this.teamKey))return;
        try {
            const href=globalThis.location.href;
            if(shellRouteKey(href)!==this.routeHost)return;
            const r=this.currentBrowserRoute(), next=writeStandupRoute(href,r);
            if(next!==href) {
                // Starting a meeting updates its existing URL instead of adding a second setup entry.
                const prior=readStandupRoute(href);
                if(replace||!this.routeCommitted||sameStandupPage(prior,r))globalThis.history.replaceState(globalThis.history.state,'',next);
                else globalThis.history.pushState(globalThis.history.state,'',next);
            }
            this.routeCommitted=next;
        } catch { /* History API can be unavailable in embedded shells; navigation still works. */ }
    }
    private scheduleBrowserRoute() {
        if(!this.routeHost||this.routeScheduled||this.routeRestoring)return;
        this.routeScheduled=true;
        queueMicrotask(()=>{this.routeScheduled=false;this.syncBrowserRoute();});
    }
    private async restoreBrowserRoute(r:StandupRoute) {
        // Never construct a private record handle from URL input. Resolve only data returned by Helix.
        if(!this.connected||this.dead||this.actor!==this.readLogin())return;
        if(r.page==='home') {if(this.tab!=='home')await this.home();this.setHomeTab(r.home);return;}
        let p=this.profiles.find(x=>x.key===r.profile&&x.enabled==='Y');
        if(!p && this.pagedPrivateOverview && /^[A-Za-z0-9_-]{1,90}$/.test(r.profile)) {
            // Resolve a deep link with RLS-filtered reads, never a client-constructed record handle.
            const g=this.generation, actor=this.actor;
            try {
                const candidates=await this.startupPage(this.cfg.profileRecord,`'${F.key}' = "${r.profile}"`);
                const target=candidates.rows.find(x=>x.key===r.profile&&x.enabled==='Y');
                if(target&&g===this.generation&&actor===this.actor&&actor===this.readLogin()&&!this.dead){
                    await this.reload({team:target.scope,profile:target.key});
                    p=this.profiles.find(x=>x.key===r.profile&&x.enabled==='Y');
                }
            } catch { /* Missing or denied private target is handled by the normal home fallback. */ }
        }
        if(!p||!(r.page==='settings'||r.page==='history'||r.page==='team-stats'?this.canManage(p):this.isMember(p))) {await this.home();return;}
        if(r.page==='team-stats') {await this.openTeamStatistics(p);return;}
        await this.openProfile(p,r.page==='settings');
        if(!this.connected||this.profileKey!==p.key)return;
        if(r.page==='meeting'&&r.meeting&&this.live?.id!==r.meeting) {await this.home();return;}
        if(r.page==='history') {
            if(r.history&&this.finishedMeetings.some(m=>m.id===r.history))this.openHistory(r.history);
            else this.showHistory();
        }
    }
    private async loadBrowserRoute() {
        if(!this.routeEnabled()) {await this.reload();return;}
        if(this.routeHost) {await this.reload();return;}
        const href=globalThis.location.href;
        this.routeHost=shellRouteKey(href);this.routeRestoring=true;
        try {await this.reload();await this.restoreBrowserRoute(readStandupRoute(href));}
        finally {this.routeRestoring=false;this.syncBrowserRoute(true);}
    }
    private onBrowserPopState = async () => {
        if(!this.routeEnabled()||!this.routeHost||this.dead)return;
        const href=globalThis.location.href;
        if(shellRouteKey(href)!==this.routeHost)return; // Let the Helix shell handle its own routes.
        if(this.routeRestoring||this.busy||this.loading||this.starting||this.personalAvatarBusy||this.teamAvatarBusy||this.statsBusy||
            ((this.draftDirty||this.helpDirty||this.showTopic&&!!this.topicText.trim())&&!globalThis.confirm(this.tr('Kasta osparade ändringar?','Discard unsaved changes?')))) {
            // Cancelled popstate: return to the last displayed page. No command is retried.
            if(this.routeCommitted&&href!==this.routeCommitted)globalThis.history.pushState(globalThis.history.state,'',this.routeCommitted);
            return;
        }
        this.routeRestoring=true;
        try {
            this.draft=null;this.closeDialog();this.closePopup();this.resetPanels();
            await this.restoreBrowserRoute(readStandupRoute(href));
        } finally {this.routeRestoring=false;this.syncBrowserRoute(true);this.cdr.markForCheck();}
    };
    actor = '';
    presentation = false;
    busy = false;
    loading = true;
    connected = false;
    startupWarning = '';
    startupError = '';
    error = '';
    private dismissedToasts = new Map<string,string>();
    get toastMessages() {
        const sources: {key:string;text:string;tone:'error'|'warning'|'success'}[] = [
            {key:'error',text:this.error,tone:'error'},
            {key:'startupWarning',text:!this.loading?this.startupWarning:'',tone:'warning'},
            {key:'preferenceWarning',text:this.preferenceWarning,tone:'warning'},
            {key:'reportWarning',text:this.reportWarning,tone:'warning'},
            {key:'catalogError',text:this.homeTab==='catalog'?this.catalogError:'',tone:'error'},
            {key:'joinError',text:this.joinError,tone:'error'},
            {key:'joinMessage',text:this.joinMessage,tone:'success'},
            {key:'templateMessage',text:this.templateMessage,tone:'success'},
            {key:'templateEditError',text:this.templateEditError,tone:'error'},
            {key:'historyReportError',text:this.historyReportError,tone:'error'},
            {key:'statsError',text:this.statsError,tone:'error'},
            {key:'teamAvatarError',text:this.teamAvatarError,tone:'error'},
            {key:'avatarError',text:this.avatarError,tone:'error'},
            {key:'directoryError',text:this.directoryError,tone:'error'}
        ];
        // The source fields remain intact: dismissing an error must not enable an unsafe action.
        return sources.filter(x=>!!x.text&&this.dismissedToasts.get(x.key)!==x.text);
    }
    dismissToast(key:string,text:string) { this.dismissedToasts.set(key,text);this.cdr.markForCheck(); }
    trackToast(_:number,item:{key:string}) {return item.key;}
    canRetryToast(key:string){return ['catalogError','joinError','startupWarning'].includes(key);}
    retryToast(key:string){if(key==='startupWarning')void this.reload();else if(key==='catalogError'||key==='joinError')void this.reloadCatalog();}


    now = Date.now();
    lastSync = 0;
    excluded = new Set<string>();
    dragged = '';
    private helpDrafts = new Map<string, {
        text: string;
        previousId: string;
        previousText: string;
    }>();
    showHistoryPicker = false;
    draftLinkedMembers: Member[] = [];
    extraMembers: Member[] = [];
    directoryQuery = '';
    directoryResults: Member[] = [];
    directoryBusy = false;
    directoryError = '';
    private directoryRequest = 0; // Cache only within this authenticated component. Parent headers are read on every poll;
    // unchanged native revisions can reuse their hydrated children for at most 30 seconds.
    private eventCache?: EventCache;
    private readonly eventCaches = new Map<string, EventCache>();
    // Network failures should not cause every connected browser to hammer an overloaded server.
    private pollFailures = 0;
    private retryPollAt = 0;
    private resetPollBackoff() { this.pollFailures = 0; this.retryPollAt = 0; }
    private schedulePollRetry() { this.pollFailures++; this.retryPollAt = Date.now() + Math.min(30000, 2000 * 2 ** Math.min(this.pollFailures - 1, 4)); }
    private clearEventCache() { this.eventCache = undefined; this.eventCaches.clear(); }
    /** Bound retained history both by scope count and total event count. */
    private rememberEventCache(id: string, cache: EventCache) {
        this.eventCache = cache;
        this.eventCaches.delete(id);
        this.eventCaches.set(id, cache);
        let total = Array.from(this.eventCaches.values()).reduce((n, c) => n + c.rows.length, 0);
        while (this.eventCaches.size > 8 || total > 10000) {
            const first = this.eventCaches.keys().next().value;
            if (first === undefined)
                break;
            total -= this.eventCaches.get(first)!.rows.length;
            this.eventCaches.delete(first);
        }
    }
    private teamLookup?: {
        source: Row[];
        rows: Map<string, Row>;
    };
    private profileCounts?: {
        source: Row[];
        counts: Map<string, number>;
    };
    topicKind = 'followup';
    topicText = '';
    topicPeople = '';
    topicSpeaker = '';
    newGuest = '';
    transferTo = '';
    draft: Profile | null = null;
    draftPrompts = '';
    draftMembers = '';
    draftName = '';
    draftDescription = '';
    draftTeamAvatar = '';
    teamAvatarBusy = false;
    teamAvatarError = '';
    private teamAvatarRequest = 0;
    newName = '';
    showTeamPicker = false;
    teamSearch = '';
    createTeamName = '';
    createTeamDescription = '';
    showNewTeam = false;
    preferenceWarning = '';
    private preferenceLoaded = false;
    private preferenceRow?: Row;
    showTools = false;
    showTopic = false;
    showGuest = false;
    showCreate = false;
    showEnd = false;
    showQueueTools = false;
    queueExpanded = false;
    topicsExpanded = false;
    private promptKey = '';
    private promptChoice = 0;
    layoutOverride: '' | 'focus' | 'overview' = '';
    showResolved = false;
    setupExpanded = false;
    private draftProfile?: Row;
    private draftTeam?: Row;
    private cfgSig = '';
    private generation = 0;
    private polling = false;
    private dead = false;
    private timer: any;
    private poller: any;
    constructor(private pages: RxRecordInstanceDataPageService, private records: RxRecordInstanceService, private cdr: ChangeDetectorRef, private currentUserService: RxCurrentUserService, private hsHostRef?: ElementRef<HTMLElement>, private http?: HttpClient, private directProcess?: RxLaunchProcessViewActionService) { super(); }
    private viewportFrame = 0;
    private pageScrollFrame = 0;
    private viewportObserver?: ResizeObserver;
    get showProfileMenuAvatar(): boolean { return !this.adminView && this.tab === 'home' && !!this.actor; }
    menuOpen = false;
    themeColor(key: ThemeColorKey): string | null { return validThemeColor(this.cfg?.[`theme${this.dark ? 'Dark' : 'Light'}${key}`]); }
    toggleMenu() { this.menuOpen = !this.menuOpen; this.cdr.markForCheck(); }
    closeMenu(restoreFocus = false) {
        if (!this.menuOpen)
            return;
        this.menuOpen = false;
        this.cdr.markForCheck();
        if (restoreFocus)
            this.hsHostRef?.nativeElement.querySelector<HTMLElement>('.hs-more-button')?.focus();
    }
    menuFocusOut(e: FocusEvent) {
        const target = e.relatedTarget as Node | null;
        if (target && !(e.currentTarget as HTMLElement).contains(target))
            this.closeMenu();
    }
    menuEscape(e: KeyboardEvent) {
        if (!this.menuOpen)
            return;
        e.stopPropagation();
        e.preventDefault();
        this.closeMenu(true);
    }
    menuAction(action: 'personal' | 'about' | 'theme') {
        this.closeMenu(true);
        if (action === 'personal')
            void this.openPersonal();
        else if (action === 'about')
            this.openAbout();
        else
            this.toggleDark();
    }
    dark = false;
    attendanceQuery = '';
    private includedInactive = new Set<string>();
    private navigationTimer: any;
    navigationLocked = false;
    homeQuery = '';
    homeTab: 'own' | 'catalog' = 'own';
    popup: 'personal' | 'about' | 'create-team' | 'create-meeting' | null = null;
    private popupReturnFocus?: HTMLElement;
    historyList = false;
    avatarError = '';
    personalAvatar = '';
    personalAvatarName = '';
    personalAvatarDraft = '';
    personalAvatarBusy = false;
    private personalAvatarRequest = 0;
    private avatarRows = new Map<string, Row>();
    private avatarRefreshAt = 0;
    private avatarRefreshKey = '';
    private avatarRefreshing = false;
    private avatarReadEpoch = 0;
    private personalAvatarBase?: Row;
    personalAvatarReady = false;
    directorySearched = false;
    textOverrides: Record<string, string> = {};
    textDraft: Record<string, string> = {};
    textQuery = '';
    textLanguage: 'sv'|'en' = 'sv';
    get filteredTextRows() { const q=this.textQuery.trim().toLowerCase();return this.textRows.filter(t=>t.key.startsWith(this.textLanguage+':')&&(!q||t.label.toLowerCase().includes(q)||(this.textDraft[t.key]||'').toLowerCase().includes(q))); }
    resetTextDraft(key:string,label:string) { if(UI_TEXT_KEYS.has(key)) this.textDraft[key]=label; }
    resetTextDrafts() { this.textDraft=Object.fromEntries(this.textRows.map(t=>[t.key,t.label])); }
    textRows = UI_TEXTS;
    statsMeetings: Meeting[] = [];
    statsBusy = false;
    statsError = '';
    statsPeriod = '30';
    private textRow?: Row;
    textReady = false;
    /** Isolated synthetic server engine test. The normal Event-based views remain untouched. */
    pilotScope = '';
    pilotState: PilotReply | null = null;
    pilotPending: PilotCommand | null = null;
    pilotBusy = false;
    pilotError = '';
    private pilotEpoch = 0;
    get pilotCanRun() { return this.adminView && this.isAdministrator && !!this.http && !this.pilotBusy && !this.loading; }
    private resetPilot() { this.pilotEpoch++; this.pilotScope=''; this.pilotState=null; this.pilotPending=null; this.pilotBusy=false; this.pilotError=''; }
    openPilot() { if(!this.pilotCanRun)return; this.resetPilot(); this.pilotScope='PILOT-'+this.uid(); this.go('server-pilot'); }
    setPilotScope(value:string) { if(this.pilotBusy||this.pilotPending)return; this.pilotEpoch++;this.pilotScope=value.trim();this.pilotState=null;this.pilotError=''; }
    get pilotHasActive() {return !!this.pilotState?.state?.speakers.some(p=>p.status==='active');}
    get pilotHasPrevious() { const q=this.pilotState?.state?.speakers||[];const i=q.findIndex(p=>p.status==='active');return q.slice(0,i<0?q.length:i).some(p=>p.status==='done'); }
    async pilotLoad() {
        if(!this.pilotCanRun||!this.pilotScope||this.pilotPending)return;
        const epoch=this.pilotEpoch,scope=this.pilotScope,actor=this.actor;
        this.pilotBusy=true;this.pilotError='';
        try { const r=await firstValueFrom(this.http!.get<unknown>(pilotPath(scope)).pipe(timeout(30000),takeUntil(this.destroyed$)));if(this.pilotEpoch===epoch&&this.actor===actor&&this.isAdministrator)this.pilotState=pilotReply(r,scope); }
        catch { if(this.pilotEpoch===epoch){this.pilotState=null;this.pilotError=this.tr('Servermotorn kunde inte läsas. Kontrollera deployment och behörigheter.','Unable to read server engine. Check deployment and permissions.');} }
        finally { if(this.pilotEpoch===epoch){this.pilotBusy=false;this.cdr.markForCheck();} }
    }
    get pilotCanCommand() { return this.pilotCanRun && !this.pilotPending && !!this.pilotState; }
    get pilotCanControl() { const s=this.pilotState?.state; return this.pilotCanCommand && !!s && s.ended===null && s.leader===this.actor; }
    get pilotWaiting() { return (this.pilotState?.state?.speakers||[]).filter(p=>p.status==='waiting'); }
    async pilotCommand(type:string,id='') {
        if(!this.pilotCanCommand||!this.pilotState)return;
        const s=this.pilotState.state; let payload:Record<string,unknown>={};
        const open=!!s&&s.ended===null;
        const person=s?.speakers.find(p=>p.id===id);
        switch(type){
            case 'start': if(open)return;payload={name:'Synthetic standup',members:[{id:'one',name:'Test 1'},{id:'two',name:'Test 2'},{id:'three',name:'Test 3'}],questions:['Vad har du gjort?','Vad gör du idag?','Behöver du hjälp?'],reorder:true};break;
            case 'next': if(!this.pilotCanControl||!this.pilotHasActive)return;break;
            case 'previous': if(!this.pilotCanControl||!this.pilotHasPrevious)return;break;
            case 'skip': if(!this.pilotCanControl||!this.pilotHasActive||!this.pilotWaiting.length)return;break;
            case 'pause': case 'resume': return;
            case 'end': if(!this.pilotCanControl)return;break;
            case 'absent': case 'return': if(!this.pilotCanControl||person?.status!==(type==='absent'?'waiting':'absent'))return;payload={id};break;
            case 'reorder': if(!this.pilotCanControl||!s?.reorder||this.pilotWaiting.length<2)return;payload={ids:this.pilotWaiting.map(p=>p.id).reverse()};break;
            case 'add': if(!this.pilotCanControl||!s||s.speakers.length>=100)return;payload={member:{id:this.uid(),name:'Test guest '+(s.speakers.length+1)}};break;
            case 'topic': if(!open||!person)return;payload={kind:'help',text:'Synthetic help request',speakerId:id,quick:true};break;
            case 'resolve': {const topic=s?.topics.find(t=>t.id===id);if(!topic)return;payload={id,done:!topic.done};break;}
            default:return;
        }
        this.pilotPending={commandId:this.uid(),expectedVersion:this.pilotState.version,type,payload};await this.pilotSend();
    }
    async pilotSend() {
        if(!this.pilotCanRun||!this.pilotPending||!this.pilotScope)return;
        const epoch=this.pilotEpoch,scope=this.pilotScope,actor=this.actor,cmd=this.pilotPending;
        this.pilotBusy=true;this.pilotError='';
        try {
            const raw=await firstValueFrom(this.http!.post<unknown>(pilotPath(scope)+'/command',cmd,{headers:{'X-Requested-By':'HelixStandup'}}).pipe(timeout(30000),takeUntil(this.destroyed$)));
            if(this.pilotEpoch!==epoch||this.actor!==actor||!this.isAdministrator)return;
            const reply=pilotReply(raw,scope);
            if(reply.version!==cmd.expectedVersion+1||reply.state?.revision!==cmd.commandId)throw Error('Unexpected server receipt');
            this.pilotPending=null;this.pilotState=reply.replayed?null:reply;
            if(reply.replayed)this.pilotError=this.tr('Kommandot var redan sparat. Hämta senaste tillstånd.','Command was already committed. Reload the latest state.');
        } catch(e:unknown) {
            if(this.pilotEpoch!==epoch)return;
            const status=(e as {status?:number})?.status;
            if(status===409||status===400||status===403||status===401){this.pilotPending=null;this.pilotState=null;this.pilotError=this.tr('Kommandot avvisades. Hämta aktuellt tillstånd.','Command rejected. Reload current state.');}
            else this.pilotError=this.tr('Svar saknas. Försök igen med samma kommando för att undvika dubbel uppdatering.','Response uncertain. Retry the same command to avoid a duplicate update.');
        } finally { if(this.pilotEpoch===epoch){this.pilotBusy=false;this.cdr.markForCheck();} }
    }
    leavePilot(){if(this.pilotBusy||this.pilotPending)return;this.resetPilot();this.go('maintenance');}
    get adminView() { return ['admin','admin-stats','admin-templates'].includes(String(this.cfg?.mode)); }
    get nativeAdminSection() { return this.cfg?.mode === 'admin-stats' || this.cfg?.mode === 'admin-templates'; }
    private get initialAdminTab() { return this.cfg?.mode === 'admin-templates' ? 'templates' : 'stats'; }
    setHomeTab(tab: 'own' | 'catalog') { this.homeTab = tab; this.overviewChoice=null; if(tab==='catalog' && this.actor && !this.loading){void this.refreshCatalog();void this.refreshJoins();} this.cdr.markForCheck(); this.scheduleBrowserRoute(); }
    onHomeTabKey(e: KeyboardEvent) {
        if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key))
            return;
        e.preventDefault();
        this.setHomeTab(e.key === 'Home' ? 'own' : e.key === 'End' ? 'catalog' : this.homeTab === 'own' ? 'catalog' : 'own');
        this.hsHostRef?.nativeElement.querySelector<HTMLElement>('#hs-tab-' + this.homeTab)?.focus();
    }
    private openPopup(kind: 'personal' | 'about' | 'create-team' | 'create-meeting') {
        if (!(this.tab === 'home' && kind !== 'create-meeting' || (kind === 'create-team' || kind === 'create-meeting') && this.tab === 'settings' && !this.draftDirty && !this.live) || this.adminView || this.dialog || this.busy || this.loading || this.popup && this.popup !== kind)
            return false;
        if (!this.popup) {
            this.popupReturnFocus = typeof document !== 'undefined' ? document.activeElement as HTMLElement : undefined;
            this.popup = kind;
            this.cdr.markForCheck();
            if (typeof requestAnimationFrame !== 'undefined')
                requestAnimationFrame(() => this.hsHostRef?.nativeElement.querySelector<HTMLElement>('.hs-popup-backdrop [role="dialog"]')?.focus());
        }
        return true;
    }
    openAbout() { this.openPopup('about'); }
    openCreateTeam() {
        if (!this.actionable || this.popup || !this.openPopup('create-team'))
            return;
        this.createTeamName = '';
        this.createTeamDescription = '';
        this.error = '';
        if (typeof requestAnimationFrame !== 'undefined')
            requestAnimationFrame(() => this.hsHostRef?.nativeElement.querySelector<HTMLInputElement>('.hs-create-team-modal input')?.focus());
    }
    openCreateMeeting() {
        if (!this.actionable || this.popup || !this.team || !this.profile || !this.canManage(this.profile) || this.draftDirty || this.live || !this.openPopup('create-meeting')) return;
        this.newName = '';
        if (typeof requestAnimationFrame !== 'undefined')
            requestAnimationFrame(() => this.hsHostRef?.nativeElement.querySelector<HTMLInputElement>('.hs-create-meeting-modal input')?.focus());
    }
    async submitCreateMeeting() {
        if (this.popup !== 'create-meeting') return;
        await this.create('profile');
    }
    async submitCreateTeam() {
        if (this.popup !== 'create-team')
            return;
        await this.createTeam(this.createTeamName, this.createTeamDescription);
    }
    closePopup() {
        if (!this.popup || this.personalAvatarBusy || this.busy)
            return;
        if (this.popup === 'create-team') {
            this.createTeamName = '';
            this.createTeamDescription = '';
            this.error = '';
        }
        if (this.popup === 'create-meeting') this.newName = '';
        this.popup = null;
        this.personalAvatarRequest++;
        this.cdr.markForCheck();
        const target = this.popupReturnFocus;
        this.popupReturnFocus = undefined;
        if (typeof requestAnimationFrame !== 'undefined')
            requestAnimationFrame(() => target?.focus());
    }
    trapPopupFocus(e: KeyboardEvent) {
        const panel = this.hsHostRef?.nativeElement.querySelector<HTMLElement>('.hs-popup-backdrop [role="dialog"]');
        if (!panel)
            return;
        const items = Array.from(panel.querySelectorAll<HTMLElement>('button:not([disabled]),input:not([disabled]),textarea:not([disabled]),select:not([disabled]),[tabindex="0"]')).filter(x => x.getClientRects().length > 0);
        if (!items.length) {
            e.preventDefault();
            panel.focus();
            return;
        }
        const first = items[0], last = items[items.length - 1], active = document.activeElement;
        if (e.shiftKey && (active === first || !items.includes(active as HTMLElement))) {
            e.preventDefault();
            last.focus();
        }
        else if (!e.shiftKey && (active === last || !items.includes(active as HTMLElement))) {
            e.preventDefault();
            first.focus();
        }
    }
    get homeProfiles() {
        const visible=this.profiles.filter(p=>(!this.ownScopeKeys||this.ownScopeKeys.has(p.scope))&&this.isMember(p));
        if(!this.nativeMeetingWorkflow)return visible.sort((a,b)=>this.overviewName(a).localeCompare(this.overviewName(b)));
        // 'My teams' is a membership search, not an authorization decision. Only use committed native rosters already returned by Helix.
        const ownTeams=new Set(visible.filter(p=>this.isMeetingMember(p)).map(p=>p.scope));
        return visible.filter(p=>ownTeams.has(p.scope)).sort((a,b)=>this.overviewName(a).localeCompare(this.overviewName(b)));
    }
    catalogQuery = '';
    catalogRows: CatalogEntry[] = [];
    catalogBusy = false;
    catalogError = '';
    private catalogEpoch = 0;
    readonly teamPageSize = 25;
    ownVisibleCount = this.teamPageSize;
    private ownScopeKeys: Set<string>|null = null;
    private ownServerHasMore = false;
    private catalogPrivate: {teams:Row[];profiles:Row[]}|null = null;
    private get pagedPrivateOverview() { return this.cfg?.eventRecord === 'com.hlx.standup:Helix Standup Event' && !this.adminView && !this.isAdministrator; }
    get visibleHomeCards() { return this.homeCards.slice(0,this.ownVisibleCount); }
    get ownPageDisabled() { return this.polling||this.loading||!this.connected||this.busy; }
    get ownHasMore() { return this.pagedPrivateOverview ? this.ownServerHasMore : this.visibleHomeCards.length<this.homeCards.length; }
    async showMoreOwn() {
        if(this.pagedPrivateOverview) {
            if(!this.ownServerHasMore||this.polling||!this.actionable||this.tab!=='home')return;
            const previous=this.ownVisibleCount;
            this.ownVisibleCount+=this.teamPageSize;
            await this.refreshHome();
            if(!this.connected)this.ownVisibleCount=previous;
        } else {this.ownVisibleCount+=this.teamPageSize;this.cdr.markForCheck();void this.refreshOverviewStatus();}
    }
    catalogHasMore = false;
    private catalogOffset = 0;
    private catalogTimer: ReturnType<typeof setTimeout>|undefined;
    setCatalogQuery(value:string) {
        this.catalogQuery=value;this.catalogEpoch++;this.catalogRows=[];this.catalogPrivate=null;this.catalogOffset=0;this.catalogHasMore=false;this.catalogBusy=true;this.catalogError='';this.dismissedToasts.delete('catalogError');this.overviewChoice=null;
        if(this.catalogTimer!==undefined)clearTimeout(this.catalogTimer);
        this.catalogTimer=setTimeout(()=>{this.catalogTimer=undefined;void this.refreshCatalog();},300);
        this.cdr.markForCheck();
    }
    private async refreshCatalog(append=false) {
        if(!this.actor||this.dead||this.adminView)return;
        if(append&&(!this.catalogHasMore||this.catalogBusy))return;
        if(this.catalogTimer!==undefined){clearTimeout(this.catalogTimer);this.catalogTimer=undefined;}
        const epoch=++this.catalogEpoch,actor=this.actor,query=this.catalogQuery.trim(),offset=append?this.catalogOffset:0;
        if(!append){this.catalogRows=[];this.catalogPrivate=null;this.catalogOffset=0;this.catalogHasMore=false;this.overviewChoice=null;}
        this.catalogBusy=true;this.catalogError='';this.dismissedToasts.delete('catalogError');this.cdr.markForCheck();
        try {
            // Never interpolate qualification metacharacters into a search expression.
            if(query.length>100||!/^[\p{L}\p{N} .@+\-]*$/u.test(query)){this.catalogError=this.tr('Sök med bokstäver, siffror, mellanslag, punkt, @, + eller bindestreck.','Search with letters, numbers, spaces, period, @, + or hyphen.');return;}
            const name=this.nativeRecord('Directory'), fields=[F.id,F.display,F.key,F.name,F.category,F.scope,F.enabled];
            const enabled=`'${F.enabled}' = "Y"`;
            const q=`('${F.category}' = "TEAM" AND ${enabled}${query?` AND '${F.name}' LIKE "%${query}%"`:''})`;
            const params={recorddefinition:name,queryExpression:q,propertySelection:fields,pageSize:this.teamPageSize+1,startIndex:offset,sortBy:[String(F.name),'1']} as unknown as IDataPageParams;
            const page:any=await firstValueFrom(this.dataPage(params,true).pipe(timeout(30000),takeUntil(this.destroyed$)));
            if(!Array.isArray(page?.data)||page.data.length>this.teamPageSize+1)throw Error('Invalid public team page');
            const parse=(r:any,expected:string):CatalogEntry=>{
                const key=String(val(r,F.key)??''),name=String(val(r,F.name)??''),category=String(val(r,F.category)??''),scope=String(val(r,F.scope)??'');
                if(String(val(r,F.enabled))!=='Y'||!(/^[A-Za-z0-9_-]{1,90}$/.test(key)&&/^[A-Za-z0-9_-]{1,90}$/.test(scope))||!name.trim()||name.length>150||category!==expected||(category==='TEAM'&&scope!=='GLOBAL'))throw Error('Invalid public directory');
                return {key,name,category:category as CatalogEntry['category'],scope};
            };
            const teams:CatalogEntry[]=page.data.slice(0,this.teamPageSize).map((r:any)=>parse(r,'TEAM'));
            const keys=new Set(teams.map(t=>t.key));if(keys.size!==teams.length)throw Error('Duplicate public team');
            if(epoch!==this.catalogEpoch||actor!==this.actor||actor!==this.readLogin()||this.dead)return;
            const profiles:CatalogEntry[]=[];
            if(teams.length){
                const scope='('+teams.map(t=>scopeQuery(t.key)).join(' OR ')+')';
                const raw=await this.rawPages(name,`('${F.category}' = "PROFILE" AND ${enabled} AND ${scope})`,Number.POSITIVE_INFINITY,true,fields);
                for(const r of raw){const p=parse(r,'PROFILE');if(!keys.has(p.scope))throw Error('Invalid public meeting scope');profiles.push(p);}
            }
            if(epoch!==this.catalogEpoch||actor!==this.actor||actor!==this.readLogin()||this.dead)return;
            const rows=[...(append?this.catalogRows:[]),...teams,...profiles];
            if(new Set(rows.map(r=>r.category+'/'+r.key)).size!==rows.length)throw Error('Directory changed; reload');
            // Public discovery does not imply membership. Resolve only private rows for the current catalog window, in the current user context.
            if(this.pagedPrivateOverview) {
                const scoped=await this.readPrivateScopes(rows.filter(r=>r.category==='TEAM').map(r=>r.key));
                if(epoch!==this.catalogEpoch||actor!==this.actor||actor!==this.readLogin()||this.dead)return;
                this.catalogPrivate=this.validPrivateSnapshot(scoped.t,scoped.p,true);
            } else this.catalogPrivate=null;
            this.catalogRows=rows;this.catalogOffset=offset+teams.length;this.catalogHasMore=page.data.length>this.teamPageSize;
        }catch(e){if(epoch===this.catalogEpoch&&actor===this.actor&&!this.dead){this.catalogError=this.tr('Teamkatalogen kunde inte hämtas. Försök igen.','Could not load the team directory. Try again.');console.warn('[HS] Public directory failed',{status:(e as any)?.status??null,type:e instanceof Error?e.name:'HTTP'});}}
        finally{if(epoch===this.catalogEpoch){this.catalogBusy=false;this.cdr.markForCheck();}}
    }
    loadMoreCatalog(){return this.refreshCatalog(true);}
    async reloadCatalog(){await this.refreshAdministrator(true);await Promise.all([this.refreshCatalog(),this.refreshJoins()]);}
    get catalogActionable(){return !!this.actor&&this.actor===this.readLogin()&&this.connected&&!this.dead&&!this.loading&&!this.busy&&!this.catalogBusy&&!this.catalogError&&!this.joinError&&(!this.pagedPrivateOverview||!!this.catalogPrivate);}
    catalogMember(p:JoinTarget){
        if(this.pagedPrivateOverview){const row=this.catalogPrivate?.profiles.find(x=>x.key===p.key&&x.scope===p.scope),team=this.catalogPrivate?.teams.find(t=>t.key===p.scope);return !!row&&!!team&&this.profileMembers(row,team).some(m=>m.login===this.actor);}
        const row=this.profiles.find(x=>x.key===p.key&&x.scope===p.scope);return !!row&&this.isMeetingMember(row);
    }
    catalogProtected(p:JoinTarget){return this.profiles.find(x=>x.key===p.key&&x.scope===p.scope);}
    async openCatalogSettings(p:JoinTarget){const row=this.catalogProtected(p);if(this.isAdministrator&&row){await this.openProfile(row,true);await this.refreshJoins();}}
    catalogPendingCount(p:JoinTarget){const row=this.catalogProtected(p);return row?this.pendingCount(row):0;}

    joinRows: Row[] = [];
    joinBusy = false;
    joinLoading = false;
    joinMessage = '';
    joinError = '';
    private joinEpoch = 0;
    /** Membership grants access regardless of attendance/active status. Created By is audit metadata only. */
    // A null/unset native Member Count denotes a legacy inherited roster. Zero is
    // an explicit empty meeting roster: never fall back to the team in that case.
    profileMembers(p: Row, team = this.teamFor(p)): Member[] {
        const members = p.payload.members === undefined ? team?.payload.members : p.payload.members;
        return Array.isArray(members) ? members : [];
    }
    private profileLookup?: {source:Row[]; rows:Map<string,Row>};
    isMeetingMember(p: Row) {
        if(this.profileLookup?.source!==this.profiles)
            this.profileLookup={source:this.profiles,rows:new Map(this.profiles.map(x=>[x.key,x]))};
        const current=this.profileLookup.rows.get(p.key);
        return !!this.actor && !!current && !!this.teamFor(current) && this.profileMembers(current).some(m=>m.login===this.actor);
    }
    /** Installed native application: RLS controls the available record set.
     * Legacy/custom mappings may still use the older UI compatibility path. */
    private get nativeMeetingWorkflow(): boolean {
        return this.cfg?.eventRecord === 'com.hlx.standup:Helix Standup Event' || this.cfg?.meetingCommandQueue === 'true';
    }
    /** Team membership is an attendance/display hint for admins and legacy mappings.
     * Ordinary native users see the private records actually returned by Helix. */
    isMember(p: Row) {
        const visible = !!this.actor && !!this.teamFor(p) && this.profiles.some(x=>x.key===p.key && x.scope===p.scope && x.enabled==='Y');
        if (this.nativeMeetingWorkflow) return visible;
        return visible && this.profiles.some(x => x.scope === p.scope && x.enabled === 'Y' && this.isMeetingMember(x));
    }
    private async freshTeamMembership(p: Row): Promise<boolean> {
        const actor=this.actor, generation=this.generation;
        const team=this.teamFor(p);
        if(!actor || !team) return false;
        const current=await this.readCurrentRow(this.cfg.teamRecord,team);
        if(!current || current.enabled!=='Y') return false;
        if (this.nativeMeetingWorkflow) {
            // Do not reconstruct an ACL from roster rows. Read the selected private
            // profile under the current Helix session; RLS is the security boundary.
            const profile=await this.readCurrentRow(this.cfg.profileRecord,p);
            return !this.dead && actor===this.actor && actor===this.readLogin() && generation===this.generation && !!profile && profile.scope===team.key && profile.enabled==='Y';
        }
        const profiles=(await this.page(this.cfg.profileRecord,scopeQuery(team.key),Number.POSITIVE_INFINITY,true)).filter(x=>x.scope===team.key && x.enabled==='Y');
        return !this.dead && actor===this.actor && actor===this.readLogin() && generation===this.generation && profiles.some(x=>x.key===p.key) && profiles.some(x=>this.profileMembers(x,current).some(m=>m.login===actor));
    }
    private async ensureTeamHasMember(team: Row, profileKey: string, replacement: Member[] | null) {
        const profiles=(await this.page(this.cfg.profileRecord,scopeQuery(team.key),Number.POSITIVE_INFINITY,true)).filter(x=>x.scope===team.key && x.enabled==='Y');
        if(!profiles.some(x=>x.key===profileKey)) throw Error('Configuration changed');
        const remaining=profiles.some(x=>x.key===profileKey ? (replacement||[]).some(m=>!!m.login) : this.profileMembers(x,team).some(m=>!!m.login));
        if(!remaining) throw Error('Last team member');
    }
    private administrator = false;
    private adminEpoch = 0;
    private adminCheckedAt = 0;
    private groupOne(value: unknown): boolean {
        if (Array.isArray(value))
            return value.some(v => this.groupOne(v));
        if (typeof value === 'number')
            return value === 1;
        if (typeof value === 'string')
            return value.split(/[;,]/).some(v => { const t = v.trim(); return t.toLowerCase() === 'administrator' || /^\d+(?:\s+\d+)*$/.test(t) && t.split(/\s+/).includes('1'); });
        if (value && typeof value === 'object') {
            const g = value as {
                groupId?: unknown;
                id?: unknown;
                groupName?: unknown;
                name?: unknown;
            };
            return this.groupOne(g.groupId ?? g.id ?? g.groupName ?? g.name);
        }
        return false;
    }
    get isAdministrator() { return !!this.actor && this.administrator && this.readLogin() === this.actor; }
    // UI/business restriction only. Native Record permissions remain authoritative.
    get nativeSettingsMemberLimited() { return this.nativeMeetingWorkflow && !this.isAdministrator && !this.directProcess; }
    get adminActiveSettings() { return this.nativeMeetingWorkflow && this.isAdministrator; }
    get settingsLocked() { return !!this.live && !this.adminActiveSettings; }
    canManage(p: Row) { return this.nativeMeetingWorkflow ? this.isMember(p) : this.isMember(p) || this.isAdministrator && !!this.teamFor(p); }
    private canOpenCurrent(p: Row) { return this.isMember(p) || (['settings', 'history', 'team-stats'].includes(this.tab) && this.canManage(p)); }
    private async refreshAdministrator(force = false) {
        if (!force && this.adminCheckedAt && Date.now() - this.adminCheckedAt < 30000)
            return;
        const actor = this.actor, epoch = ++this.adminEpoch;
        let result = false;
        if (actor && this.readLogin() === actor) {
            let nativeResolved = false;
            if (this.http) {
                try {
                    const context = await firstValueFrom(this.http.get<any>('/api/com.hlx.standup/server-access/context').pipe(timeout(5000), takeUntil(this.destroyed$)));
                    if (typeof context?.identityResolved === 'boolean' && typeof context.nativeAdmin === 'boolean') {
                        nativeResolved = true;
                        result = context.identityResolved === true && context.nativeLogin === actor && context.nativeAdmin;
                    }
                } catch { /* SDK group projection fallback; native record permissions remain authoritative. */ }
            }
            if (!nativeResolved && !this.nativeMeetingWorkflow) {
                try {
                    const u = this.currentUserService.get() as unknown as {
                        groupIds?: unknown;
                        groupList?: unknown;
                        groups?: unknown;
                    };
                    result = [u?.groupIds, u?.groupList, u?.groups].some(g => this.groupOne(g));
                }
                catch { }
                if (!result && /^[\p{L}\p{N} .@_+\-]+$/u.test(actor)) {
                    for (const record of ['ARS:User', 'User']) {
                        try {
                            const params = { recorddefinition: record, queryExpression: `'101' = "${actor}"`, propertySelection: [101, 104], pageSize: 2, startIndex: 0 } as unknown as IDataPageParams;
                            const response: any = await firstValueFrom(this.dataPage(params, true).pipe(timeout(5000), takeUntil(this.destroyed$)));
                            const rows = Array.isArray(response?.data) ? response.data.filter((row: any) => loginValue(val(row, 101)) === actor) : [];
                            if (rows.length === 1) {
                                result = this.groupOne(val(rows[0], 104));
                                break;
                            }
                        }
                        catch (e: any) {
                            if (e?.status === 403 || e?.statusCode === 403)
                                break;
                        }
                    }
                }
            }
        }
        if (!this.dead && epoch === this.adminEpoch && actor === this.actor && this.readLogin() === actor) {
            this.administrator = result;
            this.adminCheckedAt = Date.now();
            this.cdr.markForCheck();
        }
    }
    private async verifyManage(p: Row, force = true) {
        // Native visibility is returned by Helix; field Change permissions are checked on actual writes.
        if (this.nativeMeetingWorkflow) return this.freshTeamMembership(p);
        // Administrator authority is independent of the attendance roster in legacy mappings.
        if (this.isAdministrator) {
            await this.refreshAdministrator(force);
            if (this.isAdministrator) return !!this.teamFor(p);
        }
        if (await this.freshTeamMembership(p)) return true;
        await this.refreshAdministrator(force);
        return this.isAdministrator && !!this.teamFor(p);
    }
    overviewName(p: Row) {
        if (this.profileCounts?.source !== this.profiles) {
            const counts = new Map<string, number>();
            for (const profile of this.profiles)
                counts.set(profile.scope, (counts.get(profile.scope) || 0) + 1);
            this.profileCounts = { source: this.profiles, counts };
        }
        return (this.teamFor(p)?.name || p.name) + ((this.profileCounts.counts.get(p.scope) || 0) > 1 ? " · " + p.name : "");
    }
    get catalogGroups() {
        const q=this.catalogQuery.trim().toLocaleLowerCase();
        const byTeam=new Map<string,CatalogEntry[]>();
        for(const p of this.catalogRows)if(p.category==='PROFILE'){const group=byTeam.get(p.scope)||[];group.push(p);byTeam.set(p.scope,group);}
        return this.catalogRows.filter(t=>t.category==='TEAM').map(t=>({key:t.key,name:t.name,profiles:(byTeam.get(t.key)||[]).filter(p=>!q||t.name.toLocaleLowerCase().includes(q)||p.name.toLocaleLowerCase().includes(q)).sort((a,b)=>a.name.localeCompare(b.name))})).filter(t=>!q||t.name.toLocaleLowerCase().includes(q)||t.profiles.length>0);
    }
    /** Reuse the pre-directory team cards. Private decoration is available only through actual RLS-filtered Rows. */
    catalogRepresentative(group:CatalogGroup):Row|undefined {
        const profiles=this.pagedPrivateOverview?(this.catalogPrivate?.profiles||[]).filter(p=>p.scope===group.key&&p.enabled==='Y'):
            this.profiles.filter(p=>p.scope===group.key&&p.enabled==='Y'&&!!this.teamFor(p));
        return (this.isAdministrator?profiles.find(p=>this.pendingCount(p)>0):undefined)||profiles[0];
    }
    catalogAvatar(group:CatalogGroup){const p=this.catalogRepresentative(group);if(!p)return '';if(!this.pagedPrivateOverview)return this.teamAvatar(p);const a=this.catalogPrivate?.teams.find(t=>t.key===p.scope)?.payload.avatar;return validAvatar(a)?a:'';}
    catalogDescription(group:CatalogGroup){const p=this.catalogRepresentative(group);if(!p)return '';return this.pagedPrivateOverview?String(this.catalogPrivate?.teams.find(t=>t.key===p.scope)?.payload.description||''):this.teamDescription(p);}
    catalogMemberCount(p:Row){if(!this.pagedPrivateOverview)return this.groupMemberCount(p);const team=this.catalogPrivate?.teams.find(t=>t.key===p.scope);return new Set((this.catalogPrivate?.profiles||[]).filter(x=>x.scope===p.scope).flatMap(x=>this.profileMembers(x,team).map(m=>m.login?'login:'+m.login:'guest:'+m.id))).size;}
    catalogMeetingNames(group:CatalogGroup){return group.profiles.map(p=>p.name).join(' · ');}
    catalogGroupPending(group:CatalogGroup){return this.isAdministrator?this.profiles.filter(p=>p.scope===group.key).reduce((n,p)=>n+this.pendingCount(p),0):0;}
    catalogJoinChoices(group:CatalogGroup){return group.profiles.filter(p=>!this.catalogMember(p));}
    catalogAllPending(group:CatalogGroup){const choices=this.catalogJoinChoices(group);return choices.length>0&&choices.every(p=>this.joinPending(p));}
    catalogChoiceOpen(group:CatalogGroup){return this.overviewChoice?.key===group.key&&this.overviewChoice.mode==='join';}
    async chooseCatalog(group:CatalogGroup){
        if(this.isAdministrator||!this.catalogActionable||this.joinBusy||this.joinLoading)return;
        const current=this.catalogGroups.find(g=>g.key===group.key);if(!current)return;
        const choices=this.catalogJoinChoices(current);if(!choices.length||choices.every(p=>this.joinPending(p)))return;
        if(current.profiles.length===1){this.overviewChoice=null;await this.requestJoin(choices[0]);}
        else this.overviewChoice=this.catalogChoiceOpen(current)?null:{key:current.key,mode:'join'};
        this.cdr.markForCheck();
    }
    get otherProfiles(){return this.catalogGroups.flatMap(g=>g.profiles).filter(p=>!this.catalogMember(p));}
    private groupProfiles(profiles: Row[]) {
        const result = new Map<string, {
            key: string;
            name: string;
            profiles: Row[];
        }>();
        for (const profile of profiles) {
            const team = this.teamFor(profile);
            if (!team)
                continue;
            const group = result.get(team.key) || { key: team.key, name: team.name, profiles: [] };
            group.profiles.push(profile);
            result.set(team.key, group);
        }
        return [...result.values()].sort((a, b) => a.name.localeCompare(b.name));
    }
    get homeGroups() {
        const groups=this.groupProfiles(this.homeProfiles);
        if(!this.pagedPrivateOverview||!this.ownScopeKeys)return groups;
        // The ordered server window, not the browser locale, determines row order.
        const positions=new Map([...this.ownScopeKeys].map((k,i)=>[k,i]));
        return groups.sort((a,b)=>(positions.get(a.key)??Infinity)-(positions.get(b.key)??Infinity));
    }
    get homeCards(){return this.homeGroups.map(g=>g.profiles[0]);}
    teamTitle(p:Row){return this.teamFor(p)?.name||p.name;}
    groupPendingCount(p:Row){return this.overviewChoices(p,'start').reduce((n,x)=>n+this.pendingCount(x),0);}
    choiceOpen(p:Row, mode:'start'|'join'){return this.overviewChoice?.key===p.scope&&this.overviewChoice.mode===mode;}
    trackTeamCard(_i:number,p:Row){return p.scope;}
    trackGroup(_i: number, g: {
        key: string;
    }) { return g.key; }
    // New requests are per profile; legacy team-wide requests can only be resolved
    // unambiguously when there is exactly one enabled meeting.
    private joinScope(profileKey: string) { return 'JOIN-P-' + profileKey; }
    private joinScopes(p: JoinTarget): string[] { return [this.joinScope(p.key)]; }
    private requestFor(r: Row,p: JoinTarget) { return r.scope===this.joinScope(p.key) && r.payload.profile===p.key && r.payload.team===p.scope; }
    overviewChoice: {key:string, mode:'start'|'join'}|null=null;
    /** Opening a meeting always uses the private, RLS-filtered profile. */
    overviewChoices(p:Row, mode:'start'|'join'):Row[] { return mode==='start'?this.profiles.filter(x=>x.scope===p.scope&&this.isMember(x)):[]; }
    teamOverviewRunning(p:Row) {return this.overviewChoices(p,'start').some(x=>this.overviewRunning(x));}
    async chooseOverview(p:Row,mode:'start'|'join') {if(mode==='join'){this.setHomeTab('catalog');return;}const choices=this.overviewChoices(p,mode);if(!choices.length)return;if(choices.length===1){this.overviewChoice=null;await this.openProfile(choices[0]);}else this.overviewChoice=this.overviewChoice?.key===p.scope&&this.overviewChoice.mode===mode?null:{key:p.scope,mode};this.cdr.markForCheck();}
    async selectOverview(p:Row,mode:'start'|'join'){if(mode==='start'){this.overviewChoice=null;await this.openProfile(p);}else await this.requestJoin(p);}
    get editableProfiles(){return this.teamProfiles.filter(p=>this.canManage(p));}
    async editMeeting(p:Row){if(!this.draftDirty&&this.canManage(p))await this.openProfile(p,true);}
    async removeMeeting(p:Row, confirmed=false){
        if(!this.actionable||this.draftDirty||!this.canManage(p)||p.scope!==this.teamKey||this.teamProfiles.length<2)return;
        if(!confirmed){this.showDialog({title:this.tr('Ta bort möte','Remove meeting'),message:p.name+' · '+this.tr('Historiken behålls.','History is retained.'),accept:()=>{void this.removeMeeting(p,true);}});return;}
        this.busy=true;this.generation++;try{const fresh=await this.readCurrentRow(this.cfg.profileRecord,p);if(!fresh||!this.sameRow(fresh,p)||!await this.verifyManage(p))throw Error('Configuration changed');const team=this.teamFor(p);if(!team||!await this.teamEnabled(team,true))throw Error('Membership changed');await this.ensureTeamHasMember(team,p.key,null);if((await this.eventList(p.key,true)).some(m=>m.ended===null))throw Error(this.tr('Avsluta mötet först.','Finish the meeting first.'));if(this.nativeMeetingWorkflow)await this.retireNativeSettingsRow(this.cfg.profileRecord,fresh);else await this.saveRow(this.cfg.profileRecord,p.key,p.name,p.category,p.scope,p.payload,p,'N');this.draft=null;this.tab='home';this.homeTab='own';this.meetings=[];this.historyId='';this.clearEventCache();}catch(e){this.fail(e);}finally{this.busy=false;await this.reload();}
    }
    private validJoin(r: Row) { return r.category === 'JOIN' && r.enabled === 'Y' && !!loginValue(r.by) && r.payload?.login === r.by && typeof r.payload?.name === 'string' && r.payload.name.length <= 150; }
    private async readJoins(scopes: string[], own = false) {
        const found = new Map<string, Row>();
        const wanted = new Set(scopes);
        const queries: string[] = [];
        for (let i = 0; i < scopes.length; i += 20)
            queries.push('(' + scopes.slice(i, i + 20).map(scopeQuery).join(' OR ') + ')');
        if (own) {
            if (!/^[\p{L}\p{N} .@_+\-]+$/u.test(this.actor))
                throw Error('Unsupported login for request query');
            queries.push(`'${F.by}' = "${this.actor}"`);
        }
        for (const query of queries) {
            for (const row of await this.page(this.nativeRecord('Membership Request'), `('${F.category}' = "JOIN" AND ${query})`, 500, true)) {
                if (this.validJoin(row) && (wanted.has(row.scope) || (own && row.by === this.actor)))
                    found.set(row.id, row);
            }
        }
        return [...found.values()];
    }
    private async refreshJoins() {
        if (!this.actor || this.dead || this.adminView)
            return;
        const epoch = ++this.joinEpoch, actor = this.actor;
        this.joinLoading = true;this.cdr.markForCheck();
        try {
            // Admins must be able to see pending requests even if a private profile
            // is not currently displayed. Ordinary callers only query their own.
            const rows = this.isAdministrator
                ? (await this.page(this.nativeRecord('Membership Request'), `'${F.category}' = "JOIN"`, 2000, true)).filter(r=>this.validJoin(r))
                : await this.readJoins([], true);
            if (epoch === this.joinEpoch && actor === this.actor && !this.dead) {
                this.joinRows = rows;
                this.joinError = ''; this.dismissedToasts.delete('joinError');
            }
        }
        catch (e) {
            if (epoch === this.joinEpoch){this.joinRows=[];
                this.joinError = this.tr('Ansökningar kunde inte hämtas.', 'Could not load requests.');
                console.warn('[HS] Membership requests failed', {status:(e as any)?.status??(e as any)?.statusCode??null,type:e instanceof Error?e.name:'HTTP'});}
        }
        finally {
            if(epoch===this.joinEpoch)this.joinLoading=false;
            this.cdr.markForCheck();
        }
    }
    /** Administrative inbox: all loaded private profiles, never filtered by attendance or catalog search. */
    get adminPendingRequests(): {request:Row; profile:Row; teamName:string}[] {
        if(!this.isAdministrator)return [];
        const profiles=new Map(this.profiles.map(p=>[p.key,p])), seen=new Set<string>();
        const result:{request:Row;profile:Row;teamName:string}[]=[];
        for(const request of this.joinRows){
            const p=profiles.get(request.payload?.profile), team=p&&this.teamFor(p);
            if(!p||!team||p.enabled!=='Y'||!this.validJoin(request)||request.payload.status!=='pending'||!this.requestFor(request,p))continue;
            const key=p.key+'|'+request.by;if(seen.has(key))continue;seen.add(key);
            result.push({request,profile:p,teamName:team.name});
        }
        return result.sort((a,b)=>a.teamName.localeCompare(b.teamName)||a.profile.name.localeCompare(b.profile.name)||a.request.by.localeCompare(b.request.by));
    }
    get adminUnmappedRequests() {
        if(!this.isAdministrator)return 0;
        return this.joinRows.filter(r=>r.payload.status==='pending'&&!this.profiles.some(p=>p.enabled==='Y'&&!!this.teamFor(p)&&this.requestFor(r,p))).length;
    }
    trackAdminRequest(_i:number,item:{request:Row}){return item.request.id;}
    get pendingJoins() {
        if (!this.profile || !this.isAdministrator)
            return [];
        const profile = this.profile;
        const seen = new Set<string>();
        return this.joinRows.filter(r => this.requestFor(r,profile) && r.payload.status === 'pending' && !seen.has(r.by) && !!seen.add(r.by));
    }
    pendingCount(p: Row) {
        if (!this.isAdministrator)
            return 0;
        return new Set(this.joinRows.filter(r => this.requestFor(r,p) && r.payload.status === 'pending').map(r => r.by)).size;
    }
    joinPending(p: JoinTarget) { return this.joinRows.some(r => this.requestFor(r,p) && r.by === this.actor && r.payload.status === 'pending'); }
    async requestJoin(p: JoinTarget) {
        const target=this.catalogRows.find(x=>x.category==='PROFILE'&&x.key===p.key&&x.scope===p.scope);
        if (!target || !this.catalogActionable || this.joinBusy || this.catalogMember(target) || this.joinPending(target)) return;
        const actor = this.actor;
        this.joinBusy = true;this.cdr.markForCheck();
        try {
            const scope = this.joinScope(target.key);
            if ((await this.readJoins([], true)).some(r => r.by === actor && this.requestFor(r,target) && r.payload.status === 'pending')) {await this.refreshJoins();return;}
            if (this.dead || this.readLogin() !== actor) throw Error('Session changed');
            // Only native submission fields, no ACL or owner override. The native
            // ON_CREATE action checks current identity, catalog target and status.
            await this.saveRow(this.cfg.eventRecord, this.uid(), 'Membership request', 'JOIN', scope, { login: actor, name: actor, status: 'pending',profile:target.key,team:target.scope });
            await this.refreshJoins();
            if(!this.joinPending(target))throw Error(this.tr('Ansökan kunde inte verifieras. Ladda om katalogen.','The request could not be verified. Reload the directory.'));
        }
        catch (e) { this.fail(e); }
        finally { this.joinBusy = false;this.cdr.markForCheck(); }
    }
    async decideJoin(row: Row, approve: boolean, catalogProfile?: Row) {
        // The dashboard inbox explicitly targets the request's meeting, not the
        // administrator's current profile or membership. Settings retain their guard.
        const catalog = catalogProfile !== undefined;
        const profile = catalog ? this.profiles.find(p=>p.key===catalogProfile.key&&p.scope===catalogProfile.scope) : this.profile;
        const team = profile && this.teamFor(profile);
        if (!team || !profile || !this.isAdministrator || !this.actionable || this.joinBusy || this.joinLoading || this.draftDirty ||
            (catalog ? this.tab!=='home'||this.homeTab!=='catalog'||!this.adminPendingRequests.some(x=>x.request.id===row.id&&x.profile.key===profile.key) : this.tab!=='settings'||!!this.live||!this.pendingJoins.some(r=>r.id===row.id))) return;
        const actor=this.actor, generation=++this.generation;
        const checkSession=()=>{if(this.dead||this.actor!==actor||this.readLogin()!==actor||this.generation!==generation||!this.isAdministrator)throw Error('Session changed');};
        this.joinBusy=true;this.busy=true;this.error='';this.joinMessage='';this.dismissedToasts.delete('joinMessage');this.cdr.markForCheck();
        let membershipPublished=false, decisionSaved=false, phase='administrator';
        try {
            await this.refreshAdministrator(true);checkSession();
            phase='read-target';
            const latest=await this.readCurrentRow(this.cfg.teamRecord,team);
            const freshProfile=await this.readCurrentRow(this.cfg.profileRecord,profile);
            if(!latest||latest.enabled!=='Y'||!freshProfile||freshProfile.enabled!=='Y'||!this.sameRow(freshProfile,profile))throw Error('Membership changed');
            phase='live-check';
            if((await this.eventList(profile.key,true)).some(m=>m.ended===null))throw Error(this.tr('Avsluta mötet innan du sparar inställningar.', 'Finish the meeting before saving settings.'));
            checkSession();phase='read-request';
            const requests=(await this.readJoins(this.joinScopes(profile))).filter(r=>this.requestFor(r,profile)&&r.by===row.by&&r.payload.status==='pending');
            if(!requests.some(r=>r.id===row.id))throw Error(this.tr('Ansökan har redan ändrats. Uppdatera listan.','The request has already changed. Refresh the list.'));
            if(approve&&!this.profileMembers(freshProfile,latest).some(m=>m.login===row.by)){
                const members:Member[]=[...this.profileMembers(freshProfile,latest),{id:this.uid(),name:requests[0].payload.name||row.by,login:row.by}];
                validateMembers(members);checkSession();phase='publish-membership';
                await this.saveRow(this.cfg.profileRecord,freshProfile.key,freshProfile.name,freshProfile.category,freshProfile.scope,{...freshProfile.payload,members},freshProfile);
                membershipPublished=true;phase='verify-membership';
                const verified=await this.readCurrentRow(this.cfg.profileRecord,freshProfile);
                if(!verified||!this.profileMembers(verified,latest).some(m=>m.login===row.by))throw Error('Membership readback failed');
            }
            for(const request of requests){
                checkSession();phase='record-decision';
                // The native ACL rule can update related records on publication;
                // read the latest request and preserve its original audit identity.
                const current=await this.readCurrentRow(this.nativeRecord('Membership Request'),request);
                if(!current||!this.validJoin(current)||!this.requestFor(current,profile)||current.by!==row.by||current.payload.status!=='pending')throw Error('Request changed');
                await this.saveRow(this.cfg.eventRecord,current.key,current.name,current.category,current.scope,{...current.payload,status:approve?'approved':'denied'},current);
                const verified=await this.readCurrentRow(this.nativeRecord('Membership Request'),current);
                if(!verified||verified.payload.status!==(approve?'approved':'denied'))throw Error('Request decision readback failed');
            }
            decisionSaved=true;
            this.joinMessage=approve?this.tr('Medlemsansökan godkänd.','Membership request approved.'):this.tr('Medlemsansökan nekad.','Membership request declined.');
        }catch(e){
            console.warn('[HS] Membership decision failed',{phase,status:(e as any)?.status??(e as any)?.statusCode??null,type:e instanceof Error?e.name:'HTTP'});
            if(membershipPublished&&!decisionSaved){this.error=this.tr('Medlemskapet sparades, men ansökan kunde inte verifieras. Uppdatera listan och försök igen.','Membership was saved, but the request could not be verified. Refresh and retry.');console.warn('[HS] Membership decision incomplete',{status:(e as any)?.status??null,type:e instanceof Error?e.name:'HTTP'});}
            else this.fail(e);
        }finally{
            this.busy=false;this.joinBusy=false;
            if(!catalog&&this.tab==='settings'&&this.profileKey===profile.key)this.draft=null;
            await this.reload();
            if(this.actor===actor&&!this.dead){
                if(!catalog&&this.tab==='settings'&&!this.live&&this.profileKey===profile.key)this.openSettings();
                await this.refreshJoins();
            }
            this.cdr.markForCheck();
        }
    }
    dialog: {
        title: string;
        message: string;
        accept: () => void;
    } | null = null;
    private dialogReturnFocus?: HTMLElement;
    private showDialog(value: {
        title: string;
        message: string;
        accept: () => void;
    }) {
        this.dialogReturnFocus = typeof document !== 'undefined' ? document.activeElement as HTMLElement : undefined;
        this.dialog = value;
        this.cdr.markForCheck();
        if (typeof requestAnimationFrame !== 'undefined')
            requestAnimationFrame(() => this.hsHostRef?.nativeElement.querySelector<HTMLElement>('.hs-modal button')?.focus());
    }
    trapDialogFocus(e: KeyboardEvent) {
        const buttons = Array.from(this.hsHostRef?.nativeElement.querySelectorAll<HTMLButtonElement>('.hs-modal button') || []);
        if (!buttons.length)
            return;
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (e.shiftKey && document.activeElement === first) {
            e.preventDefault();
            last.focus();
        }
        else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault();
            first.focus();
        }
    }
    closeDialog() { this.dialog = null; this.dialogReturnFocus?.focus(); this.dialogReturnFocus = undefined; }
    acceptDialog() { const action = this.dialog?.accept; this.closeDialog(); action?.(); }
    get leaderName() { const login = this.current?.leader || ''; return this.current?.leaderName || this.current?.queue.find(m => m.login === login && m.name !== login)?.name || this.members.find(m => m.login === login && m.name !== login)?.name || (login === this.actor ? this.personalAvatarName : '') || login; }
    get canTakeOver() { return !!this.live && this.tab === 'meeting' && !this.canControl && !!this.live.queue.some(m => m.login === this.actor && m.status !== 'absent'); }
    async takeOver() {
        if (this.canTakeOver)
            await this.send('takeover');
    }
    /** Arrays are replaced, not mutated, after native reads. Build lookup once per snapshot. */
    teamFor(p: Row) {
        if (this.teamLookup?.source !== this.teams)
            this.teamLookup = { source: this.teams, rows: new Map(this.teams.map(t => [t.key, t])) };
        return this.teamLookup.rows.get(p.scope);
    }
    private overviewStatus = new Map<string, boolean>();
    overviewStatusError = false;
    private overviewStatusBusy = false;
    overviewRunning(p: Row) { return this.overviewStatus.get(p.key) === true; }
    /** Presentation only. Server RLS decides which native headers are returned.
     * Fresh native installations publish one header per meeting. Until the first
     * header exists, use the existing event reader. Never use the projection to authorize commands. */
    private async nativeOverviewRunning(p: Row): Promise<boolean|undefined> {
        const record = this.nativeRecord('Meeting');
        const rows = await this.rawPages(record, `(${scopeQuery(p.key)} AND '${F.category}' = "MEETING_STATE")`, 20000, true,
            [F.id,F.key,F.category,F.scope,F.enabled,N.meeting,N.team,N.profile,N.meetingStatus,N.sourceCount,N.sourceRevision,N.rev]);
        if(!rows.length) return undefined;
        let open=0; const ids=new Set<string>();
        for(const row of rows) {
            const status=String(val(row,N.meetingStatus)), meeting=String(val(row,N.meeting)??''), count=Number(val(row,N.sourceCount));
            if(val(row,F.category)!=='MEETING_STATE'||val(row,F.enabled)!=='Y'||val(row,F.scope)!==p.key||val(row,N.profile)!==p.key||val(row,N.team)!==p.scope||
                !/^STATE-[a-f0-9]{64}$/.test(String(val(row,F.key)))||!meeting||ids.has(meeting)||!['Running','Paused','Ready','Ended'].includes(status)||
                !Number.isSafeInteger(count)||count<1||!val(row,N.rev)||!val(row,N.sourceRevision)) throw Error('Invalid native meeting state header');
            ids.add(meeting); if(status!=='Ended') open++;
        }
        if(open>1) throw Error('Multiple active native meeting state headers');
        return open===1;
    }
    /** Limit concurrent profile lookups so opening the catalogue does not flood the server. */
    private async refreshOverviewStatus() {
        if (this.overviewStatusBusy || this.dead || this.tab !== 'home' || !this.connected)
            return;
        this.overviewStatusBusy = true;
        const visible = new Set(this.visibleHomeCards.map(c=>c.scope));
        const g = this.generation, actor = this.actor, profiles = this.homeProfiles.filter(p=>visible.has(p.scope)), updated = new Map<string, boolean>();
        let failed = false, index = 0;
        try {
            const worker = async () => {
                while (index < profiles.length && g === this.generation && !this.dead && this.tab === 'home') {
                    const p = profiles[index++];
                    try {
                        // Direct native publication does not yet maintain the optional status projection.
                        updated.set(p.key, (await this.eventList(p.key)).some(m => m.ended === null));
                        if (g === this.generation && actor === this.actor && this.tab === 'home' && !this.dead) {
                            this.overviewStatus.set(p.key, updated.get(p.key)!);
                            this.cdr.markForCheck();
                        }
                    }
                    catch {
                        failed = true;
                    }
                }
            };
            await Promise.all(Array.from({ length: Math.min(3, profiles.length) }, worker));
            if (g === this.generation && actor === this.actor && this.tab === 'home' && !this.dead) {
                this.overviewStatus = updated;
                this.overviewStatusError = failed;
            }
        }
        finally {
            this.overviewStatusBusy = false;
            this.cdr.markForCheck();
        }
    }
    private async refreshHome() {
        if (this.polling || this.busy || this.loading)
            return;
        const g = this.generation;
        this.polling = true;
        try {
            await this.refreshAdministrator();
            const data=await this.readPrivateOverview(this.teamKey);
            if (g !== this.generation || this.dead || this.busy || this.tab !== 'home')
                return;
            this.applyPrivateOverview(data);
            if(this.pagedPrivateOverview&&this.homeTab==='catalog'&&!this.catalogBusy&&this.catalogRows.length){
                const epoch=this.catalogEpoch;
                const scoped=await this.readPrivateScopes(this.catalogRows.filter(r=>r.category==='TEAM').map(r=>r.key));
                if(g!==this.generation||this.dead||this.busy||this.tab!=='home')return;
                if(epoch===this.catalogEpoch)this.catalogPrivate=this.validPrivateSnapshot(scoped.t,scoped.p,true);
            }
            this.connected = true;
            this.lastSync = Date.now();
            this.resetPollBackoff();
            await Promise.all([this.refreshJoins(), this.refreshOverviewStatus()]);
        }
        catch (e) {
            if (g === this.generation) {
                this.connected = false;
                this.lastSync = Date.now();
                this.schedulePollRetry();
                this.fail(e);
            }
        }
        finally {
            this.polling = false;
            this.cdr.markForCheck();
            this.syncBrowserRoute();
        }
    }
    async openProfile(p: Row, settings = false) {
        if (!this.actionable || this.draftDirty || !(settings ? this.canManage(p) : this.isMember(p)) || !this.profiles.some(x => x.key === p.key) || this.personalAvatarBusy)
            return;
        const epoch = this.generation, actor = this.actor;
        if (settings && !this.isMember(p) && !await this.verifyManage(p))
            return;
        if (this.dead || epoch !== this.generation || actor !== this.actor || !this.actionable)
            return;
        const sourceHomeTab = this.homeTab;
        this.error = '';
        this.closePopup();
        this.teamKey = p.scope;
        this.profileKey = p.key;
        this.meetings = [];
        this.historyId = '';
        this.draft = null;
        this.draftProfile = undefined;
        this.draftTeam = undefined;
        this.resetPanels();
        this.excluded.clear();
        this.includedInactive.clear();
        this.attendanceQuery = '';
        this.historyList = false;
        // Load the target meeting first. Never leave a settings page without a matching draft.
        this.tab = settings ? 'settings' : 'meeting';
        await this.reload({team:p.scope,profile:p.key});
        if (this.dead || actor !== this.actor) return;
        if (!this.connected || this.profileKey!==p.key || this.teamKey!==p.scope || !this.profile || !this.team || (settings && !this.canManage(this.profile))) {
            this.draft=null;
            this.tab='home';
            this.homeTab=sourceHomeTab;
            if(this.connected) this.error=this.tr('Det valda mötet kunde inte öppnas. Uppdatera listan och försök igen.','The selected meeting could not be opened. Refresh the list and retry.');
            this.syncBrowserRoute(true);
            this.cdr.markForCheck();
            return;
        }
        if (settings && !this.settingsLocked) {
            this.openSettings();
            if(!this.hasSettingsDraft(p.scope,p.key)) {
                this.draft=null;this.tab='home';this.homeTab=sourceHomeTab;
                this.error=this.tr('Inställningarna kunde inte läsas. Försök igen.','Settings could not be loaded. Try again.');
            }
        } else if (settings && this.settingsLocked) {
            // A team may contain multiple meeting profiles. Keep the requested settings
            // route and offer the other profiles, without opening or editing the active meeting.
            this.draft=null;
            this.tab='settings';
        }
        this.syncBrowserRoute();
        this.cdr.markForCheck();
    }
    showHistory() {
        if (this.busy || this.teamAvatarBusy)
            return;
        if (this.draftDirty) {
            this.showDialog({ title: this.tr('Osparade ändringar', 'Unsaved changes'), message: this.tr('Kasta osparade ändringar?', 'Discard unsaved changes?'), accept: () => { this.draft = null; this.showHistory(); } });
            return;
        }
        this.go('history');
        if (this.tab === 'history') {
            this.historyList = true;
            this.scheduleBrowserRoute();
            void this.loadHistoryReports();
        }
    }
    async confirmEnd() {
        if (!this.canControl || !this.actionable)
            return;
        if (await this.send('end'))
            await this.home();
    }
    async backFromPage() {
        if (this.busy || this.starting || this.personalAvatarBusy || this.teamAvatarBusy) return;
        const p = this.profile;
        if (this.tab === 'history' && this.historyFromSettings && p && this.canManage(p) && this.actionable) {
            await this.openProfile(p, true);
            return;
        }
        await this.home();
    }
    async home() {
        if (this.busy || this.starting || this.personalAvatarBusy)
            return;
        this.closePopup();
        this.homeTab = 'own';this.overviewChoice=null;
        if (this.draftDirty) {
            this.showDialog({ title: this.tr('Osparade ändringar', 'Unsaved changes'), message: this.tr('Kasta osparade ändringar?', 'Discard unsaved changes?'), accept: () => { this.draft = null; void this.home(); } });
            return;
        }
        this.draft = null;
        this.resetPanels();
        this.excluded.clear();
        this.includedInactive.clear();
        this.tab = 'home';
        await this.reload();
    }
    get attendanceMembers() { const q = this.attendanceQuery.trim().toLocaleLowerCase(); return this.meetingMembers.filter(m => !q || (m.name + ' ' + (m.login || '')).toLocaleLowerCase().includes(q)); }
    memberInactive(id: string) { return (this.profile?.payload.inactiveMemberIds || []).includes(id); }
    isSelected(id: string) { return !this.excluded.has(id) && (!this.memberInactive(id) || this.includedInactive.has(id)); }
    selectAll(activeOnly: boolean) {
        this.excluded.clear();
        this.includedInactive.clear();
        if (!activeOnly)
            for (const m of this.meetingMembers)
                this.excluded.add(m.id);
    }
    get previousAvailable() {
        const m = this.live;
        if (!m)
            return false;
        const a = active(m), i = a ? m.queue.indexOf(a) : m.queue.length;
        return m.queue.slice(0, i).some(x => x.status === 'done');
    }
    async navigateSpeaker(direction: 'next' | 'previous') {
        if (!this.canControl || !this.actionable || this.navigationLocked || (direction === 'previous' && !this.previousAvailable))
            return;
        this.navigationLocked = true;
        clearTimeout(this.navigationTimer);
        this.cdr.markForCheck();
        try {
            await this.send(direction);
        }
        finally {
            if (!this.dead)
                this.navigationTimer = setTimeout(() => { this.navigationLocked = false; this.cdr.markForCheck(); }, 2000);
        }
    }
    toggleDark() {
        this.dark = !this.dark;
        try {
            localStorage.setItem('hlx-standup-theme', this.dark ? 'dark' : 'light');
        }
        catch { }
        this.fitViewport();
    }
    get draftGuestRows(): Member[] { const names = new Set(this.lines(this.draftMembers)); return (this.draftProfile ? this.profileMembers(this.draftProfile,this.draftTeam) : []).filter((m: Member) => !m.login && names.has(m.name)); }
    draftInactive(id: string) { return this.draft?.inactiveMemberIds?.includes(id) === true; }
    toggleInactive(id: string, disabled: boolean) {
        if (!this.draft)
            return;
        const ids = new Set(this.draft.inactiveMemberIds || []);
        if (disabled)
            ids.add(id);
        else
            ids.delete(id);
        this.draft.inactiveMemberIds = [...ids];
    }
    private avatarScope(login: string) { return 'AVATAR-' + preferenceScope(login).slice(5); }
    avatarFor(m: Member) {
        if (m.login) {
            const own = this.avatarRows.get(m.login);
            if (own)
                return validAvatar(own.payload?.avatar) ? own.payload.avatar : '';
        }
        return validAvatar(m.avatar) ? m.avatar : '';
    }
    private avatarLogins() {
        const ids = new Set<string>();
        if (this.actor)
            ids.add(this.actor);
        for (const m of [...(this.profile && this.isMember(this.profile) ? this.members : []), ...this.extraMembers, ...(this.current?.queue || [])])
            if (m.login)
                ids.add(m.login);
        return [...ids].sort();
    }
    private async readAvatars(logins: string[]) {
        const record = this.cfg.eventRecord, wanted = new Set(logins), found = new Map<string, Row>();
        for (let i = 0; i < logins.length; i += 20) {
            const scopes = [...new Set(logins.slice(i, i + 20).map(l => this.avatarScope(l)))];
            const query = `('${F.category}' = "AVATAR" AND (${scopes.map(scopeQuery).join(' OR ')}))`;
            for (const row of await this.page(record, query, 500, true)) {
                if (row.category !== 'AVATAR' || row.enabled !== 'Y' || !wanted.has(row.by) || row.scope !== this.avatarScope(row.by) || row.payload?.login !== row.by || !(row.payload.avatar === '' || validAvatar(row.payload.avatar)))
                    continue;
                const old = found.get(row.by);
                if (!old || row.display.padStart(20, '0') > old.display.padStart(20, '0'))
                    found.set(row.by, row);
            }
        }
        return found;
    }
    private setOwnAvatar(row?: Row) {
        if (row)
            this.avatarRows.set(this.actor, row);
        else
            this.avatarRows.delete(this.actor);
        this.personalAvatar = row && validAvatar(row.payload?.avatar) ? row.payload.avatar : '';
    }
    private async refreshAvatars() {
        if (!this.actor || !this.cfg?.eventRecord || this.dead || this.avatarRefreshing || this.popup === 'personal')
            return;
        const logins = this.avatarLogins(), key = logins.join('\n'), actor = this.actor, record = this.cfg.eventRecord;
        if (key === this.avatarRefreshKey && Date.now() - this.avatarRefreshAt < 15000)
            return;
        this.avatarRefreshing = true;
        const epoch = ++this.avatarReadEpoch;
        try {
            const found = await this.readAvatars(logins);
            if (!this.dead && this.avatarReadEpoch === epoch && this.actor === actor && this.cfg.eventRecord === record && this.avatarLogins().join('\n') === key) {
                this.avatarRows = found;
                this.avatarRefreshAt = Date.now();
                this.avatarRefreshKey = key;
                this.setOwnAvatar(found.get(actor));
                this.cdr.markForCheck();
            }
        }
        catch {
            console.warn('[HS] Avatar lookup failed');
        }
        finally {
            this.avatarRefreshing = false;
            if (!this.dead)
                this.cdr.markForCheck();
        }
    }
    async openPersonal() {
        if (!this.actor || this.busy || this.draftDirty || this.personalAvatarBusy)
            return;
        if (!this.openPopup('personal'))
            return;
        this.avatarError = ''; this.dismissedToasts.delete('avatarError');
        this.personalAvatarBusy = true;
        this.personalAvatarReady = false;
        this.avatarReadEpoch++;
        const actor = this.actor, request = ++this.personalAvatarRequest, record = this.cfg.eventRecord;
        try {
            const [rows, name] = await Promise.all([this.readAvatars([actor]), this.creatorName(actor)]);
            if (this.dead || this.actor !== actor || this.cfg.eventRecord !== record || request !== this.personalAvatarRequest || this.popup !== 'personal')
                return;
            const row = rows.get(actor);
            this.personalAvatarBase = row;
            this.setOwnAvatar(row);
            this.personalAvatarName = name;
            this.personalAvatarDraft = this.personalAvatar;
            this.personalAvatarReady = true;
        }
        catch {
            if (this.actor === actor && this.popup === 'personal')
                this.avatarError = this.tr('Profilbilden kunde inte hämtas. Försök igen.', 'Could not load your profile photo. Retry.');
        }
        finally {
            this.personalAvatarBusy = false;
            this.cdr.markForCheck();
        }
    }
    private async compressAvatar(file: File): Promise<string> {
        if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024)
            throw Error(this.tr('Välj JPEG, PNG eller WebP (max 5 MB).', 'Choose JPEG, PNG or WebP (max 5 MB).'));
        const img = await createImageBitmap(file);
        try {
            const canvas = document.createElement('canvas');
            canvas.width = canvas.height = 96;
            const ctx = canvas.getContext('2d');
            if (!ctx)
                throw Error(this.tr('Bilden kunde inte bearbetas.', 'Could not process the image.'));
            const size = Math.min(img.width, img.height);
            ctx.fillStyle = '#fff';
            ctx.fillRect(0, 0, 96, 96);
            ctx.drawImage(img, (img.width - size) / 2, (img.height - size) / 2, size, size, 0, 0, 96, 96);
            for (const quality of [.78, .6, .45, .3]) {
                const url = canvas.toDataURL('image/jpeg', quality);
                if (validAvatar(url))
                    return url;
            }
            throw Error(this.tr('Bilden är för stor efter komprimering.', 'Image is too large after compression.'));
        }
        finally {
            img.close();
        }
    }
    async uploadTeamAvatar(e: any) {
        const input = e.target as HTMLInputElement;
        const file = input.files?.[0];
        input.value = '';
        if (!file || !this.draft || !this.profile || !this.canManage(this.profile) || !this.actionable || this.settingsLocked || this.tab !== 'settings' || this.teamAvatarBusy)
            return;
        const request = ++this.teamAvatarRequest, actor = this.actor, draft = this.draft, key = this.teamKey;
        this.teamAvatarError = ''; this.dismissedToasts.delete('teamAvatarError');
        this.teamAvatarBusy = true;
        try {
            const url = await this.compressAvatar(file);
            if (!this.dead && this.actor === actor && this.draft === draft && this.teamKey === key && this.tab === 'settings' && request === this.teamAvatarRequest)
                this.draftTeamAvatar = url;
        }
        catch (e: any) {
            if (request === this.teamAvatarRequest && this.draft === draft)
                this.teamAvatarError = this.errorMessage(e);
        }
        finally {
            if (request === this.teamAvatarRequest) {
                this.teamAvatarBusy = false;
                this.cdr.markForCheck();
            }
        }
    }
    removeTeamAvatar() {
        if (this.draft && this.profile && this.canManage(this.profile) && this.actionable && !this.settingsLocked && !this.teamAvatarBusy) {
            this.draftTeamAvatar = '';
            this.teamAvatarError = ''; this.dismissedToasts.delete('teamAvatarError');
            this.cdr.markForCheck();
        }
    }
    async uploadPersonalAvatar(e: any) {
        const input = e.target as HTMLInputElement;
        const file = input.files?.[0];
        input.value = '';
        if (!file || !this.actor || this.popup !== 'personal' || this.personalAvatarBusy || !this.personalAvatarReady)
            return;
        this.avatarError = ''; this.dismissedToasts.delete('avatarError');
        const actor = this.actor, request = ++this.personalAvatarRequest;
        this.personalAvatarBusy = true;
        try {
            const url = await this.compressAvatar(file);
            if (this.actor === actor && request === this.personalAvatarRequest && this.popup === 'personal' && !this.dead)
                this.personalAvatarDraft = url;
        }
        catch (e: any) {
            this.avatarError = this.errorMessage(e);
        }
        finally {
            this.personalAvatarBusy = false;
            this.cdr.markForCheck();
        }
    }
    async savePersonalAvatar() {
        if (!this.actor || this.popup !== 'personal' || !this.actionable || this.personalAvatarBusy || !this.personalAvatarReady || !(this.personalAvatarDraft === '' || validAvatar(this.personalAvatarDraft)))
            return;
        const actor = this.actor, avatar = this.personalAvatarDraft, scope = this.avatarScope(actor), record = this.cfg.eventRecord;
        this.personalAvatarBusy = true;
        this.busy = true;
        this.avatarError = ''; this.dismissedToasts.delete('avatarError');
        this.avatarReadEpoch++;
        let saved = false;
        try {
            const old = (await this.readAvatars([actor])).get(actor), base = this.personalAvatarBase;
            if (this.dead || this.actor !== actor || this.readLogin() !== actor || this.cfg.eventRecord !== record)
                throw Error('Session changed');
            if (old?.id !== base?.id || old?.raw !== base?.raw || old?.version !== base?.version)
                throw Error(this.tr('Profilbilden ändrades i en annan session. Ladda om profilen.', 'The profile photo changed in another session. Reload the profile.'));
            await this.saveRow(record, old?.key || this.uid(), 'Personal avatar', 'AVATAR', scope, { login: actor, avatar }, old);
            const verified = (await this.readAvatars([actor])).get(actor);
            if (this.actor !== actor || this.dead || this.cfg.eventRecord !== record)
                return;
            if (!verified || verified.payload?.avatar !== avatar)
                throw Error('Avatar save could not be verified');
            this.personalAvatarBase = verified;
            this.setOwnAvatar(verified);
            this.avatarRefreshAt = 0;
            saved = true;
        }
        catch (e: any) {
            this.avatarError = this.errorMessage(e);
        }
        finally {
            this.busy = false;
            this.personalAvatarBusy = false;
            if (saved && !this.dead && this.actor === actor && this.popup === 'personal' && this.cfg.eventRecord === record) this.closePopup();
            this.cdr.markForCheck();
        }
    }
    private statsProjection?: {
        meetings: Meeting[];
        period: string;
        list: Meeting[];
        average: number;
        participation: number;
        help: number;
    };
    private get statsData() {
        if (this.statsProjection?.meetings === this.statsMeetings && this.statsProjection.period === this.statsPeriod)
            return this.statsProjection;
        const since = this.statsPeriod === 'all' ? 0 : Date.now() - Number(this.statsPeriod) * 86400000;
        const list = this.statsMeetings.filter(m => m.ended !== null && m.ended >= Math.floor(since/1000)*1000);
        let total = 0, participation = 0, help = 0;
        for (const m of list) {
            total += meetingSeconds(m, m.ended!);
            help += m.topics.filter(x => x.kind === 'help' || x.kind === 'blocker').length;
            participation += m.queue.filter(p => p.status !== 'absent').length;
        }
        return this.statsProjection = { meetings: this.statsMeetings, period: this.statsPeriod, list, average: list.length ? Math.round(total / list.length) : 0, participation: list.length ? Math.round(participation / list.length * 10) / 10 : 0, help };
    }
    get statsFiltered() { return this.statsData.list; }
    get statsAverage() { return this.statsData.average; }
    get statsParticipation() { return this.statsData.participation; }
    get statsHelp() { return this.statsData.help; }
    private statsTeamByMeeting = new Map<string, string>();
    private teamStatsCache?: {
        list: Meeting[];
        rows: {
            key: string;
            name: string;
            count: number;
            help: number;
            seconds: number;
            participants: number;
        }[];
    };
    get statsTeams() {
        const list = this.statsFiltered;
        if (this.teamStatsCache?.list === list)
            return this.teamStatsCache.rows;
        const groups = new Map<string, {
            key: string;
            name: string;
            count: number;
            help: number;
            seconds: number;
            participants: number;
        }>();
        for (const m of list) {
            const key = this.statsTeamByMeeting.get(m.id) || m.snapshot.team;
            const row = groups.get(key) || { key, name: this.teams.find(t => t.key === key)?.name || m.snapshot.team, count: 0, help: 0, seconds: 0, participants: 0 };
            row.count++;
            row.help += m.topics.filter(x => x.kind === 'help' || x.kind === 'blocker').length;
            row.seconds += meetingSeconds(m, m.ended!);
            row.participants += m.queue.filter(p => p.status !== 'absent').length;
            groups.set(key, row);
        }
        const rows = [...groups.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
        this.teamStatsCache = { list, rows };
        return rows;
    }
    get statsMaxHelp() { return this.statsTeams.reduce((max, t) => Math.max(max, t.help), 1); }
    private memberStatsCache?: {
        list: Meeting[];
        rows: {
            key: string;
            name: string;
            count: number;
            help: number;
        }[];
    };
    get statsMembers() {
        const list = this.statsFiltered;
        if (this.memberStatsCache?.list === list)
            return this.memberStatsCache.rows;
        const map = new Map<string, {
            key: string;
            name: string;
            count: number;
            help: number;
        }>();
        for (const m of list) {
            const ids = new Map<string, string>(), seen = new Set<string>();
            for (const p of m.queue) {
                const key = p.login ? 'login:' + p.login : 'guest:' + p.id;
                ids.set(p.id, key);
                const row = map.get(key) || { key, name: p.name, count: 0, help: 0 };
                if (p.status !== 'absent' && !seen.has(key)) {
                    row.count++;
                    seen.add(key);
                }
                map.set(key, row);
            }
            for (const topic of m.topics) {
                if (topic.kind !== 'help' && topic.kind !== 'blocker')
                    continue;
                const key = topic.speakerId ? ids.get(topic.speakerId) : undefined;
                const row = key ? map.get(key) : undefined;
                if (row)
                    row.help++;
            }
        }
        const rows = [...map.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
        this.memberStatsCache = { list, rows };
        return rows;
    }
    attendancePercent(count: number) { return this.statsFiltered.length ? Math.round(100 * count / this.statsFiltered.length) : 0; }
    get statsHelpAverage() { return this.statsFiltered.length ? Math.round(10 * this.statsHelp / this.statsFiltered.length) / 10 : 0; }
    get statsHelpMembers() { return this.statsMembers.filter(p => p.help > 0).sort((a, b) => b.help - a.help || a.name.localeCompare(b.name)).slice(0, 5); }
    /** The archive is never queried by the live event replay or written by this client. */
    private async readReports(p: Row, period: string, archived = false): Promise<MeetingResult[]> {
        const map=archived?this.archiveMapping():undefined;
        if(archived && !map) return [];
        const start=periodStart(period), record=map?map['Meeting']:this.nativeRecord('Meeting');
        const q=`(${scopeQuery(p.key)} AND '${N.profile}' = "${p.key}" AND '${N.meetingStatus}' = "Ended" AND '${F.category}' = "MEETING_RESULT" AND '${F.enabled}' = "Y"${start?` AND '${N.endTime}' >= ${start}`:''})`;
        const rows=await this.hydrate(record,await this.rawPages(record,q,20000,true),map);
        const ids=new Set<string>();
        const results:MeetingResult[]=[];
        for(const row of rows) {
            const x=row.payload as MeetingResult;
            if(row.scope!==p.key || row.category!=='MEETING_RESULT' || row.enabled!=='Y' || x.profile!==p.key || x.team!==p.scope || x.meeting!==row.key || ids.has(row.key)) throw Error('Invalid or duplicate meeting result');
            reportMeeting(x);
            ids.add(row.key);
            if(x.endTime>=start) results.push(x);
        }
        return results;
    }
    private async statisticsForProfile(p: Row): Promise<Meeting[]> {
        // Native mode is deliberately opt-in: it requires complete, server-verified backfill.
        if(this.nativeReporting) {
            const live=await this.readReports(p,this.statsPeriod);
            const archived=await this.readReports(p,this.statsPeriod,true);
            const reports=mergeReports(live,archived);
            if(!this.checkpointEnabled) return reports.map(reportMeeting);
            // A completed event can precede its report projection. Include the replay tail
            // so failed or delayed materialization cannot silently undercount statistics.
            const byId=new Map(reports.map(r=>[r.meeting,reportMeeting(r)]));
            const reportById=new Map(reports.map(r=>[r.meeting,r]));
            const start=periodStart(this.statsPeriod)*1000;
            for(const m of await this.eventList(p.key)) {
                const report=reportById.get(m.id);
                if(report && (m.ended===null || !sameNative('MEETING_RESULT',completedResult(m,p.scope,p.key),report))) throw Error('Conflicting meeting results');
                if(m.ended!==null && m.ended>=start && !report) byId.set(m.id,m);
            }
            return Array.from(byId.values());
        }
        const events=await this.eventList(p.key);
        if(!this.archiveConfigured) return events;
        const archived=await this.readReports(p,this.statsPeriod,true);
        const byId=new Map(events.map(m=>[m.id,m]));
        for(const r of archived) {
            const m=byId.get(r.meeting);
            if(m) {
                if(m.ended===null || !sameNative('MEETING_RESULT',completedResult(m,p.scope,p.key),r)) throw Error('Conflicting meeting results');
            } else byId.set(r.meeting,reportMeeting(r));
        }
        return Array.from(byId.values());
    }
    async selectStatsPeriod(period:string) {
        if(this.statsBusy) return;
        periodStart(period);
        this.statsPeriod=period;
        if(this.nativeReporting||this.archiveConfigured) {
            if(this.adminView) await this.loadStatistics(); else await this.loadTeamStatistics();
        }
    }
    private historyReports?: {actor:string; profile:string; rows:Meeting[]};
    historyReportError='';
    historyReportBusy=false;
    private clearHistoryReports() { this.historyReports=undefined; this.historyReportError=''; }
    private async loadHistoryReports() {
        if(!this.archiveConfigured && !this.nativeReporting) return;
        const p=this.profile,team=this.team,g=this.generation,actor=this.actor;
        if(!p||!team||this.historyReportBusy||!this.canManage(p)) return;
        this.clearHistoryReports();this.historyReportBusy=true;this.cdr.markForCheck();
        try {
            if(!await this.teamEnabled(team,true)) throw Error('Access denied');
            const rows=mergeReports(this.nativeReporting?await this.readReports(p,'all'):[],await this.readReports(p,'all',true));
            const live=new Map(this.meetings.map(m=>[m.id,m]));
            for(const r of rows) {
                const m=live.get(r.meeting);
                if(m && (m.ended===null || !sameNative('MEETING_RESULT',completedResult(m,p.scope,p.key),r))) throw Error('Conflicting meeting results');
            }
            if(!this.dead&&this.generation===g&&this.actor===actor&&this.profileKey===p.key&&this.tab==='history'&&this.canManage(p))
                this.historyReports={actor,profile:p.key,rows:rows.map(reportMeeting)};
        } catch(e) { if(this.generation===g&&this.actor===actor) this.historyReportError=this.errorMessage(e); }
        finally { this.historyReportBusy=false;this.cdr.markForCheck(); }
    }
    /** Only the accepted, completed event stream is allowed to create a report. A failure
     * must never undo a successfully committed end event. Backfill remains the repair path. */
    reportWarning='';
    private async persistCompletedReport(m:Meeting,p:Row) {
        const record=this.nativeRecord('Meeting'), result=completedResult(m,p.scope,p.key);
        const q=scopeQuery(p.key)+ ' AND '+scopeQuery(m.id).replace(String(F.scope),String(F.key));
        const rows=(await this.page(record,q,20000,true)).filter(r=>r.key===m.id);
        if(rows.length>1) throw Error('Invalid or duplicate meeting result');
        const old=rows[0];
        if(old && old.category!=='MEETING_RESULT') throw Error('Meeting report key collision');
        if(old && old.enabled==='Y' && sameNative('MEETING_RESULT',result,old.payload)) return;
        // Check for already archived copy before writing any replacement.
        if(this.archiveConfigured) {
            const map=this.archiveMapping()!;
            const archived=(await this.hydrate(map['Meeting'],await this.rawPages(map['Meeting'],q,20000,true),map)).filter(r=>r.key===m.id);
            if(archived.length) throw Error('Archived meeting is read only');
        }
        await this.saveRow(record,m.id,result.meetingName,'MEETING_RESULT',p.key,result,old);
        const verified=(await this.page(record,q,20000,true)).filter(r=>r.key===m.id);
        if(verified.length!==1||!sameNative('MEETING_RESULT',result,verified[0].payload)) throw Error('Meeting result read-back failed');
    }
    async openTeamStatistics(p: Row) {
        if (!this.actionable || this.statsBusy || this.draftDirty || !this.canManage(p) || !this.profiles.some(x => x.key === p.key))
            return;
        const g = this.generation;
        if (!await this.verifyManage(p) || g !== this.generation || this.dead)
            return;
        this.resetPanels();
        this.teamKey = p.scope;
        this.profileKey = p.key;
        this.meetings = [];
        this.historyId = '';
        this.tab = 'team-stats';
        this.statsPeriod = 'all';
        this.statsMeetings = [];
        this.statsError = '';
        await this.loadTeamStatistics();
    }
    async loadTeamStatistics() {
        if (this.tab !== 'team-stats' || !this.actionable || this.statsBusy || !this.profile || !this.team)
            return;
        const g = ++this.generation, actor = this.actor, team = this.team, p = this.profile;
        this.statsBusy = true;
        this.statsError = '';
        this.statsMeetings = [];
        this.cdr.markForCheck();
        try {
            if (!await this.teamEnabled(team, true))
                throw Error(this.tr('Åtkomst saknas', 'Access denied'));
            const all: Meeting[] = [];
            for (const profile of this.profiles.filter(x => x.scope === p.scope && this.canManage(x))) {
                if (this.dead || g !== this.generation || actor !== this.actor || this.tab !== 'team-stats')
                    return;
                all.push(...await this.statisticsForProfile(profile));
            }
            if(new Set(all.map(m=>m.id)).size!==all.length) throw Error('Conflicting meeting results');
            if (g === this.generation && this.tab === 'team-stats' && !this.dead)
                this.statsMeetings = all;
        }
        catch (e: any) {
            if (g === this.generation)
                this.statsError = this.errorMessage(e);
        }
        finally {
            this.statsBusy = false;
            this.cdr.markForCheck();
        }
    }
    async loadStatistics() {
        if (!this.adminView || !this.actionable || this.statsBusy)
            return;
        this.statsBusy = true;
        this.statsError = '';
        this.statsMeetings = [];
        this.statsTeamByMeeting.clear();
        this.teamStatsCache = undefined;
        const g = this.generation;
        try {
            await this.refreshAdministrator(true);
            if(!this.isAdministrator) throw Error('Administrator required');
            const all: Meeting[] = [];
            for (const p of this.profiles) {
                if (this.dead || g !== this.generation)
                    return;
                const meetings = await this.statisticsForProfile(p);
                for (const m of meetings)
                    this.statsTeamByMeeting.set(m.id, p.scope);
                all.push(...meetings);
            }
            if(new Set(all.map(m=>m.id)).size!==all.length) throw Error('Conflicting meeting results');
            if (g === this.generation)
                this.statsMeetings = all;
        }
        catch (e: any) {
            this.statsError = this.errorMessage(e);
        }
        finally {
            this.statsBusy = false;
            this.cdr.markForCheck();
        }
    }
    /** Installed native UI strings are independent rows. The admin editor is a Helix view. */
    get nativeTextAdmin(): boolean {
        return this.cfg?.textRecord === 'com.hlx.standup:Helix Standup Text' && this.nativeMeetingWorkflow;
    }
    private async readNativeTextOverrides(): Promise<Record<string, string>> {
        // Presentation data only. The session's native RLS determines which rows are returned.
        const q = `${scopeQuery('GLOBAL')} AND '${F.category}' = "UI_TEXT" AND '${F.enabled}' = "Y" AND '${N.textValue}' != $NULL$ AND '${N.textValue}' != ""`;
        const rows = await this.rawPages(this.nativeRecord('Text Value'), q, 1000, true,
            [F.id,F.display,F.scope,F.category,F.enabled,N.textKey,N.textValue]);
        const overrides: Record<string,string> = Object.create(null);
        const seen = new Set<string>();
        for (const r of rows) {
            if (val(r,F.scope)!=='GLOBAL'||val(r,F.category)!=='UI_TEXT'||val(r,F.enabled)!=='Y') continue;
            const key=val(r,N.textKey), value=val(r,N.textValue);
            if (typeof key!=='string'||!UI_TEXT_KEYS.has(key)) continue;
            if (seen.has(key)) throw Error('Duplicate native UI text key');
            seen.add(key);
            if(typeof value==='string'&&value.trim()&&value.length<=500) overrides[key]=value;
        }
        return overrides;
    }
    async loadTexts() {
        this.textReady = false;
        if (!this.cfg?.textRecord)
            return;
        const generation = this.generation;
        try {
            if (this.nativeTextAdmin) {
                const overrides=await this.readNativeTextOverrides();
                if (generation !== this.generation || this.dead) return;
                this.textRow=undefined;
                this.textOverrides=overrides;
                this.textReady=true;
                return;
            }
            const rows = await this.page(this.cfg.textRecord, scopeQuery('GLOBAL'));
            if (generation !== this.generation || this.dead)
                return;
            const matches = rows.filter(r => r.key === 'UI-TEXT' && r.category === 'TEXT' && r.enabled === 'Y');
            if (matches.length > 1)
                throw Error('Multiple UI-TEXT records; resolve in Innovation Studio');
            const row = matches[0];
            this.textRow = row;
            const data = row?.payload?.texts;
            this.textOverrides = Object.create(null);
            if (data && typeof data === 'object')
                for (const [k, v] of Object.entries(data))
                    if (typeof v === 'string' && v.length <= 500 && UI_TEXT_KEYS.has(k))
                        this.textOverrides[k] = v;
            this.textReady = true;
        }
        catch (e) {
            console.warn('[HS] Text configuration unavailable', {status: (e as any)?.status ?? null});
            this.textRow = undefined;
            this.textOverrides = {};
        }
    }
    resultBusy = false;
    resultMessage = '';
    resultError = '';
    confirmResults() {
        if (!this.adminView || !this.isAdministrator || !this.actionable || this.statsBusy || this.resultBusy || this.migrationBusy)
            return;
        this.showDialog({ title: this.tr('Bygg mötesrecords', 'Build meeting records'), message: this.tr('Kör endast under ett underhållsfönster med alla möten avslutade. Befintliga händelser ändras inte.', 'Run only in a maintenance window with all meetings ended. Existing events are not changed.'), accept: () => { void this.buildMeetingResults(); } });
    }
    async buildMeetingResults() {
        if (!this.adminView || !this.actionable || this.resultBusy || this.migrationBusy || this.statsBusy)
            return;
        this.resultBusy = true;
        this.busy = true;
        this.resultMessage = '';
        this.resultError = '';
        let written = 0, unchanged = 0;
        const actor = this.actor;
        try {
            await this.refreshAdministrator(true);
            if (!this.isAdministrator)
                throw Error('Administrator required');
            const profiles = (await this.page(this.cfg.profileRecord, '', 1000, true)).filter(p => p.category === 'PROFILE');
            const all: {
                p: Row;
                meetings: Meeting[];
            }[] = [];
            for (const p of profiles) {
                if (this.dead || this.actor !== actor || this.readLogin() !== actor)
                    throw Error('Session changed');
                const meetings = await this.eventList(p.key,true,true);
                if (meetings.some(m => m.ended === null))
                    throw Error(this.tr('Avsluta alla pågående standups innan mötesrecords byggs.', 'End all active standups before building meeting records.'));
                all.push({ p, meetings });
            }
            const record = this.nativeRecord('Meeting');
            for (const { p, meetings } of all) {
                await this.refreshAdministrator(true);
                if (!this.isAdministrator || this.dead || this.actor !== actor)
                    throw Error('Administrator session changed');
                const fresh = await this.eventList(p.key, true,true);
                if (fresh.some(m => m.ended === null) || fresh.length !== meetings.length || fresh.some((m, i) => !sameNative('MEETING_RESULT', completedResult(m, p.scope, p.key), completedResult(meetings[i], p.scope, p.key))))
                    throw Error('Meeting stream changed; retry in maintenance window');
                const oldRows = await this.page(record, `(${scopeQuery(p.key)} AND '${F.category}' = "MEETING_RESULT")`, 5000, true);
                const byKey = new Map<string, Row>();
                for (const old of oldRows) {
                    if (old.category !== 'MEETING_RESULT' || old.scope !== p.key || byKey.has(old.key))
                        throw Error('Unexpected or duplicate meeting result: ' + old.key);
                    byKey.set(old.key, old);
                }
                for (const m of fresh) {
                    await this.refreshAdministrator(true);
                    if (this.dead || this.actor !== actor || this.readLogin() !== actor || !this.isAdministrator)
                        throw Error('Session changed');
                    const result = completedResult(m, p.scope, p.key), old = byKey.get(m.id);
                    if (old && sameNative('MEETING_RESULT', result, old.payload) && old.enabled === 'Y') {
                        unchanged++;
                        continue;
                    }
                    if(this.archiveConfigured) {
                        const archive=this.archiveMapping()!;
                        const lookup=scopeQuery(p.key)+' AND '+scopeQuery(m.id).replace(String(F.scope),String(F.key));
                        const archived=(await this.hydrate(archive['Meeting'],await this.rawPages(archive['Meeting'],lookup,20000,true),archive)).filter(r=>r.key===m.id);
                        if(archived.length) {
                            if(archived.length!==1||!sameNative('MEETING_RESULT',result,archived[0].payload)) throw Error('Conflicting meeting results');
                            unchanged++;continue;
                        }
                    }
                    await this.saveRow(record, m.id, result.meetingName, 'MEETING_RESULT', p.key, result, old);
                    const verified = (await this.page(record, scopeQuery(p.key) + ' AND ' + scopeQuery(m.id).replace(String(F.scope), String(F.key)), 5000, true)).filter(r => r.key === m.id);
                    if (verified.length !== 1 || !sameNative('MEETING_RESULT', result, verified[0].payload))
                        throw Error('Meeting result read-back failed: ' + m.id);
                    written++;
                    this.resultMessage = `${written} / ${unchanged}`;
                    this.cdr.markForCheck();
                }
            }
            this.resultMessage = this.tr('Sparade: ', 'Saved: ') + written + ' · ' + this.tr('Oförändrade: ', 'Unchanged: ') + unchanged;
        }
        catch (e: any) {
            this.resultError = this.errorMessage(e) + ' (' + written + ' ' + this.tr('sparade', 'saved') + ')';
        }
        finally {
            this.resultBusy = false;
            this.busy = false;
            this.cdr.markForCheck();
        }
    }
    auditBusy=false;
    auditMessage='';
    auditError='';
    /** Read-only coverage check, run during maintenance before selecting native reporting.
     * This checks every retained event stream; it cannot prove completeness of already deleted data. */
    async auditMeetingReports() {
        if(!this.adminView||!this.actionable||this.statsBusy||this.resultBusy||this.migrationBusy||this.auditBusy) return;
        this.auditBusy=true;this.busy=true;this.auditMessage='';this.auditError='';
        const actor=this.actor;
        let expected=0,matched=0,missing=0,conflicts=0,onlyReports=0;
        try {
            await this.refreshAdministrator(true);
            if(!this.isAdministrator) throw Error('Administrator required');
            const profiles=(await this.page(this.cfg.profileRecord,'',1000,true)).filter(p=>p.category==='PROFILE');
            for(const p of profiles) {
                await this.refreshAdministrator(true);
                if(this.dead||this.actor!==actor||!this.isAdministrator) throw Error('Session changed');
                const events=await this.eventList(p.key,true,true);
                if(events.some(m=>m.ended===null)) throw Error(this.tr('Avsluta alla pågående standups innan kontrollen.','End all active standups before auditing.'));
                const reports=mergeReports(await this.readReports(p,'all'),await this.readReports(p,'all',true));
                const byId=new Map(reports.map(r=>[r.meeting,r]));
                for(const m of events) {
                    expected++;
                    const r=byId.get(m.id);
                    if(!r) missing++;
                    else if(!sameNative('MEETING_RESULT',completedResult(m,p.scope,p.key),r)) conflicts++;
                    else matched++;
                    byId.delete(m.id);
                }
                onlyReports+=byId.size;
            }
            this.auditMessage=this.tr('Verifierade / händelsebaserade möten: ','Verified / event-based meetings: ')+`${matched}/${expected} · `+this.tr('Saknas: ','Missing: ')+`${missing} · `+this.tr('Avvikelser: ','Conflicts: ')+`${conflicts} · `+this.tr('Enbart rapport/arkiv: ','Report/archive only: ')+onlyReports;
            if(missing||conflicts||onlyReports) this.auditError=this.tr('Rapporttäckningen är inte fullständigt verifierad. Aktivera inte arkivering med borttagning.','Report coverage is not fully verified. Do not enable archive with deletion.');
        } catch(e) { this.auditError=this.errorMessage(e); }
        finally { this.auditBusy=false;this.busy=false;this.cdr.markForCheck(); }
    }
    checkpointBusy=false;
    checkpointMessage='';
    checkpointError='';
    confirmReplayCheckpoints() {
        if(!this.adminView||!this.isAdministrator||!this.actionable||this.checkpointBusy) return;
        this.showDialog({title:this.tr('Publicera verifierade replaygränser','Publish verified replay cutoffs'),message:this.tr('Alla klienter måste vara stoppade och alla möten avslutade. Kör endast i underhållsfönster efter backup. Gamla händelser raderas inte.','Stop all clients and end all meetings. Run only during maintenance after backup. Old events are not deleted.'),accept:()=>{void this.publishReplayCheckpoints();}});
    }
    async publishReplayCheckpoints() {
        if(!this.adminView||!this.actionable||this.checkpointBusy||this.auditBusy||this.resultBusy||this.migrationBusy||this.statsBusy) return;
        this.checkpointBusy=true;this.busy=true;this.checkpointMessage='';this.checkpointError='';
        const actor=this.actor;let written=0;
        try {
            await this.refreshAdministrator(true);
            if(!this.isAdministrator) throw Error('Administrator required');
            const profiles=(await this.page(this.cfg.profileRecord,'',1000,true)).filter(p=>p.category==='PROFILE');
            // Validate every profile before publishing any checkpoint. Retain all events; this is a non-destructive cutover.
            const plans:{p:Row;cutoff:string;signature:string;old?:Row}[]=[];
            const record=this.nativeRecord('Replay Checkpoint');
            const headers=async (key:string)=>this.rawPages(this.cfg.eventRecord,`(${scopeQuery(key)} AND '${F.category}' = "EVENT")`,Number.POSITIVE_INFINITY,true);
            const signature=(rows:any[])=>stableValue(rows.map(r=>nativeSelection('Event',true).map(f=>val(r,f))));
            for(const p of profiles) {
                const before=await headers(p.key);
                if(before.some(r=>!/^\d{15}$/.test(String(val(r,F.display))))) throw Error('Invalid event Display ID for checkpoint');
                const events=await this.eventList(p.key,true,true);
                if(events.some(m=>m.ended===null)) throw Error('Active meeting prevents checkpoint');
                const reports=mergeReports(await this.readReports(p,'all'),await this.readReports(p,'all',true));
                const byId=new Map(reports.map(x=>[x.meeting,x]));
                for(const m of events) {
                    const report=byId.get(m.id);
                    if(!report||!sameNative('MEETING_RESULT',completedResult(m,p.scope,p.key),report)) throw Error('Incomplete or conflicting report coverage');
                    byId.delete(m.id);
                }
                if(byId.size) throw Error('Unexplained report-only history prevents checkpoint');
                if(!before.length) continue;
                const cutoff=before.map(r=>String(val(r,F.display))).sort().at(-1)!;
                const old=await this.checkpointRow(p.key);
                if(old && old.payload.replayCutoff>cutoff) throw Error('Checkpoint cannot move backwards');
                if(signature(await headers(p.key))!==signature(before)) throw Error('Meeting stream changed');
                plans.push({p,cutoff,signature:signature(before),old});
            }
            for(const plan of plans) {
                await this.refreshAdministrator(true);
                if(this.dead||this.actor!==actor||this.readLogin()!==actor||!this.isAdministrator) throw Error('Session changed');
                if(signature(await headers(plan.p.key))!==plan.signature) throw Error('Meeting stream changed');
                if(plan.old?.payload.replayCutoff===plan.cutoff) continue;
                await this.saveRow(record,plan.p.key,'Replay checkpoint','REPLAY_CHECKPOINT',plan.p.key,{replayCutoff:plan.cutoff},plan.old);
                const actual=await this.checkpointRow(plan.p.key);
                if(actual?.payload.replayCutoff!==plan.cutoff) throw Error('Checkpoint read-back failed');
                written++;
            }
            this.clearEventCache();
            this.checkpointMessage=this.tr('Verifierade profiler: ','Verified profiles: ')+plans.length+' · '+this.tr('Publicerade: ','Published: ')+written;
        } catch(e) { this.checkpointError=this.errorMessage(e)+' ('+written+' '+this.tr('publicerade','published')+')'; }
        finally { this.checkpointBusy=false;this.busy=false;this.cdr.markForCheck(); }
    }
    migrationBusy = false;
    migrationMessage = '';
    migrationError = '';
    migrationCount = 0;
    private async legacyScan() {
        const names = [this.cfg.teamRecord, this.cfg.templateRecord, this.cfg.profileRecord, this.cfg.eventRecord, this.cfg.textRecord].filter(Boolean) as string[];
        const all: Row[] = [];
        for (const name of names) {
            const rows = await this.page(name, '', name === this.cfg.eventRecord ? 5000 : 1000, true);
            all.push(...rows);
        }
        return all;
    }
    private assertMigrationSafe(rows: Row[]) {
        const streams = new Map<string, Event[]>();
        for (const r of rows.filter(x => x.category === 'EVENT' && x.enabled === 'Y' && x.payload?.actor === x.by)) {
            const at = dateMs(r.created);
            if (!r.display || !Number.isFinite(at))
                throw Error('Missing event timestamp');
            const list = streams.get(r.scope) || [];
            list.push({ ...r.payload, id: r.key, at, order: r.display.padStart(20, '0') });
            streams.set(r.scope, list);
        }
        for (const events of streams.values())
            if (replay(events).some(m => m.ended === null))
                throw Error(this.tr('Avsluta alla pågående standups innan migrering.', 'End all active standups before migration.'));
        for (const r of rows.filter(x => x.legacyRaw))
            encodeNative(r.category, r.payload);
    }
    async inspectMigration() {
        if (!this.adminView || !this.actionable || this.migrationBusy)
            return;
        await this.refreshAdministrator(true);
        if (!this.isAdministrator)
            return;
        this.migrationBusy = true;
        this.migrationError = '';
        this.migrationMessage = '';
        try {
            const rows = await this.legacyScan();
            this.assertMigrationSafe(rows);
            this.migrationCount = rows.filter(x => x.legacyRaw).length;
            this.migrationMessage = this.migrationCount + ' ' + this.tr('äldre poster kan migreras.', 'legacy rows can be migrated.');
        }
        catch (e: any) {
            this.migrationError = this.errorMessage(e);
            this.migrationCount = 0;
        }
        finally {
            this.migrationBusy = false;
            this.cdr.markForCheck();
        }
    }
    confirmMigration() {
        if (!this.adminView || !this.isAdministrator || !this.actionable || this.migrationBusy || !this.migrationCount)
            return;
        this.showDialog({ title: this.tr('Migrera äldre data', 'Migrate legacy data'), message: this.tr('Kör endast under ett underhållsfönster med säkerhetskopia och samtliga andra klienter stängda. Poster uppdateras på plats och läses tillbaka innan äldre JSON rensas.', 'Run only in a maintenance window with a backup and every other client closed. Rows are updated in place and read back before legacy JSON is cleared.'), accept: () => { void this.migrateLegacy(); } });
    }
    async migrateLegacy() {
        if (!this.adminView || !this.actionable || this.migrationBusy)
            return;
        await this.refreshAdministrator(true);
        if (!this.isAdministrator)
            return;
        this.migrationBusy = true;
        this.busy = true;
        this.migrationError = '';
        this.migrationMessage = '';
        let done = 0;
        try {
            const rows = await this.legacyScan();
            this.assertMigrationSafe(rows);
            const legacy = rows.filter(x => x.legacyRaw);
            for (const row of legacy) {
                await this.refreshAdministrator(true);
                if (!this.isAdministrator || this.dead)
                    throw Error('Administrator session changed');
                await this.saveRow(row.record!, row.key, row.name, row.category, row.scope, row.payload, row, row.enabled);
                done++;
                this.migrationMessage = done + ' / ' + legacy.length;
                this.cdr.markForCheck();
            }
            this.migrationCount = 0;
            this.migrationMessage = done + ' ' + this.tr('poster migrerade. Kontrollera native records och historik.', 'rows migrated. Verify native records and history.');
            this.clearEventCache();
        }
        catch (e: any) {
            this.migrationError = this.errorMessage(e) + ' (' + done + ' ' + this.tr('klara', 'completed') + ')';
        }
        finally {
            this.busy = false;
            this.migrationBusy = false;
            this.cdr.markForCheck();
            await this.reload();
        }
    }
    editTexts() {
        if (!this.adminView || this.nativeTextAdmin)
            return;
        if (this.templateEditing) { this.showDialog({title:this.tr('Osparade ändringar','Unsaved changes'),message:this.tr('Kasta osparade ändringar?','Discard unsaved changes?'),accept:()=>{this.clearTemplateEdit();this.editTexts();}}); return; }
        this.textDraft = Object.fromEntries(this.textRows.map(t=>[t.key,this.textOverrides[t.key]||t.label]));
        this.tab = 'texts';
    }
    async saveTexts() {
        if (!this.adminView || this.nativeTextAdmin || !this.actionable || !this.cfg.textRecord || !this.textReady)
            return;
        const texts: Record<string, string> = {};
        for (const { key, label } of this.textRows) {
            const v = this.textDraft[key];
            if (typeof v === 'string' && v.trim() && v.length <= 500 && v !== label)
                texts[key] = v;
        }
        this.busy = true;
        try {
            await this.saveRow(this.cfg.textRecord, 'UI-TEXT', 'Helix Standup UI text', 'TEXT', 'GLOBAL', { texts }, this.textRow);
            await this.loadTexts();
            this.textDraft = Object.fromEntries(this.textRows.map(t=>[t.key,this.textOverrides[t.key]||t.label]));
        }
        catch (e) {
            this.fail(e);
        }
        finally {
            this.busy = false;
            this.cdr.markForCheck();
        }
    }
    private resetPageScroll() {
        const el = this.hsHostRef?.nativeElement;
        if (!el || typeof requestAnimationFrame === 'undefined')
            return;
        cancelAnimationFrame(this.pageScrollFrame);
        this.pageScrollFrame = requestAnimationFrame(() => {
            if (this.dead)
                return;
            const body = el.querySelector<HTMLElement>('.hs-page-body');
            if (body)
                body.scrollTop = 0;
        });
    }
    private fitViewport = () => {
        const el = this.hsHostRef?.nativeElement;
        if (!el || this.dead || !el.getClientRects().length)
            return;
        const style = el.style;
        const rect = el.getBoundingClientRect();
        const width = document.documentElement.clientWidth;
        const previousLeft = Number.parseFloat(style.getPropertyValue('--hs-bleed-left')) || 0, previousRight = Number.parseFloat(style.getPropertyValue('--hs-bleed-right')) || 0;
        const naturalWidth = rect.width - previousLeft - previousRight;
        const full = String(this.cfg?.fullPage ?? 'true') !== 'false' && naturalWidth >= width * .8;
        const left = full ? Math.max(0, rect.left + previousLeft) : 0, right = full ? Math.max(0, width - rect.right + previousRight) : 0;
        style.setProperty('--hs-bleed-left', Math.floor(left) + 'px');
        style.setProperty('--hs-bleed-right', Math.floor(right) + 'px');
        const previousTop = Number.parseFloat(style.getPropertyValue('--hs-bleed-top')) || 0, naturalTop = rect.top + previousTop;
        let top = 0;
        if (full && naturalTop >= 0) {
            let padding = 0, scrolled = false;
            for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
                const cs = getComputedStyle(p);
                padding += Number.parseFloat(cs.paddingTop) || 0;
                scrolled = scrolled || p.scrollTop > 0;
                if (/auto|scroll|hidden|clip/.test(cs.overflowY))
                    break;
            }
            if (scrolled || document.scrollingElement?.scrollTop)
                top = previousTop;
            else {
                top = Math.min(96, padding, naturalTop);
                const x = Math.min(width - 1, Math.max(0, rect.left + rect.width / 2));
                for (let y = Math.max(0, naturalTop - top) + 1; y < naturalTop - 1; y += 4) {
                    const hit = document.elementFromPoint(x, y);
                    if (hit && !hit.contains(el) && !el.contains(hit)) {
                        top = 0;
                        break;
                    }
                }
            }
        }
        style.setProperty('--hs-bleed-top', Math.floor(top) + 'px');
        let bottom = window.innerHeight;
        for (let p = el.parentElement; p; p = p.parentElement) {
            const cs = getComputedStyle(p);
            if (/auto|scroll|hidden|clip/.test(cs.overflowY) && p.clientHeight > 0) {
                const box = p.getBoundingClientRect();
                bottom = Math.min(bottom, box.top + p.clientTop + p.clientHeight);
            }
        }
        let reserve = 0, paddingBottom = 0, standalone = true;
        for (let node = el, p = el.parentElement; p && p !== document.body; node = p, p = p.parentElement) {
            for (let sibling = node.nextElementSibling; sibling; sibling = sibling.nextElementSibling) {
                const sr = sibling.getBoundingClientRect();
                if (sr.width > 0 && sr.height > 0 && getComputedStyle(sibling).position !== 'fixed') {
                    standalone = false;
                    break;
                }
            }
            const cs = getComputedStyle(p), padding = Number.parseFloat(cs.paddingBottom) || 0;
            paddingBottom += padding;
            reserve += padding + (Number.parseFloat(cs.borderBottomWidth) || 0);
            if (/auto|scroll|hidden|clip/.test(cs.overflowY))
                break;
        }
        const bleedBottom = full && standalone ? Math.min(96, paddingBottom) : 0;
        const available = Math.floor(bottom - Math.max(0, naturalTop - top) - reserve + bleedBottom);
        const own = full && standalone && available >= 240;
        if (!own) {
            style.setProperty('--hs-bleed-left', '0px');
            style.setProperty('--hs-bleed-right', '0px');
            style.setProperty('--hs-bleed-top', '0px');
        }
        style.setProperty('--hs-bleed-bottom', (own ? bleedBottom : 0) + 'px');
        el.classList.toggle('hs-viewport-owned', own);
        style.setProperty('--hs-viewport-height', Math.max(0, available) + 'px');
        style.setProperty('--hs-viewport-offset', Math.max(0, Math.ceil(naturalTop - top)) + 'px');
        style.setProperty('--hs-host-page', this.themeColor('Page') || (this.dark ? '#121212' : '#f9f7f6'));
        const body = el.querySelector('.hs-page-body');
        style.setProperty('--hs-scroll-gutter', (own && body ? Math.max(0, Math.round(body.getBoundingClientRect().width - body.clientWidth)) : 0) + 'px');
    };
    tr(s: string, e: string) { const key = this.cfg?.preferredLanguage === 'en' ? e : s; const id = (this.cfg?.preferredLanguage === 'en' ? 'en:' : 'sv:') + key; return this.textOverrides[id] || key; }
    ngOnInit() {
        super.ngOnInit();
        globalThis.addEventListener?.('popstate', this.onBrowserPopState);
        this.tab = 'home';
        try {
            this.dark = localStorage.getItem('hlx-standup-theme') === 'dark';
        }
        catch { }
        ;
        if (this.hsHostRef?.nativeElement) {
            this.viewportFrame = globalThis.requestAnimationFrame(this.fitViewport);
            globalThis.addEventListener('resize', this.fitViewport);
            const parent = this.hsHostRef.nativeElement.parentElement;
            if (parent && typeof ResizeObserver !== 'undefined') {
                let lastWidth = -1;
                this.viewportObserver = new ResizeObserver(entries => {
                    const width = entries[0]?.contentRect.width;
                    if (width === lastWidth)
                        return;
                    lastWidth = width;
                    globalThis.cancelAnimationFrame(this.viewportFrame);
                    this.viewportFrame = globalThis.requestAnimationFrame(this.fitViewport);
                });
                this.viewportObserver.observe(parent);
            }
        }
        this.notifyPropertyChanged('api', { refresh: () => this.reload() });
        this.config.pipe(takeUntil(this.destroyed$)).subscribe(c => {
            if (this.cfg && (this.cfg.userRecord !== c.userRecord || this.cfg.userLoginField !== c.userLoginField || this.cfg.userNameField !== c.userNameField))
                this.clearDirectory();
            this.cfg = c;
            this.fitViewport();
            if (this.adminView && (!this.cfgSig || this.nativeAdminSection))
                this.tab = this.initialAdminTab;
            this.isHidden = c.hidden === true || String(c.hidden) === 'true' || String(c.hidden) === '1';
            const user = this.readLogin();
            const changed = user !== this.actor;
            if (changed && this.busy && this.actor) {
                this.connected = false;
                globalThis.location.reload();
                return;
            }
            if (changed)
                this.applyIdentity(user);
            const sig = JSON.stringify([c.teamRecord, c.templateRecord, c.profileRecord, c.eventRecord, c.mode, c.textRecord, c.reportingMode,c.replayCheckpoints,c.autoMeetingResults,c.meetingCommandQueue,c.meetingArchiveRecord,c.participantArchiveRecord,c.helpArchiveRecord,user]);
            if (sig !== this.cfgSig) {
                this.cfgSig = sig;
                void this.loadBrowserRoute();
            }
            this.cdr.markForCheck();
        });
        this.timer = setInterval(() => {
            if (this.tab === 'meeting' && this.live && this.live.readyAt === null) {
                this.now = Date.now();
                this.cdr.markForCheck();
            }
        }, 1000);
        this.poller = setInterval(() => {
            if (this.dead || !this.cfg || this.busy || this.isHidden)
                return;
            const user = this.readLogin();
            if (user !== this.actor) {
                this.applyIdentity(user);
                this.cfgSig = JSON.stringify([this.cfg.teamRecord, this.cfg.templateRecord, this.cfg.profileRecord, this.cfg.eventRecord, this.cfg.mode, this.cfg.textRecord, this.actor]);
                void this.reload();
                return;
            }
            if (this.backgroundPollDue('home')) {
                void this.refreshHome();
                return;
            }
            if (this.backgroundPollDue('profile'))
                void this.poll();
        }, 2000);
    }
    /** Automatic polling only; explicit reads and commands retain their existing semantics. */
    private backgroundPollDue(mode: 'home' | 'profile', now = Date.now()): boolean {
        if (this.dead || this.busy || this.loading || this.polling || this.isHidden || this.adminView || globalThis.document?.hidden || now < this.retryPollAt)
            return false;
        if (mode === 'home')
            return this.tab === 'home' && now - this.lastSync >= 15000;
        return !['home', 'new-team', 'team-stats'].includes(this.tab) && !!this.profileKey && (!this.connected || !!this.live || now - this.lastSync >= 10000);
    }
    private readLogin(): string {
        try {
            return loginValue(this.currentUserService.get()?.loginName);
        }
        catch {
            return '';
        }
    }
    private async creatorName(actor: string): Promise<string> {
        const clean = (v: unknown) => typeof v === 'string' && v.trim().length <= 150 && !/[\u0000-\u001f]/.test(v) ? v.trim() : '';
        try {
            const u = this.currentUserService.get() as unknown as {
                loginName?: string;
                fullName?: string;
                displayName?: string;
                firstName?: string;
                lastName?: string;
                name?: string;
            } | undefined;
            if (loginValue(u?.loginName) === actor) {
                for (const n of [clean(u?.fullName), clean(u?.displayName), [clean(u?.firstName), clean(u?.lastName)].filter(Boolean).join(' '), clean(u?.name)])
                    if (n && n !== actor && n.length <= 150)
                        return n;
            }
        }
        catch { /* directory fallback */ }
        if (this.directoryAvailable && /^[\p{L}\p{N} .@_+\-]+$/u.test(actor))
            try {
                const { login } = this.directoryMapping;
                const matches = (await this.directoryPage(`'${login}' = "${actor}"`, 2)).filter(m => m.login === actor);
                if (matches.length === 1)
                    return clean(matches[0].name) || actor;
            }
            catch { /* login remains a valid fallback */ }
        return actor;
    }
    private applyIdentity(user: string) { this.dismissedToasts.clear(); this.error='';this.startupWarning='';this.startupError='';this.avatarError='';this.teamAvatarError='';this.directoryError='';this.statsError='';this.templateMessage=''; this.resetPilot(); this.clearTemplateEdit(); this.overviewChoice=null; this.resetPollBackoff(); this.clearHistoryReports(); this.reportWarning=''; this.closeMenu(); this.overviewStatus.clear(); this.overviewStatusError = false; this.administrator = false; this.adminCheckedAt = 0; this.adminEpoch++; this.popup = null; this.popupReturnFocus = undefined; this.homeTab = 'own'; this.joinEpoch++; this.joinRows = []; this.joinLoading=false; this.joinMessage='';this.dismissedToasts.delete('joinMessage'); this.joinError = ''; this.dismissedToasts.delete('joinError'); this.catalogEpoch++;if(this.catalogTimer!==undefined){clearTimeout(this.catalogTimer);this.catalogTimer=undefined;}this.catalogRows=[];this.catalogOffset=0;this.catalogHasMore=false;this.ownVisibleCount=this.teamPageSize;this.ownScopeKeys=null;this.ownServerHasMore=false;this.catalogPrivate=null;this.teams=[];this.profiles=[];this.templates=[];this.catalogQuery='';this.catalogBusy=false;this.catalogError='';this.dismissedToasts.delete('catalogError'); this.dialog = null; this.clearEventCache(); this.avatarReadEpoch++; this.avatarRows.clear(); this.personalAvatarReady = false; this.personalAvatarBase = undefined; this.avatarRefreshAt = 0; this.avatarRefreshKey = ''; this.personalAvatar = this.personalAvatarDraft = this.personalAvatarName = ''; this.personalAvatarRequest++; this.generation++; this.actor = user; this.connected = false; this.preferenceLoaded = false; this.preferenceRow = undefined; this.preferenceWarning = ''; this.teamKey = ''; this.profileKey = ''; this.meetings = []; this.historyId = ''; this.excluded.clear(); this.draft = null; this.tab = this.adminView ? this.initialAdminTab : 'home'; this.textOverrides = {}; this.textRow = undefined; this.textReady = false; this.statsMeetings = []; this.historyList = false; this.includedInactive.clear(); this.presentation = false; this.resetPanels(); this.closeTeamPicker(); }
    ngOnDestroy() {
        this.dead = true;
        this.catalogEpoch++;if(this.catalogTimer!==undefined){clearTimeout(this.catalogTimer);this.catalogTimer=undefined;}
        globalThis.removeEventListener?.('popstate', this.onBrowserPopState);
        this.resetPilot();
        this.clearEventCache();
        this.viewportObserver?.disconnect();
        clearTimeout(this.navigationTimer);
        if (this.hsHostRef?.nativeElement) {
            globalThis.cancelAnimationFrame(this.viewportFrame);
            globalThis.cancelAnimationFrame(this.pageScrollFrame);
            globalThis.removeEventListener('resize', this.fitViewport);
        }
        this.generation++;
        clearInterval(this.timer);
        clearInterval(this.poller);
        super.ngOnDestroy();
    }
    get team() { return this.teams.find(x => x.key === this.teamKey); }
    get profile() { return this.profiles.find(x => x.key === this.profileKey); }
    get teamProfiles() { return this.profiles.filter(x => x.scope === this.teamKey); }
    get members(): Member[] { return this.profile ? this.profileMembers(this.profile) : []; }
    get meetingMembers(): Member[] { return [...this.members, ...this.extraMembers]; }
    private directoryLiteral(value: unknown, fallback: string) {
        let v = String(value ?? '').trim();
        if (v.startsWith('"') && v.endsWith('"'))
            try {
                const decoded = JSON.parse(v);
                if (typeof decoded === 'string')
                    v = decoded.trim();
            }
            catch { }
        return v || fallback;
    }
    private get directoryMapping() { const record = this.directoryLiteral(this.cfg?.userRecord, 'ARS:User'); const lf = this.directoryLiteral(this.cfg?.userLoginField, '101'), nf = this.directoryLiteral(this.cfg?.userNameField, '8'), login = Number(lf), name = Number(nf); return { record, login, name, valid: !!record && /^\d+$/.test(lf) && /^\d+$/.test(nf) && Number.isSafeInteger(login) && login > 0 && Number.isSafeInteger(name) && name > 0 && login !== name }; }
    get directoryAvailable() { return this.directoryMapping.valid; }
    get directorySource() { return this.directoryMapping.record; }
    private async directoryPage(queryExpression: string, pageSize: number) {
        const { record, login, name, valid } = this.directoryMapping;
        if (!valid)
            throw Error('Invalid user record or field IDs');
        const aliases = record === 'ARS:User' ? ['ARS:User', 'User'] : record === 'User' ? ['User', 'ARS:User'] : [record];
        let response: any;
        for (let i = 0; i < aliases.length; i++) {
            const params = { recorddefinition: aliases[i], queryExpression, propertySelection: [login, name], pageSize, startIndex: 0 } as unknown as IDataPageParams;
            try {
                response = await firstValueFrom(this.dataPage(params, true).pipe(timeout(15000), takeUntil(this.destroyed$)));
                break;
            }
            catch (e: any) {
                const status = e?.status ?? e?.statusCode;
                const missing = status === 404 || (!status && /record (?:definition|name).*not found|unknown record definition|schema.*not found/i.test(e?.message || ''));
                if (!missing || i === aliases.length - 1)
                    throw e;
            }
        }
        if (!Array.isArray(response?.data))
            throw Error('Invalid directory response');
        const users = new Map<string, Member>();
        for (const row of response.data) {
            const l = loginValue(val(row, login));
            const n = String(val(row, name) || l).trim();
            if (l && n && n.length <= 150)
                users.set(l, { id: '', name: n, login: l });
        }
        if (response.data.length && !users.size)
            throw Error('Login field missing from directory response: ' + login);
        return [...users.values()];
    }
    clearDirectory() { this.setDirectoryQuery(''); }
    setDirectoryQuery(value: string) { this.directoryRequest++; this.directoryQuery = value; this.directoryResults = []; this.directoryError = ''; this.dismissedToasts.delete('directoryError'); this.directoryBusy = false; this.directorySearched = false; }
    async searchUsers() {
        const q = this.directoryQuery.trim(), request = ++this.directoryRequest, g = this.generation;
        this.directoryResults = [];
        this.directoryError = ''; this.dismissedToasts.delete('directoryError');
        this.directoryBusy = false;
        this.directorySearched = false;
        if (!this.directoryAvailable || q.length < 2)
            return;
        // A deliberately restricted query alphabet avoids qualification injection and wildcard expansion.
        if (q.length > 100 || !/^[\p{L}\p{N} .@_+\-]+$/u.test(q)) {
            this.directoryError = this.tr('Sök med bokstäver, siffror eller . @ _ + -', 'Search with letters, numbers or . @ _ + -');
            return;
        }
        const { login, name, record } = this.directoryMapping;
        this.directoryBusy = true;
        this.cdr.markForCheck();
        try {
            const result = await this.directoryPage(`('${login}' LIKE "%${q}%" OR '${name}' LIKE "%${q}%")`, 30);
            if (request !== this.directoryRequest || g !== this.generation || this.dead || this.directoryQuery.trim() !== q)
                return;
            this.directoryResults = result;
            this.directorySearched = true;
        }
        catch (e) {
            if (request === this.directoryRequest && g === this.generation && this.directoryQuery.trim() === q) {
                this.directoryError = this.tr('Användarsökningen misslyckades. Kontrollera recordmappning och läsbehörighet.', 'User search failed. Check record mapping and read permission.') + ` (${record}; ${login}/${name})`;
                console.warn('[HS] Directory lookup failed', { record, loginField: login, nameField: name, status: (e as any)?.status ?? (e as any)?.statusCode ?? 'unknown' });
            }
        }
        finally {
            if (request === this.directoryRequest) {
                this.directoryBusy = false;
                this.cdr.markForCheck();
            }
        }
    }
    addDirectoryMember(u: Member) {
        if (!u.login || !this.directoryResults.some(x => x.login === u.login) || !this.actionable)
            return;
        const m: Member = { ...u, id: this.uid() };
        if (this.tab === 'settings') {
            if (!this.draft || this.draftLinkedMembers.length + this.lines(this.draftMembers).length >= 100 || this.draftLinkedMembers.some(x => x.login === u.login))
                return;
            this.draftLinkedMembers = [...this.draftLinkedMembers, m];
        }
        else if (this.live) {
            if (!this.canControl || this.live.queue.length >= 100 || this.live.queue.some(x => x.login === u.login))
                return;
            void this.send('add', { member: m });
        }
        else {
            if (this.meetingMembers.length >= 100 || this.meetingMembers.some(x => x.login === u.login))
                return;
            this.extraMembers = [...this.extraMembers, m];
        }
        this.clearDirectory();
    }
    removeLinkedMember(id: string) { this.draftLinkedMembers = this.draftLinkedMembers.filter(x => x.id !== id); }
    addSetupGuest() {
        const name = this.newGuest.trim();
        if (!name || name.length > 150 || this.meetingMembers.length >= 100)
            return;
        this.extraMembers = [...this.extraMembers, { id: this.uid(), name }];
        this.newGuest = '';
    }
    removeSetupGuest(id: string) { this.extraMembers = this.extraMembers.filter(m => m.id !== id); this.excluded.delete(id); }
    isExtraMember(id: string) { return this.extraMembers.some(m => m.id === id); }
    openHistory(id: string) {
        if (!id || !this.finishedMeetings.some(m => m.id === id))
            return;
        this.go('history');
        if (this.tab === 'history')
            this.historyId = id;
        this.historyList = false;
        this.resetPageScroll();
        this.scheduleBrowserRoute();
    }
    private readonly defaultTemplates = [{ "key": "STANDARD", "name": "Standard", "prompts": ["Vad gjorde jag igår?", "Vad ska jag göra idag?", "Behöver jag hjälp eller har jag blockers?"] }, { "key": "SHORT", "name": "Kort standup", "prompts": ["Vad är viktigast idag?", "Behöver jag hjälp?"] }, { "key": "SUPPORT", "name": "Support", "prompts": ["Ärenden sedan sist", "Prioriteringar idag", "Hinder och hjälp"] }, { "key": "SPRINT", "name": "Sprintfokus", "prompts": ["Framsteg mot sprintmålet", "Nästa steg", "Risker och blockers"] }];
    get availableTemplates(): {
        key: string;
        name: string;
        payload: {
            prompts: string[];
        };
    }[] { const existing = this.templates; const keys = new Set(existing.map(t => t.key)); return [...existing, ...this.defaultTemplates.filter(t => !keys.has(t.key)).map(t => ({ key: t.key, name: t.name, payload: { prompts: t.prompts } }))]; }
    get selectableMeetingTemplates() { return this.nativeMeetingWorkflow && !this.isAdministrator ? this.templates.filter(t=>t.enabled==='Y') : this.availableTemplates; }
    templateBusy = false;
    templateMessage = '';
    templateEditBase: Row | null = null;
    templateEditName = '';
    templateEditPrompts = '';
    templateEditError = '';
    templateCreating = false;
    templateQuery = '';
    get filteredTemplates() { const q=this.templateQuery.trim().toLocaleLowerCase();return this.templates.filter(t=>!q||t.name.toLocaleLowerCase().includes(q)||(t.payload?.prompts||[]).some((p:string)=>p.toLocaleLowerCase().includes(q))); }
    get templateEditing() { return this.templateCreating || this.templateEditBase !== null; }
    createTemplate() {
        if(!this.adminView||!this.isAdministrator||!this.actionable||this.templateBusy||this.templateEditing)return;
        this.templateCreating=true;this.templateEditName='';this.templateEditPrompts='';this.templateEditError='';this.dismissedToasts.delete('templateEditError');this.templateMessage='';this.dismissedToasts.delete('templateMessage');
    }
    editTemplate(row: Row) {
        if (!this.adminView || !this.isAdministrator || !this.actionable || this.templateBusy || this.templateEditing) return;
        this.templateEditBase = clone(row);
        this.templateEditName = row?.name || '';
        this.templateEditPrompts = (row?.payload?.prompts || []).join('\n');
        this.templateEditError = ''; this.dismissedToasts.delete('templateEditError'); this.templateMessage = ''; this.dismissedToasts.delete('templateMessage');
    }
    cancelTemplateEdit() {
        if (this.templateBusy) return;
        this.clearTemplateEdit();
    }
    private clearTemplateEdit() {
        this.templateEditBase = null;
        this.templateCreating = false;
        this.templateEditName = ''; this.templateEditPrompts = ''; this.templateEditError = ''; this.dismissedToasts.delete('templateEditError');
    }
    async saveTemplateEdit() {
        if (!this.adminView || !this.isAdministrator || !this.actionable || this.templateBusy || !this.templateEditing) return;
        const name = this.templateEditName.trim(), prompts = this.lines(this.templateEditPrompts), old = this.templateEditBase;
        const actor = this.actor, creating = this.templateCreating;
        try {
            if (!name || name.length > 150) throw Error(this.tr('Ange ett namn (max 150 tecken).','Enter a name (max 150 characters).'));
            validatePrompts(prompts);
        } catch(e) { this.templateEditError = e instanceof Error ? e.message : String(e); return; }
        this.templateBusy = true; this.busy = true; this.generation++;
        this.templateEditError = ''; this.dismissedToasts.delete('templateEditError'); this.templateMessage = ''; this.dismissedToasts.delete('templateMessage');
        try {
            await this.refreshAdministrator(true);
            if (!this.isAdministrator || this.actor !== actor || this.readLogin() !== actor) throw Error('Administrator required');
            if (!creating && (!old || old.category !== 'TEMPLATE' || old.scope !== 'GLOBAL' || old.enabled !== 'Y')) throw Error('Invalid template');
            const key = creating ? this.uid() : old!.key;
            await this.saveRow(this.cfg.templateRecord,key,name,'TEMPLATE','GLOBAL',{prompts},old || undefined);
            this.clearTemplateEdit();
            this.templateMessage = this.tr('Frågemallen har sparats.','Question template saved.');
        } catch(e) {
            this.templateEditError = e instanceof Error ? e.message : this.tr('Det gick inte att spara frågemallen.','Could not save question template.');
        } finally {
            this.templateBusy = false; this.busy = false;
            await this.reload(); this.cdr.markForCheck();
        }
    }

    async restoreTemplates() {
        if (!this.adminView || !this.isAdministrator || !this.actionable || this.templateBusy || this.templateEditing)
            return;
        this.templateBusy = true;
        this.busy = true;
        this.templateMessage = ''; this.dismissedToasts.delete('templateMessage');
        try {
            await this.refreshAdministrator(true);
            if (!this.isAdministrator)
                throw Error('Administrator required');
            const rows = await this.page(this.cfg.templateRecord);
            let count = 0;
            for (const t of this.defaultTemplates) {
                if (rows.some(r => r.key === t.key))
                    continue;
                await this.saveRow(this.cfg.templateRecord, t.key, t.name, 'TEMPLATE', 'GLOBAL', { prompts: t.prompts });
                count++;
            }
            this.templateMessage = `${count} ` + this.tr('frågemallar skapades.', 'question templates created.');
        }
        catch (e) {
            this.fail(e);
        }
        finally {
            this.templateBusy = false;
            this.busy = false;
            await this.reload();
        }
    }
    teamAvatar(p: Row): string { const avatar = this.teamFor(p)?.payload.avatar; return validAvatar(avatar) ? avatar : ''; }
    teamDescription(p: Row) { return String(this.teamFor(p)?.payload.description || ''); }
    teamMemberCount(p: Row) { return this.profileMembers(p).length; }
    groupMemberCount(p:Row){return new Set(this.profiles.filter(x=>x.scope===p.scope).flatMap(x=>this.profileMembers(x).map(m=>m.login?'login:'+m.login:'guest:'+m.id))).size;}
    get prompts(): string[] { const p = this.profile?.payload as Profile | undefined; return p?.customPrompts ?? this.availableTemplates.find(t => t.key === p?.template)?.payload.prompts ?? this.availableTemplates.find(t => t.key === 'STANDARD')?.payload.prompts ?? []; }
    get live() { return this.meetings.find(m => m.ended === null); }
    get finishedMeetings() {
        const live=this.meetings.filter(m=>m.ended!==null), h=this.historyReports;
        if(this.tab!=='history'||!h||h.actor!==this.actor||h.profile!==this.profileKey||!this.profile||!this.canManage(this.profile)) return live;
        const ids=new Set(live.map(m=>m.id));
        return [...live,...h.rows.filter(m=>!ids.has(m.id))].sort((a,b)=>a.started-b.started||a.id.localeCompare(b.id));
    }
    get current() { return this.tab === 'history' ? this.finishedMeetings.find(m => m.id === this.historyId) : this.tab === 'meeting' ? this.live : undefined; }
    get speaker() { return this.current ? active(this.current) : undefined; }
    get canControl() { return Boolean(this.live && this.actor && this.actor === this.live.leader && this.tab === 'meeting'); }
    get actionable() { return Boolean(this.actor) && this.connected && !this.busy && !this.loading; }
    get visibleTopics() { return (this.current?.topics || []).filter(t => !this.speaker || this.showResolved || !t.done); }
    get openTopics() { return (this.current?.topics || []).filter(t => !t.done).length; }
    get draftDirty() {
        if (!this.draft || !this.draftProfile || !this.draftTeam)
            return false;
        const d = clone(this.draft);
        if (d.customPrompts !== null)
            d.customPrompts = this.lines(this.draftPrompts);
        return !sameNative('PROFILE', d, this.draftProfile.payload) || this.draftName !== this.draftProfile.name || this.draftDescription.trim() !== String(this.draftTeam.payload.description || '') || this.draftTeamAvatar !== String(this.draftTeam.payload.avatar || '') || this.draftMembers !== this.profileMembers(this.draftProfile,this.draftTeam).filter(x => !x.login).map(x => x.name).join('\n') || stableValue(this.draftLinkedMembers) !== stableValue(this.profileMembers(this.draftProfile,this.draftTeam).filter(x => x.login));
    }
    get selectedCount() { return this.meetingMembers.filter(m => this.isSelected(m.id)).length; }
    trackKey(_i: number, r: {
        key: string;
    }) { return r.key; }
    trackId(_i: number, r: {
        id: string;
    }) { return r.id; }
    trackIndex(i: number) { return i; }
    trackLogin(_i: number, m: Member) { return m.login; }
    get filteredTeams() { const q = this.teamSearch.trim().toLocaleLowerCase(); return this.teams.filter(t => !q || t.name.toLocaleLowerCase().includes(q)); }
    toggleTeamPicker() {
        if (this.showTeamPicker) {
            this.closeTeamPicker();
            return;
        }
        if (this.busy || this.loading || this.draftDirty)
            return;
        this.showTeamPicker = true;
        this.teamSearch = '';
        this.showNewTeam = false;
        this.createTeamName = '';
    }
    closeTeamPicker() { this.showTeamPicker = false; this.showNewTeam = false; this.teamSearch = ''; this.createTeamName = ''; }
    openNewTeam() {
        if (!this.showTeamPicker || !this.actionable || this.draftDirty)
            return;
        this.createTeamName = '';
        this.createTeamDescription = '';
        this.error = '';
        this.showNewTeam = true;
    }
    cancelNewTeam() {
        if (this.busy)
            return;
        this.showNewTeam = false;
        this.createTeamName = '';
        this.createTeamDescription = '';
        this.error = '';
    }
    private preferenceKey() { return 'hlx-standup-selection-v4:' + encodeURIComponent(this.cfg.eventRecord) + ':' + encodeURIComponent(this.actor); }
    private async restoreSelection() {
        if (this.preferenceLoaded || !this.actor)
            return;
        const actor = this.actor, g = this.generation;
        // Navigation preferences are not business data. Ordinary native users have
        // no Personal Selection submit/change permission. Keep the local choice per
        // login and resolve it through the existing RLS-filtered reload.
        if (this.pagedPrivateOverview) {
            try {
                const pending = JSON.parse(localStorage.getItem(this.preferenceKey()) || 'null');
                if (pending && typeof pending.team === 'string' && typeof pending.profile === 'string') {
                    this.teamKey = pending.team;
                    this.profileKey = pending.profile;
                }
            } catch { }
            this.preferenceWarning = '';
            this.preferenceLoaded = true;
            return;
        }
        let selected: any;
        try {
            const rows = await this.page(this.cfg.eventRecord, scopeQuery(preferenceScope(actor)), 500);
            if (g !== this.generation || actor !== this.actor)
                return;
            this.preferenceRow = rows.filter(r => r.category === 'PREFERENCE' && r.enabled === 'Y' && r.by === actor).sort((a, b) => a.display.padStart(20, '0').localeCompare(b.display.padStart(20, '0'))).slice(-1)[0];
            selected = this.preferenceRow?.payload;
        }
        catch {
            if (g !== this.generation || actor !== this.actor)
                return;
            this.preferenceWarning = this.tr('Personligt val kunde inte hämtas från Helix.', 'Personal selection could not be loaded from Helix.');
        }
        try {
            const pending = JSON.parse(localStorage.getItem(this.preferenceKey()) || 'null');
            if (pending && typeof pending.team === 'string' && typeof pending.profile === 'string') {
                selected = pending;
                this.preferenceWarning = this.tr('Lokalt teamval används. Välj team igen för att spara det i Helix.', 'Local selection in use. Select a team again to save it in Helix.');
            }
        }
        catch { }
        if (selected && typeof selected.team === 'string' && typeof selected.profile === 'string') {
            this.teamKey = selected.team;
            this.profileKey = selected.profile;
        }
        this.preferenceLoaded = true;
    }
    private async rememberSelection() {
        if (!this.actor || !this.teamKey || this.actor !== this.readLogin() || this.dead)
            return;
        const actor = this.actor, g = this.generation, payload = { team: this.teamKey, profile: this.profileKey };
        let localSaved = false;
        try {
            const serialized = JSON.stringify(payload);
            localStorage.setItem(this.preferenceKey(), serialized);
            localSaved = localStorage.getItem(this.preferenceKey()) === serialized;
        }
        catch { }
        if (this.pagedPrivateOverview) {
            // No server write, no ACL changes. Disabled storage does not stop
            // navigation or turn an already-created team into a failed operation.
            this.preferenceWarning = localSaved ? '' : this.tr('Valet kunde inte sparas lokalt. Det gäller endast i denna session.', 'Selection could not be saved locally. It applies only to this session.');
            this.cdr.markForCheck();
            return;
        }
        if (this.preferenceRow && JSON.stringify(this.preferenceRow.payload) === JSON.stringify(payload)) {
            try {
                localStorage.removeItem(this.preferenceKey());
            }
            catch { }
            this.preferenceWarning = '';
            return;
        }
        this.busy = true;
        this.cdr.markForCheck();
        try {
            const scope = preferenceScope(actor);
            const old = this.preferenceRow;
            await this.saveRow(this.cfg.eventRecord, old?.key || this.uid(), 'Personal selection', 'PREFERENCE', scope, payload, old);
            if (g !== this.generation || actor !== this.actor)
                return;
            this.preferenceRow = (await this.page(this.cfg.eventRecord, scopeQuery(scope), 500)).filter(r => r.category === 'PREFERENCE' && r.enabled === 'Y' && r.by === actor).sort((a, b) => a.display.padStart(20, '0').localeCompare(b.display.padStart(20, '0'))).slice(-1)[0];
            if (!this.preferenceRow || JSON.stringify(this.preferenceRow.payload) !== JSON.stringify(payload))
                throw Error('Preference not verified');
            try {
                localStorage.removeItem(this.preferenceKey());
            }
            catch { }
            this.preferenceWarning = '';
        }
        catch {
            if (g === this.generation && actor === this.actor) {
                this.preferenceRow = undefined;
                this.preferenceWarning = this.tr('Valet kunde inte sparas i Helix. Lokal reserv används om tillgänglig.', 'Selection could not be saved in Helix. Local fallback used if available.');
            }
        }
        finally {
            this.busy = false;
            this.cdr.markForCheck();
        }
    }
    private setMeetings(ms: Meeting[]) {
        if (ms !== this.meetings && JSON.stringify(ms) !== JSON.stringify(this.meetings)) {
            const previous = this.live?.id;
            const priorSpeaker = this.speaker?.id;
            this.meetings = ms;
            if (priorSpeaker !== this.speaker?.id) {
                this.promptKey = '';
                this.promptChoice = 0;
            }
            this.now = Date.now();
            if (this.live && this.live.id !== previous) {
                this.extraMembers = [];
                this.clearDirectory();
                this.excluded.clear();
                this.setupExpanded = false;
                this.queueExpanded = false;
                this.topicsExpanded = false;
                this.layoutOverride = '';
            }
            if (this.tab === 'history' && !this.finishedMeetings.some(m => m.id === this.historyId))
                this.historyId = this.finishedMeetings.slice(-1)[0]?.id || '';
        }
    }
    resetPanels() { this.helpDrafts.clear(); this.clearDirectory(); this.extraMembers = []; this.showHistoryPicker = false; this.historyList = false; this.includedInactive.clear(); this.promptKey = ''; this.promptChoice = 0; this.queueExpanded = false; this.topicsExpanded = false; this.layoutOverride = ''; this.showTools = false; this.showTopic = false; this.showGuest = false; this.showEnd = false; this.showQueueTools = false; this.showResolved = false; this.setupExpanded = false; this.topicText = ''; this.topicPeople = ''; this.topicSpeaker = ''; this.topicKind = 'followup'; this.newGuest = ''; this.transferTo = ''; }
    go(tab: string) {
        if (this.busy || tab === 'settings' && this.settingsLocked)
            return;
        if (this.templateEditing && tab !== 'templates') {
            this.showDialog({title:this.tr('Osparade ändringar','Unsaved changes'),message:this.tr('Kasta osparade ändringar?','Discard unsaved changes?'),accept:()=>{this.clearTemplateEdit();this.go(tab);}});
            return;
        }
        if (this.draftDirty && tab !== 'settings') {
            this.showDialog({ title: this.tr('Osparade ändringar', 'Unsaved changes'), message: this.tr('Kasta osparade ändringar?', 'Discard unsaved changes?'), accept: () => { this.draft = null; this.go(tab); } });
            return;
        }
        this.resetPanels();
        this.closeTeamPicker();
        this.now = Date.now();
        this.presentation = false;
        this.tab = tab;
        this.draft = null;
        if(this.adminView && tab==='stats' && this.connected && !this.statsBusy) void this.loadStatistics();
        if (tab === 'history' && !this.finishedMeetings.some(m => m.id === this.historyId))
            this.historyId = this.finishedMeetings.slice(-1)[0]?.id || '';
    }
    cancelSettings() {
        this.draft = null;
        if (this.profile && !this.isMember(this.profile)) {
            void this.home().then(() => this.setHomeTab('catalog'));
            return;
        }
        this.go('meeting');
    }
    openTopic(kind = 'followup') { this.topicsExpanded = true; this.topicKind = kind; this.topicSpeaker = this.speaker?.id || ''; this.showTopic = true; }
    get focusLayout() { return false; }
    toggleLayout() { this.layoutOverride = this.focusLayout ? 'overview' : 'focus'; }
    toggleQueue() {
        this.queueExpanded = !this.queueExpanded;
        if (!this.queueExpanded) {
            this.showQueueTools = false;
            this.showGuest = false;
        }
    }
    toggleTopics() {
        if (this.showTopic) {
            this.topicsExpanded = true;
            return;
        }
        this.topicsExpanded = !this.topicsExpanded;
    }
    avatarHue(id: string) {
        let n = 0;
        for (const c of id)
            n = (n * 31 + c.charCodeAt(0)) | 0;
        return (n >>> 0) % 360;
    }
    onShortcut(e: KeyboardEvent) {
        if (this.popup || this.dialog || e.defaultPrevented || e.repeat || !e.altKey || !e.shiftKey || e.ctrlKey || e.metaKey || !this.canControl || !this.actionable || this.showTopic || this.showQueueTools)
            return;
        const target = e.target as HTMLElement | null;
        if (target?.closest('input,textarea,select,button,[contenteditable],[role="textbox"]'))
            return;
        if (e.code === 'KeyN' || e.code === 'KeyP') {
            e.preventDefault();
            void this.navigateSpeaker(e.code === 'KeyN' ? 'next' : 'previous');
        }
    }
    get remaining() { return this.current?.queue.filter(x => x.status === 'waiting') || []; }
    get completed() { return this.current?.queue.filter(x => x.status === 'done').length || 0; }
    get absentCount() { return this.current?.queue.filter(x => x.status === 'absent').length || 0; }
    get settled() { return this.completed + this.absentCount; }
    get meetingProgress() { const n = this.current?.queue.length || 0; return n ? 100 * this.settled / n : 0; }
    get meetingPhase() { const m = this.current; return !m ? '' : m.ended !== null ? this.tr('Avslutat', 'Ended') : m.paused ? this.tr('Pausat', 'Paused') : !active(m) ? this.tr('Redo att avsluta', 'Ready to end') : this.tr('Pågår', 'Live'); }
    get timerText() { return fmt(this.current ? meetingSeconds(this.current, this.now) : 0); }
    format(n: number) { return fmt(n); }
    date(n: number | null) { return n ? new Date(n).toLocaleString(this.cfg?.preferredLanguage === 'en' ? 'en-GB' : 'sv-SE') : ''; }
    initials(n: string) { return n.split(/\s+/).slice(0, 2).map(x => x[0]).join('').toUpperCase(); }
    private dataPage(params: IDataPageParams, preferPost = true): Observable<any> {
        const service = this.pages as unknown as {
            get(x: {
                params: IDataPageParams;
            }): Observable<any>;
            post?(x: {
                params: IDataPageParams;
            }): Observable<any>;
        };
        return preferPost && typeof service.post === 'function' ? service.post({ params }) : service.get({ params });
    }
    // The UI's legacy DTOs are projections only. All newly persisted values use native fields.
    private nativeRecord(kind: string) { const base = this.cfg.eventRecord; const i = base.lastIndexOf(':'); return (i < 0 ? 'native:' : base.slice(0, i + 1)) + 'Helix Standup ' + kind; }
    private archiveMapping(): Record<string,string> | undefined {
        const map = {'Meeting':String(this.cfg?.meetingArchiveRecord||'').trim(),'Meeting Participant Result':String(this.cfg?.participantArchiveRecord||'').trim(),'Help':String(this.cfg?.helpArchiveRecord||'').trim()};
        const names=Object.values(map);
        if(!names.some(Boolean)) return undefined;
        if([this.cfg.meetingArchiveRecord,this.cfg.participantArchiveRecord,this.cfg.helpArchiveRecord].some((n,i)=>n!==names[i]) || names.some(n=>!n||n.length>255||/[\u0000-\u001f]/.test(n)) || new Set(names).size!==3 || names.some(n=>[this.cfg.teamRecord,this.cfg.templateRecord,this.cfg.profileRecord,this.cfg.eventRecord,this.cfg.textRecord,...Object.keys(nativeFields).map(k=>this.nativeRecord(k))].includes(n)))
            throw Error('Incomplete archive mapping');
        return map;
    }
    get nativeReporting() { return this.cfg?.reportingMode === 'native'; }
    get archiveConfigured() { return !!(this.cfg?.meetingArchiveRecord||this.cfg?.participantArchiveRecord||this.cfg?.helpArchiveRecord); }
    private recordKind(name: string) {
        if (name === this.cfg.teamRecord)
            return 'Team';
        if (name === this.cfg.templateRecord)
            return 'Template';
        if (name === this.cfg.profileRecord)
            return 'Profile';
        if (name === this.cfg.eventRecord)
            return 'Event';
        if (name === this.cfg.textRecord)
            return 'Text';
        const native=name.split('Helix Standup ').pop() || '';
        // Validate mappings in readReports; do not make a partial mapping break live reads.
        if(Object.prototype.hasOwnProperty.call(nativeFields,native)) return native;
        if(name===this.cfg.meetingArchiveRecord) return 'Meeting';
        if(name===this.cfg.participantArchiveRecord) return 'Meeting Participant Result';
        if(name===this.cfg.helpArchiveRecord) return 'Help';
        return native;
    }
    private legacyRecord(name: string) { return [this.cfg.teamRecord, this.cfg.templateRecord, this.cfg.profileRecord, this.cfg.eventRecord, this.cfg.textRecord].includes(name); }
    /** Bounded native paging. Reject repeated IDs or incomplete pages instead of silently reporting partial data. */
    private async rawPages(name: string, scope = '', max = 500, preferPost = true, selection?:number[], window = Number.POSITIVE_INFINITY, sortBy: string[] = ['1']): Promise<any[]> {
        if (!name)
            throw Error('Missing record definition mapping');
        const result: any[] = [], seen = new Set<string>(), started = Date.now(), deadline = started + 45000;
        let calls = 0;
        for (let offset = 0; result.length<window; offset=result.length) {
            const pageSize=Math.min(100,window-result.length);
            const remaining = deadline - Date.now();
            if (remaining <= 0)
                throw Error('Record page time limit reached: ' + name);
            const params = { recorddefinition: name, queryExpression: scope, propertySelection: selection??nativeSelection(this.recordKind(name), this.legacyRecord(name)), pageSize, startIndex: offset, sortBy } as unknown as IDataPageParams;
            calls++;
            const r: any = await firstValueFrom(this.dataPage(params, preferPost).pipe(timeout(Math.min(30000, remaining)), takeUntil(this.destroyed$)));
            if (!Array.isArray(r?.data)||r.data.length>pageSize)
                throw Error('Invalid Helix record page: ' + name);
            for (const raw of r.data) {
                const id = String(val(raw, F.id) ?? '');
                if (!id || seen.has(id))
                    throw Error('Duplicate or missing record ID during paging: ' + name);
                seen.add(id);
                result.push(raw);
            }
            if (result.length > max)
                throw Error('Record limit reached: ' + name);
            if (r.data.length < pageSize)
                break;
        }
        // Diagnostics are opt-in, with no qualifications, field values, identities or credentials in logs.
        try {
            if (globalThis.localStorage?.getItem('hlx-standup-perf') === '1')
                console.debug('[HS PERF]', { record: name, rows: result.length, pages: calls, ms: Date.now() - started });
        }
        catch { /* storage can be disabled */ }
        return result;
    }
    /** Resolve only the child rows referenced by the parent revision. Staged/obsolete revisions are never joined. */
    private async hydrate(name: string, raws: any[], archive?: Record<string,string>, startupFailures?: any[]): Promise<Row[]> {
        const result: Row[] = [];
        const groups = new Map<string, any[]>();
        const children = new Map<any, Map<string, any[]>>();
        const rejected = new Set<any>();
        for (const r of raws) {
            const rev = String(val(r, N.rev) ?? '');
            if (!rev)
                continue;
            if (startupFailures && !/^[A-Za-z0-9_-]{1,90}$/.test(rev)) {
                startupFailures.push(r); rejected.add(r); continue;
            }
            children.set(r, new Map());
            for (const [kind, count] of requiredChildren(String(val(r, F.category)), String(val(r, N.type) ?? ''), val(r,N.c3)!=null && val(r,N.c3)!=='')) {
                if (kind==='Template Question' && val(r,N.customQuestions))continue;
                if (Number(val(r, N[count])) === 0)
                    continue;
                const list = groups.get(kind) || [];
                list.push(r);
                groups.set(kind, list);
            }
        }
        for (const [kind, parents] of groups) {
            for (let i = 0; i < parents.length; i += 20) {
                const chunk = parents.slice(i, i + 20);
                const byKey = new Map<string, any>();
                const q = chunk.map(r => {
                    const key = String(val(r, F.key)), rev = String(val(r, N.rev));
                    byKey.set(key + '|' + rev, r);
                    if (!/^[A-Za-z0-9_-]{1,90}$/.test(rev))
                        throw Error('Invalid native revision');
                    return '(' + scopeQuery(key) + ` AND '${N.rev}' = "${rev}")`;
                }).join(' OR ');
                const found = await this.rawPages(archive ? archive[kind] : this.nativeRecord(kind), '(' + q + ')', 20000, true);
                for (const x of found) {
                    if (String(val(x, F.enabled)) !== 'Y')
                        continue;
                    const parent = byKey.get(String(val(x, F.scope)) + '|' + String(val(x, N.rev)));
                    if (!parent)
                        continue;
                    const map = children.get(parent)!;
                    const a = map.get(kind) || [];
                    a.push(x);
                    map.set(kind, a);
                }
            }
        }
        for (const r of raws) {
            if (rejected.has(r)) continue;
            try {
                const rev = String(val(r, N.rev) ?? '');
                if (rev)
                    result.push(parseRow(r, decodeNative(r, children.get(r)!), name, rev));
                else {
                    if (!this.legacyRecord(name))
                        throw Error('Missing native revision: ' + name);
                    result.push(parseRow(r, undefined, name));
                }
            } catch (e) {
                // Only a startup caller can quarantine an incomplete snapshot.
                // Other paths (including all writes) must retain strict decoding.
                if (!startupFailures || !(e instanceof Error) || !/^(Incomplete or duplicate native children:|Invalid child count for|Missing native revision:)/.test(e.message)) throw e;
                startupFailures.push(r);
            }
        }
        return result;
    }
    /** Startup alone may quarantine a broken parent; native child reads remain
     * batched. An HTTP/auth failure is never interpreted as an empty roster. */
    private async startupPage(name: string, scope=''): Promise<{rows: Row[]; failed: any[]}> {
        const raw = (await this.rawPages(name, scope?`(${scope} AND '${F.enabled}' = "Y")`:`'${F.enabled}' = "Y"`, Number.POSITIVE_INFINITY, true)).filter(r => String(val(r,F.enabled)) === 'Y');
        const failed: any[] = [];
        const rows = await this.hydrate(name, raw, undefined, failed);
        if (failed.length) console.warn('[HS] Incomplete startup records quarantined', {record: name, count: failed.length});
        return {rows, failed};
    }
    /** Read actual private rows only. RLS stays authoritative; directory keys are only filters. */
    private async readPrivateScopes(scopes:string[]) {
        const t={rows:[] as Row[],failed:[] as any[]},p={rows:[] as Row[],failed:[] as any[]};
        const keys=[...new Set(scopes)];
        for(let i=0;i<keys.length;i+=20){
            const chunk=keys.slice(i,i+20);
            if(chunk.some(k=>!(/^[A-Za-z0-9_-]{1,90}$/.test(k))))throw Error('Invalid private scope');
            const [teams,profiles]=await Promise.all([
                this.startupPage(this.cfg.teamRecord,'('+chunk.map(k=>`'${F.key}' = "${k}"`).join(' OR ')+')'),
                this.startupPage(this.cfg.profileRecord,'('+chunk.map(scopeQuery).join(' OR ')+')')]);
            t.rows.push(...teams.rows.filter(r=>chunk.includes(r.key)));t.failed.push(...teams.failed);
            p.rows.push(...profiles.rows.filter(r=>chunk.includes(r.scope)));p.failed.push(...profiles.failed);
        }
        return {t,p};
    }
    private validPrivateSnapshot(t:{rows:Row[];failed:any[]},p:{rows:Row[];failed:any[]},strict=false) {
        const blocked=new Set([...t.failed.map(x=>String(val(x,F.key)??'')),...p.failed.map(x=>String(val(x,F.scope)??''))]);
        if(blocked.has('')||(strict&&blocked.size))throw Error('Invalid private snapshot');
        const teams=t.rows.filter(x=>x.enabled==='Y'&&!blocked.has(x.key));
        const keys=new Set(teams.map(x=>x.key));
        const profiles=p.rows.filter(x=>x.enabled==='Y'&&keys.has(x.scope));
        if(keys.size!==teams.length||new Set(profiles.map(x=>x.key)).size!==profiles.length)throw Error('Duplicate private snapshot');
        return {teams,profiles,blocked:blocked.size};
    }
    private async readPrivateOverview(selected='') {
        if(!this.pagedPrivateOverview){
            const [t,p]=await Promise.all([this.startupPage(this.cfg.teamRecord),this.startupPage(this.cfg.profileRecord)]);
            return {...this.validPrivateSnapshot(t,p),keys:null as Set<string>|null,hasMore:false};
        }
        // Re-read the bounded prefix on refresh rather than mixing offsets from different snapshots.
        // The extra row is a lookahead, and is never hydrated as part of this page.
        const raw=await this.rawPages(this.cfg.teamRecord,`'${F.enabled}' = "Y"`,Number.POSITIVE_INFINITY,true,undefined,this.ownVisibleCount+1,[String(F.name),'1']);
        const hasMore=raw.length>this.ownVisibleCount;
        const prefix=raw.slice(0,this.ownVisibleCount).filter(r=>String(val(r,F.enabled))==='Y');
        const keys=new Set(prefix.map(r=>String(val(r,F.key)??'')));
        if(keys.size!==prefix.length||keys.has(''))throw Error('Invalid team page');
        const t={rows:[] as Row[],failed:[] as any[]};
        t.rows=await this.hydrate(this.cfg.teamRecord,prefix,undefined,t.failed);
        const p={rows:[] as Row[],failed:[] as any[]};
        const scopes=[...keys];
        for(let i=0;i<scopes.length;i+=20){
            const chunk=scopes.slice(i,i+20);
            const result=await this.startupPage(this.cfg.profileRecord,'('+chunk.map(scopeQuery).join(' OR ')+')');
            p.rows.push(...result.rows.filter(r=>chunk.includes(r.scope)));p.failed.push(...result.failed);
        }
        // Preserve the selected team (including a newly created team or saved deep link) without listing it in the first page.
        if(selected&&!keys.has(selected)&&/^[A-Za-z0-9_-]{1,90}$/.test(selected)){
            const extra=await this.readPrivateScopes([selected]);
            t.rows.push(...extra.t.rows);t.failed.push(...extra.t.failed);p.rows.push(...extra.p.rows);p.failed.push(...extra.p.failed);
        }
        return {...this.validPrivateSnapshot(t,p),keys,hasMore};
    }
    private applyPrivateOverview(data:{teams:Row[];profiles:Row[];blocked:number;keys:Set<string>|null;hasMore:boolean}){
        // Preserve the order of surviving visible teams across background refreshes.
        // New rows are appended, so expanding the prefix never inserts rows above the reader.
        const keys=data.keys&&new Set([...(this.ownScopeKeys||[])].filter(k=>data.keys!.has(k)).concat([...data.keys]));
        this.teams=data.teams;this.profiles=data.profiles;this.ownScopeKeys=keys;this.ownServerHasMore=data.hasMore;
        if(data.blocked)this.startupWarning=this.tr('Vissa team kunde inte läsas fullständigt. De visas inte förrän behörigheter och data har kontrollerats.','Some teams could not be loaded completely. They are hidden until permissions and data have been checked.');
    }
    private categoryRecord(category: string) { return category === 'AVATAR' ? this.nativeRecord('User Profile') : category === 'PREFERENCE' ? this.nativeRecord('Personal Selection') : category === 'JOIN' ? this.nativeRecord('Membership Request') : this.cfg.eventRecord; }
    private async page(name: string, scope = '', max = 500, preferPost = true): Promise<Row[]> {
        const names = [name];
        if (name === this.cfg.eventRecord) {
            if (scope.includes(`'${F.category}' = "JOIN"`))
                names.push(this.categoryRecord('JOIN'));
            else if (scope.includes(`'${F.category}' = "AVATAR"`))
                names.push(this.categoryRecord('AVATAR'));
            else if (scope.includes('"PREF-'))
                names.push(this.categoryRecord('PREFERENCE'));
        }
        const results = await Promise.all(names.map(async (n) => this.hydrate(n, await this.rawPages(n, scope, max, preferPost))));
        return results.flat();
    }
    /** Read the authoritative event stream, ordered by server Display ID.
     * Do not assume events are immutable: compare all selected parent fields, and re-read
     * child records periodically even when a native revision did not change. A missing,
     * changed or deleted parent invalidates its cached projection immediately.
     * Full stream reads remain necessary until server-side Meeting state replaces replay.
     */
    private async checkpointRow(key: string): Promise<Row|undefined> {
        const record=this.nativeRecord('Replay Checkpoint');
        const rows=await this.page(record,scopeQuery(key),10,true);
        if(rows.length>1 || rows.some(r=>r.key!==key || r.scope!==key || r.category!=='REPLAY_CHECKPOINT' || r.enabled!=='Y' || !/^\d{15}$/.test(r.payload.replayCutoff))) throw Error('Invalid replay checkpoint');
        return rows[0];
    }
    get checkpointEnabled() { return this.nativeReporting && this.cfg?.replayCheckpoints==='true'; }
    /** A checkpoint may only be published after a full closed-stream audit in a maintenance window.
     * It is not a live state record or a replacement for server authorization. */
    private async eventList(key: string, forceVerify = false, fullHistory = false): Promise<Meeting[]> {
        const record = this.cfg.eventRecord, g = this.generation, actor = this.actor;
        const marker=!fullHistory&&this.checkpointEnabled?await this.checkpointRow(key):undefined;
        const cutoff=marker?.payload.replayCutoff||'';
        const qualification=`(${scopeQuery(key)} AND '${F.category}' = "EVENT"${cutoff?` AND '${F.display}' > "${cutoff}"`:''})`;
        const raw = await this.rawPages(record, qualification, Number.POSITIVE_INFINITY);
        // Never allow an SDK/filter mismatch to silently replay the historical prefix.
        if(cutoff && raw.some(r=>!/^\d{15}$/.test(String(val(r,F.display))) || String(val(r,F.display))<=cutoff)) throw Error('Invalid replay cutoff response');
        const cacheId = record + "\n" + key + (cutoff?'\n'+cutoff:'');
        const prior = this.eventCaches.get(cacheId);
        const cache = !forceVerify && prior && Date.now() - prior.verifiedAt < 30000 ? prior : undefined;
        const fields = nativeSelection(this.recordKind(record), this.legacyRecord(record));
        // Stable field projection works for both SDK record wrappers and plain page objects.
        const headers = new Map<string, string>();
        const changed: any[] = [];
        const previous = new Map(cache?.rows.map(r => [r.id, r]) || []);
        for (const r of raw) {
            const id = String(val(r, F.id));
            const signature = stableValue(fields.map(f => val(r, f)));
            headers.set(id, signature);
            if (!previous.has(id) || cache?.headers.get(id) !== signature)
                changed.push(r);
        }
        const hydrated = await this.hydrate(record, changed);
        for (const r of hydrated)
            previous.set(r.id, r);
        const rows = raw.map(r => previous.get(String(val(r, F.id)))!);
        if (rows.some(r => !r))
            throw Error('Missing hydrated event');
        const unchanged = prior && prior.record === record && prior.key === key && rows.length === prior.rows.length && rows.every((r, i) => {
            const c = prior.rows[i];
            return r === c || r.id === c.id && r.key === c.key && r.raw === c.raw && r.enabled === c.enabled && r.category === c.category && r.scope === c.scope && r.by === c.by && r.display === c.display && String(r.created) === String(c.created);
        });
        const meetings = unchanged ? prior.meetings : replay(rows.filter(r => r.category === 'EVENT' && r.enabled === 'Y' && r.scope === key && !!loginValue(r.by) && r.payload?.actor === r.by).map(r => {
            const at = dateMs(r.created);
            if (!r.display || !Number.isFinite(at))
                throw Error('Missing server event timestamp or display ID');
            return { ...r.payload, id: r.key, at, order: r.display.padStart(20, '0') } as Event;
        }));
        if (g === this.generation && actor === this.actor && record === this.cfg.eventRecord && !this.dead)
            this.rememberEventCache(cacheId, { record, key, rows, meetings, headers, verifiedAt: cache?.verifiedAt ?? Date.now() });
        return meetings;
    }
    /** Compare canonical data-page projections, not SDK handles that may omit fields. */
    private async readCurrentRow(record: string, expected: Row): Promise<Row | undefined> {
        const q=scopeQuery(expected.key).replace(String(F.scope),String(F.key));
        const rows=(await this.hydrate(record,await this.rawPages(record,q,500,true))).filter(r=>r.key===expected.key);
        if(rows.length>1) throw Error('Duplicate configuration key');
        const row=rows[0];
        return row?.id===expected.id?row:undefined;
    }
    /** Recheck membership before writes and during polling; not server-side RLS. */
    private async teamEnabled(team: Row, manage = false, forceAdmin = true): Promise<boolean> {
        const generation=this.generation, actor=this.actor, profileKey=this.profileKey;
        const valid=()=>!this.dead && generation===this.generation && actor===this.actor && profileKey===this.profileKey;
        const fresh=await this.readCurrentRow(this.cfg.teamRecord,team);
        if(!valid()) return false;
        if(!fresh || fresh.enabled!=='Y') {
            this.teams=this.teams.filter(t=>t.key!==team.key);
            this.profiles=this.profiles.filter(p=>p.scope!==team.key);
            return false;
        }
        if(!this.sameRow(fresh,team)) this.teams=this.teams.map(t=>t.key===team.key?fresh:t);
        const profile=this.profiles.find(p=>p.scope===team.key&&p.key===this.profileKey);
        if(!profile)return false;
        const current=await this.readCurrentRow(this.cfg.profileRecord,profile);
        if(!valid()) return false;
        if(!current||current.enabled!=='Y'){this.profiles=this.profiles.filter(p=>p.key!==profile.key);return false;}
        if(!this.sameRow(current,profile))this.profiles=this.profiles.map(p=>p.key===current.key?current:p);
        // The native session already read both current parents. Do not reconstruct or re-read ACLs.
        if (this.nativeMeetingWorkflow) return valid();
        return manage?await this.verifyManage(current,forceAdmin):await this.freshTeamMembership(current);
    }
    private sameRow(a: Row | undefined, b: Row) { return !!a && a.id === b.id && a.key === b.key && a.name === b.name && a.category === b.category && a.scope === b.scope && a.enabled === b.enabled && a.version === b.version && (a.nativeRevision || '') === (b.nativeRevision || '') && (a.category === 'TEAM' || a.category === 'PROFILE' ? sameNative(a.category, a.payload, b.payload) : stableValue(a.payload) === stableValue(b.payload)); }
    private errorMessage(e: any) {
        const raw = String(e?.message || e);
        if (raw.startsWith('Meeting command was not confirmed'))
            return this.tr('Möteskommandot sparades men har inte kvitterats av Helix. Ladda om sidan och kontrollera mötet innan du försöker igen.', 'The meeting command was saved but Helix has not confirmed it. Reload and check the meeting before retrying.');
        if (raw.startsWith('Meeting command rejected'))
            return this.tr('Helix nekade möteskommandot. Kontrollera medlemskap och aktuell mötesstatus.', 'Helix rejected the meeting command. Check membership and current meeting state.');
        if (e?.status===403 || e?.statusCode===403 || raw.includes('HTTP 403'))
            return this.tr('Helix nekade åtgärden (HTTP 403). Kontrollera behörigheten på servern.', 'Helix denied the action (HTTP 403). Check server permissions.');
        if (this.cfg?.preferredLanguage === 'en')
            return raw;
        const translations: Record<string, string> = { "Last team member":"Minst en inloggningskopplad medlem måste finnas kvar i teamet.", "Invalid replay checkpoint":"Replaygränsen är ogiltig eller duplicerad. Kontakta administratören.", "Active meeting prevents checkpoint":"Avsluta alla pågående möten före publicering.", "Incomplete or conflicting report coverage":"Rapporttäckningen är ofullständig eller innehåller avvikelser. Bygg och verifiera mötesrecords först.", "Unexplained report-only history prevents checkpoint":"Rapporthistorik utan motsvarande events hittades. Publicering stoppad.", "Invalid replay cutoff response":"Helix returnerade events utanför replaygränsen. Kontrollera serverns qualification.", "Incomplete archive mapping":"Arkivmappningen är ofullständig eller ogiltig. Kontrollera View Designer.", "Conflicting meeting results":"Mötesdata skiljer sig mellan aktiva records och arkivet. Statistik kan inte verifieras.", "Invalid or duplicate meeting result":"Ogiltiga eller dubbla mötesrecords. Kontrollera dataintegriteten.", "Invalid meeting result":"Mötesrecordet innehåller ogiltiga värden.", "Archived meeting is read only":"Arkiverade möten kan inte ändras.", "Duplicate configuration key":"Flera poster har samma konfigurationsnyckel. Kontakta administratören.", "Configuration changed": "Konfigurationen har ändrats av en annan session. Öppna inställningarna på nytt och försök igen.", "Settings selection changed": "Valt team eller standup har ändrats. Öppna inställningarna på nytt.", "Session changed": "Sessionen har ändrats. Ladda om sidan.", "Administrator required": "Administratörsbehörighet krävs.", "Administrator session changed": "Administratörens session har ändrats.", "Membership changed": "Medlemskapet har ändrats. Ladda om sidan.", "Team has been removed or access changed": "Teamet har tagits bort eller åtkomsten har ändrats.", "Name is required": "Namn måste anges.", "Use unique display names": "Använd unika visningsnamn i teamet.", "Enter 1–100 unique participants": "Ange 1–100 unika deltagare.", "Enter 1–15 questions": "Ange 1–15 frågor med högst 250 tecken per fråga.", "Action rejected": "Mötesstatusen har ändrats. Den senaste statusen visas.", "Native child read-back": "De relaterade posterna kunde inte verifieras. Huvudposten är oförändrad.", "Native read-back failed": "Native-data kunde inte verifieras. Äldre data har behållits.", "Meeting stream changed": "Mötet har ändrats. Försök igen under ett underhållsfönster.", "Avatar save could not": "Profilbilden kunde inte verifieras.", "Record limit reached": "För många poster hittades. Kontakta administratören.", "Record page time limit": "Datahämtningen tog för lång tid. Försök igen.", "Invalid Helix record page": "Helix returnerade ett oväntat svar.", "Duplicate or missing record ID": "Helix returnerade saknade eller dubbla post-ID:n.", "Missing record definition mapping": "Recordmappning saknas i View Designer.", "Invalid inactive members": "Listan över inaktiva medlemmar är ogiltig.", "Invalid timer configuration": "Äldre timerinställningar är ogiltiga.", "Invalid meeting layout": "Möteslayouten är ogiltig.", "Invalid sound setting": "Äldre ljudinställningar är ogiltiga.", "Team created but initial standup": "Teamet skapades men den första standupen kunde inte skapas." };
        const prefix = Object.keys(translations).find(k => raw.startsWith(k));
        if (prefix)
            return translations[prefix];
        if (/^(Välj en befintlig frågemall|Inställningarna för medlemslistor|Standupinställningarna|Åtkomst|Avsluta|Ange|Hjälptexten|Inställningarna|Profilbilden|JPEG|Bild|Canvas|Ingen|Kunde|Du |Mötet|Teamet|Sök|Användar|Borttagningen|Teamkatalogen)/.test(raw))
            return raw;
        console.warn('[HS]', e);
        return this.tr('Åtgärden kunde inte genomföras. Försök igen eller kontakta administratören.', 'The action could not be completed. Try again or contact an administrator.');
    }
    private fail(e: any) {
        if (!this.dead) {
            this.dismissedToasts.delete('error');
            this.error = this.errorMessage(e);
            this.cdr.markForCheck();
        }
    }
    async reload(requested?:{team:string;profile:string}) {
        if (!this.cfg || this.dead || this.busy)
            return;
        const previous = this.tab === 'meeting' ? this.live?.id : undefined;
        const g = ++this.generation;
        this.clearHistoryReports();
        this.loading = true;
        this.connected = false;
        this.startupWarning = '';this.dismissedToasts.delete('startupWarning');
        this.startupError = '';
        this.cdr.markForCheck();
        try {
            await this.refreshAdministrator();
            await this.restoreSelection();
            if(g!==this.generation||this.dead)return;
            const [data,q]=await Promise.all([this.readPrivateOverview(requested?.team||this.teamKey),this.startupPage(this.cfg.templateRecord)]);
            if(g!==this.generation||this.dead)return;
            this.applyPrivateOverview(data);
            this.templates=q.rows.filter(x=>x.enabled==='Y');
            if(q.failed.length)this.startupWarning=this.tr('Vissa frågemallar kunde inte läsas fullständigt.','Some question templates could not be loaded completely.');
            if(!this.pagedPrivateOverview||this.homeTab==='catalog')await this.refreshCatalog();
            else {this.catalogEpoch++;this.catalogRows=[];this.catalogPrivate=null;this.catalogOffset=0;this.catalogHasMore=false;this.catalogBusy=false;this.catalogError='';this.dismissedToasts.delete('catalogError');}
            if(g!==this.generation||this.dead)return;
            if(requested) {
                // Explicit navigation wins over the saved personal selection. If Helix no
                // longer returns the target, fail closed instead of opening another team.
                const target=this.profiles.find(x=>x.key===requested.profile&&x.scope===requested.team);
                this.teamKey=target?requested.team:'';
                this.profileKey=target?requested.profile:'';
            } else {
                if (!this.team)
                    this.teamKey = this.profiles.find(p=>this.isMember(p))?.scope || this.teams[0]?.key || '';
                if (!this.teamProfiles.some(x => x.key === this.profileKey))
                    this.profileKey = (this.teamProfiles.find(p=>this.isMember(p)) || this.teamProfiles[0])?.key || '';
            }
            await this.loadTexts();
            if (g !== this.generation || this.dead)
                return;
            if (!this.adminView && ['meeting', 'settings', 'history', 'team-stats'].includes(this.tab) && (!this.profile || !this.canOpenCurrent(this.profile))) {
                this.tab = 'home';
                this.statsMeetings = [];
                this.draft = null;
                this.resetPanels();
                this.clearEventCache();
                this.historyId = '';
            }
            const ms = this.profileKey && !this.adminView && ['meeting', 'settings', 'history'].includes(this.tab) && this.profile && this.canOpenCurrent(this.profile) ? await this.eventList(this.profileKey) : [];
            if (g !== this.generation || this.dead)
                return;
            if (previous && this.tab === 'meeting' && ms.some(x => x.id === previous && x.ended !== null)) {
                this.resetPanels();
                this.historyId = '';
                this.homeTab = 'own';
                this.tab = 'home';
                this.setMeetings([]);
            }
            else
                this.setMeetings(ms);
            this.connected = true;
            this.resetPollBackoff();
            this.lastSync = Date.now();
            if (!this.adminView) {
                void this.refreshAvatars();
                await this.refreshJoins();
            }
        }
        catch (e) {
            if (g === this.generation) {
                const status = (e as any)?.status ?? (e as any)?.statusCode ?? null;
                this.startupError = status === 0 || (e instanceof Error && e.name === 'TimeoutError') ? this.tr('Anslutning saknas','Offline') : status === 401 || status === 403 ? this.tr('Åtkomst till mötesdata nekades','Access to meeting data was denied') : this.tr('Mötesdata kunde inte läsas','Meeting data could not be loaded');
                // Do not display stale team data after a failed authoritative load.
                this.teams = []; this.profiles = []; this.templates = []; this.ownScopeKeys=null;this.ownServerHasMore=false;this.catalogPrivate=null; this.setMeetings([]);
                console.warn('[HS] Reload failed', {status, type: e instanceof Error ? e.name : 'HTTP'});
                this.fail(e);
            }
        }
        finally {
            if (g === this.generation) {
                this.loading = false;
                this.cdr.markForCheck();
                this.syncBrowserRoute();
                if (this.tab === 'home' && this.connected && !this.adminView)
                    void this.refreshOverviewStatus();
                if (this.adminView && this.tab === 'stats' && this.connected && !this.statsMeetings.length && !this.statsBusy)
                    void this.loadStatistics();
            }
        }
    }
    async selectTeam(k: string) {
        if (this.busy || this.loading || !this.profiles.some(p => p.scope === k && this.isMember(p)))
            return;
        if (this.teamKey === k) {
            this.closeTeamPicker();
            if (this.actionable && (!this.preferenceRow || this.preferenceWarning))
                await this.rememberSelection();
            return;
        }
        const settings = this.tab === 'settings';
        if (this.draftDirty)
            return;
        this.teamKey = k;
        this.profileKey = (this.teamProfiles.find(p=>this.isMember(p)) || this.teamProfiles[0])?.key || '';
        this.excluded.clear();
        this.resetPanels();
        this.tab = 'meeting';
        this.draft = null;
        this.historyId = '';
        this.meetings = [];
        this.closeTeamPicker();
        await this.reload();
        if (this.connected)
            await this.rememberSelection();
        if (settings)
            this.openSettings();
    }
    async selectProfile(k: string) {
        if (this.busy || this.loading || !this.teamProfiles.some(p => p.key === k && this.isMember(p)))
            return;
        if (this.profileKey === k) {
            this.closeTeamPicker();
            if (this.actionable && (!this.preferenceRow || this.preferenceWarning))
                await this.rememberSelection();
            return;
        }
        const settings = this.tab === 'settings';
        if (this.draftDirty)
            return;
        this.profileKey = k;
        this.excluded.clear();
        this.resetPanels();
        this.tab = 'meeting';
        this.draft = null;
        this.historyId = '';
        this.meetings = [];
        this.closeTeamPicker();
        await this.reload();
        if (this.connected)
            await this.rememberSelection();
        if (settings)
            this.openSettings();
    }
    /** Discard late responses after navigation or a session change; never run two poll cycles concurrently. */
    async poll() {
        if (this.polling || this.loading || this.busy || !this.profileKey)
            return;
        const g = this.generation, k = this.profileKey, actor = this.actor;
        const valid = () => g === this.generation && k === this.profileKey && actor === this.actor && !this.dead && !this.busy;
        this.polling = true;
        try {
            const team = this.team;
            if (team && !await this.teamEnabled(team, ['settings', 'history'].includes(this.tab), false)) {
                if (valid()) {
                    this.draft = null;
                    this.clearHistoryReports();
                    this.tab = 'home';
                    this.resetPanels();
                    this.teamKey = '';
                    this.profileKey = '';
                    this.meetings = [];
                    this.historyId = '';
                    this.clearEventCache();
                    await this.reload();
                }
                return;
            }
            if (!valid()) return;
            const m = await this.eventList(k);
            if (!valid())
                return;
            const previous = this.live?.id;
            this.setMeetings(m);
            if (previous && this.tab === 'meeting' && m.some(x => x.id === previous && x.ended !== null)) {
                await this.home();
                return;
            }
            if (this.tab === 'settings' && !this.settingsLocked)
                void this.refreshJoins();
            if (this.tab === 'settings') {
                if (this.settingsLocked) {
                    this.draft = null;
                    this.draftProfile=undefined; this.draftTeam=undefined;
                } else if (!this.draft && this.connected && this.profile && this.canManage(this.profile)) {
                    this.openSettings();
                }
            }
            if (!this.connected)
                this.error = '';
            this.connected = true;
            this.resetPollBackoff();
            this.lastSync = Date.now();
            void this.refreshAvatars();
        }
        catch (e) {
            if (valid()) {
                this.connected = false;
                this.schedulePollRetry();
                this.fail(e);
            }
        }
        finally {
            this.polling = false;
            this.cdr.markForCheck();
            this.syncBrowserRoute();
        }
    }
    private uid() { return globalThis.crypto?.randomUUID?.() ?? ('hs-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2) + '-' + Math.random().toString(36).slice(2)); }
    private async nativeCreate(record: string, fields: [
        number,
        any
    ][]) {
        const r = await firstValueFrom(this.records.getNew(record).pipe(timeout(30000), takeUntil(this.destroyed$)));
        for (const [id, v] of fields)
            r.setFieldValue(id, v);
        await firstValueFrom(this.records.create(r).pipe(timeout(30000), takeUntil(this.destroyed$)));
    }
    /** Optimistic write with staged child revisions and read-back. Not a database transaction or compare-and-swap. */
    private async saveRow(record: string, key: string, name: string, category: string, scope: string, payload: any, old?: Row, enabled = 'Y') {
        const physical = old?.record || (record === this.cfg.eventRecord ? this.categoryRecord(category) : record), native = encodeNative(category, payload), revision = this.uid(), actor = this.actor;
        const check = async () => {
            if (this.dead || this.actor !== actor || this.readLogin() !== actor)
                throw Error('Session changed');
            if (!old)
                return;
            const r = await firstValueFrom(this.records.get(physical, old.id).pipe(timeout(30000), takeUntil(this.destroyed$)));
            const actual=await this.readCurrentRow(physical,old);
            if (!this.sameRow(actual, old))
                throw Error('Configuration changed; reload and retry');
            // Reject explicit identity/version differences, not omitted system fields.
            for(const [field,value] of [[F.id,old.id],[F.key,old.key],[F.version,old.version],[N.rev,old.nativeRevision||'']] as [number,string|number][]) {
                const provided=val(r,field);
                if(provided!=null && provided!=='' && String(provided)!==String(value)) throw Error('Configuration changed; record handle differs');
            }
            return r;
        };
        await check();
        // Stage children under a unique revision, then commit the parent last. A failed stage is never selected by a reader.
        for (const set of native.children) {
            const child = this.nativeRecord(set.kind);
            const relation: [
                number,
                any
            ][] = set.kind === 'Team Member' ? (category==='PROFILE'?[[N.team,scope],[N.profile,key]]:[[N.team,key]]) : set.kind === 'Template Question' ? [[N.template, key]] : set.kind.startsWith('Profile ') ? [[N.profile, key]] : category === 'MEETING_RESULT' ? [[N.meeting, payload.meeting], [N.profile, scope], [N.team, payload.team]] : set.kind.startsWith('Meeting ') ? [[N.meeting, payload.meeting], [N.profile, scope]] : [];
            for (let offset = 0; offset < set.rows.length; offset += 4) {
                if (this.dead || this.actor !== actor || this.readLogin() !== actor)
                    throw Error('Session changed');
                await Promise.all(set.rows.slice(offset, offset + 4).map((cells, i) => this.nativeCreate(child, [[F.key, this.uid()], [F.name, set.kind], [F.category, 'NATIVE'], [F.scope, key], [F.version, 1], [F.enabled, 'Y'], [8, set.kind], [N.rev, revision], [N.position, offset + i], ...relation, ...Object.entries(cells).map(([k, v]) => [N[k as NativeKey], v] as [
                        number,
                        any
                    ])])));
            }
        }
        const fields: [
            number,
            any
        ][] = [[F.key, key], [F.name, name], [F.category, category], [F.scope, scope], [F.version, (old?.version || 0) + 1], [F.enabled, enabled], [N.rev, revision], ...Object.entries(native.cells).map(([k, v]) => [N[k as NativeKey], v] as [
                number,
                any
            ])];
        if (category === 'PROFILE')
            fields.push([N.team, scope]);
        if (category === 'EVENT')
            fields.push([N.profile, scope]);
        if (category === 'JOIN' && physical !== this.cfg.eventRecord && !payload.team)
            fields.push([N.team, payload.team || scope.replace(/^JOIN-/, '')]);
        if (category === 'PREFERENCE' && physical !== this.cfg.eventRecord)
            fields.push([N.login, actor]);
        if (native.children.some(x => x.rows.length)) {
            const [staged] = await this.hydrate(physical, [Object.fromEntries(fields)]);
            if (!sameNative(category, payload, staged.payload))
                throw Error('Native child read-back did not match; parent unchanged');
        }
        const r = await check();
        if (!old) {
            fields.push([8, name.slice(0, 254)]);
            await this.nativeCreate(physical, fields);
        }
        else {
            for (const [id, v] of fields)
                r!.setFieldValue(id, v);
            await firstValueFrom(this.records.save(r!).pipe(timeout(30000), takeUntil(this.destroyed$)));
            // A self-removal can revoke record access after the parent commit. Leave legacy
            // payload cleanup to an administrator in that case; native revision takes precedence.
            const leaving = !this.isAdministrator && ((category==='TEAM' && (old.payload.members||[]).some((m:Member)=>m.login===actor)) || (category==='PROFILE' && this.profileMembers(old).some(m=>m.login===actor))) && payload.members!==undefined && !payload.members.some((m:Member)=>m.login===actor);
            if (old.legacyRaw && this.legacyRecord(physical) && !leaving) {
                const verify = await firstValueFrom(this.records.get(physical, old.id).pipe(timeout(30000), takeUntil(this.destroyed$)));
                const [actual] = await this.hydrate(physical, [verify]);
                if (actual.nativeRevision !== revision || actual.id !== old.id || actual.by !== old.by || String(actual.created) !== String(old.created) || actual.display !== old.display || !sameNative(category, payload, actual.payload))
                    throw Error('Native read-back failed; legacy value retained');
                verify.setFieldValue(F.json, '');
                await firstValueFrom(this.records.save(verify).pipe(timeout(30000), takeUntil(this.destroyed$)));
            }
        }
    }
    toggleMember(id: string, selected: boolean) {
        if (selected) {
            this.excluded.delete(id);
            if (this.memberInactive(id))
                this.includedInactive.add(id);
        }
        else {
            this.excluded.add(id);
            this.includedInactive.delete(id);
        }
    }
    starting = false;
    async start() {
        if (this.starting || this.live || !this.profile || !this.isMember(this.profile) || !this.actor || !this.actionable)
            return;
        this.starting = true;
        this.cdr.markForCheck();
        const g = this.generation, actor = this.actor, key = this.profileKey;
        try {
            if (this.nativeMeetingWorkflow) {
                // The native processor resolves names, prompts, rules and random order from records.
                const selected = this.meetingMembers.filter(x => this.isSelected(x.id));
                const roster = new Set(this.members.map(x => x.id));
                const attendance = selected.map(member => roster.has(member.id) ? { id: member.id }
                    : { id: member.id, guestName: member.name, ...(member.login ? { guestLogin: member.login } : {}) });
                if (this.dead || g !== this.generation || actor !== this.actor || key !== this.profileKey || this.tab !== 'meeting' || this.live) return;
                await this.send('start', { attendance }, this.uid());
                return;
            }
            const rules = clone(this.profile.payload as Profile);
            delete rules.members; // only attendance snapshots belong in meeting events
            rules.timer = 'up';
            rules.limit = 120;
            rules.warning = 90;
            rules.sound = false;
            validateProfile(rules);
            const members = this.meetingMembers.filter(x => this.isSelected(x.id)).map(({ avatar, ...member }) => member);
            validateMembers(members);
            validatePrompts(this.prompts);
            const s: Snapshot = { name: this.profile.name, team: this.team!.name, leaderName: this.members.find(m => m.login === actor && m.name !== actor)?.name || (this.nativeMeetingWorkflow ? actor : await this.creatorName(actor)), members: rules.random ? shuffle(members) : clone(members), prompts: clone(this.prompts), rules };
            if (this.dead || g !== this.generation || actor !== this.actor || key !== this.profileKey || this.tab !== 'meeting' || this.live)
                return;
            await this.send('start', s, this.uid());
        }
        catch (e) {
            this.fail(e);
        }
        finally {
            this.starting = false;
            this.cdr.markForCheck();
        }
    }
    /** Native scalar arguments are directly available to Rule/Process Designer.
     * Only the two ordered collections still use bounded JSON transport. */
    private nativeCommandFields(type: string, p: any): [number, any][] {
        switch (type) {
            case 'start': return [[536871091, JSON.stringify({attendance:p.attendance})]];
            case 'reorder': return [[536871091, JSON.stringify({ids:p.ids})]];
            case 'next': case 'previous': case 'skip': case 'takeover': case 'end': return [];
            case 'absent': case 'return': return [[N.targetId,p.id]];
            case 'transfer': return [[N.targetActor,p.actor]];
            case 'resolve': return [[N.targetId,p.id],[N.done,p.done?1:0]];
            case 'add': return [[N.memberId,p.member.id],[N.memberName,p.member.name],[N.memberLogin,p.member.login||'']];
            case 'topic': return [[N.kind,p.kind],[N.text,p.text],[N.speakerId,p.speakerId||''],[N.people,p.people||''],[N.quick,p.quick?1:0]];
            case 'speakerHelp': return [[N.speakerId,p.speakerId],[N.previousId,p.previousId||''],[N.previousText,p.previousText||''],[N.text,p.text]];
            default: throw Error('Unknown meeting command');
        }
    }
    /** The process only receives a private admitted request key. It checks the
     * current user again before the fixed protected configuration task runs. */
    private async publishConfiguration(type:'create-profile'|'replace-roster'|'retire-profile'|'retire-team',team:Row,profile:Row,name='',roster?:{members:Member[],inactive:string[]|null}):Promise<string> {
        if(!this.directProcess||!team.nativeRevision||!profile.nativeRevision||profile.scope!==team.key)throw Error('Native configuration process unavailable');
        const id='HSCFG-'+this.uid(), actor=this.actor,generation=this.generation, record=this.nativeRecord('Configuration Command'),label='Standup configuration command';
        const session=()=>{if(this.dead||this.actor!==actor||this.readLogin()!==actor||this.generation!==generation)throw Error('Session changed');};
        const fields:[number,any][]=[[2,actor],[8,label],[F.key,id],[F.name,label],[F.category,'CONFIG'],[F.scope,team.key],[N.team,team.key],[N.profile,profile.key],[N.type,type],[536871055,profile.nativeRevision],[536871058,team.nativeRevision]];
        if(type==='create-profile')fields.push([N.text,name]);
        if(type==='replace-roster'&&roster)fields.push([536871091,JSON.stringify({members:roster.members.map(m=>({id:m.id,name:m.name,...(m.login?{login:m.login}:{})})),inactive:roster.inactive})]);
        let phase='submit';
        try {
            session();await this.nativeCreate(record,fields);
            session();phase='launch';
            // Launch once, then use the immutable request's private receipt. A
            // transport failure must not trigger another process or submission.
            const uncertain=(e:unknown)=>console.warn('[HS] Configuration diagnostic',{phase:'process-response-uncertain',command:id,status:(e as any)?.status??null});
            try{void firstValueFrom(this.directProcess.execute({processDefinitionName:'com.hlx.standup:Helix Standup Process configuration command',waitForProcessCompletion:true,actionProcessInputParams:{'Command Key':id}}).pipe(timeout(120000),takeUntil(this.destroyed$))).catch(uncertain);}catch(e){uncertain(e);}
            phase='receipt';const deadline=Date.now()+120000;
            const queryExpression=scopeQuery(id).replace(String(F.scope),String(F.key));
            const params={recorddefinition:record,queryExpression,propertySelection:[F.id,F.by,F.key,F.scope,F.category,N.team,N.profile,N.type,N.status,N.rev],pageSize:2,startIndex:0} as unknown as IDataPageParams;
            for(let attempt=0;attempt<120&&Date.now()<deadline;attempt++){
                session();const receipt=await firstValueFrom(this.dataPage(params,true).pipe(timeout(Math.max(1,Math.min(5000,deadline-Date.now()))),takeUntil(this.destroyed$)));session();
                if(!Array.isArray(receipt?.data)||receipt.data.length>1)throw Error('Invalid configuration receipt');
                if(receipt.data.length===1){const row=receipt.data[0];if(val(row,F.key)!==id||val(row,F.by)!==actor||val(row,F.scope)!==team.key||val(row,F.category)!=='CONFIG'||val(row,N.team)!==team.key||val(row,N.profile)!==profile.key||val(row,N.type)!==type||val(row,N.rev)!==id)throw Error('Configuration receipt identity differs');
                    if(val(row,N.status)==='done')return id;
                    if(val(row,N.status)!=='pending')throw Error('Configuration command not admitted');}
                if(attempt<119)await this.waitMeetingReceipt();
            }
            throw Error('Configuration command not confirmed');
        }catch(e){console.warn('[HS] Configuration diagnostic',{phase,command:id,type,status:(e as any)?.status??null});throw Error(this.tr('Konfigurationsändringen kunde inte verifieras. Ladda om och kontrollera innan du försöker igen.','Configuration change could not be verified. Reload and verify before retrying.'));}
    }
    private async publishMeetingCommand(id: string, meeting: string, type: string, base: string, payload: any) {
        const profile = this.profile;
        const team = this.team;
        const actor = this.actor;
        if (!profile?.nativeRevision || !team?.nativeRevision) throw Error('Native meeting configuration unavailable');
        if (!this.directProcess) throw Error('Native process service unavailable');
        const sameSession=()=>!this.dead && this.actor===actor && this.readLogin()===actor && this.profileKey===profile.key;
        const checkSession=()=>{if(!sameSession()) throw Error('Session or meeting selection changed');};
        const record = this.nativeRecord('Meeting Command');
        const input = this.nativeCommandFields(type, payload);
        const label = 'Meeting command';
        checkSession();
        // Admission remains an ordinary native ON_CREATE transaction. No event/ACL
        // fields are authored by the browser. Only a confirmed command can be launched.
        try { await this.nativeCreate(record, [
            [8,label],[F.key,id],[F.name,label],[F.category,'COMMAND'],[F.scope,profile.key],
            [N.team,team.key],[N.profile,profile.key],[N.meeting,meeting],[N.type,type],[N.base,base],
            [N.sourceRevision,profile.nativeRevision],[N.replayCutoff,team.nativeRevision],
            ...input
        ]); } catch (e) {
            console.warn('[HS] Meeting command diagnostic',{phase:'submit',command:id,status:(e as any)?.status??(e as any)?.statusCode??null});
            throw e;
        }
        checkSession();
        const reportError=(e:unknown)=>console.warn('[HS] Meeting command diagnostic',{phase:'launch-response-uncertain',command:id,status:(e as any)?.status??(e as any)?.statusCode??null});
        // Launch exactly once, in the existing authenticated user session. An SDK
        // error/empty result does not establish whether the process committed.
        try {
            void firstValueFrom(this.directProcess.execute({
                processDefinitionName:'com.hlx.standup:Helix Standup Process admitted meeting command',
                waitForProcessCompletion:true,
                actionProcessInputParams:{'Command Key':id}
            }).pipe(timeout(120000),takeUntil(this.destroyed$))).catch(reportError);
        } catch(e) { reportError(e); }
        // A private command is only admission evidence. The committed native Event
        // with this exact command revision is the publication receipt. Never use a
        // rival's event claim or resubmit because the SDK response was ambiguous.
        const queryExpression=scopeQuery(profile.key)+' AND '+scopeQuery(id).replace(String(F.scope),String(N.rev))+` AND '${F.category}' = "EVENT"`;
        const params={recorddefinition:this.cfg.eventRecord,queryExpression,propertySelection:[F.key,F.by,F.scope,F.category,F.enabled,N.rev,N.profile,N.team,N.meeting,N.actor,N.type],pageSize:2,startIndex:0} as unknown as IDataPageParams;
        const deadline=Date.now()+120000;
        for(let attempt=0;attempt<120;attempt++) {
            if(Date.now()>=deadline) break;
            checkSession();
            const receipt=await firstValueFrom(this.dataPage(params,true).pipe(timeout(Math.max(1,Math.min(5000,deadline-Date.now()))),takeUntil(this.destroyed$)));
            checkSession();
            if(!Array.isArray(receipt?.data)||receipt.data.length>1)throw Error('Invalid meeting command receipt');
            if(receipt.data.length===1){
                const row=receipt.data[0], eventKey=String(val(row,F.key)||'');
                if(!/^[A-Za-z0-9_-]{1,90}$/.test(eventKey)||val(row,N.rev)!==id||val(row,F.by)!==actor||val(row,N.actor)!==actor||val(row,F.scope)!==profile.key||val(row,N.profile)!==profile.key||val(row,N.team)!==team.key||val(row,N.meeting)!==meeting||val(row,N.type)!==type||val(row,F.category)!=='EVENT'||val(row,F.enabled)!=='Y')throw Error('Meeting receipt identity differs');
                return eventKey;
            }
            if(attempt<119)await this.waitMeetingReceipt();
        }
        console.warn('[HS] Meeting command diagnostic',{phase:'receipt',command:id,status:'publication-timeout'});
        throw Error('Meeting command was not confirmed; reload before retrying');
    }
    private waitMeetingReceipt():Promise<void> { return new Promise(resolve=>setTimeout(resolve,1000)); }

    async send(type: string, payload: any = {}, newMeeting = '') {
        if(type==='pause'||type==='resume')return;
        if (!this.actionable || !this.actor || !this.profileKey || !this.profile || !this.isMember(this.profile))
            return;
        const m = this.current;
        if (type !== 'start' && (!m || m.reportedDuration !== undefined))
            return;
        // Native Rule admission is authoritative. UI controls remain presentation hints.
        if (!this.nativeMeetingWorkflow && type === 'takeover' && !this.canTakeOver)
            return;
        if (!this.nativeMeetingWorkflow && !['start', 'topic', 'resolve', 'speakerHelp', 'takeover'].includes(type) && !this.canControl)
            return;
        if (['topic', 'speakerHelp'].includes(type) && (this.tab !== 'meeting' || !this.live))
            return;
        const id = this.uid(), meeting = newMeeting || m!.id, base = m?.revision || '', key = this.profileKey;
        let remoteEnd = false;
        const detectEnd = (ms: Meeting[]) => {
            if (type !== 'end' && m?.ended === null && this.tab === 'meeting' && ms.some(x => x.id === m.id && x.ended !== null))
                remoteEnd = true;
        };
        this.busy = true;
        this.generation++;
        this.error = '';
        this.cdr.markForCheck();
        const commandStarted = Date.now();
        let publishMs = 0, refreshMs = 0, commandOutcome = 'error';
        try {
            // The native command validates current team, profile and roster on
            // the server. Avoid repeating that entire read path in the client.
            if (!this.team || (!this.nativeMeetingWorkflow && !await this.teamEnabled(this.team)))
                throw Error(this.tr('Teamet har tagits bort. Ladda om.', 'Team has been removed. Reload.'));
            if (m?.ended!==null && type==='resolve' && this.archiveConfigured) {
                const map=this.archiveMapping()!;
                const q=scopeQuery(key)+' AND '+scopeQuery(meeting).replace(String(F.scope),String(F.key));
                // Archive reads fail closed: do not append an event against an immutable archived result.
                if((await this.rawPages(map['Meeting'],q,10,true)).length) throw Error('Archived meeting is read only');
            }
            let eventId: string=id;
            const publishStarted = Date.now();
            if (this.nativeMeetingWorkflow)
                eventId=await this.publishMeetingCommand(id,meeting,type,base,payload);
            else
                await this.saveRow(this.cfg.eventRecord, id, type, 'EVENT', key, { meeting, actor: this.actor, type, base, payload });
            publishMs = Date.now() - publishStarted;
            const refreshStarted = Date.now();
            const ms = await this.eventList(key);
            refreshMs = Date.now() - refreshStarted;
            if (this.dead)
                return;
            detectEnd(ms);
            this.setMeetings(ms);
            this.connected = true;
            this.lastSync = Date.now();
            if (!ms.some(x => x.accepted.includes(eventId))) {
                if (this.nativeMeetingWorkflow) throw Error('Meeting command confirmed by Helix, but the view is not synchronized; reload before retrying');
                throw Error('Action rejected: meeting state changed. The latest state is shown.');
            }
            if (type === 'start') {
                this.tab = 'meeting';
                void this.refreshAvatars();
                this.includedInactive.clear();
                this.helpDrafts.clear();
                this.extraMembers = [];
                this.excluded.clear();
                this.setupExpanded = false;
            }
            if (type === 'topic') {
                this.topicText = '';
                this.topicPeople = '';
                this.topicSpeaker = '';
                this.showTopic = false;
            }
            if (type === 'add') {
                this.newGuest = '';
                this.showGuest = false;
            }
            if ((type==='end'||type==='resolve') && this.cfg.autoMeetingResults==='true' && (!this.nativeMeetingWorkflow || this.isAdministrator)) {
                const completed=ms.find(x=>x.id===meeting&&x.ended!==null);
                if(completed && this.profile) {
                    try { await this.persistCompletedReport(completed,this.profile); }
                    catch(e) { this.reportWarning=this.tr('Mötet sparades, men rapportposten kunde inte verifieras. Be administratören bygga mötesrecords.','Meeting saved, but reporting record could not be verified. Ask an administrator to build meeting records.'); console.warn('[HS] Meeting report write failed',e); }
                }
            }
            if (type === 'end') {
                this.helpDrafts.clear();
                this.showEnd = false;
                this.tab = 'history';
                this.historyId = meeting;
                this.historyList = false;
            }
            if (type === 'transfer') {
                this.showTools = false;
                this.transferTo = '';
            }
            commandOutcome = 'ok';
            return true;
        }
        catch (e) {
            this.fail(e);
            console.warn('[HS] Meeting action failed', { type, status: (e as any)?.status ?? (e as any)?.statusCode ?? 'unknown' });
            try {
                // On an uncertain native result, refresh current configuration and
                // access before recovery. Never retry the command automatically.
                const stillMember = !this.nativeMeetingWorkflow || (!!this.team && await this.teamEnabled(this.team,false,false));
                if (stillMember && this.profile && this.isMember(this.profile)) {
                    const latest = await this.eventList(key);
                    detectEnd(latest);
                    this.setMeetings(latest);
                    this.connected = true;
                    this.lastSync = Date.now();
                }
                else {
                    this.tab = 'home';
                    this.meetings = [];
                    this.clearEventCache();
                    this.resetPanels();
                }
            }
            catch {
                this.connected = false;
            }
        }
        finally {
            if (this.nativeMeetingWorkflow)
                console.debug('[HS] Meeting command timing', { type, outcome: commandOutcome, publishMs, refreshMs, totalMs: Date.now()-commandStarted });
            this.busy = false;
            this.cdr.markForCheck();
            this.syncBrowserRoute();
            if (remoteEnd && !this.dead)
                await this.home();
        }
    }
    private get helpDraftKey() { return (this.live?.id || '') + ':' + (this.speaker?.id || ''); }
    get savedHelp() { return this.live && this.speaker ? speakerHelp(this.live, this.speaker.id) : undefined; }
    get helpDraft() { return this.helpDrafts.get(this.helpDraftKey)?.text ?? this.savedHelp?.text ?? ''; }
    get helpDirty() { return this.helpDraft.trim() !== (this.savedHelp?.text || ''); }
    set helpDraft(value: string) {
        if (this.live && this.speaker) {
            const old = this.helpDrafts.get(this.helpDraftKey);
            this.helpDrafts.set(this.helpDraftKey, { text: value, previousId: old?.previousId ?? this.savedHelp?.id ?? '', previousText: old?.previousText ?? this.savedHelp?.text ?? '' });
        }
    }
    discardHelpDraft() { this.helpDrafts.delete(this.helpDraftKey); }
    async saveHelp() {
        const speaker = this.speaker, key = this.helpDraftKey, text = this.helpDraft.trim(), draft = this.helpDrafts.get(key);
        if (!speaker || !this.live || this.tab !== 'meeting' || !this.actionable || !this.helpDirty || text.length > 500 || !draft)
            return;
        if (await this.send('speakerHelp', { text, speakerId: speaker.id, previousId: draft.previousId, previousText: draft.previousText }))
            this.helpDrafts.delete(key);
        this.cdr.markForCheck();
    }
    get helpConflict() { const d = this.helpDrafts.get(this.helpDraftKey); return !!d && (d.previousId !== (this.savedHelp?.id || '') || d.previousText !== (this.savedHelp?.text || '')); }
    get summarySpeakers() { return (this.current?.queue || []).filter(s => s.status === 'done').sort((a, b) => a.seconds - b.seconds || a.name.localeCompare(b.name)); }
    get summaryTotal() { return this.current ? meetingSeconds(this.current, this.now) : 0; }
    get summaryAverage() { const speakers = this.summarySpeakers; return speakers.length ? Math.round(speakers.reduce((sum, s) => sum + s.seconds, 0) / speakers.length) : 0; }
    durationLabel(seconds: number) { const s = Math.max(0, Math.floor(seconds)); return `${Math.floor(s / 60)}m ${s % 60}s`; }
    meetingDate(n: number) { const d = new Date(n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; }
    async addTopic() {
        const text = this.topicText.trim();
        if (!text || text.length > 500)
            return;
        const s = this.live?.queue.find(x => x.id === this.topicSpeaker);
        await this.send('topic', { kind: this.topicKind, text, speaker: s?.name || '', speakerId: s?.id || '', people: this.topicPeople.trim() });
    }
    // Flag state is derived from shared events, not a local toggle. Detailed legacy topics remain intact.
    speakerTopics(s: Member, kind: 'help' | 'followup') { return (this.current?.topics || []).filter(t => !t.done && (t.speakerId ? t.speakerId === s.id : !!t.speaker && t.speaker === s.name) && (kind === 'help' ? t.kind === 'help' || t.kind === 'blocker' : t.kind === 'followup')); }
    hasFlag(s: Member, kind: 'help' | 'followup') { return this.speakerTopics(s, kind).length > 0; }
    flagLabel(s: Member, kind: 'help' | 'followup') { const title = kind === 'help' ? this.tr('Behöver hjälp', 'Needs help') : this.tr('Uppföljning', 'Follow-up'); return title + ': ' + s.name; }
    async quickFlag(kind: 'help' | 'followup') {
        const s = this.speaker;
        if (!s || !this.actionable || this.tab !== 'meeting' || !this.live)
            return;
        const items = this.speakerTopics(s, kind);
        const quick = items.find(t => t.quick && t.kind === kind);
        if (quick) {
            await this.send('resolve', { id: quick.id, done: true });
            return;
        }
        if (items.length) {
            this.topicsExpanded = true;
            return;
        }
        await this.send('topic', { kind, text: kind === 'help' ? this.tr('Behöver hjälp', 'Needs help') : this.tr('Uppföljning efter mötet', 'Follow-up after meeting'), speaker: s.name, speakerId: s.id, people: '', quick: true });
    }
    quickHelp() { return this.quickFlag('help'); }
    get promptIndex() { const key = (this.current?.id || '') + ':' + (this.speaker?.id || ''); return this.promptKey === key ? this.promptChoice : 0; }
    choosePrompt(i: number) {
        if (!this.current || i < 0 || i >= this.current.snapshot.prompts.length)
            return;
        this.promptKey = this.current.id + ':' + (this.speaker?.id || '');
        this.promptChoice = i;
    }
    reshuffle() {
        if (this.canControl && this.live?.snapshot.rules.reorder)
            void this.send('reorder', { ids: shuffle(this.remaining.map(x => x.id)) });
    }
    meetingDuration(m: Meeting) { return fmt(meetingSeconds(m, this.now)); }
    move(id: string, target: string) {
        if (!this.canControl || !this.live?.snapshot.rules.reorder || id === target)
            return;
        const ids = this.remaining.map(x => x.id);
        const a = ids.indexOf(id), b = ids.indexOf(target);
        if (a < 0 || b < 0)
            return;
        ids.splice(a, 1);
        ids.splice(b, 0, id);
        void this.send('reorder', { ids });
    }
    moveStep(id: string, d: number) {
        const ids = this.remaining.map(x => x.id);
        const i = ids.indexOf(id);
        if (ids[i + d])
            this.move(id, ids[i + d]);
    }
    addGuest() {
        const n = this.newGuest.trim();
        if (n)
            void this.send('add', { member: { id: this.uid(), name: n } });
    }
    private hasSettingsDraft(team: string, profile: string): boolean { return !!this.draft && this.draftProfile?.key===profile && this.draftTeam?.key===team; }
    openSettings() {
        if (!this.profile || !this.team || this.profile.scope!==this.team.key || !this.canManage(this.profile) || !this.connected || this.loading)
            return;
        if (this.busy || this.settingsLocked) {
            if (this.settingsLocked)
                this.error = this.tr('Avsluta mötet innan du öppnar inställningar.', 'Finish the meeting before opening settings.');
            return;
        }
        this.avatarError = ''; this.dismissedToasts.delete('avatarError');
        this.closeTeamPicker();
        if (this.tab === 'settings' && this.draftDirty)
            return;
        this.resetPanels();
        this.showCreate = false;
        this.tab = 'settings';
        this.draftProfile = this.profile ? clone(this.profile) : undefined;
        this.draftTeam = this.team ? clone(this.team) : undefined;
        this.draft = this.profile ? clone(this.profile.payload) : null;
        if(this.draft?.customPrompts!==null && this.draft) this.draft.template='';
        this.draftPrompts = this.prompts.join('\n');
        this.draftLinkedMembers = clone(this.members.filter(x => !!x.login));
        this.draftMembers = this.members.filter(x => !x.login).map(x => x.name).join('\n');
        this.draftName = this.profile?.name || '';
        this.draftDescription = String(this.team?.payload.description || '');
        this.draftTeamAvatar = validAvatar(this.team?.payload.avatar) ? this.team!.payload.avatar : '';
        this.teamAvatarRequest++;
        this.teamAvatarBusy = false;
        this.teamAvatarError = ''; this.dismissedToasts.delete('teamAvatarError');
        void this.refreshJoins();
    }
    changeTemplate(key: string) {
        if (!this.draft || this.draft.customPrompts!==null) return;
        this.draft.template = key;
        this.draftPrompts = this.promptsFor(key);
    }
    setCustomQuestions(enabled: boolean) {
        if(!this.draft || enabled===(this.draft.customPrompts!==null)) return;
        if(enabled){
            this.draftPrompts=this.promptsFor(this.draft.template);
            this.draft.customPrompts=this.lines(this.draftPrompts);
            this.draft.template='';
        } else {
            const available=this.selectableMeetingTemplates;
            this.draft.template=(available.find(t=>t.key==='STANDARD')||available[0])?.key||'';
            this.draft.customPrompts=null;
            this.draftPrompts=this.promptsFor(this.draft.template);
        }
    }
    promptsFor(key: string) { return (this.availableTemplates.find(t => t.key === key)?.payload.prompts || []).join('\n'); }
    lines(v: string) { return v.split(/\r?\n/).map(x => x.trim()).filter(Boolean); }
    /** The native Edit label grants CHANGE on a narrow scalar allowlist only.
     * Do not stage a new revision or rewrite membership/ACL fields for these edits.
     * Helix checks field-level Change permissions in the authenticated session. */
    private async saveEditableSettingsRow(record: string, old: Row, expected: Row, fields: [number,any][]) {
        if (!fields.length) return;
        const allowed = old.category==='TEAM' ? [N.description,N.avatar] : old.category==='PROFILE' ? [F.name,N.template,N.custom,N.customQuestions,N.random,N.reorder] : [];
        if (fields.some(([id])=>!allowed.includes(id)) || new Set(fields.map(([id])=>id)).size!==fields.length)
            throw Error('Unsupported settings fields');
        const actor=this.actor, generation=this.generation;
        const session=()=>{if(this.dead||this.actor!==actor||this.readLogin()!==actor||generation!==this.generation)throw Error('Session changed');};
        session();
        if(!this.sameRow(await this.readCurrentRow(record,old),old))throw Error('Configuration changed; reopen settings');
        const instance=await firstValueFrom(this.records.get(record,old.id).pipe(timeout(30000),takeUntil(this.destroyed$)));
        session();
        for(const [id,value] of [[F.id,old.id],[F.key,old.key],[F.version,old.version],[N.rev,old.nativeRevision||'']] as [number,string|number][]) {
            const provided=val(instance,id);
            if(provided!=null&&provided!==''&&String(provided)!==String(value))throw Error('Configuration changed; record handle differs');
        }
        for(const [id,value] of fields)instance.setFieldValue(id,value);
        try {
            await firstValueFrom(this.records.save(instance).pipe(timeout(30000),takeUntil(this.destroyed$)));
        } catch(e) {
            console.warn('[HS] Settings diagnostic',{phase:'native-scalar-save',kind:old.category,fields:fields.map(([id])=>id),status:(e as any)?.status??(e as any)?.statusCode??null});
            // No automatic retry: SDK transport errors do not establish whether a write committed.
            throw Error(this.tr('Inställningarna kunde inte sparas eller kvitteras av Helix. Ladda om och kontrollera ändringen innan du försöker igen.','Settings could not be saved or confirmed by Helix. Reload and verify the change before retrying.'));
        }
        session();
        if(!this.sameRow(await this.readCurrentRow(record,old),expected))
            throw Error(this.tr('Inställningarna sparades men kunde inte verifieras. Ladda om och kontrollera värdena innan du försöker igen.','Settings were saved but could not be verified. Reload and check values before retrying.'));
    }
    /** Only independent settings fields; never write a roster, ACL, or revision here. */
    private memberSettingsChanges(team: Row, old: Row, teamPayload: any, profilePayload: Profile, name: string) {
        const expectedTeam={...team,payload:{...team.payload,description:teamPayload.description,avatar:teamPayload.avatar}};
        const after=profilePayload.customPrompts;
        validateProfile(profilePayload);
        const template=after!==null?'':profilePayload.template;
        if(after===null && (old.payload.template!==template||old.payload.customPrompts!==null) && !this.templates.some(t=>t.enabled==='Y'&&t.key===template))
            throw Error(this.tr('Välj en befintlig frågemall för ett möte utan egna frågor.','Select an existing question template for a meeting without custom questions.'));
        if(after!==null&&after.some(q=>q!==q.trim()||/[\u0000-\u001f\u007f]/.test(q)))throw Error('Enter 1–15 questions, max 250 characters each');
        const expectedProfile={...old,name,payload:{...old.payload,template,customPrompts:after,random:profilePayload.random,reorder:profilePayload.reorder}};
        if(!sameNative('TEAM',expectedTeam.payload,teamPayload)||!sameNative('PROFILE',expectedProfile.payload,profilePayload))
            throw Error(this.tr('Inställningarna för medlemslistor kräver administratör i denna version. Inga ändringar sparades.','Roster settings require an administrator in this version. No changes were saved.'));
        const teamFields: [number,any][]=[];
        const profileFields: [number,any][]=[];
        if(String(team.payload.description||'')!==String(teamPayload.description||''))teamFields.push([N.description,teamPayload.description]);
        if(String(team.payload.avatar||'')!==String(teamPayload.avatar||''))teamFields.push([N.avatar,teamPayload.avatar]);
        if(old.name!==name)profileFields.push([F.name,name]);
        const before=old.payload.customPrompts;
        if((before!==null)!==(after!==null) || stableValue(before)!==stableValue(after) || old.payload.template!==template){
            // Always publish the mode and list together when changing question source.
            profileFields.push([N.template,template||null],[N.custom,after!==null?1:0],[N.customQuestions,after!==null?after.join('\n'):null]);
        }
        if(old.payload.random!==profilePayload.random)profileFields.push([N.random,profilePayload.random?1:0]);
        if(old.payload.reorder!==profilePayload.reorder)profileFields.push([N.reorder,profilePayload.reorder?1:0]);
        return {expectedTeam,expectedProfile,teamFields,profileFields};
    }
    async saveSettings() {
        if (this.teamAvatarBusy || !this.draft || !this.profile || !this.team || !this.actionable || this.settingsLocked)
            return;
        const old = this.draftProfile, team = this.draftTeam;
        if (!old || !team || old.key !== this.profileKey || team.key !== this.teamKey) {
            this.fail(new Error('Settings selection changed; reopen settings'));
            return;
        }
        let settingsPhase='validate';
        try {
            const p = clone(this.draft);
            if (p.customPrompts !== null) {
                p.customPrompts = this.lines(this.draftPrompts);
                p.template='';
            }
            validateProfile(p);
            const names = this.lines(this.draftMembers);
            const members: Member[] = [...clone(this.draftLinkedMembers), ...names.map(n => clone(this.profileMembers(old,team).find(m => m.name === n && !m.login) || { name: n, id: this.uid() }))];
            if (p.inactiveMemberIds)
                p.inactiveMemberIds = p.inactiveMemberIds.filter(id => members.some(m => m.id === id));
            const order = new Map(this.profileMembers(old,team).map((m, i) => [m.id, i]));
            members.sort((a, b) => (order.get(a.id) ?? 1000) - (order.get(b.id) ?? 1000));
            // A team may have an empty roster; a meeting may not.
            if(members.length) validateMembers(members);
            if (!this.draftName.trim())
                throw Error('Name is required');
            if (new Set(names).size !== names.length)
                throw Error('Use unique display names in a team');
            this.busy = true;
            this.generation++;
            this.error = '';
            this.cdr.markForCheck();
            settingsPhase='membership';
            if (!await this.teamEnabled(team, true))
                throw Error('Team has been removed or access changed');
            await this.ensureTeamHasMember(team,old.key,members);
            if (this.draftTeamAvatar && !validAvatar(this.draftTeamAvatar))
                throw Error(this.tr('Ogiltig teamavatar.', 'Invalid team avatar.'));
            if(old.payload.members!==undefined || stableValue(members)!==stableValue(this.profileMembers(old,team))) p.members=members;
            const teamPayload = { ...team.payload, description: this.draftDescription.trim().slice(0, 500), avatar: this.draftTeamAvatar };
            const teamChanged=!sameNative('TEAM',teamPayload,team.payload);
            const name=this.draftName.trim().slice(0,150);
            const profileChanged=name!==old.name||!sameNative('PROFILE',p,old.payload);
            settingsPhase='active-meeting-check';
            const profiles=teamChanged?(await this.page(this.cfg.profileRecord,scopeQuery(team.key),Number.POSITIVE_INFINITY,true)).filter(x=>x.scope===team.key&&x.enabled==='Y'):[old];
            // Configuration edits do not rewrite the active meeting snapshot. Roster
            // changes can revoke active participants' RLS, so preserve the roster until end.
            const activeProfiles: Row[]=[];
            for(const profile of profiles) if((await this.eventList(profile.key,true)).some(m=>m.ended===null)) activeProfiles.push(profile);
            if(activeProfiles.length) {
                if(!this.adminActiveSettings) throw Error(this.tr('Avsluta alla pågående möten i teamet innan du sparar inställningar.','Finish all active meetings in the team before saving settings.'));
                await this.refreshAdministrator(true);
                if(!this.adminActiveSettings) throw Error('Administrator required');
                const priorRoster=this.profileMembers(old,team);
                const rosterChanged=stableValue(members)!==stableValue(priorRoster);
                if(activeProfiles.some(x=>x.key===old.key)&&rosterChanged)
                    throw Error(this.tr('Avsluta det pågående mötet innan du ändrar dess medlemslista.','Finish the active meeting before changing its roster.'));
            }
            settingsPhase='read-current';
            const [freshTeam,freshProfile]=await Promise.all([this.readCurrentRow(this.cfg.teamRecord,team),this.readCurrentRow(this.cfg.profileRecord,old)]);
            if(!this.sameRow(freshTeam,team)||!this.sameRow(freshProfile,old)) throw Error('Configuration changed; reopen settings');
            // Save shared team information first, then the meeting configuration.
            // Separate native writes are not transactional; report partial success.
            if(this.nativeMeetingWorkflow)await this.refreshAdministrator(true);
            settingsPhase='settings-plan';
            const scalarOnly=sameNative('PROFILE',{...old.payload,template:p.template,customPrompts:p.customPrompts,random:p.random,reorder:p.reorder},p);
            const ordinaryRosterChange=this.nativeMeetingWorkflow&&!this.isAdministrator&&!scalarOnly&&!!this.directProcess;
            // Scalar fields still use the ordinary native Change permission. Roster
            // revision publication is separate; never send protected ACL fields.
            const scalarProfile=ordinaryRosterChange?{...p,members:old.payload.members,inactiveMemberIds:old.payload.inactiveMemberIds}:p;
            const memberEdit=this.nativeMeetingWorkflow&&(!this.isAdministrator||scalarOnly) ? this.memberSettingsChanges(team,old,teamPayload,scalarProfile,name) : undefined;
            let profileSaved=false;
            try {
                if(memberEdit) {
                    if(memberEdit.teamFields.length) {
                        settingsPhase='team-scalar-save';await this.saveEditableSettingsRow(this.cfg.teamRecord,team,memberEdit.expectedTeam,memberEdit.teamFields);profileSaved=true;
                    }
                    if(memberEdit.profileFields.length){settingsPhase='profile-scalar-save';await this.saveEditableSettingsRow(this.cfg.profileRecord,old,memberEdit.expectedProfile,memberEdit.profileFields);profileSaved=true;}
                    if(ordinaryRosterChange){settingsPhase='native-roster-command';await this.publishConfiguration('replace-roster',team,old,'',{members,inactive:p.inactiveMemberIds??null});}
                } else {
                    if(teamChanged) { settingsPhase='team-revision-save';await this.saveRow(this.cfg.teamRecord,team.key,team.name,'TEAM','GLOBAL',teamPayload,team);profileSaved=true; }
                    if(profileChanged){settingsPhase='profile-revision-save';await this.saveRow(this.cfg.profileRecord,old.key,name,'PROFILE',team.key,p,old);}
                }
            } catch(e) {
                if(profileSaved) {this.draft=null;this.tab='meeting';throw Error(this.tr('En del av inställningarna sparades, men resterande ändringar kunde inte verifieras. Öppna inställningarna igen.','Some settings were saved, but the remaining changes could not be verified. Reopen settings.'));}
                throw e;
            }
            if(teamChanged) this.teams=this.teams.map(t=>t.key===team.key?{...t,payload:teamPayload}:t);
            this.tab='home';this.homeTab='own';this.draft=null;this.meetings=[];this.historyId='';this.overviewChoice=null;this.resetPanels();
        }
        catch (e) {
            console.warn('[HS] Settings diagnostic',{phase:settingsPhase,status:(e as any)?.status??(e as any)?.statusCode??null});
            this.fail(e);
        }
        finally {
            this.busy = false;
            await this.reload();
        }
    }
    /** Retire a native header without publishing a new roster revision. Existing
     * native reconciliation and directory rules own the related writes. */
    private async retireNativeSettingsRow(record:string,old:Row) {
        await this.refreshAdministrator(true);
        if(!this.isAdministrator&&this.nativeMeetingWorkflow&&this.directProcess){
            const team=old.category==='TEAM'?old:this.teamFor(old), profile=old.category==='PROFILE'?old:this.profile;
            if(!team||!profile)throw Error('Membership changed');
            await this.publishConfiguration(old.category==='TEAM'?'retire-team':'retire-profile',team,profile);
            return;
        }
        const actor=this.actor,generation=this.generation;
        const sameSession=()=>{if(this.dead||this.actor!==actor||this.readLogin()!==actor||this.generation!==generation)throw Error('Session changed');};
        sameSession();if(!this.sameRow(await this.readCurrentRow(record,old),old))throw Error('Configuration changed; reopen settings');
        const instance=await firstValueFrom(this.records.get(record,old.id).pipe(timeout(30000),takeUntil(this.destroyed$)));
        sameSession();for(const [id,value] of [[F.id,old.id],[F.key,old.key],[F.version,old.version],[N.rev,old.nativeRevision||'']] as [number,string|number][]) {
            const provided=val(instance,id);if(provided!=null&&provided!==''&&String(provided)!==String(value))throw Error('Configuration changed; record handle differs');
        }
        instance.setFieldValue(F.enabled,'N');
        try{await firstValueFrom(this.records.save(instance).pipe(timeout(30000),takeUntil(this.destroyed$)));}
        catch(e){const status=(e as any)?.status??(e as any)?.statusCode??null;console.warn('[HS] Retirement diagnostic',{phase:'native-save',kind:old.category,field:F.enabled,status});if(status===403)throw Error(this.tr('Helix nekade borttagningen (HTTP 403). Ladda om och kontrollera status innan du försöker igen.','Helix denied removal (HTTP 403). Reload and verify status before retrying.'));throw Error(this.tr('Borttagningen kunde inte kvitteras. Ladda om och kontrollera innan du försöker igen.','Removal could not be confirmed. Reload and verify before retrying.'));}
        sameSession();const saved=await this.rawPages(record,scopeQuery(old.key).replace(String(F.scope),String(F.key)),2,true,[F.id,F.key,F.enabled,F.category,F.scope]);
        if((this.isAdministrator&&!saved.length)||saved.length>1||saved.some(r=>String(val(r,F.id))!==old.id||String(val(r,F.key))!==old.key||String(val(r,F.category))!==old.category||String(val(r,F.scope))!==old.scope||String(val(r,F.enabled))!=='N'))throw Error(this.tr('Borttagningen kunde inte verifieras. Ladda om innan du försöker igen.','Removal could not be verified. Reload before retrying.'));
        const target=`('${F.category}' = "${old.category}" AND ${scopeQuery(old.key).replace(String(F.scope),String(F.key))})`;
        const q=old.category==='TEAM'?`(${target} OR ('${F.category}' = "PROFILE" AND ${scopeQuery(old.key)}))`:target;
        const directoryFields=[F.id,F.key,F.category,F.scope,F.enabled];
        if((await this.rawPages(this.nativeRecord('Directory'),`(${q} AND '${F.enabled}' = "Y")`,Number.POSITIVE_INFINITY,true,directoryFields,1)).length)throw Error(this.tr('Teamkatalogen kunde inte verifieras. Ladda om innan du försöker igen.','Directory could not be verified. Reload before retrying.'));
    }
    async deleteTeam(confirmed = false) {
        const team = this.team;
        if (!team || !this.profile || !this.canManage(this.profile) || !this.actionable || this.tab !== 'settings' || this.draftDirty)
            return;
        if (!confirmed) {
            this.showDialog({ title: this.tr('Ta bort team', 'Remove team'), message: team.name + ' · ' + this.tr('Teamet och dess standups försvinner ur appen. Historiken behålls i databasen.', 'The team and its standups disappear from the app. History remains in the database.'), accept: () => {
                    if (this.teamKey === team.key)
                        void this.deleteTeam(true);
                } });
            return;
        }
        this.busy = true;
        this.generation++;
        this.error = '';
        this.cdr.markForCheck();
        let removed = false;
        try {
            if (!await this.teamEnabled(team, true))
                throw Error('Team has been removed or access changed');
            const profiles = (await this.page(this.cfg.profileRecord, scopeQuery(team.key),Number.POSITIVE_INFINITY,true)).filter(p => p.enabled === 'Y' && p.scope === team.key);
            
            for (const p of profiles) {
                if ((await this.eventList(p.key, true)).some(m => m.ended === null))
                    throw Error(this.tr('Avsluta alla pågående standups innan teamet tas bort.', 'Finish all active standups before removing the team.'));
            }
            if(this.nativeMeetingWorkflow)await this.retireNativeSettingsRow(this.cfg.teamRecord,team);else await this.saveRow(this.cfg.teamRecord, team.key, team.name, team.category, team.scope, team.payload, team, 'N');
            removed = true;
            this.clearEventCache();
            this.draft = null;
            this.draftTeam = undefined;
            this.draftProfile = undefined;
            this.teamKey = '';
            this.profileKey = '';
            this.historyId = '';
            this.meetings = [];
            // A removed team must never implicitly open another team's meeting.
            this.homeTab = 'own';
            this.tab = 'home';
            this.clearHistoryReports();
            this.statsMeetings = [];
            this.excluded.clear();
            for (const profile of profiles) this.overviewStatus.delete(profile.key);
            this.resetPanels();
            this.closeTeamPicker();
        }
        catch (e) {
            this.fail(e);
        }
        finally {
            this.busy = false;
            if (removed) {
                await this.reload();
            }
            this.cdr.markForCheck();
        }
    }
    /** The native bootstrap Rules derive every protected field in Current User context.
     * Only the initial creator can create the deterministic roster and profile.
     * Never automatically retry a partial creation or write any ACL field from the browser. */
    private async createNativeTeamBootstrap(key:string,name:string,description:string,actor:string) {
        const marker='Native team bootstrap',profile=key+'-DAILY';
        const base: [number,any][]=[[2,actor],[8,marker]];
        let step='team';
        const check=()=>{if(this.dead||this.actor!==actor||this.readLogin()!==actor)throw Error('Session changed');};
        try {
            check();await this.nativeCreate(this.cfg.teamRecord,[...base,[F.key,key],[F.name,name],[N.description,description.trim().slice(0,500)]]);
            step='initial member';check();await this.nativeCreate(this.nativeRecord('Team Member'),[...base,[F.scope,key]]);
            step='initial profile';check();await this.nativeCreate(this.cfg.profileRecord,[...base,[F.scope,key],[F.name,this.tr('Daglig standup','Daily standup')]]);
            step='private readback';check();const scoped=await this.readPrivateScopes([key]);const snapshot=this.validPrivateSnapshot(scoped.t,scoped.p,true);
            const team=snapshot.teams.find(t=>t.key===key),p=snapshot.profiles.find(t=>t.key===profile&&t.scope===key);
            if(!team||!p||this.profileMembers(p,team).length!==1||this.profileMembers(p,team)[0].login!==actor)throw Error('Initial team not visible to creator');
            // Publish the exact server-validated public projections only after private readback.
            step='team directory';check();await this.nativeCreate(this.nativeRecord('Directory'),[...base,[F.key,key]]);
            step='profile directory';check();await this.nativeCreate(this.nativeRecord('Directory'),[...base,[F.key,profile]]);
            step='directory readback';check();const rows=await this.rawPages(this.nativeRecord('Directory'),`('536870913' = "${key}" OR '536870913' = "${profile}")`,2,true,[F.id,F.key,F.category,F.scope,F.enabled]);
            if(rows.length!==2||!rows.some(r=>String(val(r,F.key))===key&&String(val(r,F.category))==='TEAM'&&String(val(r,F.scope))==='GLOBAL'&&String(val(r,F.enabled))==='Y')||!rows.some(r=>String(val(r,F.key))===profile&&String(val(r,F.category))==='PROFILE'&&String(val(r,F.scope))===key&&String(val(r,F.enabled))==='Y'))throw Error('Directory readback incomplete');
            return profile;
        } catch(e) {
            console.warn('[HS] Team bootstrap diagnostic',{step,key,status:(e as any)?.status??null,type:e instanceof Error?e.name:'HTTP'});
            throw Error(this.tr('Teamet kunde inte skapas fullständigt. Försök inte skapa om det innan resultatet har kontrollerats.','Team creation could not be verified. Do not retry until the result has been checked.'));
        }
    }
    async createTeam(name: string, description = "") {
        name = name.trim();
        if (!this.actionable || this.draftDirty || !name)
            return;
        if (name.length > 150 || this.teams.some(t => t.name.toLocaleLowerCase() === name.toLocaleLowerCase())) {
            this.fail(new Error(this.tr('Ange ett unikt teamnamn (max 150 tecken).', 'Enter a unique team name (max 150 characters).')));
            return;
        }
        const key = this.pagedPrivateOverview ? 'HSBOOT-'+this.uid().replace(/[^a-z0-9]/gi,'').toLowerCase() : this.uid(), profile = this.pagedPrivateOverview ? key+'-DAILY' : this.uid();
        const actor = this.actor;
        let teamCreated = false, created = false;
        this.busy = true;
        this.generation++;
        this.error = '';
        this.cdr.markForCheck();
        try {
            if(this.pagedPrivateOverview){
                // The server also validates the name against the public catalog;
                // do not scan all private teams just to create a new team.
                if(!/^[^"\\\u0000-\u001f]{1,150}$/u.test(name))throw Error(this.tr('Ange ett teamnamn utan citattecken, omvänt snedstreck eller kontrolltecken.','Team name contains invalid characters.'));
                await this.createNativeTeamBootstrap(key,name,description,actor);
                this.teamKey=key;this.profileKey=profile;this.tab='meeting';this.draft=null;this.historyId='';this.meetings=[];this.excluded.clear();this.resetPanels();this.closeTeamPicker();this.newName='';created=true;
                return;
            }
            const fullName = await this.creatorName(actor);
            if (this.dead || this.readLogin() !== actor)
                throw Error('Session changed');
            const firstMember={id:this.uid(),name:fullName,login:actor};
            await this.saveRow(this.cfg.teamRecord, key, name, 'TEAM', 'GLOBAL', { members: [], description: description.trim().slice(0, 500) });
            teamCreated = true;
            this.teamKey = key;
            this.profileKey = '';
            this.tab = 'meeting';
            this.draft = null;
            this.historyId = '';
            this.meetings = [];
            this.excluded.clear();
            this.resetPanels();
            this.closeTeamPicker();
            await this.saveRow(this.cfg.profileRecord, profile, this.tr('Daglig standup', 'Daily standup'), 'PROFILE', key, { template: 'STANDARD', customPrompts: null, timer: 'up', limit: 120, warning: 90, random: true, reorder: true,members:[firstMember] });
            this.profileKey = profile;
            created = true;
            this.newName = '';
        }
        catch (e) {
            this.fail(e);
        }
        finally {
            this.busy = false;
            if (created) {
                this.closePopup();
                await this.reload(this.pagedPrivateOverview?{team:key,profile}:undefined);
                if (this.connected) {
                    await this.rememberSelection();
                    this.openSettings();
                }
            }
            else if (teamCreated) {
                const reason = this.error;
                this.closePopup();
                this.tab = 'home';
                await this.reload();
                this.fail(new Error('Team created but initial standup could not be created: ' + reason));
            }
            else
                this.cdr.markForCheck();
        }
    }
    async create(kind: 'team' | 'profile') {
        if(kind==='team'){await this.createTeam(this.newName);return;}
        if(kind!=='profile'||!this.newName.trim()||!this.actionable||this.draftDirty||!this.team)return;
        const name=this.newName.trim().slice(0,150), scope=this.team.key;let key:string=this.uid();
        let created=false;
        try {
            this.busy=true;this.generation++;this.cdr.markForCheck();
            if(!this.team||this.team.key!==scope||!await this.teamEnabled(this.team,true))throw Error('Team has been removed or access changed');
            if(this.nativeMeetingWorkflow&&!this.isAdministrator){
                if(!this.profile)throw Error('Meeting unavailable');
                key=await this.publishConfiguration('create-profile',this.team,this.profile,name);
            }else {
            const payload={template:'STANDARD',customPrompts:null,timer:'up',limit:120,warning:90,random:true,reorder:true,members:[{id:this.uid(),login:this.actor,name:await this.creatorName(this.actor)}]};
                await this.saveRow(this.cfg.profileRecord,key,name,'PROFILE',scope,payload);
            }
            this.newName='';this.profileKey=key;this.draft=null;this.showCreate=false;created=true;
        }catch(e){this.fail(e);}
        finally{
            this.busy=false;
            if(created){
                if(this.popup==='create-meeting')this.closePopup();
                await this.reload({team:scope,profile:key});
                if(this.connected&&this.profileKey===key){await this.rememberSelection();this.openSettings();}
            }
            this.cdr.markForCheck();
        }
    }
}
