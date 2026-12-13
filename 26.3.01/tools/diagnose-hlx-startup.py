#!/usr/bin/env python3
"""Read-only HLX Standup 0.10.34 startup / fixture diagnostic.
Run from installed SDK root. Never modifies records, never logs raw responses.
Extra records are reported, not deleted. GET DataPage uses the UI field selection;
actual browser POST transport must be checked separately if GET succeeds.
"""
import argparse
import collections
import json
import os
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import quote, urlencode

BASE='/api/rx/application/datapage'
ACCESS='/api/com.hlx.standup/server-access'
RLS='/api/com.hlx.standup/server-rls'
PREFIX='com.hlx.standup:Helix Standup '
ID=379; KEY=536870913; CAT=536870915; SCOPE=536870916; ENABLED=536870919
REV=536871000; C1=536871001; C2=536871002; C3=536871003; POS=536871040; ACL=536871090

def value(row, field):
    if not isinstance(row, dict): return None
    for fields in [row]+[row.get(k) for k in ('fieldInstances','fieldValues','values','fields')]:
        if isinstance(fields,dict): v=fields.get(str(field),fields.get(field))
        elif isinstance(fields,list): v=next((x for x in fields if isinstance(x,dict) and str(x.get('fieldId',x.get('id',x.get('fieldDefinitionId'))))==str(field)),None)
        else: continue
        if v is not None: return v.get('value') if isinstance(v,dict) else v
    return None

def safe(s):
    if not isinstance(s,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,90}',s): raise ValueError('Unsafe or absent native key/revision')
    return s

def eq(field, s): return f"'{field}' = \"{safe(s)}\""

def selection(root):
    """Use exactly the installed component's nativeSelection map, not all record fields."""
    schema=(root/'app/src/shared/native-schema.ts').read_text()
    port=(root/'app/src/shared/record-port.ts').read_text()
    n=json.loads(schema.split('export const N=',1)[1].split(' as const;',1)[0])
    fields=json.loads(schema.split('export const nativeFields:Record<string,NativeKey[]>=',1)[1].split(';',1)[0])
    common=json.loads(re.sub(r'(\w+)\s*:',r'"\1":',port.split('export const F = ',1)[1].split(';',1)[0]))
    legacy={'Team','Profile','Template','Event','Text'}
    return {kind:[v for k,v in common.items() if k!='json' or kind in legacy]+[n[k] for k in keys] for kind,keys in fields.items()}

def child_specs(row):
    cat=value(row,CAT)
    if cat=='TEAM': return [('Team Member',C1)]
    if cat=='TEMPLATE': return [('Template Question',C1)]
    if cat=='PROFILE': return [('Profile Question',C1),('Profile Inactive Member',C2)]+([('Team Member',C3)] if value(row,C3) not in (None,'') else [])
    if cat=='TEXT': return [('Text Value',C1)]
    return []

def count_value(v):
    if v in (None,'') or isinstance(v,bool): raise ValueError('Missing child count')
    n=int(v)
    if n<0 or n>1000 or float(v)!=n: raise ValueError('Invalid child count')
    return n

def valid_positions(rows,n):
    try: return len(rows)==n and sorted(count_value(value(x,POS)) for x in rows)==list(range(n))
    except (ValueError,TypeError,OverflowError): return False

class Diagnostic:
    def __init__(self,c,sessions,admin,sel,status_detail):
        self.c=c; self.sessions=sessions; self.admin=admin; self.sel=sel; self.status_detail=status_detail; self.results=[]
    def log(self,status,tag,detail=''):
        self.results.append(dict(status=status,test=tag,detail=detail));print(f'{status}: {tag}'+(' — '+detail if detail else ''),flush=True)
    def check(self,ok,tag,detail=''):
        self.log('PASS' if ok else 'FAIL',tag,detail);return ok
    def obj(self,who,path):
        code,b=self.c.call(path,self.sessions[who]);detail=self.status_detail(code,b)
        if code!=200:return None,detail
        try:
            obj=json.loads(b)
            if not isinstance(obj,dict):raise ValueError()
            return obj,detail
        except (ValueError,TypeError):return None,detail+' invalid JSON object'
    def page(self,who,kind,q,fields,limit=500):
        rows=[];seen=set()
        for offset in range(0,limit+100,100):
            args={'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':PREFIX+kind,'queryExpression':q,'propertySelection':','.join(map(str,fields)),'pageSize':'100','startIndex':str(offset),'sortBy':'1'}
            code,b=self.c.call(BASE+'?'+urlencode(args),self.sessions[who]);detail=self.status_detail(code,b)
            if code!=200:return None,detail
            try:
                data=json.loads(b)['data']
                if not isinstance(data,list) or len(data)>100:raise ValueError()
                for r in data:
                    ident=value(r,ID)
                    if not ident or str(ident) in seen:raise ValueError()
                    seen.add(str(ident));rows.append(r)
            except (ValueError,KeyError,TypeError):return None,detail+' malformed page, missing or duplicate 379'
            if len(rows)>limit:return None,detail+' exceeds diagnostic row limit'
            if len(data)<100:return rows,detail+'; rows='+str(len(rows))
        return None,'Incomplete pagination'
    def probe(self,who,kind,q,tag,limit=500):
        minimal,md=self.page(who,kind,q,[ID],limit)
        rows,fd=self.page(who,kind,q,self.sel[kind],limit)
        self.check(minimal is not None,tag+' ID-only GET',md)
        self.check(rows is not None,tag+' UI-field GET',fd)
        if minimal is not None and rows is not None:
            self.check({str(value(r,ID)) for r in minimal}=={str(value(r,ID)) for r in rows},tag+' same visible IDs')
        if rows is None and minimal is not None:
            # Isolate field-level failures with single field probes, without printing values.
            for f in self.sel[kind]:
                if f==ID:continue
                result,detail=self.page(who,kind,q,[ID,f],limit)
                if result is None:self.log('FAIL',tag+' field '+str(f),detail)
        return rows
    def hydrate(self,who,kind,rows):
        if rows is None:
            self.log('BLOCKED',who+' '+kind+' hydration','Parent query failed');return
        for i,r in enumerate(rows,1):
            tag=f'{who} {kind} parent #{i}'
            rev=value(r,REV); key=value(r,KEY)
            if not rev:
                try: json.loads(value(r,536870917));self.log('REVIEW',tag,'Legacy JSON fallback; not a native revision')
                except (TypeError,ValueError):self.log('FAIL',tag,'Missing revision and invalid legacy JSON')
                continue
            try: safe(str(rev));safe(str(key))
            except ValueError as e:self.log('FAIL',tag,str(e));continue
            for child,f in child_specs(r):
                try: n=count_value(value(r,f))
                except (ValueError,TypeError,OverflowError):self.log('FAIL',tag+' '+child,'Invalid child count in '+str(f));continue
                if not n:continue
                q='('+eq(SCOPE,str(key))+' AND '+eq(REV,str(rev))+')'
                data=self.probe(who,child,q,tag+' '+child,2000)
                if data is None:continue
                enabled=[x for x in data if value(x,ENABLED)=='Y']
                actual=[x for x in enabled if str(value(x,SCOPE))==str(key) and str(value(x,REV))==str(rev)]
                self.check(valid_positions(actual,n),tag+' '+child+' hydrate',f'expected={n}; matching enabled={len(actual)}; positions must be 0..{n-1}')
    def startup(self,who,seed):
        print('\n=== Startup GET controls: '+who+' ===',flush=True)
        for kind in ('Team','Template','Profile'):
            rows=self.probe(who,kind,'',who+' '+kind)
            if rows is not None:
                expected={r['id'] for r in seed if r['kind']==kind and (who==self.admin or who in r['readers'])}
                actual={str(value(r,ID)) for r in rows}
                self.check(expected<=actual,who+' '+kind+' expected visible fixture subset',f'expected={len(expected)}; missing={len(expected-actual)}')
                unexpected={r['id'] for r in seed if r['kind']==kind and who!=self.admin and who not in r['readers']} & actual
                self.check(not unexpected,who+' '+kind+' protected fixture isolation',f'unexpected={len(unexpected)}')
            self.hydrate(who,kind,rows)
        # loadTexts catches errors; report separately from the fatal bootstrap trio.
        text=self.probe(who,'Text',eq(SCOPE,'GLOBAL'),who+' Text (optional startup configuration)')
        self.hydrate(who,'Text',text)
    def current_team_readers(self,team):
        """Independent native GET calculation of current roster, including explicit
        Profile revisions. Empty/duplicate/incomplete data is not a grant."""
        who=self.admin
        teams,_=self.page(who,'Team',eq(KEY,team),self.sel['Team'])
        if teams is None or len(teams)!=1 or value(teams[0],ENABLED)!='Y':raise ValueError('Missing active team')
        t=teams[0];profiles,_=self.page(who,'Profile',eq(SCOPE,team),self.sel['Profile'])
        if profiles is None:raise ValueError('Profile query failed')
        readers=set();seen=set();profile_keys=set()
        for p in profiles:
            if value(p,ENABLED)!='Y':continue
            pk=safe(value(p,KEY));rev=safe(value(p,REV))
            if pk in profile_keys or value(p,CAT)!='PROFILE' or value(p,536871016) not in (None,'',team):raise ValueError('Invalid profile')
            profile_keys.add(pk)
            explicit=value(p,C3) not in (None,'');header=p if explicit else t;scope=pk if explicit else team
            rev=safe(value(header,REV));n=count_value(value(header,C3 if explicit else C1));ref=(scope,rev)
            if ref in seen:continue
            seen.add(ref);rows,_=self.page(who,'Team Member',eq(SCOPE,scope)+' AND '+eq(REV,rev),self.sel['Team Member'],2000)
            if rows is None:raise ValueError('Roster query failed')
            rows=[x for x in rows if value(x,ENABLED)=='Y']
            if not valid_positions(rows,n):raise ValueError('Incomplete roster')
            ids=set();logins=set()
            for x in rows:
                ident=value(x,536871037);login=value(x,536871039)
                if not isinstance(ident,str) or not ident or ident in ids or value(x,CAT)!='NATIVE' or value(x,SCOPE)!=scope or value(x,REV)!=rev or value(x,536871016)!=team or (value(x,536871017) or '')!=(pk if explicit else ''):raise ValueError('Invalid roster child')
                ids.add(ident)
                if login not in (None,''):
                    if not isinstance(login,str) or not login.strip() or login in logins or len(login)>150 or any(ord(c)<32 for c in login):raise ValueError('Invalid member login')
                    logins.add(login)
            readers.update(logins)
        return readers,[('Team',t)]+[('Profile',p) for p in profiles if value(p,ENABLED)=='Y']
    def inventory(self,actual,seeds):
        a={(r['kind'],r['id'],r['key']) for r in actual};e={(r['kind'],r['id'],r['key']) for r in seeds}
        self.check(e<=a,'All known installation fixtures still present',f'expected={len(e)}; actual={len(a)}; missing={len(e-a)}')
        extra=collections.Counter(k for k,_,_ in a-e)
        self.log('REVIEW' if extra else 'PASS','Additional records',json.dumps(extra,sort_keys=True)+'; not classified as a security failure or automatically authorized')
    def seeds(self,rows):
        for r in rows:
            kind=r['kind'];ident=safe(r['id']);tag=kind+' '+r['key']
            p='/api/rx/application/record/recordinstance/'+quote(PREFIX+kind,safe='')+'/'+quote(ident,safe='')
            control,d=self.obj(self.admin,p)
            if not self.check(control is not None and str(control.get('id') or value(control,ID))==ident and value(control,KEY)==r['key'],'Admin control '+tag,d):continue
            self.check(set((value(control,ACL) or '').split(','))-{''}==set(r['readers']),'Admin fixture ACL '+tag)
            for who,t in self.sessions.items():
                if who==self.admin:continue
                allowed=who in r['readers'];status,b=self.c.call(p,t);detail=self.status_detail(status,b)
                obj=None
                if status==200:
                    try:obj=json.loads(b)
                    except ValueError:pass
                ok=isinstance(obj,dict) and str(obj.get('id') or value(obj,ID))==ident if allowed else status in (403,404)
                self.check(status==200 and ok if allowed else ok,who+' '+tag+' ID',detail)
                data,det=self.page(who,kind,eq(ID,ident),[ID]);self.check(data is not None and [str(value(x,ID)) for x in data]==([ident] if allowed else []) or not allowed and data is None and re.match(r'^HTTP (403|404)\b',det) is not None,who+' '+tag+' DataPage',det)
                if allowed and isinstance(obj,dict):self.check(value(obj,ACL) in (None,''),who+' '+tag+' ACL hidden')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default='dice');p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--all-seeds',action='store_true');p.add_argument('--report',type=Path);a=p.parse_args()
    if not a.confirm_sandbox:p.error('--confirm-sandbox required')
    root=a.root.resolve(); A=runpy.run_path(str(root/'tools/rls-admin.py')); old=runpy.run_path(str(root/'tools/test-hlx-standup-access.py')); doc=json.loads((root/'app/demo/fresh-rls-seeds.json').read_text()); accounts=doc['accounts'];rows=doc['rows'];sel=selection(root)
    if len(accounts)!=2 or len({x.casefold() for x in [a.admin,*accounts]})!=3:p.error('Three distinct accounts required')
    c=A['Client'](a.url);d=None
    try:
        sessions={u:c.login(u) for u in [a.admin,*accounts]};d=Diagnostic(c,sessions,a.admin,sel,old['status_detail'])
        for who,t in sessions.items():
            x=c.get(ACCESS+'/context',t)
            if not d.check(x.get('release')=='0.10.34' and x.get('nativeLogin')==who and x.get('identityResolved') is True and x.get('nativeAdmin') is (who==a.admin),'Identity '+who):raise RuntimeError('Unexpected identity/release; stopped')
        admin=sessions[a.admin];status=c.get(RLS+'/status',admin);d.check(status.get('nativeWorkflowMetadata') is True and status.get('nativeDefinitions')=={k:True for k in A['KINDS']},'Native definition audit')
        try:d.inventory(A['inventory'](c,admin),rows)
        except Exception as e:d.log('ERROR','Inventory',type(e).__name__+'; continuing startup checks')
        for who in sessions:
            try:d.startup(who,rows)
            except Exception as e:d.log('ERROR','Startup '+who,type(e).__name__+'; next account')
        for team,seed_readers in doc['teams'].items():
            try:readers,parents=d.current_team_readers(team)
            except (ValueError,TypeError) as e:
                d.log('FAIL','Current native roster '+team,str(e));d.log('BLOCKED','Java reader union '+team,'Independent roster invalid');continue
            if readers!=set(seed_readers):d.log('REVIEW','Roster changed since seed '+team,'Current native roster used, not fixture membership')
            for kind,parent in parents:
                rid=safe(str(value(parent,ID)));obj,det=d.obj(a.admin,'/api/rx/application/record/recordinstance/'+quote(PREFIX+kind,safe='')+'/'+quote(rid,safe=''))
                actual=set((value(obj,ACL) or '').split(','))-{''} if obj is not None else None
                d.check(actual==readers,'Current roster matches protected ACL '+kind+' '+str(value(parent,KEY)),det+'; expected count='+str(len(readers))+'; ACL count='+str(len(actual)) if actual is not None else det)
            obj,detail=d.obj(a.admin,RLS+'/team-readers/'+quote(team,safe=''))
            reason=obj.get('error') if obj else None
            # Only known server diagnostics; never echo arbitrary body content.
            allowed_reasons={'Team unavailable','Invalid team profile','Missing roster count','Invalid roster count','Invalid roster child','Unexpected roster children','Invalid roster','Team membership changed','Too many team profiles'}
            if reason:detail+='; '+(reason if reason in allowed_reasons else 'Server reported native conversion/query error')
            ok=obj is not None and obj.get('team')==team and not reason and isinstance(obj.get('readers'),list) and sorted(obj['readers'])==sorted(readers)
            d.check(ok,'Java reader union '+team,detail)
        if a.all_seeds:d.seeds(rows)
        else:d.log('SKIP','All individual seed ID and DataPage tests','Use --all-seeds if needed')
        d.log('MANUAL','Browser POST transport and rendering','GET checks use the same fields, but do not execute Angular SDK POST or render UI')
    except Exception as e:
        if d is None:print('ERROR:',type(e).__name__,file=sys.stderr);return 2
        d.log('ERROR','Diagnostic stopped',type(e).__name__)
    finally:c.close()
    summary=collections.Counter(r['status'] for r in d.results);print('\nSUMMARY:',json.dumps(summary,sort_keys=True),'— no records modified')
    if a.report:
        with os.fdopen(os.open(a.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump({'release':'0.10.34','summary':summary,'results':d.results},f,indent=2);f.write('\n')
        print('Report:',a.report)
    return int(any(summary[k] for k in ('FAIL','ERROR','BLOCKED')))

if __name__=='__main__':sys.exit(main())
