#!/usr/bin/env python3
"""Read-only inspection of existing standup start commands. No submit/retry/repair.
Run from an existing Helix Standup SDK root, including 0.10.43.
Uses the existing session client and prompts for two passwords; never prints tokens.
"""
import argparse, json, os, re, runpy, sys
from pathlib import Path
from urllib.parse import quote, urlencode

BASE='/api/rx/application/datapage?'
ACCESS='/api/com.hlx.standup/server-access'
PREFIX='com.hlx.standup:Helix Standup '
KEY, BY, ID, CREATED, DISPLAY, PROFILE, TYPE, STATUS, MEETING, ACL, REV = 536870913,2,379,3,1,536871017,536871021,536871018,536871019,536871090,536871000

def value(row,f):
    v=row.get(str(f),row.get('fieldInstances',{}).get(str(f)))
    return v.get('value') if isinstance(v,dict) else v

def qual(f,v):
    if not re.fullmatch(r'[A-Za-z0-9_.@+-]{1,150}',v):raise ValueError('Unsupported login or identifier')
    return f"'{f}' = \"{v}\""

def page(client,session,kind,q,fields):
    rows=[]; seen=set()
    for offset in range(0,1000,100):
        params={'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':PREFIX+kind,'queryExpression':q,'propertySelection':','.join(map(str,fields)),'pageSize':'100','startIndex':str(offset)}
        code,b=client.call(BASE+urlencode(params),session)
        if code!=200:return code,None
        data=json.loads(b)['data']
        if not isinstance(data,list) or len(data)>100:raise ValueError('Invalid DataPage')
        for row in data:
            ident=str(value(row,ID) or row.get('id') or '')
            if not ident or ident in seen:raise ValueError('Invalid or repeated record ID')
            seen.add(ident);rows.append(row)
        if len(data)<100:return code,rows
    raise ValueError('Too many matching records; choose a specific command key')

def safe_print(v):
    s=str(v or '')
    return s if re.fullmatch(r'[A-Za-z0-9_.:+@-]{0,150}',s) else '[not displayed]'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
    p.add_argument('--admin',default='dice');p.add_argument('--member',default='test_user');p.add_argument('--profile',default='ATLAS-DAILY');p.add_argument('--command',help='Optional command key from the browser console');p.add_argument('--confirm-sandbox',action='store_true')
    a=p.parse_args()
    if not a.confirm_sandbox or a.admin==a.member:p.error('Explicit sandbox confirmation and separate accounts required')
    q=' AND '.join([qual(BY,a.member),qual(PROFILE,a.profile),qual(TYPE,'start')]+([qual(KEY,a.command)] if a.command else []))
    A=runpy.run_path(str(a.root.resolve()/'tools/rls-admin.py'));c=A['Client'](a.url)
    try:
        admin=c.login(a.admin);member=c.login(a.member)
        for name,session,expected in [(a.admin,admin,True),(a.member,member,False)]:
            ctx=c.get(ACCESS+'/context',session)
            if ctx.get('nativeAdmin') is not expected:raise RuntimeError('Unexpected role for '+name)
            print('Context:',name,'release='+safe_print(ctx.get('release')),'administrator='+str(expected))
        code,b=c.call(ACCESS+'/membership/'+quote(a.profile,safe=''),member)
        print('Membership:',code,('member='+str(json.loads(b).get('member'))) if code==200 else '')
        fields=[ID,DISPLAY,KEY,CREATED,BY,PROFILE,TYPE,STATUS,MEETING,ACL,REV]
        code,rows=page(c,admin,'Meeting Command',q,fields)
        print('Admin command query:',code,'rows='+str(len(rows)) if rows is not None else '')
        if rows is None:
            print("Command query failed; cannot assess persisted commands.")
            return
        if not rows:
            print('No persisted start command in this selection. Inspect the failed browser submit response; no processing conclusion can be drawn.')
            return
        rows.sort(key=lambda r:str(value(r,DISPLAY) or ''),reverse=True)
        for row in rows[:5]:
            k=str(value(row,KEY) or ''); status=str(value(row,STATUS) or '')
            print('\nCommand:',safe_print(k),'status='+safe_print(status),'created='+safe_print(value(row,CREATED)))
            print('Admission stamp matches creator:',value(row,ACL)==a.member,'revision matches key:',value(row,REV)==k)
            rc,rr=page(c,member,'Meeting Command',qual(KEY,k),[ID,KEY,BY,STATUS])
            print('Member receipt:',rc,'rows='+str(len(rr)) if rr is not None else '', 'status='+safe_print(value(rr[0],STATUS)) if rr and len(rr)==1 else '')
            ec,er=page(c,admin,'Event',qual(REV,k),[ID,KEY,TYPE])
            print('Event with exact command revision:',ec,'rows='+str(len(er)) if er is not None else '')
            if status=='pending':print('Admission pending: '+('matching Event exists.' if er and len(er)==1 else 'publication has not been confirmed. Do not retry blindly.'))
            elif status=='rejected':print('Server rejected the command during processing.')
            elif status.startswith('ok-'):print('Server acknowledged processing; investigate the view/readback if UI still fails.')
        print('\nRead-only inspection complete. No application records changed.')
    finally:c.close()
if __name__=='__main__':
    try:main()
    except Exception as e:print('Inspection stopped:',type(e).__name__,file=sys.stderr);sys.exit(1)
