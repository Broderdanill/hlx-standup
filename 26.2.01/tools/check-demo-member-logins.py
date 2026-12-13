#!/usr/bin/env python3
"""Read exact imported fixture Member Login values. Supports 0.10.26 and 0.10.34. No writes."""
import argparse, hashlib, json, os, runpy, sys
from pathlib import Path
from urllib.parse import quote
BASE='/api/rx/application/record/recordinstance'
RECORD='com.hlx.standup:Helix Standup Team Member'
ACCESS='/api/com.hlx.standup/server-access'
RLS='/api/com.hlx.standup/server-rls'
LOGIN=536871039; MID=536871037; SCOPE=536870916; KEY=536870913; ACL=536871090
MISSING=object()
def value(row,f):
    if str(f) in row: v=row[str(f)]
    else:
        fields=row.get('fieldInstances',{})
        if isinstance(fields,dict): v=fields.get(str(f),MISSING)
        elif isinstance(fields,list): v=next((x for x in fields if isinstance(x,dict) and str(x.get('id',x.get('fieldId')))==str(f)),MISSING)
        else: raise ValueError('Invalid fieldInstances')
    if isinstance(v,dict): return v.get('value',MISSING)
    return v

def describe(v,known):
    if v is MISSING: return '<missing>'
    if v is None:return 'JSON null'
    if isinstance(v,str):
        # Only echo demo accounts and recognized null markers. Unknown values stay private.
        if v in known or v.strip().casefold() in ('','null','none','$null$','undefined','<null>','\\null') or (',' in v and all(x in known for x in v.split(','))):return repr(v)
        return 'unexpected string len='+str(len(v))+' sha256='+hashlib.sha256(v.encode()).hexdigest()[:12]
    return 'unexpected type '+type(v).__name__

def valid(v,expected):
    # Missing field, JSON null and actual empty string are empty. Do not silently normalize literal placeholders.
    return (v is MISSING or v is None or v=='') if expected is None else isinstance(v,str) and v==expected

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default='dice');p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:
        assert valid(value({'fieldInstances':{str(LOGIN):{'value':None}}},LOGIN),None)
        assert valid(value({},LOGIN),None)
        assert valid(value({'fieldInstances':[{ 'id':LOGIN,'value':'test_user'}]},LOGIN),'test_user')
        assert not valid('null',None) and not valid('test_user',None) and not valid('test_user,test_user2','test_user')
        assert describe('test_user,test_user2',{'test_user','test_user2'})=="'test_user,test_user2'"
        assert 'private-value' not in describe('private-value',set())
        print('PASS 8 representation/fixture privacy assertions');return 0
    if not a.confirm_sandbox:p.error('--confirm-sandbox required')
    root=a.root.resolve();seed=runpy.run_path(str(root/'tools/stage-fresh-rls.py'));_,_,rows=seed['seed_signature']((root/'app/definitions/db/record/Helix Standup Team Member.data').read_text());known=set(seed['ACCOUNTS']);expected=seed['MEMBER_LOGINS'];teams=seed['TEAM_LOGINS']
    if len(rows)!=16 or len(expected)!=4:raise RuntimeError('Unexpected fixture; use clean 0.10.26/27 package')
    client=runpy.run_path(str(root/'tools/rls-admin.py'))['Client'](a.url);failed=0
    try:
        token=client.login(a.admin);ctx=client.get(ACCESS+'/context',token)
        if ctx.get('nativeAdmin') is not True or ctx.get('release') not in ('0.10.26','0.10.34'):raise RuntimeError('Expected administrator on 0.10.26/27')
        print('Release:',ctx['release'],'— GET-only fixture check')
        for row in sorted(rows,key=lambda r:r[MID]):
            ident=row[379];mid=row[MID];team=row[SCOPE];exp=expected.get(mid)
            status,body=client.call(BASE+'/'+quote(RECORD,safe='')+'/'+quote(ident,safe=''),token)
            if status!=200:
                print('FAIL',mid,'HTTP',status);failed+=1;continue
            obj=json.loads(body)
            if (obj.get('id') or value(obj,379))!=ident or value(obj,MID)!=mid or value(obj,SCOPE)!=team or value(obj,KEY)!=row[KEY]:
                print('FAIL',mid,'fixture identity mismatch');failed+=1;continue
            actual=value(obj,LOGIN);acl=value(obj,ACL);ok=valid(actual,exp);failed+=not ok
            same_as_acl=isinstance(actual,str) and bool(actual) and actual==acl
            print(('PASS' if ok else 'FAIL'),mid,'expected='+describe(exp,known),'actual='+describe(actual,known),'same-as-ACL='+str(same_as_acl))
        for team in ('ATLAS','ORION','NOVA','FLUX'):
            status,body=client.call(RLS+'/team-readers/'+quote(team,safe=''),token)
            if status==200:
                obj=json.loads(body);readers=obj.get('readers');ok=isinstance(readers,list) and all(isinstance(x,str) for x in readers) and len(readers)==len(teams[team]) and set(readers)==set(teams[team]);detail=', '.join(describe(x,known) for x in readers) if isinstance(readers,list) else obj.get('error','invalid response')
            else:ok=False;detail='HTTP '+str(status)
            failed+=not ok;print(('PASS' if ok else 'FAIL'),team,'Java readers:',detail)
        print('Failures:',failed,'— no records modified');return int(bool(failed))
    finally:client.close()
if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as e: print('ERROR:',str(e) if isinstance(e,RuntimeError) else type(e).__name__,file=sys.stderr);sys.exit(2)
