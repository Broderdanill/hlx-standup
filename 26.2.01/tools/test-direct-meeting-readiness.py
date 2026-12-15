#!/usr/bin/env python3
"""Read-only acceptance of the integrated Direct Meeting model on native configuration.
No meetings or other application records are created, updated, or deleted.
Run against clean sandbox seed data. No secrets printed; passwords prompted by Client.
"""
import argparse, json, os, re, runpy, sys, time
from pathlib import Path
from urllib.parse import quote

ACCESS='/api/com.hlx.standup/server-access'

def check(client, session, profile, expected):
    start=time.monotonic()
    status,body=client.call(ACCESS+'/direct-meeting-preview/'+quote(profile,safe=''),session)
    elapsed=round((time.monotonic()-start)*1000)
    if expected:
        if status!=200:
            print('FAIL',profile,'HTTP',status,'ms',elapsed)
            return False
        result=json.loads(body)
        ok=(result.get('previewOnly') is True and result.get('persisted') is False
            and result.get('eventReplay') is False and result.get('roundTrip') is True
            and result.get('profile')==profile and result.get('status')=='Running'
            and type(result.get('participants')) is int and result['participants']>0
            and type(result.get('questions')) is int and result['questions']>0
            and result.get('help')==0)
        print('PASS' if ok else 'FAIL',profile,'HTTP',status,'ms',elapsed,
              'participants',result.get('participants'),'questions',result.get('questions'),
              'in-memory round trip',result.get('roundTrip'))
        return ok
    ok=status==404
    print('PASS denied' if ok else 'FAIL expected denial',profile,'HTTP',status,'ms',elapsed)
    return ok

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
    p.add_argument('--member',default='test_user');p.add_argument('--second-member',default='test_user2')
    p.add_argument('--profile',default='NOVA-DAILY');p.add_argument('--negative-profile',default='ORION-DAILY')
    p.add_argument('--second-negative-profile',default='ATLAS-DAILY')
    p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
    if not a.confirm_sandbox or a.member.casefold()==a.second_member.casefold():p.error('Confirm sandbox and use two distinct non-admin users')
    for key in (a.profile,a.negative_profile,a.second_negative_profile):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,90}',key):p.error('Invalid profile key')
    if a.profile in (a.negative_profile,a.second_negative_profile):p.error('Positive and negative profiles must be distinct')
    cls=runpy.run_path(str(Path(__file__).with_name('rls-admin.py')))['Client']
    c=cls(a.url)
    try:
        results=[]
        for login,negative in ((a.member,a.negative_profile),(a.second_member,a.second_negative_profile)):
            s=c.login(login);ctx=c.get(ACCESS+'/context',s)
            if ctx.get('nativeAdmin') is not False or ctx.get('release')!='0.10.69':
                raise RuntimeError('Expected non-administrator account on 0.10.69')
            print('Context:',login,'release=0.10.69 administrator=False')
            results.append(check(c,s,a.profile,True));results.append(check(c,s,negative,False))
        print('Read-only test:',sum(results),'/',len(results),'PASS. No application records changed.')
        return 0 if all(results) else 1
    finally:c.close()

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('Test stopped:',type(e).__name__,file=sys.stderr);sys.exit(1)
