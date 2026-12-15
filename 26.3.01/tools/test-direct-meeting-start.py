#!/usr/bin/env python3
"""One real native direct-start acceptance in a disposable sandbox.
Polls for one synthetic meeting started by the separate native process test view, then
checks the persisted header, participant/question counts, direct native reads and
server readback. No retries, automatic repair, deletion or privilege changes.
This does not test the browser, end/next actions or cross-record rollback.
"""
import argparse, json, os, re, runpy, sys, time
from pathlib import Path
from urllib.parse import quote

HERE=Path(__file__).resolve().parent
ACCESS='/api/com.hlx.standup/server-access'
MEETING=536871019; PROFILE=536871017; SCOPE=536870916; KEY=536870913
STATUS=536871044; PARTICIPANTS=536871001; QUESTIONS=536871003


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
    p.add_argument('--admin',default='dice');p.add_argument('--member',default='test_user');p.add_argument('--other',default='test_user2')
    p.add_argument('--profile',choices=('NOVA-DAILY','ATLAS-DAILY'),default='NOVA-DAILY')
    p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--timeout',type=int,default=120);p.add_argument('--meeting-key',help='Exact HSQA key shown by the diagnostic view');a=p.parse_args()
    if not a.confirm_sandbox or len({a.admin.casefold(),a.member.casefold(),a.other.casefold()})!=3:
        p.error('Confirm a disposable sandbox and use three distinct accounts')
    if a.meeting_key is not None and not re.fullmatch(r'HSQA-[a-f0-9]{32}',a.meeting_key):p.error('Invalid HSQA meeting key')
    T=runpy.run_path(str(HERE/'test-hlx-standup-access.py'))
    Client=runpy.run_path(str(HERE/'rls-admin.py'))['Client']
    c=Client(a.url)
    try:
        sessions={}
        for name in (a.admin,a.member,a.other):
            sessions[name]=c.login(name)
            ctx=c.get(ACCESS+'/context',sessions[name]);admin=name==a.admin
            if ctx.get('nativeAdmin') is not admin or ctx.get('release')!='0.10.60' or ctx.get('nativeLogin')!=name or ctx.get('identityResolved') is not True:raise RuntimeError('Unexpected role or release')
            print('Context:',name,'release=0.10.60 administrator='+str(admin),flush=True)
        s=T['Suite'](c,sessions,a.admin)
        membership=c.get(ACCESS+'/membership/'+a.profile,sessions[a.member]);other=c.get(ACCESS+'/membership/'+a.profile,sessions[a.other])
        expected_other=a.profile=='NOVA-DAILY'
        if membership.get('member') is not True or other.get('member') is not expected_other:raise RuntimeError('Unexpected seed membership; no writes')
        if not 1<=a.timeout<=600:raise RuntimeError('Timeout must be between 1 and 600 seconds')
        # Read-only: never submit or restart a meeting. Observe the one synthetic
        # candidate created by the native view action, including a failed one.
        deadline=time.monotonic()+a.timeout;row=None;last=None
        value=T['value'];rid=T['rid'];fields=','.join(map(str,[379,2,KEY,STATUS,PARTICIPANTS,QUESTIONS,PROFILE,MEETING]))
        print('Waiting for direct process candidate:',a.profile,flush=True)
        while True:
            code,rows,detail=s.page(a.admin,'Direct Meeting',T['qual'](SCOPE,a.profile),fields)
            if code!=200 or rows is None or len(rows)>1:raise RuntimeError('Header lookup failed: '+detail)
            if rows:
                row=rows[0];key=value(row,MEETING);status=value(row,STATUS)
                if not isinstance(key,str) or not re.fullmatch(r'HSQA-[a-f0-9]{32}',key) or (a.meeting_key is not None and key!=a.meeting_key) or value(row,2)!=a.member or value(row,PROFILE)!=a.profile:
                    raise RuntimeError('Existing candidate does not match expected sandbox identity')
                if status!=last:print('Header:',rid(row),'status',status,'meeting',key,flush=True);last=status
                if status=='Running':break
            if time.monotonic()>=deadline:break
            time.sleep(2)
        if row is None:
            s.check('Exactly one persisted process header',False,'Timed out; inspect launch result and Manage Processes');return 1
        scope=value(row,KEY);status=value(row,STATUS)
        s.check('Process created ordinary-owned header',True)
        if not isinstance(scope,str) or not scope.startswith('DM-'):raise RuntimeError('Unexpected native header key')
        s.check('Header status Running',status=='Running')
        if status=='Preparing':print('Header persisted but not published before timeout. Inspect process/application logs for HS_DIRECT_START; no retry.',flush=True)
        s.reads(a.member,'Direct Meeting',rid(row),True,'Initiator header')
        s.reads(a.other,'Direct Meeting',rid(row),expected_other,'Second ordinary account header')
        for kind,count in [('Direct Participant',PARTICIPANTS),('Direct Question',QUESTIONS)]:
            code,children,detail=s.page(a.admin,kind,T['qual'](SCOPE,scope))
            n=value(row,count);expected=int(n) if n is not None and str(n).isdigit() else -1
            s.check(kind+' count',code==200 and children is not None and len(children)==expected and expected>0,detail+'; expected '+str(expected))
            for child in children or []:
                s.reads(a.member,kind,rid(child),True,'Initiator '+kind)
                s.reads(a.other,kind,rid(child),expected_other,'Second account '+kind)
        endpoint=ACCESS+'/direct-meeting-state/'+quote(a.profile,safe='')+'/'+quote(key,safe='')
        for user,expected in [(a.member,True),(a.other,expected_other)]:
            code,body=c.call(endpoint,sessions[user]);obj=json.loads(body) if code==200 else {}
            ok=(code==200 and obj.get('persisted') is True and obj.get('eventReplay') is False and obj.get('status')=='Running' and obj.get('meeting')==key) if expected else code==404
            s.check('Read persisted direct snapshot '+user,ok,'HTTP '+str(code)+(' (incomplete or inconsistent snapshot)' if code==409 else ' (native read failure; inspect HS_DIRECT_START logs)' if code==503 else ''))
        passed=all(x['status']=='PASS' for x in s.results)
        print('Direct start acceptance:', 'PASS' if passed else 'FAIL',flush=True)
        return 0 if passed else 1
    finally:
        c.close();print('Candidate records retained for inspection. No retry or automatic deletion.',flush=True)

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('Test stopped:',type(e).__name__,str(e) if isinstance(e,RuntimeError) else '',file=sys.stderr);sys.exit(1)
