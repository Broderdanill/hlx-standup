#!/usr/bin/env python3
"""Read-only acceptance of a manually selected question template in a clean sandbox.
Run after saving the selected template as the licensed ordinary user. No writes or retry.
The profile revision, child counts and ACL must still match the installation fixture.
"""
import argparse, json, os, runpy, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ACCESS='/api/com.hlx.standup/server-access'
ID=379; KEY=536870913; CAT=536870915; SCOPE=536870916; VER=536870918; ENABLED=536870919; REV=536871000
C1=536871001; C2=536871002; C3=536871003; TEMPLATE=536871004; CUSTOM=536871005; ACL=536871090; POS=536871040; QUESTION=536871041

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
    p.add_argument('--admin',default='dice');p.add_argument('--member',default='test_user');p.add_argument('--other',default='test_user2')
    p.add_argument('--profile',choices=('ATLAS-DAILY','NOVA-DAILY'),required=True)
    p.add_argument('--template',choices=('STANDARD','SHORT','SUPPORT','SPRINT'),required=True)
    p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
    if not a.confirm_sandbox or len({a.admin.casefold(),a.member.casefold(),a.other.casefold()})!=3:p.error('Confirm sandbox and distinct accounts')
    if (a.member,a.other)!=('test_user','test_user2'):p.error('This fixture check requires the seeded member and observer accounts')
    T=runpy.run_path(str(HERE/'test-hlx-standup-access.py'));value,rid,qual=T['value'],T['rid'],T['qual']
    Client=runpy.run_path(str(HERE/'rls-admin.py'))['Client'];c=Client(a.url)
    seeds=json.loads((HERE.parent/'app/demo/native-seeds.json').read_text());seed=next(x for x in seeds['Profile'] if x[str(KEY)]==a.profile)
    fixture=next(x for x in seeds['Template'] if x[str(KEY)]==a.template)
    try:
        sessions={}
        for u in (a.admin,a.member,a.other):
            sessions[u]=c.login(u);ctx=c.get(ACCESS+'/context',sessions[u]);admin=u==a.admin
            if ctx.get('nativeAdmin') is not admin or ctx.get('release')!='0.10.67' or ctx.get('nativeLogin')!=u or ctx.get('identityResolved') is not True:raise RuntimeError('Unexpected role or release')
            print('Context:',u,'release=0.10.67 administrator='+str(admin))
        s=T['Suite'](c,sessions,a.admin);other_allowed=a.profile=='NOVA-DAILY'
        def one(kind,q,fields):
            code,rows,detail=s.page(a.admin,kind,q,','.join(map(str,fields)))
            if code!=200 or rows is None or len(rows)!=1:raise RuntimeError(kind+' unavailable or ambiguous: '+detail)
            return rows[0]
        row=one('Profile',qual(KEY,a.profile),[ID,KEY,CAT,SCOPE,VER,ENABLED,REV,C1,C2,C3,TEMPLATE,CUSTOM,ACL,536871092])
        s.check('Expected profile identity',rid(row)==seed[str(ID)] and value(row,CAT)=='PROFILE' and value(row,SCOPE)==seed[str(SCOPE)] and value(row,ENABLED)=='Y')
        s.check('Selected template persisted',value(row,TEMPLATE)==a.template)
        def norm(v):return None if v in (None,'') else str(v)
        s.check('Original profile revision and counts retained',all(norm(value(row,f))==norm(seed.get(str(f))) for f in (REV,VER,C1,C2,C3)))
        s.check('No custom-question override',str(value(row,CUSTOM)).lower() in ('0','false') and not value(row,536871092))
        expected='test_user,test_user2' if other_allowed else 'test_user'
        s.check('Original seed reader ACL retained',value(row,ACL)==expected)
        for u,allowed in ((a.member,True),(a.other,other_allowed)):
            obj=s.reads(u,'Profile',rid(row),allowed,'Profile '+u)
            if allowed:s.check('Selected template visible to '+u,value(obj,TEMPLATE)==a.template)
        t=one('Template',qual(KEY,a.template),[ID,KEY,CAT,ENABLED,REV,C1]);count=value(t,C1)
        s.check('Selected template enabled',value(t,CAT)=='TEMPLATE' and value(t,ENABLED)=='Y' and rid(t)==fixture[str(ID)] and value(t,REV)==fixture[str(REV)])
        code,qs,detail=s.page(a.admin,'Template Question',qual(SCOPE,a.template)+' AND '+qual(REV,str(value(t,REV))),','.join(map(str,[ID,KEY,REV,CAT,ENABLED,POS,QUESTION])))
        expected_questions=sorted((int(x[str(POS)]),x[str(QUESTION)]) for x in seeds['Template Question'] if x[str(SCOPE)]==a.template)
        actual_questions=sorted((int(value(x,POS)),value(x,QUESTION)) for x in (qs or []))
        s.check('Template question rows match seed',code==200 and actual_questions==expected_questions and int(count)==len(expected_questions) and all(value(q,CAT)=='NATIVE' and value(q,ENABLED)=='Y' for q in (qs or [])))
        passed=all(x['status']=='PASS' for x in s.results);print('Template selection acceptance:', 'PASS' if passed else 'FAIL');return 0 if passed else 1
    finally:c.close();print('Read-only test complete. No application records changed.')
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('Test stopped:',type(e).__name__,str(e) if isinstance(e,RuntimeError) else '',file=sys.stderr);sys.exit(1)
