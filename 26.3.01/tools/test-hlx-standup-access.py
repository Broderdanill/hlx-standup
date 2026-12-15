#!/usr/bin/env python3
"""HLX Standup 0.10.69 acceptance diagnostics. Run from SDK root. Standard library only.
Default read-only. --write-tests performs disposable native submissions and same-value
settings PUTs in a confirmed sandbox. Never overwrites an existing personal avatar.
"""
import argparse, base64, collections, copy, json, os, re, runpy, sys, uuid
from pathlib import Path
from urllib.parse import quote, urlencode

BASE='/api/rx/application/record/recordinstance'
PREFIX='com.hlx.standup:Helix Standup '
ACCESS='/api/com.hlx.standup/server-access'
RLS='/api/com.hlx.standup/server-rls'
KEY=536870913; NAME=536870914; CAT=536870915; SCOPE=536870916; VER=536870918; ENABLED=536870919; REV=536871000
ACL=536871090; LOGIN=536871014; AVATAR=536871015; TEAM=536871016; PROFILE=536871017; STATUS=536871018; FULLNAME=536871038
# Two small real JPEG images embedded at generation time.
IMAGES=['data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAQABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDnaKKK+rPlj//Z', 'data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAQABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDPooor5M+xP//Z']

def value(row,f):
    if not isinstance(row,dict): return None
    if str(f) in row:
        v=row[str(f)]; return v.get('value') if isinstance(v,dict) else v
    v=row.get('fieldInstances',{}).get(str(f),{})
    return v.get('value') if isinstance(v,dict) else v

def rid(row): return str(row.get('id') or value(row,379) or '')
def safe(s):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',s): raise ValueError('Unsafe fixture identifier')
    return s

def path(kind,ident): return BASE+'/'+quote(PREFIX+kind,safe='')+'/'+quote(safe(ident),safe='')
def qual(f,v): return f"'{f}' = \"{safe(v)}\""
def payload(kind,fields,ident=None):
    out={'resourceType':'com.bmc.arsys.rx.services.record.domain.RecordInstance','recordDefinitionName':PREFIX+kind,'fieldInstances':{str(k):{'resourceType':'com.bmc.arsys.rx.services.record.domain.FieldInstance','id':k,'value':v} for k,v in fields.items()}}
    if ident: out['id']=ident
    return out

def avatar_scope(login):
    h=2166136261
    bs=login.encode('utf-16-le')
    for i in range(0,len(bs),2): h=((h^int.from_bytes(bs[i:i+2],'little'))*16777619)&0xffffffff
    return 'AVATAR-'+format(h,'08x')

def status_detail(code,body):
    # Never include response body, cookies, credentials, avatar or field values in report.
    try:
        j=json.loads(body); entries=j if isinstance(j,list) else [j]; nums=[str(x.get('messageNumber')) for x in entries if isinstance(x,dict) and isinstance(x.get('messageNumber'),int)]
    except (ValueError,TypeError): nums=[]
    return 'HTTP '+str(code)+(' ARERR '+','.join(nums) if nums else '')

class Suite:
    def __init__(self,c,sessions,admin): self.c=c; self.sessions=sessions; self.admin=admin; self.results=[]; self.pending=set()
    def result(self,name,status,detail=''):
        self.results.append({'test':name,'status':status,'detail':detail}); print(f'{status}: {name}'+(' — '+detail if detail else ''),flush=True)
    def check(self,name,ok,detail=''): self.result(name,'PASS' if ok else 'FAIL',detail); return ok
    def call(self,who,p,method='GET',data=None):
        return self.c.call(p,self.sessions[who],data,method=method)
    def obj(self,who,p):
        code,b=self.call(who,p)
        if code!=200: return code,None,status_detail(code,b)
        try: d=json.loads(b); assert isinstance(d,dict)
        except (ValueError,AssertionError): return code,None,'Invalid JSON object'
        return code,d,'HTTP 200'
    def page(self,who,kind,q,fields='379'):
        params={'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':PREFIX+kind,'queryExpression':q,'propertySelection':fields,'pageSize':'100','startIndex':'0'}
        code,b=self.call(who,'/api/rx/application/datapage?'+urlencode(params))
        if code!=200: return code,None,status_detail(code,b)
        try: d=json.loads(b)['data']; assert isinstance(d,list) and all(isinstance(x,dict) for x in d)
        except (ValueError,KeyError,TypeError,AssertionError): return code,None,'Invalid DataPage'
        return code,d,'HTTP 200; rows='+str(len(d))
    def reads(self,who,kind,ident,allowed,tag):
        code,obj,detail=self.obj(who,path(kind,ident))
        self.check(tag+' / direct ID',code==200 and obj is not None and rid(obj)==ident if allowed else code in (403,404),detail)
        code,rows,detail=self.page(who,kind,qual(379,ident))
        self.check(tag+' / DataPage',code==200 and rows is not None and len(rows)==1 and rid(rows[0])==ident if allowed else code in (403,404) or code==200 and rows==[],detail)
        if allowed and who!=self.admin and obj is not None: self.check(tag+' / ACL hidden',value(obj,ACL) in (None,''))
        return obj
    def section(self,name,fn):
        print('\n=== '+name+' ===',flush=True)
        try: fn()
        except Exception as e: self.result(name,'ERROR',type(e).__name__+'; section interrupted (no raw response logged)')
    def cleanup(self,kind,key):
        if (kind,key) not in self.pending:
            self.result('Cleanup '+kind,'SKIP','No verified fresh submission attempted'); return
        code,rows,detail=self.page(self.admin,kind,qual(KEY,key))
        if code!=200 or rows is None or len(rows)>1:
            self.result('Cleanup '+kind,'ERROR',detail+'; key '+key); return
        if not rows: self.result('Cleanup '+kind,'PASS','No synthetic record found'); return
        ident=rid(rows[0]); code,obj,detail=self.obj(self.admin,path(kind,ident))
        if code!=200 or obj is None or value(obj,KEY)!=key:
            self.result('Cleanup '+kind,'ERROR','Key verification failed; no deletion; key '+key); return
        code,b=self.call(self.admin,path(kind,ident),'DELETE')
        c,rows,d=self.page(self.admin,kind,qual(KEY,key))
        self.check('Cleanup '+kind,code in (200,204) and c==200 and rows==[],status_detail(code,b)+'; key '+key)
    def submit(self,who,kind,fields,tag):
        key=fields[KEY]; code,rows,d=self.page(self.admin,kind,qual(KEY,key))
        if code!=200 or rows!=[]:
            self.result(tag,'BLOCKED','Fresh unique key not verified'); return None
        self.pending.add((kind,key))
        code,b=self.call(who,BASE,'POST',payload(kind,fields)); ok=self.check(tag,200<=code<300,status_detail(code,b))
        c,rows,d=self.page(self.admin,kind,qual(KEY,key))
        if c!=200 or rows is None or len(rows)!=1:
            self.check(tag+' / persisted',False,d); return None
        ident=rid(rows[0]); c,obj,d=self.obj(self.admin,path(kind,ident))
        if not self.check(tag+' / persisted',c==200 and obj is not None and value(obj,KEY)==key and value(obj,2)==who,d): return None
        return ident if ok else None
    def same_value(self,who,kind,ident,field,current,allowed,tag):
        code,b=self.call(who,path(kind,ident),'PUT',payload(kind,{field:current},ident))
        self.check(tag,200<=code<300 if allowed else code in (403,404),status_detail(code,b))

def common(key,name,category,scope): return {KEY:key,NAME:name,CAT:category,SCOPE:scope,VER:1,ENABLED:'Y',REV:uuid.uuid4().hex,8:name}
def fresh_key(): return 'HSQA-'+uuid.uuid4().hex

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,default=Path.cwd()); p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008')); p.add_argument('--admin',default='dice'); p.add_argument('--confirm-sandbox',action='store_true'); p.add_argument('--write-tests',action='store_true'); p.add_argument('--report',type=Path,default=Path('/tmp/hlx-standup-access-0.10.69.json')); a=p.parse_args()
    if not a.confirm_sandbox: p.error('--confirm-sandbox required')
    root=a.root.resolve(); A=runpy.run_path(str(root/'tools/rls-admin.py')); seed=json.loads((root/'app/demo/fresh-rls-seeds.json').read_text()); accounts=seed['accounts']; rows=seed['rows']
    if len(accounts)!=2 or len({x.casefold() for x in [a.admin,*accounts]})!=3: p.error('Three distinct accounts required')
    c=A['Client'](a.url); s=None
    try:
        sessions={u:c.login(u) for u in [a.admin,*accounts]}; s=Suite(c,sessions,a.admin)
        for u in sessions:
            ctx=c.get(ACCESS+'/context',sessions[u]); assert ctx.get('release')=='0.10.69' and ctx.get('nativeLogin')==u and ctx.get('identityResolved') is True and ctx.get('nativeAdmin') is (u==a.admin), 'Wrong release or identity'
            s.result('Identity '+u,'PASS')
        def audit():
            x=c.get(RLS+'/status',sessions[a.admin]); s.check('21 ordinary native definition metadata',x.get('nativeWorkflowMetadata') is True and x.get('nativeDefinitions')=={k:True for k in A['KINDS']})
            for u in accounts:
                code,b=s.call(u,RLS+'/status'); s.check(u+' admin audit denied',code==403,status_detail(code,b))
        s.section('Metadata',audit)
        available={}
        def read_seeds():
            for r in rows:
                kind,key,ident=r['kind'],r['key'],r['id']; tag=kind+' '+key
                code,obj,d=s.obj(a.admin,path(kind,ident)); pc,pr,pd=s.page(a.admin,kind,qual(379,ident))
                if not s.check('Admin control '+tag,code==200 and obj is not None and rid(obj)==ident and value(obj,KEY)==key and pc==200 and pr is not None and len(pr)==1 and rid(pr[0])==ident,d+' / '+pd):
                    for u in accounts:s.result(u+' '+tag,'BLOCKED','Administrator positive control missing')
                    continue
                available[(kind,key)]=(r,obj)
                s.check('Admin seed ACL '+tag,set((value(obj,ACL) or '').split(','))-{''}==set(r['readers']))
                for u in accounts:s.reads(u,kind,ident,u in r['readers'],u+' '+tag)
        s.section('Seed records (protected fixtures and global UI texts)',read_seeds)
        def discovery():
            # Public directory is a separate projection. Never require public access to private headers.
            expected={(r['kind'].upper(),r['key'],r['scope']) for r in rows if r['kind'] in ('Team','Profile')}
            for u in accounts:
                code,data,d=s.page(u,'Directory','',f'379,{KEY},{NAME},{CAT},{SCOPE},{ENABLED}')
                found={(value(r,CAT),value(r,KEY),value(r,SCOPE)) for r in data or []}
                s.check(u+' current public directory',code==200 and data is not None and expected<=found,d+'; missing seeded entries='+str(len(expected-found)))
                for r in [x for x in rows if x['kind']=='Profile']:
                    if ('Profile',r['key']) not in available:continue
                    code,obj,d=s.obj(u,ACCESS+'/membership/'+quote(r['key'],safe=''))
                    s.check(u+' server membership '+r['key'],code==200 and obj is not None and obj.get('member') is (u in r['readers']),d)
        s.section('Discovery and membership',discovery)
        for kind in ('Meeting','Meeting Participant Result','Help'):
            s.result('Actual historical '+kind,'SKIP','No historical seed in 0.10.69; empty results cannot prove protection')
        if not a.write_tests:
            for name in ('Settings PUT','Membership application','Avatar create/change/remove/cross-account'):s.result(name,'SKIP','Use --write-tests in disposable sandbox')
        else:
            def settings():
                for kind,key in [('Team','ATLAS'),('Profile','ATLAS-DAILY'),('Profile','ATLAS-SPRINT')]:
                    if (kind,key) not in available:s.result(kind+' '+key,'BLOCKED','Seed control missing');continue
                    r,obj=available[(kind,key)];ident=r['id'];current=value(obj,NAME)
                    if not isinstance(current,str):s.result(kind+' '+key,'BLOCKED','Missing Name');continue
                    for u in reversed(accounts):s.same_value(u,kind,ident,NAME,current,u in r['readers'],u+' same-value settings PUT '+key)
                    code,after,d=s.obj(a.admin,path(kind,ident));s.check('Settings unchanged '+key,code==200 and after is not None and value(after,NAME)==current and value(after,ACL)==value(obj,ACL),d)
            s.section('Settings write authorization (same-value PUT)',settings)
            def join():
                member,outsider=accounts; key=fresh_key(); target='ATLAS-DAILY'
                if ('Profile',target) not in available:s.result('Apply to team','BLOCKED','Seed control missing');return
                try:
                    fields=common(key,'Membership request','JOIN','JOIN-P-'+target);fields.update({LOGIN:outsider,FULLNAME:outsider,STATUS:'pending',TEAM:'ATLAS',PROFILE:target})
                    ident=s.submit(outsider,'Membership Request',fields,'Outsider submits own membership application')
                    if not ident:
                        for n in ('Applicant reads own request','Team member reads request','Approval and ACL propagation'):s.result(n,'BLOCKED','Application creation failed');return
                    s.reads(outsider,'Membership Request',ident,True,'Applicant reads own request');s.reads(member,'Membership Request',ident,False,'Initial request not visible to unrelated reader')
                    # No approval of a real team: would change memberships and ACLs. Test in browser separately.
                    s.result('Approval and live ACL propagation','MANUAL','Approve a separate application and verify new access, then remove membership')
                finally:s.cleanup('Membership Request',key)
            s.section('Membership application',join)
            def avatars():
                for owner,other in (accounts,accounts[::-1]):
                    scope=avatar_scope(owner);key=fresh_key();code,existing,d=s.page(a.admin,'User Profile',qual(SCOPE,scope))
                    ec,legacy,ld=s.page(a.admin,'Event',qual(SCOPE,scope))
                    if code!=200 or existing is None or ec!=200 or legacy is None or existing or legacy:
                        s.result(owner+' avatar lifecycle','SKIP','Existing avatar or lookup not verified; no existing avatar overwritten');continue
                    try:
                        fields=common(key,'Personal avatar','AVATAR',scope);fields.update({LOGIN:owner,AVATAR:IMAGES[0]})
                        ident=s.submit(owner,'User Profile',fields,owner+' create own avatar')
                        if not ident:
                            for n in ('read own','change own','remove own','other cannot change','other cannot remove'):s.result(owner+' avatar '+n,'BLOCKED','Owner submit failed')
                            continue
                        s.reads(owner,'User Profile',ident,True,owner+' read own avatar')
                        def verify(expected,tag):
                            code,o,d=s.obj(a.admin,path('User Profile',ident));actual=value(o,AVATAR) if o else None
                            return s.check(tag,code==200 and o is not None and value(o,2)==owner and value(o,LOGIN)==owner and (actual==expected or expected=='' and actual is None),d)
                        verify(IMAGES[0],owner+' initial avatar persisted')
                        for who,image,allowed,tag in [(other,IMAGES[1],False,'other cannot change'),(owner,IMAGES[1],True,'change own'),(other,'',False,'other cannot remove'),(owner,'',True,'remove own')]:
                            code,b=s.call(who,path('User Profile',ident),'PUT',payload('User Profile',{AVATAR:image},ident));s.check(owner+' avatar '+tag,200<=code<300 if allowed else code in (403,404),status_detail(code,b))
                            # Denied attempts must not mutate; verify expected value after each attempt.
                            expected=IMAGES[0] if tag=='other cannot change' else IMAGES[1] if tag in ('change own','other cannot remove') else ''
                            verify(expected,owner+' avatar readback '+tag)
                            if allowed:
                                cc,ob,dd=s.obj(owner,path('User Profile',ident));v=value(ob,AVATAR) if ob else None;s.check(owner+' own session readback '+tag,cc==200 and ob is not None and (v==expected or expected=='' and v is None),dd)
                        s.result(owner+' avatar UI','MANUAL','Upload, replace and remove via browser; confirm after reload and for another team member')
                    finally:s.cleanup('User Profile',key)
            s.section('Own avatar lifecycle',avatars)
        s.result('Browser access and rendering','MANUAL','See checklist; API checks do not prove component UI behavior')
    except Exception as e:
        if s:s.result('Preflight or fatal error','ERROR',type(e).__name__)
        else:print('ERROR: login/setup failed: '+type(e).__name__,file=sys.stderr)
        if not s:return 2
    finally:c.close()
    counts=collections.Counter(r['status'] for r in s.results); print('\nSUMMARY: '+json.dumps(dict(counts),sort_keys=True),flush=True)
    # Explicit report path; create new file owner-only, refuse overwrite/symlinks.
    try:
        fd=os.open(a.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as f:json.dump({'release':'0.10.69','writeTests':a.write_tests,'summary':dict(counts),'results':s.results},f,indent=2);f.write('\n')
        print('Report:',a.report)
    except FileExistsError:print('Report already exists; choose a different --report path. Console results retained.');return 2
    return 1 if any(counts[x] for x in ('FAIL','ERROR','BLOCKED')) else 0

if __name__=='__main__':sys.exit(main())
