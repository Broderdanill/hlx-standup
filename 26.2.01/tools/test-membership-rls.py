#!/usr/bin/env python3
"""Native membership lifecycle. Creates/deletes ONLY isolated HSQA records.
No ACL input is sent. Requires no other writers and a disposable sandbox.
Tests actual native REST and DataPage, not just computed ACL values.
"""
import argparse, collections, json, os, runpy, sys, uuid
from pathlib import Path
R=Path.cwd().resolve()
if not (R/'tools/rls-admin.py').is_file():
    sys.exit('Run from the installed SDK directory (26.3.01 or 26.2.01).')
A=runpy.run_path(str(R/'tools/rls-admin.py'));T=runpy.run_path(str(R/'tools/test-hlx-standup-access.py'))
KEY,NAME,CAT,SCOPE,VER,ENABLED,REV,ACL,TEAM,PROFILE=(T[k] for k in ('KEY','NAME','CAT','SCOPE','VER','ENABLED','REV','ACL','TEAM','PROFILE'))
C1,C2,C3=536871001,536871002,536871003

def run(s,accounts,acl_only=False):
    a,b=accounts;admin=s.admin;created=[];headers={};current={};checks=[]
    def need(ok,why):
        if not ok:
            s.result("Lifecycle progression","BLOCKED",why);raise RuntimeError(why)
    def create(kind,fields,tag):
        k=fields[KEY];need(k.startswith('HSQA-') and ACL not in fields,'Unsafe test record')
        try:
            ident=s.submit(admin,kind,fields,tag)
        finally:
            if (kind,k) in s.pending:created.append((kind,k))
        need(ident,'Creation failed; no further writes');return ident
    def common(k,kind,scope):return T['common'](k,'HSQA '+kind,kind,scope)
    def roster(profile,rev,logins):
        out=[]
        for i,login in enumerate(logins):
            k=T['fresh_key']();f=common(k,'NATIVE',profile);f.update({REV:rev,TEAM:team,PROFILE:profile,536871037:k,536871038:'Synthetic member '+str(i+1),536871039:login,536871040:i})
            out.append(create('Team Member',f,'Stage member '+str(i+1)))
        return out
    def access(rows,expected,tag):
        before=len(s.results)
        for kind,ident in rows:
            obj=s.reads(admin,kind,ident,True,tag+' / '+kind+' admin')
            raw=T['value'](obj,ACL);readers=set((raw or '').split(','))-{''} if raw is None or isinstance(raw,str) else None
            s.check(tag+' / '+kind+' protected ACL',obj is not None and readers==set(expected))
            for who in accounts:s.reads(who,kind,ident,who in expected,tag+' / '+kind+' '+who)
        return not any(x['status']!='PASS' for x in s.results[before:])
    def publish(profile,logins,tag,rollback=False,invalid=False):
        old,ident=headers[profile];rev=uuid.uuid4().hex;staged=roster(profile,rev,logins)
        # No client may read a staged roster before its parent selects the revision.
        need(access([('Team Member', child_id) for child_id in staged],[],tag+' / staged roster'), 'Staged roster exposed')
        changes={REV:rev,C3:len(logins)+(1 if invalid else 0),VER:old[VER]+1}
        if rollback:changes[NAME]='HSQA rollback probe'
        code,body=s.call(admin,T['path']('Profile',ident),'PUT',T['payload']('Profile',changes,ident))
        if rollback or invalid:
            need(s.check(tag+' / rejected',code in (400,409,422,500),T['status_detail'](code,body)),'Expected rejection failed')
            c,obj,d=s.obj(admin,T['path']('Profile',ident));need(s.check(tag+' / unchanged parent',c==200 and obj is not None and T['value'](obj,REV)==old[REV] and T['value'](obj,NAME)==old[NAME],d),'Parent changed after failed operation')
            if rollback:
                # A generic wrapped error alone is not proof that the fault was reached.
                s.check(tag+' / intended post-write fault reached',b'HS_TEAM_ACL: synthetic rollback after related writes' in body,'Known diagnostic marker required; otherwise rollback is inconclusive')
            return staged
        need(s.check(tag+' / published',200<=code<300,T['status_detail'](code,body)),'Publication failed')
        c,obj,d=s.obj(admin,T['path']('Profile',ident));need(s.check(tag+' / revision readback',c==200 and obj is not None and T['value'](obj,REV)==rev and int(T['value'](obj,C3))==len(logins),d),'Unexpected parent')
        headers[profile]=({**old,**changes},ident);oldids=current[profile];current[profile]=staged;return oldids
    def edit(who,ident,allowed,tag):
        if acl_only:
            s.result(tag,'SKIP','ACL-only mode: ordinary-user write permissions are not certified');return
        c,obj,d=s.obj(admin,T['path']('Team',ident));need(c==200 and obj is not None,'Missing synthetic team')
        previous=T['value'](obj,NAME);rev=T['value'](obj,REV);changed='HSQA name '+uuid.uuid4().hex[:8]
        code,body=s.call(who,T['path']('Team',ident),'PUT',T['payload']('Team',{NAME:changed},ident))
        need(s.check(tag+' / native PUT',(200<=code<300) if allowed else code in (403,404),T['status_detail'](code,body)),'Unexpected edit status')
        c,obj,d=s.obj(admin,T['path']('Team',ident));need(s.check(tag+' / changed-value readback',c==200 and obj is not None and T['value'](obj,NAME)==(changed if allowed else previous) and T['value'](obj,REV)==rev,d),'Unexpected edit result')
        if allowed:
            code,body=s.call(admin,T['path']('Team',ident),'PUT',T['payload']('Team',{NAME:previous},ident));need(s.check(tag+' / restore',200<=code<300,T['status_detail'](code,body)),'Restore failed')
    def new_profile():
        p=T['fresh_key']();f=common(p,'PROFILE',team);f.update({TEAM:team,C1:0,C2:0,C3:1,536871004:'STANDARD',536871005:0,536871006:'up',536871007:120,536871008:90,536871009:1,536871010:1,536871013:0})
        current[p]=roster(p,f[REV],[a]);ident=create('Profile',f,'Create explicit profile');headers[p]=(f,ident);checks.append(('Profile',ident));return p
    def current_rows():return checks+[('Team Member',ident) for ids in current.values() for ident in ids]
    team=T['fresh_key']();print('Synthetic isolated team:',team,flush=True)
    try:
        f=common(team,'TEAM','GLOBAL');f[C1]=0;tid=create('Team',f,'Create isolated team');checks.append(('Team',tid))
        p1=new_profile();p2=new_profile()
        # A synthetic historic event and a result are attached to a valid profile.
        e=T['fresh_key']();f=common(e,'EVENT',p2);f.update({PROFILE:p2,536871019:e,536871021:'start',C1:0,C2:1,C3:0});eid=create('Event',f,'Create historical event');checks.append(('Event',eid))
        q=T['fresh_key']();qf=common(q,'NATIVE',e);qf.update({REV:f[REV],PROFILE:p2,536871019:e,536871040:0,536871041:'Synthetic question'});qid=create('Meeting Question',qf,'Create historical child');checks.append(('Meeting Question',qid))
        m=T['fresh_key']();mf=common(m,'MEETING_RESULT',p2);mf.update({TEAM:team,PROFILE:p2,536871019:m,C1:0,C2:0,536871044:'Ended'});mid=create('Meeting',mf,'Create historical meeting result');checks.append(('Meeting',mid))
        need(access(current_rows(),[a],'Initial first reader'),'Initial native access did not match')
        edit(a,tid,True,'Member Edit label');edit(b,tid,False,'Outsider Edit label')
        oldids=publish(p1,[a,b],'Grant via first meeting')
        need(access(current_rows(),[a,b],'Grant propagated'),'Grant did not propagate')
        edit(b,tid,True,'New member Edit label')
        need(access([('Team Member',x) for x in oldids],[],'Old roster revision retired'),'Old roster remains visible')
        # Ordinary user cannot change revision/ACL or add themselves by native PUT.
        for who in accounts:
            if acl_only:
                s.result('Direct security/revision edit denied '+who,'SKIP','ACL-only mode: negative write control not certified');continue
            code,body=s.call(who,T['path']('Profile',headers[p1][1]),'PUT',T['payload']('Profile',{ACL:a,REV:uuid.uuid4().hex},headers[p1][1]));need(s.check('Direct security/revision edit denied '+who,code in (403,404),T['status_detail'](code,body)),'Security field exposed')
        publish(p2,[a,b],'Grant via second meeting')
        oldids=publish(p1,[a],'Remove from first meeting')
        need(access(current_rows(),[a,b],'Retain access through second meeting'),'Reader incorrectly revoked')
        need(access([('Team Member',x) for x in oldids],[],'Retire first old roster'),'Old revision remains visible')
        # Valid staged revision, deliberate failure after related record updates.
        # Verify the original effective ACL and parent revision, not just status.
        failed=publish(p2,[a],'Synthetic rollback',rollback=True)
        need(access(current_rows(),[a,b],'Rollback retained existing access'),'Cross-record rollback not verified')
        need(access([('Team Member',x) for x in failed],[a,b],'Rollback retained staged ACL'),'Staged ACL changed despite rejection')
        oldids=publish(p2,[a],'Remove from last meeting')
        need(access(current_rows(),[a],'Final revocation including history'),'Former reader still has access')
        edit(b,tid,False,'Former member Edit label')
        need(access([('Team Member',x) for x in oldids],[],'Final old roster retired'),'Old revision still visible')
        invalid=publish(p1,[a,b],'Invalid roster count',invalid=True)
        need(access(current_rows(),[a],'Invalid revision left access unchanged'),'Invalid revision changed ACL')
        # Regrant to exercise empty/null and replacement transitions again.
        publish(p1,[a,b],'Regrant');need(access(current_rows(),[a,b],'Regrant propagated'),'Regrant failed')
        print('Native lifecycle checks complete; same authenticated sessions used.',flush=True)
    finally:
        # Only exact IDs proven fresh by Suite.submit. Delete in dependency order.
        order={'Meeting Question':0,'Event':1,'Meeting':1,'Team Member':2,'Profile':3,'Team':4}
        for kind,k in sorted(created,key=lambda x:order[x[0]]):
            try:s.cleanup(kind,k)
            except Exception:s.result('Cleanup '+kind,'ERROR','Cleanup failed for synthetic key '+k)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--write-tests',action='store_true');p.add_argument('--acl-only',action='store_true',help='Skip ordinary-user PUT tests; exercise administrator-driven ACL lifecycle only');p.add_argument('--expect-release',default='0.10.69',help='Require this installed Standup version');a=p.parse_args()
    if not(a.confirm_sandbox and a.write_tests):p.error('Requires --confirm-sandbox --write-tests; stop other writers')
    accounts=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text())['accounts'];assert len(set([a.admin,*accounts]))==3
    c=A['Client'](a.url);s=None
    try:
        sessions={u:c.login(u) for u in [a.admin,*accounts]};s=T['Suite'](c,sessions,a.admin)
        for login,session in sessions.items():
            ctx=c.get(T['ACCESS']+'/context',session)
            if ctx.get('release')!=a.expect_release or ctx.get('nativeLogin')!=login or ctx.get('nativeAdmin') is not (login==a.admin):raise RuntimeError('Incorrect version or identity')
        A['check_metadata'](c,sessions[a.admin],native=True)
        if a.acl_only:print('ACL-ONLY: ordinary-user PUT tests are skipped; no Change or negative-write certification.',flush=True)
        s.section('Native membership lifecycle',lambda:run(s,accounts,a.acl_only))
    finally:c.close()
    if s is None:return 2
    counts=collections.Counter(x['status'] for x in s.results);print('SUMMARY:',dict(counts),'; only synthetic HSQA records created or modified')
    if a.acl_only:print('PARTIAL COVERAGE: ordinary-user write checks must be run separately with write-licensed accounts.',flush=True)
    return int(any(counts[k] for k in ('FAIL','ERROR','BLOCKED')))
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('ERROR:',type(e).__name__,file=sys.stderr);sys.exit(2)
