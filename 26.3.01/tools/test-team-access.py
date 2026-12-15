#!/usr/bin/env python3
"""Read-only acceptance check for team-wide membership on existing native data.
Requires one active team with >=2 active profiles; member is on at least one, outsider on none.
This does not certify production RLS or permission to write directly through native REST.
"""
import argparse, importlib.util, os, sys
from pathlib import Path
from urllib.parse import quote
spec=importlib.util.spec_from_file_location('preview',Path(__file__).with_name('preview-team-rls.py'))
preview=importlib.util.module_from_spec(spec);spec.loader.exec_module(preview)
EP='/api/com.hlx.standup/server-rls';ACCESS='/api/com.hlx.standup/server-access'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--member',required=True);p.add_argument('--outsider',required=True);p.add_argument('--team');p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
 if not a.confirm_sandbox or len({x.casefold() for x in (a.admin,a.member,a.outsider)})!=3:p.error('Sandbox confirmation and three distinct accounts required')
 c=preview.admin.Client(a.url)
 try:
  sessions={x:c.login(x) for x in (a.admin,a.member,a.outsider)}
  for login,t in sessions.items():
   ctx=c.get(ACCESS+'/context',t)
   if ctx.get('release')!='0.10.69' or ctx.get('nativeAdmin') is not (login==a.admin) or ctx.get('nativeLogin')!=login or ctx.get('identityResolved') is not True:raise RuntimeError('Unexpected server identity or release')
  admin=sessions[a.admin];candidates=[]
  offset=0
  while True:
   data=c.get(EP+'/policy-inventory/Team?offset='+str(offset),admin);rows=data.get('rows');
   if not isinstance(rows,list) or len(rows)>100 or data.get('nextOffset')!=offset+len(rows) or data.get('complete')!=(len(rows)<100):raise RuntimeError('Invalid team inventory')
   for row in rows:
    if row.get('category')!='TEAM' or row.get('enabled')!='Y' or a.team and row.get('key')!=a.team:continue
    team=row['key'];x=c.get(EP+'/team-readers/'+quote(team,safe=''),admin);readers=x.get('readers');profiles=x.get('profiles')
    if x.get('team')!=team or x.get('previewOnly') is not True or not isinstance(readers,list) or not isinstance(profiles,list):raise RuntimeError('Invalid team preview')
    if a.member in readers and a.outsider not in readers and len(profiles)>=2:candidates.append((team,profiles))
   if data['complete']:break
   offset=data['nextOffset']
  if not candidates:raise RuntimeError('No matching team: create two meetings; add member to one and outsider to neither')
  team,profiles=sorted(candidates)[0];print('Selected team:',team,'profiles:',len(profiles))
  for login,expected in ((a.member,True),(a.outsider,False)):
   token=sessions[login]
   status,_=c.call(EP+'/team-readers/'+quote(team,safe=''),token)
   if status!=403:raise RuntimeError('Administrative ACL endpoint not denied: HTTP '+str(status))
   for profile in profiles:
    result=c.get(ACCESS+'/membership/'+quote(profile,safe=''),token)
    if result.get('member') is not expected:raise RuntimeError('Wrong team membership for profile '+profile)
    print('PASS:',login,'team membership',expected,'profile',profile)
  print('PASS: existing native team membership diagnostics; no records modified')
 finally:c.close()
if __name__=='__main__':
 try:main()
 except (ValueError,RuntimeError,OSError) as exc:print('FAIL:',str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__,file=sys.stderr);sys.exit(1)
