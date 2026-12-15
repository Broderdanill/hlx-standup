#!/usr/bin/env python3
"""Read-only acceptance test for the *actual* ordinary records of a clean 0.10.67 install.
Run immediately after clean import for fixture assertions. Extra records are reported, not automatically authorized. No migration or writes.
"""
import argparse, json, os, runpy, sys
from pathlib import Path
from urllib.parse import quote, urlencode
from collections import Counter
R=Path(__file__).resolve().parents[1]
A=runpy.run_path(str(Path(__file__).with_name('rls-admin.py')))
ACCESS='/api/com.hlx.standup/server-access'; EP=A['ENDPOINT']; FIELD='536871090'

def check(ok,label):
 if not ok:raise RuntimeError('FAIL: '+label)
 print('PASS:',label,flush=True)
def val(obj,field):return obj.get('fieldInstances',{}).get(str(field),{}).get('value')
def native_id(obj):return str(obj.get('id') or val(obj,'379') or '')
def read_row(c,token,r,allowed,who):
 record=A['PREFIX']+r['kind'];rid=r['id'];assert rid.isalnum()
 path='/api/rx/application/record/recordinstance/'+quote(record,safe='')+'/'+quote(rid,safe='')
 code,b=c.call(path,token);tag=who+' '+r['kind']+' '+r['key']
 if allowed:
  check(code==200,tag+' native ID (HTTP '+str(code)+')');obj=json.loads(b);check(native_id(obj)==rid,tag+' correct ID')
 else:
  check(code in (403,404),tag+' denied native ID (HTTP '+str(code)+')');obj=None
 q=urlencode({'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':record,'queryExpression':f"'379' = \"{rid}\"",'propertySelection':'379','pageSize':'2','startIndex':'0'})
 code,b=c.call('/api/rx/application/datapage?'+q,token)
 if code==200:
  result=json.loads(b);check(isinstance(result,dict) and isinstance(result.get('data'),list),tag+' valid DataPage');check(len(result['data'])==(1 if allowed else 0),tag+' native DataPage count')
 else:check(not allowed and code in (403,404),tag+' DataPage denied (HTTP '+str(code)+')')
 return obj

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--require-clean',action='store_true',help='Require exact fixture inventory before opening the app');a=p.parse_args()
 if not a.confirm_sandbox:p.error('--confirm-sandbox required')
 doc=json.loads((R/'app/demo/fresh-rls-seeds.json').read_text());accounts=doc['accounts'];rows=doc['rows'];check(len(accounts)==2 and len({x.casefold() for x in [a.admin,*accounts]})==3,'Distinct seeded ordinary accounts and admin')
 c=A['Client'](a.url)
 try:
  sessions={x:c.login(x) for x in [a.admin,*accounts]}
  for login,t in sessions.items():
   x=c.get(ACCESS+'/context',t);check(x.get('release')=='0.10.67' and x.get('nativeAdmin') is (login==a.admin) and x.get('nativeLogin')==login and x.get('identityResolved') is True,'Verified 0.10.67 native identity for '+login)
  admin=sessions[a.admin];status=c.get(EP+'/status',admin);check(status.get('nativeWorkflowMetadata') is True and status.get('nativeDefinitions')=={k:True for k in A['KINDS']},'All 21 ordinary records have protected native Security Label metadata')
  inv=A['inventory'](c,admin);expected={(r['kind'],r['id'],r['key']) for r in rows};actual={(r['kind'],r['id'],r['key']) for r in inv}
  check(expected<=actual,'All known installation records present')
  if actual-expected:print('REVIEW: Additional records by type: '+str(dict(Counter(x[0] for x in actual-expected)))+'; seed-only checks below do not authorize these records.',flush=True)
  if a.require_clean:check(actual==expected,'Exact clean protected installation inventory (expected '+str(len(expected))+', actual '+str(len(actual))+'); close all app views and remove previous test data before reinstall')
  # These seed profiles all inherit their team roster. Check before the Java union call,
  # so a stale count cannot be mistaken for an ACL or connection error.
  for r in rows:
   if r['kind']!='Profile':continue
   path='/api/rx/application/record/recordinstance/'+quote(A['PREFIX']+'Profile',safe='')+'/'+quote(r['id'],safe='')
   code,b=c.call(path,admin);check(code==200,r['key']+' profile control read')
   obj=json.loads(b);check(native_id(obj)==r['id'],r['key']+' profile identity')
   check(val(obj,'536871003') in (None,''),r['key']+' expected inherited roster (Member Count must be NULL, not zero or a prior count)')
  for team,readers in doc['teams'].items():
   obj=c.get(EP+'/team-readers/'+quote(team,safe=''),admin);check(obj.get('team')==team and not obj.get('error') and isinstance(obj.get('readers'),list) and set(obj['readers'])==set(readers) and len(obj['readers'])==len(readers),'Actual native roster reader union for '+team)
  for login in accounts:
   code,_=c.call(EP+'/status',sessions[login]);check(code==403,login+' denied admin audit')
  counts={u:Counter() for u in accounts}
  for r in rows:
   obj=read_row(c,admin,r,True,a.admin);check(str(val(obj,'536870913'))==r['key'],r['kind']+' seed key matches');check((val(obj,FIELD) or '')==','.join(r['readers']),r['kind']+' protected seed ACL input persisted')
   for login in accounts:
    allowed=login in r['readers'];obj=read_row(c,sessions[login],r,allowed,login);counts[login]['allowed' if allowed else 'denied']+=1
    if allowed:check(val(obj,FIELD) in (None,''),login+' cannot read protected ACL input')
  for login,n in counts.items():check(n['allowed']>0 and n['denied']>0,login+' exercised both allow and deny: '+str(dict(n)))
  print('PASS: Known seed-record RLS acceptance. Additional records, if any, were not certified. No records modified. Directory has 13 separate fixtures; run test-directory-join.py. Administrator membership lifecycle requires separate native Rule test.',flush=True)
 finally:c.close()
if __name__=='__main__':
 try:main()
 except Exception as e:print(str(e) if isinstance(e,RuntimeError) else 'FAIL: '+type(e).__name__,file=sys.stderr);sys.exit(1)
