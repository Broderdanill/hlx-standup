#!/usr/bin/env python3
"""Read-only acceptance of a complete native custom question list in a confirmed sandbox.
Optionally create a local metadata fingerprint before editing and compare afterwards.
No writes to Helix, no retries, no repairs. All question text is passed by the operator.
"""
import argparse, hashlib, json, os, re, runpy, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ACCESS='/api/com.hlx.standup/server-access'
ID=379; KEY=536870913; NAME=536870914; CAT=536870915; SCOPE=536870916; VER=536870918; ENABLED=536870919; REV=536871000
C1=536871001; C2=536871002; C3=536871003; TEMPLATE=536871004; CUSTOM=536871005; ACL=536871090; POS=536871040; QUESTION=536871041; PROFILE=536871017

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
    p.add_argument('--admin',default='dice');p.add_argument('--member',default='test_user');p.add_argument('--other',default='test_user2')
    p.add_argument('--profile',choices=('ATLAS-DAILY','NOVA-DAILY'),required=True)
    p.add_argument('--expected-question',action='append',required=True,help='Repeat in order for every configured question')
    b=p.add_mutually_exclusive_group();b.add_argument('--save-baseline',type=Path,help='Create a new local metadata fingerprint file');b.add_argument('--baseline',type=Path,help='Compare protected metadata with a previously saved fingerprint')
    p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
    if not a.confirm_sandbox or len({a.admin.casefold(),a.member.casefold(),a.other.casefold()})!=3:p.error('Confirm disposable sandbox and distinct accounts')
    if not 1<=len(a.expected_question)<=15 or any(not q.strip() or q!=q.strip() or len(q)>250 or '\n' in q or '\r' in q for q in a.expected_question):p.error('Invalid expected custom question set')
    if a.save_baseline and a.save_baseline.exists():p.error('Baseline already exists; choose a new local filename')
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
            if code!=200 or rows is None or len(rows)>=100:raise RuntimeError(kind+' unavailable or ambiguous: '+detail)
            return rows
        pf=[ID,KEY,NAME,CAT,SCOPE,VER,ENABLED,REV,C1,C2,C3,TEMPLATE,CUSTOM,ACL,536871009,536871010,536871013,536871092]
        parents=page('Profile',qual(KEY,a.profile),pf)
        if len(parents)!=1:raise RuntimeError('Expected one Profile')
        parent=parents[0];rev=str(value(parent,REV) or '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,90}',rev):raise RuntimeError('Invalid Profile revision')
        s.check('Current custom profile',value(parent,CAT)=='PROFILE' and value(parent,ENABLED)=='Y' and value(parent,CUSTOM) in (True,1,'1'))
        s.check('No template linked in custom mode',not value(parent,TEMPLATE))
        s.check('Expected complete native question list',value(parent,536871092)=='\n'.join(a.expected_question))
        seed=next(x for x in json.loads((HERE.parent/'app/demo/native-seeds.json').read_text())['Profile'] if x[str(KEY)]==a.profile)
        def norm(v):return None if v in (None,'') else str(v)
        s.check('Original membership revision and child counts retained',all(norm(value(parent,f))==norm(seed.get(str(f))) for f in (REV,VER,C1,C2,C3)))
        s.check('Reader ACL unchanged',value(parent,ACL)==('test_user,test_user2' if other_allowed else 'test_user'))
        for u,allowed in ((a.member,True),(a.other,other_allowed)):
            obj=s.reads(u,'Profile',rid(parent),allowed,'Profile '+u)
            if allowed:s.check('Expected visible question list '+u,obj is not None and value(obj,536871092)=='\n'.join(a.expected_question) and not value(obj,TEMPLATE))
        metadata={'schema':2,'profile':a.profile,'parent':[value(parent,f) for f in pf if f not in (TEMPLATE,CUSTOM,536871092)]}
        fingerprint={'schema':2,'profile':a.profile,'sha256':hashlib.sha256(json.dumps(metadata,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()}
        if a.baseline:s.check('Protected metadata and ACL fingerprint unchanged',json.loads(a.baseline.read_text())==fingerprint)
        passed=all(x['status']=='PASS' for x in s.results)
        if passed and a.save_baseline:
            with a.save_baseline.open('x') as out:json.dump(fingerprint,out,indent=2);out.write('\n')
            print('Saved local protected metadata fingerprint:',a.save_baseline)
        print('Custom question acceptance:', 'PASS' if passed else 'FAIL');return 0 if passed else 1
    finally:c.close();print('Read-only test complete. No application records changed.')
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('Test stopped:',type(e).__name__,str(e) if isinstance(e,RuntimeError) else '',file=sys.stderr);sys.exit(1)
