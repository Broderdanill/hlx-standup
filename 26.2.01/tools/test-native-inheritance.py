#!/usr/bin/env python3
"""0.10.60 acceptance: native parent ACL inheritance on ordinary record creation.
Read-only by default. With --write-tests, creates only unique synthetic, unreferenced child revisions in a confirmed sandbox. Stop other writers during the test.
No ACL is supplied on create. Does not publish parent revisions or change membership.
"""
import argparse, collections, json, os, runpy, sys, uuid
from pathlib import Path
R=Path.cwd().resolve() if (Path.cwd()/"tools/rls-admin.py").is_file() else Path(__file__).resolve().parents[1]
A=runpy.run_path(str(R/'tools/rls-admin.py'))
T=runpy.run_path(str(R/'tools/test-hlx-standup-access.py'))
D=runpy.run_path(str(R/'tools/diagnose-hlx-startup.py'))
KEY,NAME,CAT,SCOPE,VER,ENABLED,REV,ACL,TEAM,PROFILE=(T[k] for k in ('KEY','NAME','CAT','SCOPE','VER','ENABLED','REV','ACL','TEAM','PROFILE'))

def check_context(c,sessions,admin):
    for login,session in sessions.items():
        x=c.get(T['ACCESS']+'/context',session)
        if x.get('release')!='0.10.60' or x.get('nativeAdmin') is not (login==admin) or x.get('nativeLogin')!=login or x.get('identityResolved') is not True:raise RuntimeError('Wrong release or identity')

def fields(kind,team,profile):
    k=T['fresh_key']();name='Synthetic native inheritance';f=T['common'](k,name,'NATIVE',profile if kind=='Team Member' else k)
    f[536871040]=0
    if kind=='Team Member':
        f.update({TEAM:team,PROFILE:profile,536871037:k,536871038:'Synthetic guest'})
    elif kind=='Meeting Question':
        f.update({PROFILE:profile,536871019:k,536871041:'Synthetic question'})
    else:raise ValueError('Unexpected probe kind')
    assert ACL not in f
    return f

def precheck(s,d,kind,team,profile,expected,require_fixture=False):
    label=kind+' '+team
    # Independent native GET roster. Never treat a missing roster as an empty ACL.
    try:
        readers,parents=d.current_team_readers(team)
    except (ValueError,TypeError) as e:
        known={'Missing active team','Profile query failed','Invalid profile','Unsafe or absent native key/revision','Missing child count','Invalid child count','Roster query failed','Incomplete roster','Invalid roster child','Invalid member login'}
        s.result(label,'BLOCKED','Independent roster: '+(str(e) if str(e) in known else type(e).__name__));return None
    known_accounts=set(s.sessions)-{s.admin}
    fixture=set(expected)
    detail=f'expected fixture={sorted(fixture & known_accounts)}; current={sorted(readers & known_accounts)}; total current={len(readers)}; other accounts={len(readers-known_accounts)}'
    s.result(label+' / fixture comparison','PASS' if readers==fixture else ('FAIL' if require_fixture else 'REVIEW'),detail)
    if require_fixture and readers!=fixture:return None
    # A changed roster is acceptable only if independent readers, Java readers and
    # all active parent ACL inputs agree. Do not repair security data in a test.
    code,obj,det=s.obj(s.admin,T['RLS']+'/team-readers/'+team)
    ok=code==200 and isinstance(obj,dict) and obj.get('team')==team and not obj.get('error') and isinstance(obj.get('readers'),list) and all(isinstance(x,str) for x in obj['readers']) and len(obj['readers'])==len(readers) and set(obj['readers'])==readers
    if not s.check(label+' / Java reader union agrees with native roster',ok,det):
        s.result(label,'BLOCKED','Independent and Java membership must agree; no writes');return None
    parent_kind='Team' if kind=='Team Member' else 'Profile'; parent_key=team if kind=='Team Member' else profile
    match=[p for k,p in parents if k==parent_kind and D['value'](p,KEY)==parent_key]
    if len(match)!=1:
        s.result(label,'BLOCKED',f'Expected one {parent_kind} parent; found {len(match)}; no writes');return None
    for k,parent in parents:
        ident=str(D['value'](parent,379) or '')
        if not ident.isalnum():
            s.result(label,'BLOCKED','Missing or invalid parent native ID; no writes');return None
        code,p,detail=s.obj(s.admin,T['path'](k,ident));raw=T['value'](p,ACL)
        actual=set(raw.split(','))-{''} if isinstance(raw,str) else set() if raw is None else None
        ok=code==200 and p is not None and T['rid'](p)==ident and T['value'](p,KEY)==D['value'](parent,KEY) and T['value'](p,REV)==D['value'](parent,REV) and actual==readers
        if not s.check(label+' / parent ACL '+k+' '+str(D['value'](parent,KEY)),ok,detail+'; expected readers='+str(len(readers))+'; actual readers='+str(len(actual)) if actual is not None else detail+'; malformed ACL'):
            s.result(label,'BLOCKED','Parent ACL or revision differs from current membership; no writes');return None
    if readers-known_accounts-{s.admin}:
        s.result(label+' / account coverage','REVIEW','Some current readers have no test session; their actual reads are not tested')
    return readers

def probe(s,d,kind,team,profile,expected,require_fixture=False,write=True):
    label=kind+' '+team
    readers=precheck(s,d,kind,team,profile,expected,require_fixture)
    if readers is None:return
    if not write:
        s.result(label+' / writes','SKIP','Read-only precheck');return
    f=fields(kind,team,profile);k=f[KEY]
    try:
        ident=s.submit(s.admin,kind,f,label+' / admin native create without ACL')
        if not ident:s.result(label+' / readback','BLOCKED','Native create did not succeed');return
        obj=s.reads(s.admin,kind,ident,True,label+' / admin')
        s.check(label+' / copied ACL',obj is not None and set((T['value'](obj,ACL) or '').split(','))-{''}==readers)
        for login in s.sessions:
            if login==s.admin:continue
            s.reads(login,kind,ident,login in readers,label+' / '+login)
        if readers & (set(s.sessions)-{s.admin}):
            login=sorted(readers & (set(s.sessions)-{s.admin}))[0]; outsider=next((x for x in s.sessions if x!=s.admin and x not in readers),None)
            if outsider:
                code,b=s.call(login,T['path'](kind,ident),'PUT',T['payload'](kind,{ACL:outsider},ident))
                s.check(label+' / ordinary user cannot replace ACL',code in (403,404),T['status_detail'](code,b))
                code,obj,detail=s.obj(s.admin,T['path'](kind,ident));s.check(label+' / denied ACL write did not persist',code==200 and obj is not None and set((T['value'](obj,ACL) or '').split(','))-{''}==readers,detail)
                s.reads(outsider,kind,ident,False,label+' / outsider after ACL attempt')
    finally:s.cleanup(kind,k)
    # Ordinary submit is not enabled yet; check that a forged parent relationship
    # cannot create a child. Use the same exact cleanup verification if unexpected.
    for login in s.sessions:
        if login==s.admin:continue
        f=fields(kind,team,profile);k=f[KEY]
        code,rows,detail=s.page(s.admin,kind,T['qual'](KEY,k))
        if code!=200 or rows!=[]:
            s.result(label+' / submit '+login,'BLOCKED','Fresh synthetic key not verified');continue
        s.pending.add((kind,k))
        try:
            code,b=s.call(login,T['BASE'],'POST',T['payload'](kind,f));s.check(label+' / ordinary submit denied '+login,code in (403,404),T['status_detail'](code,b))
            c,rows,det=s.page(s.admin,kind,T['qual'](KEY,k));s.check(label+' / no unauthorized child '+login,c==200 and rows==[],det)
        finally:s.cleanup(kind,k)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--write-tests',action='store_true');p.add_argument('--team',choices=['ATLAS','NOVA','FLUX']);p.add_argument('--require-fixture',action='store_true');a=p.parse_args()
    if not a.confirm_sandbox:p.error('--confirm-sandbox required; --write-tests enables synthetic creates and cleanup')
    seeds=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text());accounts=seeds['accounts'];assert len({a.admin,*accounts})==3
    c=A['Client'](a.url);s=None
    try:
        sessions={u:c.login(u) for u in [a.admin,*accounts]};check_context(c,sessions,a.admin)
        s=T['Suite'](c,sessions,a.admin);d=D['Diagnostic'](c,sessions,a.admin,D['selection'](R),T['status_detail'])
        for kind,team,profile in [('Team Member','ATLAS','ATLAS-DAILY'),('Team Member','NOVA','NOVA-DAILY'),('Team Member','FLUX','FLUX-DAILY'),('Meeting Question','ATLAS','ATLAS-DAILY')]:
            if a.team and team!=a.team:continue
            s.section(kind+' '+team,lambda k=kind,t=team,p=profile:probe(s,d,k,t,p,seeds['teams'][t],a.require_fixture,a.write_tests))
    finally:c.close()
    if s is None:return 2
    counts=collections.Counter(x['status'] for x in s.results);print('SUMMARY:',dict(counts),'; no parent revision or existing membership changed')
    return int(any(counts[k] for k in ('FAIL','ERROR','BLOCKED')))
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('ERROR:',type(e).__name__,file=sys.stderr);sys.exit(2)
