#!/usr/bin/env python3
"""Directory/requests acceptance for 0.10.60. Read-only unless --write-tests.
Writes only a new isolated HSQA team/meeting, requests and roster. No existing team changes.
Run in disposable sandbox with no concurrent writers. Does not certify browser rendering.
"""
import argparse, collections, json, os, runpy, sys, uuid
from pathlib import Path
R=Path.cwd().resolve()
A=runpy.run_path(str(R/'tools/rls-admin.py'));T=runpy.run_path(str(R/'tools/test-hlx-standup-access.py'))
KEY,NAME,CAT,SCOPE,VER,ENABLED,REV,ACL,TEAM,PROFILE,LOGIN,FULLNAME,STATUS=(T[x] for x in ('KEY','NAME','CAT','SCOPE','VER','ENABLED','REV','ACL','TEAM','PROFILE','LOGIN','FULLNAME','STATUS'))
C1,C2,C3=536871001,536871002,536871003
FIELDS='379,1,'+','.join(map(str,[KEY,NAME,CAT,SCOPE,ENABLED]));v=T['value'];rid=T['rid'];qual=T['qual'];path=T['path'];payload=T['payload'];fresh=T['fresh_key'];common=T['common'];detail=T['status_detail']

def need(ok,why):
    if not ok: raise RuntimeError(why)

def directory(s,who,q='',tag='Directory'):
    c,rows,d=s.page(who,'Directory',q,FIELDS)
    need(s.check(tag+' / '+who,c==200 and rows is not None,d),'Directory query failed')
    return rows

def read_seeds(s,accounts):
    seeds=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text())['rows']
    expected={(x['kind'].upper(),x['key'],x['scope']) for x in seeds if x['kind'] in ('Team','Profile','Template')}
    for who in [s.admin,*accounts]:
        rows=directory(s,who,tag='Public directory seed records')
        found={(v(r,CAT),v(r,KEY),v(r,SCOPE)) for r in rows}
        need(s.check(who+' all seeded catalog entries',expected<=found and len(found)==len(rows),'expected '+str(len(expected))+'; visible '+str(len(rows))),'Missing public entries')
        for row in rows:
            if (v(row,CAT),v(row,KEY),v(row,SCOPE)) not in expected:continue
            c,obj,d=s.obj(who,path('Directory',rid(row)))
            need(s.check(who+' directory direct ID',c==200 and obj is not None and v(obj,KEY)==v(row,KEY) and v(obj,NAME)==v(row,NAME),d),'Direct read failed')
            if who!=s.admin:
                s.check(who+' directory contains no private data',all(v(obj,f) in (None,'') for f in [2,3,4,5,6,7,8,16,ACL,REV,C1,C2,C3,536870917,536871015,536871057,536871039]))
    for who in accounts:
        for row in seeds:
            if row['kind'] in ('Team','Profile'):s.reads(who,row['kind'],row['id'],who in row['readers'],who+' protected '+row['key'])

def writes(s,accounts):
    admin=s.admin;a,b=accounts;created=[];team=fresh();meeting=fresh();dkeys=[team,meeting];projection_checked=set()
    def create(who,kind,f,tag):
        k=f[KEY]
        try: ident=s.submit(who,kind,f,tag)
        finally:
            if (kind,k) in s.pending:created.append((kind,k))
        need(ident,'Creation failed');return ident
    def edit(who,kind,ident,f,tag):
        c,body=s.call(who,path(kind,ident),'PUT',payload(kind,f,ident));need(s.check(tag,200<=c<300,detail(c,body)),'Edit failed')
    def projection(k,expected,cat=None,name=None):
        for who in [admin,*accounts]:
            rows=directory(s,who,qual(KEY,k),'Projection '+k)
            need(s.check('Expected catalog state '+who,len(rows)==int(expected) and (not expected or v(rows[0],CAT)==cat and v(rows[0],NAME)==name)),'Projection mismatch')
    def request(who,k=None,**changes):
        f=common(k or fresh(),'Membership request','JOIN','JOIN-P-'+meeting);f.update({LOGIN:who,FULLNAME:who,STATUS:'pending',TEAM:team,PROFILE:meeting});f.update({int(x):y for x,y in changes.items()});return f
    def reject(who,f,tag):
        k=f[KEY];c,rows,d=s.page(admin,'Membership Request',qual(KEY,k));need(c==200 and rows==[],'Unsafe synthetic key');s.pending.add(('Membership Request',k));created.append(('Membership Request',k))
        c,body=s.call(who,T['BASE'],'POST',payload('Membership Request',f));s.check(tag,c in (400,403,404,409,422,500),detail(c,body));c,rows,d=s.page(admin,'Membership Request',qual(KEY,k));need(s.check(tag+' / no persistence',c==200 and rows==[],d),'Unexpected persistence')
    try:
        tf=common(team,'HSQA Directory team','TEAM','GLOBAL');tf[C1]=0;tid=create(admin,'Team',tf,'Create isolated team');projection(team,True,'TEAM',tf[NAME])
        pf=common(meeting,'HSQA Directory meeting','PROFILE',team);pf.update({TEAM:team,C1:0,C2:0,C3:0,536871004:'STANDARD',536871005:0,536871006:'up',536871007:120,536871008:90,536871009:1,536871010:1,536871013:0});pid=create(admin,'Profile',pf,'Create isolated meeting');projection(meeting,True,'PROFILE',pf[NAME])
        edit(admin,'Profile',pid,{NAME:'HSQA Renamed meeting'},'Rename meeting');pf[NAME]='HSQA Renamed meeting';projection(meeting,True,'PROFILE',pf[NAME])
        edit(admin,'Profile',pid,{ENABLED:'N'},'Disable meeting');projection(meeting,False)
        edit(admin,'Profile',pid,{ENABLED:'Y'},'Reenable meeting');projection(meeting,True,'PROFILE',pf[NAME])
        for who in accounts:
            s.reads(who,'Team',tid,False,'Before request protected team '+who);s.reads(who,'Profile',pid,False,'Before request protected meeting '+who)
        reject(a,request(a,**{str(LOGIN):b,str(FULLNAME):b}),'Reject forged login')
        reject(a,request(a,**{str(2):b}),'Reject forged Created By')
        reject(a,request(a,**{str(STATUS):'approved'}),'Reject preapproved submission')
        reject(a,request(a,**{str(PROFILE):fresh()}),'Reject mismatched target')
        unknown=fresh();reject(a,request(a,**{str(PROFILE):unknown,str(SCOPE):'JOIN-P-'+unknown}),'Reject unknown meeting')
        reject(a,request(a,**{str(ACL):b}),'Reject caller ACL')
        fa=request(a);ra=create(a,'Membership Request',fa,'Ordinary native submit A (no ACL)');fb=request(b);rb=create(b,'Membership Request',fb,'Ordinary native submit B (no ACL)')
        for ident,owner,other in [(ra,a,b),(rb,b,a)]:
            s.reads(admin,'Membership Request',ident,True,'Admin request read');o=s.reads(owner,'Membership Request',ident,True,'Applicant own request');need(s.check('Applicant identity and pending state',o is not None and v(o,2)==owner and v(o,LOGIN)==owner and v(o,STATUS)=='pending'),'Request identity/status mismatch');s.reads(other,'Membership Request',ident,False,'Other applicant denied')
        reject(a,request(a),'Reject duplicate pending request')
        # A request alone never grants access; the native admin publishes the actual roster.
        for who in accounts:s.reads(who,'Profile',pid,False,'After request still protected '+who)
        rev=uuid.uuid4().hex;mk=fresh();mf=common(mk,'Team Member','NATIVE',meeting);mf.update({REV:rev,TEAM:team,PROFILE:meeting,536871037:mk,536871038:a,536871039:a,536871040:0});mid=create(admin,'Team Member',mf,'Stage approved member')
        pf.update({REV:rev,C3:1,VER:2});edit(admin,'Profile',pid,pf,'Publish approval roster (native ACL recalculation)')
        edit(admin,'Membership Request',ra,{STATUS:'approved'},'Mark request A approved');edit(admin,'Membership Request',rb,{STATUS:'denied'},'Mark request B denied')
        for who in accounts:
            s.reads(who,'Team',tid,who==a,'Approval protected team '+who);s.reads(who,'Profile',pid,who==a,'Approval protected meeting '+who)
        for owner,ident,expected in [(a,ra,'approved'),(b,rb,'denied')]:
            c,o,d=s.obj(owner,path('Membership Request',ident));s.check('Applicant sees decision '+expected,c==200 and o is not None and v(o,STATUS)==expected,d)
        projection(meeting,True,'PROFILE',pf[NAME]);print('Directory/request lifecycle checks complete. Native REST only, not Angular or concurrent approval.',flush=True)
    finally:
        order={'Membership Request':0,'Team Member':1,'Profile':2,'Team':3}
        for kind,k in sorted(created,key=lambda x:order[x[0]]):
            try:s.cleanup(kind,k)
            except Exception:s.result('Cleanup '+kind,'ERROR','Cleanup failed for synthetic key '+k)
        for k in dkeys:
            try:
                c,rows,d=s.page(admin,'Directory',qual(KEY,k));s.check('Projection removed on parent deletion',c==200 and rows==[],d)
                # No direct automatic catalog deletion; unexpected projection is reported.
            except Exception:s.result('Directory cleanup','ERROR','Check failed; synthetic key '+k)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--write-tests',action='store_true');args=p.parse_args()
    if not args.confirm_sandbox:p.error('--confirm-sandbox required')
    accounts=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text())['accounts'];need(len(set([args.admin,*accounts]))==3,'Distinct accounts required');c=A['Client'](args.url)
    try:
        sessions={u:c.login(u) for u in [args.admin,*accounts]};s=T['Suite'](c,sessions,args.admin)
        for login,session in sessions.items():
            ctx=c.get(T['ACCESS']+'/context',session);need(ctx.get('release')=='0.10.60' and ctx.get('nativeLogin')==login and ctx.get('nativeAdmin') is (login==args.admin),'Incorrect version or identity')
        A['check_metadata'](c,sessions[args.admin],native=True);s.section('Catalog discovery and private seed isolation',lambda:read_seeds(s,accounts))
        if args.write_tests:
            if any(x['status']!='PASS' for x in s.results):s.result('Write tests','BLOCKED','Read checks failed; no writes')
            else:s.section('Native directory and membership requests',lambda:writes(s,accounts))
        else:s.result('Writes','SKIP','Use --write-tests in disposable sandbox')
        counts=collections.Counter(x['status'] for x in s.results);print('SUMMARY:',dict(counts));return int(any(counts[k] for k in ('FAIL','ERROR','BLOCKED')))
    finally:c.close()
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('ERROR:',type(e).__name__,file=sys.stderr);sys.exit(2)
