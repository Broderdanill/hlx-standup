#!/usr/bin/env python3
"""Read-only inspection of a normal meeting created by the 0.10.67 UI.
After start, next, previous, end: inspect persisted events and
children, command ownership/revisions, and RLS via native direct ID and DataPage.
Does not start, retry, delete, or repair meetings. UI behavior is checked manually.
"""
import argparse, os, re, runpy, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ACCESS='/api/com.hlx.standup/server-access'
ID=379; DISPLAY=1; BY=2; KEY=536870913; CAT=536870915; SCOPE=536870916; ENABLED=536870919; REV=536871000
C1=536871001; C2=536871002; C3=536871003; TEAM=536871016; PROFILE=536871017; MEETING=536871019; ACTOR=536871020; TYPE=536871021; BASE=536871022; POS=536871040

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
    p.add_argument('--admin',default='dice');p.add_argument('--member',default='test_user');p.add_argument('--other',default='test_user2')
    p.add_argument('--profile',choices=('ATLAS-DAILY','NOVA-DAILY'),required=True)
    p.add_argument('--meeting-id',help='Exact meeting key if more than one normal meeting was started')
    expected=p.add_mutually_exclusive_group()
    expected.add_argument('--expected-question',action='append',help='Expected custom question text, repeat in display order for each question')
    expected.add_argument('--expected-template',choices=('STANDARD','SHORT','SUPPORT','SPRINT'),help='Verify start snapshot uses this actual seed template and questions')
    p.add_argument('--start-only',action='store_true',help='Check publication and RLS without requiring control actions')
    p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
    if not a.confirm_sandbox or len({a.admin.casefold(),a.member.casefold(),a.other.casefold()})!=3:p.error('Confirm disposable sandbox and three distinct accounts')
    if a.meeting_id and not re.fullmatch(r'[A-Za-z0-9_-]{1,90}',a.meeting_id):p.error('Invalid meeting ID')
    T=runpy.run_path(str(HERE/'test-hlx-standup-access.py'));value,rid,qual=T['value'],T['rid'],T['qual']
    Client=runpy.run_path(str(HERE/'rls-admin.py'))['Client'];c=Client(a.url)
    try:
        sessions={}
        for u in (a.admin,a.member,a.other):
            sessions[u]=c.login(u);ctx=c.get(ACCESS+'/context',sessions[u]);admin=u==a.admin
            if ctx.get('nativeAdmin') is not admin or ctx.get('release')!='0.10.67' or ctx.get('nativeLogin')!=u or ctx.get('identityResolved') is not True:raise RuntimeError('Unexpected role or release')
            print('Context:',u,'release=0.10.67 administrator='+str(admin))
        s=T['Suite'](c,sessions,a.admin);other_allowed=a.profile=='NOVA-DAILY'
        for u,expected in [(a.member,True),(a.other,other_allowed)]:
            if c.get(ACCESS+'/membership/'+a.profile,sessions[u]).get('member') is not expected:raise RuntimeError('Unexpected seed membership')
        def page(kind,q,fields):
            code,rows,detail=s.page(a.admin,kind,q,','.join(map(str,fields)))
            if code!=200 or rows is None or len(rows)>=100:raise RuntimeError(kind+' read failed or ambiguous: '+detail)
            return rows
        events_fields=[ID,DISPLAY,BY,KEY,CAT,SCOPE,ENABLED,REV,C1,C2,C3,TEAM,PROFILE,MEETING,ACTOR,TYPE,BASE,536871004,536871005]
        q=qual(PROFILE,a.profile)+' AND '+qual(TYPE,'start')+' AND '+qual(CAT,'EVENT')
        if a.meeting_id:q+=' AND '+qual(MEETING,a.meeting_id)
        starts=page('Event',q,events_fields)
        # Distinguish the new flow from seed/history events using exact command revision.
        candidates=[]; rejected_owner=0; rejected_revision=0; rejected_command=0
        for row in starts:
            revision=str(value(row,REV) or '')
            if value(row,BY)!=a.member:
                rejected_owner+=1
                owner=value(row,BY)
                print('Excluded start: meeting',value(row,MEETING),'owner',owner if owner in (a.admin,a.member,a.other) else '[another account]')
                continue
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,90}',revision):
                rejected_revision+=1; continue
            cmd=page('Meeting Command',qual(KEY,revision),[ID,KEY,BY,TYPE,PROFILE,MEETING,REV])
            if len(cmd)==1 and value(cmd[0],TYPE)=='start' and value(cmd[0],MEETING)==value(row,MEETING) and value(cmd[0],BY)==a.member:candidates.append(row)
            else:
                rejected_command+=1
                print('Rejected start for selected member:',value(row,MEETING),'matching command rows:',len(cmd))
        if len(candidates)!=1:
            print('Start records:',len(starts),'accepted:',len(candidates),'other owner:',rejected_owner,'invalid revision:',rejected_revision,'command mismatch:',rejected_command)
            for row in candidates:print('Candidate meeting:',value(row,MEETING))
            if not candidates:raise RuntimeError('No qualifying normal start for '+a.member+' in '+a.profile+'; inspect diagnostics. No writes or retry.')
            raise RuntimeError('Multiple qualifying normal starts; rerun with --meeting-id from the candidate list. No writes or retry.')
        meeting=str(value(candidates[0],MEETING));print('Meeting:',meeting)
        events=page('Event',qual(PROFILE,a.profile)+' AND '+qual(MEETING,meeting)+' AND '+qual(CAT,'EVENT'),events_fields)
        events.sort(key=lambda r:str(value(r,DISPLAY) or ''));types=[value(r,TYPE) for r in events]
        print('Persisted event sequence:',', '.join(map(str,types)))
        s.check('Exactly one start',types.count('start')==1 and types[0]=='start')
        s.check('No pause/resume events',not any(x in ('pause','resume') for x in types))
        if a.expected_template:
            s.check('Expected start template',value(events[0],536871004)==a.expected_template)
            import json
            seeds=json.loads((HERE.parent/'app/demo/native-seeds.json').read_text())
            expected_questions=sorted((int(x['536871040']),x['536871041']) for x in seeds['Template Question'] if x['536870916']==a.expected_template)
            qs=page('Meeting Question',qual(SCOPE,str(value(events[0],KEY)))+' AND '+qual(REV,str(value(events[0],REV))),[POS,536871041])
            s.check('Expected persisted meeting questions',sorted((int(value(x,POS)),value(x,536871041)) for x in qs)==expected_questions)
        if a.expected_question:
            if not 1<=len(a.expected_question)<=15 or any(not q.strip() or len(q)>250 or '\n' in q or '\r' in q for q in a.expected_question):raise RuntimeError('Invalid expected custom question set')
            s.check('Custom question mode recorded',value(events[0],536871005) in (1,True,'1') and not value(events[0],536871004))
            qs=page('Meeting Question',qual(SCOPE,str(value(events[0],KEY)))+' AND '+qual(REV,str(value(events[0],REV))),[POS,536871041])
            s.check('Expected persisted custom question text/order',sorted((int(value(x,POS)),value(x,536871041)) for x in qs)==list(enumerate(a.expected_question)))
        if not a.start_only:
            required=['start','next','previous','end'];it=iter(types)
            s.check('Required lifecycle actions in sequence',all(any(v==x for v in it) for x in required));s.check('End is final event',types[-1]=='end')
        revisions=set();keys=set();previous=None
        for row in events:
            key=str(value(row,KEY) or '');revision=str(value(row,REV) or '');actor=value(row,BY);typ=value(row,TYPE);tag='Event '+str(typ)
            s.check(tag+' exact identity',bool(key and revision and key not in keys and revision not in revisions and actor==value(row,ACTOR) and value(row,PROFILE)==a.profile and value(row,SCOPE)==a.profile and value(row,MEETING)==meeting and value(row,ENABLED)=='Y'))
            keys.add(key);revisions.add(revision)
            cmd=page('Meeting Command',qual(KEY,revision),[ID,KEY,BY,TYPE,PROFILE,MEETING,REV,BASE])
            s.check(tag+' exact admitted command',len(cmd)==1 and all(value(cmd[0],f)==value(row,f) for f in (BY,TYPE,PROFILE,MEETING,REV)))
            if previous is not None and typ in ('next','previous','pause','resume','end','reorder','skip','add','absent','return','transfer','takeover'):s.check(tag+' control predecessor',value(row,BASE)==previous)
            if typ not in ('topic','resolve','speakerHelp'):previous=key
            s.reads(a.member,'Event',rid(row),True,tag+' initiator');s.reads(a.other,'Event',rid(row),other_allowed,tag+' second account')
            kinds=[('Meeting Participant',C1),('Meeting Question',C2),('Meeting Inactive Member',C3)] if typ=='start' else [('Meeting Reorder Item',C1)] if typ=='reorder' else []
            for kind,f in kinds:
                children=page(kind,qual(SCOPE,key)+' AND '+qual(REV,revision),[ID,BY,KEY,CAT,SCOPE,ENABLED,REV,PROFILE,MEETING,POS]);count=value(row,f)
                count=int(count) if str(count).isdigit() else -1
                ok=len(children)==count and all(value(r,REV)==revision and value(r,MEETING)==meeting and value(r,PROFILE)==a.profile and value(r,BY)==actor and value(r,CAT)=='NATIVE' and value(r,ENABLED)=='Y' for r in children)
                ok=ok and sorted(str(value(r,POS)) for r in children)==sorted(map(str,range(len(children))))
                if kind in ('Meeting Participant','Meeting Question'):ok=ok and count>0
                s.check(kind+' exact revision/count/positions',ok,f'rows={len(children)} expected={count}')
                for child in children:
                    s.reads(a.member,kind,rid(child),True,kind+' initiator');s.reads(a.other,kind,rid(child),other_allowed,kind+' second account')
        passed=all(x['status']=='PASS' for x in s.results);print('Normal meeting acceptance:', 'PASS' if passed else 'FAIL');return 0 if passed else 1
    finally:c.close();print('Read-only test complete. No application records changed.')
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('Test stopped:',type(e).__name__,str(e) if isinstance(e,RuntimeError) else '',file=sys.stderr);sys.exit(1)
