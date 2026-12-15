#!/usr/bin/env python3
"""Focused 0.10.60 membership diagnosis, plus optional actual Name write/restore.
Run from SDK root. Default GET only. --write-test requires exclusive sandbox access.
Never print JWTs, passwords, raw response bodies, avatar values or member names.
"""
import argparse, json, os, re, runpy, sys, uuid
from pathlib import Path
from urllib.parse import quote, urlencode

BASE='/api/rx/application/record/recordinstance'
ACCESS='/api/com.hlx.standup/server-access'
PREFIX='com.hlx.standup:Helix Standup '
ID=379; KEY=536870913; NAME=536870914; CAT=536870915; SCOPE=536870916; ENABLED=536870919; REV=536871000
C1=536871001; C3=536871003; TEAM=536871016; PROFILE=536871017; MID=536871037; LOGIN=536871039; POS=536871040; ACL=536871090

def val(row,field):
    v=row.get(str(field),row.get('fieldInstances',{}).get(str(field)))
    if isinstance(v,dict): v=v.get('value')
    return '' if v is None else str(v)
def rid(row): return str(row.get('id') or val(row,ID))
def safe(s):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,90}',s): raise ValueError('Unsafe fixture key')
    return s
def eq(field,v): return f"'{field}' = \"{safe(v)}\""
def path(kind,ident): return BASE+'/'+quote(PREFIX+kind,safe='')+'/'+quote(safe(ident),safe='')
def details(code,b):
    try:
        x=json.loads(b); entries=x if isinstance(x,list) else [x]
        numbers=[str(y['messageNumber']) for y in entries if isinstance(y,dict) and isinstance(y.get('messageNumber'),int)]
        wrapped=[y.get('appendedText','') for y in entries if isinstance(y,dict) and y.get('messageNumber')==8790]
        # Do not echo arbitrary server text, only explicitly recognized HTTP statuses.
        known=next((str(y) for y in wrapped if y in ('HTTP 503 Service Unavailable','HTTP 404 Not Found','HTTP 403 Forbidden','HTTP 400 Bad Request')), '')
    except (ValueError,TypeError,KeyError): numbers=[]; known=''
    return 'HTTP '+str(code)+(' ARERR '+','.join(numbers) if numbers else '')+(' ('+known+')' if known else '')

class Checks:
    def __init__(self,client,sessions): self.c=client;self.sessions=sessions;self.failed=0
    def check(self,name,ok,detail=''):
        print(('PASS' if ok else 'FAIL')+': '+name+(' — '+detail if detail else ''),flush=True)
        self.failed+=not ok;return ok
    def call(self,who,p,method='GET',body=None): return self.c.call(p,self.sessions[who],body,method=method)
    def obj(self,who,p):
        status,b=self.call(who,p)
        if status!=200: raise RuntimeError(details(status,b))
        obj=json.loads(b)
        if not isinstance(obj,dict): raise RuntimeError('Invalid object')
        return obj
    def rows(self,who,kind,q,sort=ID):
        result=[]; seen=set()
        for offset in range(0,10000,100):
            params={'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':PREFIX+kind,'queryExpression':q,'propertySelection':str(ID),'pageSize':'100','startIndex':str(offset),'sortBy':str(sort)}
            code,b=self.call(who,'/api/rx/application/datapage?'+urlencode(params))
            if code!=200: raise RuntimeError(details(code,b))
            rows=json.loads(b).get('data')
            if not isinstance(rows,list) or len(rows)>100: raise RuntimeError('Invalid DataPage')
            for row in rows:
                ident=rid(row)
                if not ident or ident in seen: raise RuntimeError('Missing/repeated ID')
                seen.add(ident); obj=self.obj(who,path(kind,ident))
                if rid(obj)!=ident: raise RuntimeError('ID mismatch')
                result.append(obj)
            if len(rows)<100:return result
        raise RuntimeError('Page limit exceeded')
    def parent(self,who,kind,key):
        rows=self.rows(who,kind,eq(KEY,key))
        if len(rows)!=1: raise RuntimeError(kind+' expected 1 row, got '+str(len(rows)))
        row=rows[0]
        if val(row,KEY)!=key or val(row,CAT)!=kind.upper() or val(row,ENABLED)!='Y' or not val(row,REV): raise RuntimeError('Invalid '+kind+' header')
        return row
    def roster(self,who,team,profile,t):
        pk=val(profile,KEY); explicit=bool(val(profile,C3));scope=pk if explicit else team;header=profile if explicit else t;rev=val(header,REV);raw=val(header,C3 if explicit else C1)
        if not raw: raise RuntimeError('Missing roster count')
        count=int(raw)
        if not 0<=count<=1000: raise RuntimeError('Invalid roster count')
        rows=self.rows(who,'Team Member',eq(SCOPE,scope)+' AND '+eq(REV,rev)+' AND '+eq(ENABLED,'Y'),POS)
        ids=[val(r,MID) for r in rows];logins=[val(r,LOGIN) for r in rows if val(r,LOGIN)];positions=[int(val(r,POS)) for r in rows]
        checks={'count':len(rows)==count,'positions':sorted(positions)==list(range(count)),'member IDs':all(ids) and len(ids)==len(set(ids)) if rows else count==0,'unique logins':len(logins)==len(set(logins)),'links':all(val(r,CAT)=='NATIVE' and val(r,ENABLED)=='Y' and val(r,SCOPE)==scope and val(r,REV)==rev and val(r,TEAM)==team and val(r,PROFILE)==(pk if explicit else '') for r in rows)}
        failed=[k for k,v in checks.items() if not v]
        self.check(who+' roster '+pk,not failed,f'expected={count}; visible={len(rows)}; linked accounts={len(logins)}; invalid='+(','.join(failed) or 'none'))
        return set(logins) if not failed else None
    def team(self,who,team,expected_profiles,expected_member):
        t=self.parent(who,'Team',team);ps=self.rows(who,'Profile',eq(SCOPE,team)+' AND '+eq(ENABLED,'Y'))
        keys={val(p,KEY) for p in ps}
        ok=keys==set(expected_profiles) and len(keys)==len(ps) and all(val(p,CAT)=='PROFILE' and val(p,SCOPE)==team and val(p,ENABLED)=='Y' and val(p,REV) and val(p,TEAM) in ('',team) for p in ps)
        self.check(who+' team '+team+' profile set',ok,'visible='+str(len(ps))+'; expected='+str(len(expected_profiles)))
        members=set();valid=ok
        for p in ps:
            r=self.roster(who,team,p,t)
            if r is None:valid=False
            else:members.update(r)
        t2=self.parent(who,'Team',team);p2=self.rows(who,'Profile',eq(SCOPE,team)+' AND '+eq(ENABLED,'Y'))
        stable=val(t,REV)==val(t2,REV) and {val(p,KEY):val(p,REV) for p in ps}=={val(p,KEY):val(p,REV) for p in p2}
        self.check(who+' '+team+' stable revision',stable)
        if expected_member:self.check(who+' '+team+' roster includes current user',valid and stable and who in members)
        return valid and stable,members
    def membership(self,who,pk,expected):
        code,b=self.call(who,ACCESS+'/membership/'+quote(safe(pk),safe=''))
        try: d=json.loads(b);actual=d.get('member') if isinstance(d,dict) else None
        except ValueError: actual=None
        return self.check(who+' membership API '+pk,code==200 and actual is expected,details(code,b))
    def write(self,who,kind,ident,value):
        body={'resourceType':'com.bmc.arsys.rx.services.record.domain.RecordInstance','recordDefinitionName':PREFIX+kind,'id':ident,'fieldInstances':{str(NAME):{'resourceType':'com.bmc.arsys.rx.services.record.domain.FieldInstance','id':NAME,'value':value}}}
        return self.call(who,path(kind,ident),'PUT',body)
    def actual_write(self,admin,member,outsider,seed):
        kind,ident=seed['kind'],seed['id'];p=path(kind,ident);old=self.obj(admin,p)
        if val(old,KEY)!=seed['key'] or val(old,ENABLED)!='Y' or set(val(old,ACL).split(','))!=set(seed['readers']) or not val(old,NAME): raise RuntimeError('Unexpected fixture; no write')
        original=val(old,NAME);marker='HSQA-'+uuid.uuid4().hex; outmarker='HSQA-denied-'+uuid.uuid4().hex;write_attempt=False
        try:
            # Positive control of actual value change, not a same-value PUT.
            write_attempt=True; code,b=self.write(member,kind,ident,marker)
            now=self.obj(admin,p);self.check(kind+' member actual change',code in (200,204) and val(now,NAME)==marker,details(code,b))
            current=val(now,NAME)
            code,b=self.write(outsider,kind,ident,outmarker)
            now=self.obj(admin,p);self.check(kind+' outsider change denied',code in (403,404) and val(now,NAME)==current,details(code,b))
            self.check(kind+' ACL unchanged',val(now,ACL)==val(old,ACL))
        finally:
            if write_attempt:
                now=self.obj(admin,p);current=val(now,NAME)
                if current not in (original,marker,outmarker):
                    raise RuntimeError('Concurrent change detected; no automatic restore; inspect '+kind+' '+seed['key'])
                if current!=original:
                    code,b=self.write(admin,kind,ident,original)
                    if code not in (200,204): raise RuntimeError('RESTORE FAILED '+kind+' '+seed['key']+' '+details(code,b))
                now=self.obj(admin,p)
                if not self.check(kind+' original name/ACL restored',val(now,NAME)==original and val(now,ACL)==val(old,ACL)): raise RuntimeError('RESTORE VERIFICATION FAILED; inspect fixture')

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path.cwd());ap.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));ap.add_argument('--admin',default='dice');ap.add_argument('--confirm-sandbox',action='store_true');ap.add_argument('--write-test',action='store_true',help='Temporarily change names of ATLAS team and ATLAS-DAILY; restore via admin. No concurrent writers.');a=ap.parse_args()
    if not a.confirm_sandbox:ap.error('--confirm-sandbox required')
    root=a.root.resolve();seed=json.loads((root/'app/demo/fresh-rls-seeds.json').read_text());accounts=seed['accounts']
    if len(accounts)!=2 or len({x.casefold() for x in [a.admin,*accounts]})!=3: raise RuntimeError('Distinct test accounts required')
    Client=runpy.run_path(str(root/'tools/rls-admin.py'))['Client'];c=Client(a.url)
    try:
        sessions={u:c.login(u) for u in [a.admin,*accounts]};s=Checks(c,sessions)
        for u in sessions:
            ctx=c.get(ACCESS+'/context',sessions[u]);assert ctx.get('release')=='0.10.60' and ctx.get('nativeLogin')==u and ctx.get('identityResolved') is True and ctx.get('nativeAdmin') is (u==a.admin),'Wrong release or identity'
        profiles=[r for r in seed['rows'] if r['kind']=='Profile']
        for team in ('ATLAS','ORION','NOVA'):
            ps=[r['key'] for r in profiles if r['scope']==team]
            for who in [a.admin,*seed['teams'][team]]:
                try:s.team(who,team,ps,who!=a.admin)
                except (RuntimeError,ValueError,KeyError,TypeError) as e:s.check(who+' '+team+' native roster',False,str(e) if isinstance(e,RuntimeError) else type(e).__name__)
            code,b=s.call(a.admin,'/api/com.hlx.standup/server-rls/team-readers/'+quote(team,safe=''))
            try:
                o=json.loads(b); ok=isinstance(o,dict) and o.get('team')==team and o.get('previewOnly') is True and set(o.get('readers',[]))==set(seed['teams'][team]) and set(o.get('profiles',[]))==set(ps)
            except (ValueError,TypeError):ok=False
            s.check('Administrator Java reader union '+team,code==200 and ok,details(code,b))
            for who in accounts:
                for pk in ps:s.membership(who,pk,who in seed['teams'][team])
        if a.write_test:
            print('WRITE TEST: use only with no concurrent writers. Name values will be restored; modification timestamps may change.')
            if input('Type YES to confirm disposable sandbox and exclusive access: ')!='YES':raise RuntimeError('Write test cancelled; no writes performed')
            for kind,key in [('Team','ATLAS'),('Profile','ATLAS-DAILY')]:
                r=next(r for r in seed['rows'] if r['kind']==kind and r['key']==key)
                s.actual_write(a.admin,accounts[0],accounts[1],r)
        else:print('Write test not run (default read-only).')
        print('Failures:',s.failed);return 1 if s.failed else 0
    finally:c.close()
if __name__=='__main__':
    try:sys.exit(main())
    except (RuntimeError,ValueError,OSError,AssertionError,KeyError) as e:
        print('ERROR:',str(e) if isinstance(e,(RuntimeError,AssertionError)) else type(e).__name__,file=sys.stderr);sys.exit(2)
