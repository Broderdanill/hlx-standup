#!/usr/bin/env python3
"""Administrator-reviewed native RLS migration; isolated sandbox/maintenance only.
Export all ordinary rows, explicitly review each ACL, validate exact inventory, apply in batches.
No automatic identity inference or public fallback. Verify native IS reads; AR REST checks require actual AR form mapping and are manual.
"""
import argparse, getpass, json, os, sys, http.cookiejar, re, urllib.parse as u, urllib.request as req, urllib.error
from pathlib import Path
from importlib.machinery import SourceFileLoader
from importlib.util import spec_from_loader, module_from_spec
loader=SourceFileLoader('stage_rls',str(Path(__file__).with_name('stage-rls.py'))); spec=spec_from_loader(loader.name,loader); module=module_from_spec(spec);loader.exec_module(module)
KINDS=module.KINDS
PREFIX='com.hlx.standup:Helix Standup '
ENDPOINT='/api/com.hlx.standup/server-rls'
FIELDS={'kind','id','key','scope','revision','category','modified'}
class NoRedirect(req.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
class Client:
 def __init__(self,url):
  self.base=url.rstrip('/');self.sessions=[]
  if not (self.base.startswith('https://') or self.base=='http://ars.sandbox:8008'):raise ValueError('HTTPS required except known sandbox')
 def call(self,path,token=None,data=None,method=None):
  h={'Accept':'application/json','X-Requested-By':'XMLHttpRequest'};body=None
  opener,jar,raw=token
  if raw and not any(c.name=='AR-JWT' and c.value==raw for c in jar):h['Cookie']='AR-JWT='+raw
  if data is not None:body=json.dumps(data).encode();h['Content-Type']='application/json;charset=UTF-8'
  try:
   with opener.open(req.Request(self.base+path,data=body,headers=h,method=method),timeout=120) as f:return f.status,f.read(8_000_000)
  except urllib.error.HTTPError as e:return e.code,e.read(10000)
 def login(self,login):
  jar=http.cookiejar.CookieJar();opener=req.build_opener(req.ProxyHandler({}),NoRedirect(),req.HTTPCookieProcessor(jar));session=(opener,jar,None)
  code,b=self.call('/api/rx/authentication/loginrequest',session,{'userName':login,'password':getpass.getpass('Password for '+login+': '),'locale':'en-us'},method='POST')
  if not 200<=code<300:raise RuntimeError('Login failed: HTTP '+str(code))
  cookies=[x.value for x in jar if x.name=='AR-JWT' and x.value]
  if cookies:
   if len(set(cookies))!=1:raise RuntimeError('Ambiguous AR-JWT cookies')
  else:
   raw=b.decode().strip()
   if raw.startswith('"'):raw=json.loads(raw)
   if not isinstance(raw,str) or not re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',raw):raise RuntimeError('No valid RX session cookie or JWT')
   session=(opener,jar,raw)
  self.sessions.append(session)
  context=self.get('/api/com.hlx.standup/server-access/context',session)
  if context.get('nativeLogin')!=login or context.get('identityResolved') is not True:raise RuntimeError('Native identity mismatch')
  return session
 def get(self,path,token):
  code,b=self.call(path,token)
  if code!=200:raise RuntimeError('GET failed: HTTP '+str(code)+' '+path.split('?')[0])
  return json.loads(b)
 def close(self):
  # RX logout semantics not verified; discard local credentials, server timeout applies.
  for _,jar,_ in self.sessions:jar.clear()
  self.sessions.clear()

def validate(rows,reviewed=True):
 if not isinstance(rows,list):raise ValueError('Invalid rows')
 seen=set();out={}
 for r in rows:
  if not isinstance(r,dict) or set(r)!=FIELDS|{'readers'} or r['kind'] not in KINDS:raise ValueError('Invalid row schema')
  if any(not isinstance(r[k],str) for k in FIELDS) or not r['id']:raise ValueError('Invalid row identity')
  key=(r['kind'],r['id'])
  if key in seen:raise ValueError('Duplicate row')
  seen.add(key)
  acl=r['readers']
  if acl is None and not reviewed:pass
  elif not isinstance(acl,list) or len(acl)>200 or any(not isinstance(x,str) or not x.strip() or len(x)>150 or any(ord(c)<32 for c in x) for x in acl) or len({x.casefold() for x in acl})!=len(acl):raise ValueError('Explicit readers list required for every row (use [] for admin-only)')
  out[key]=r
 return out

def inventory(c,token):
 rows=[]
 for kind in KINDS:
  offset=0
  while True:
   result=c.get(ENDPOINT+'/inventory/'+u.quote(kind,safe='')+'?offset='+str(offset),token);page=result['rows']
   if not isinstance(page,list) or len(page)>100 or result['nextOffset']!=offset+len(page) or result['complete']!=(len(page)<100):raise RuntimeError('Invalid inventory pagination')
   rows.extend(dict(r,kind=kind,readers=None) for r in page)
   if result['complete']:break
   offset=result['nextOffset']
 validate(rows,False);return rows

def exact(plan,current,compare_modified=True):
 a=validate(plan);b=validate(current,False)
 fields=FIELDS if compare_modified else FIELDS-{'modified'}
 if set(a)!=set(b) or any(any(a[k][f]!=b[k][f] for f in fields) for k in a):raise ValueError('Inventory changed; export and review again. No automatic remapping.')

def check_metadata(c,token,native=False):
 s=c.get(ENDPOINT+'/status',token)
 if s.get('nativeWorkflowMetadata' if native else 'strictMetadata') is not True or s.get('nativeDefinitions' if native else 'definitions')!={k:True for k in KINDS}:raise RuntimeError('Strict RLS definition audit failed; no label writes')

def verify(c,admin,rows,login,token):
 # Native API only; no custom read endpoint and no assumptions from visible UI.
 code,_=c.call(ENDPOINT+'/status',token)
 if code !=403:raise RuntimeError('Test account is not denied administrator endpoint')
 counts=[0,0]
 for r in rows:
  expected=login in r['readers'];name=PREFIX+r['kind'];rid=r['id'];path='/api/rx/application/record/recordinstance/'+u.quote(name,safe='')+'/'+u.quote(rid,safe='')
  control,_=c.call(path,admin)
  if control!=200:raise RuntimeError('Administrator control read failed: '+r['kind']+' HTTP '+str(control))
  status,body=c.call(path,token)
  if expected:
   if status!=200:raise RuntimeError('Expected access denied: '+r['kind']+' HTTP '+str(status))
   obj=json.loads(body);rawid=obj.get('id') or obj.get('fieldInstances',{}).get('379',{}).get('value')
   if str(rawid)!=rid:raise RuntimeError('Unexpected native ID')
  elif status not in (403,404):raise RuntimeError('Unexpected read status (possible exposure): '+r['kind']+' HTTP '+str(status))
  # Independent DataPage check: never count HTTP 500 or malformed responses as a denial.
  if not all(x.isalnum() or x in '_-' for x in rid):raise ValueError('Unsafe native ID in plan')
  query=u.urlencode({'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':name,'queryExpression':f"'379' = \"{rid}\"",'propertySelection':'379','pageSize':'2','startIndex':'0'})
  control,b=c.call('/api/rx/application/datapage?'+query,admin)
  if control!=200 or len(json.loads(b).get('data',[]))!=1:raise RuntimeError('Administrator DataPage positive control failed')
  status,b=c.call('/api/rx/application/datapage?'+query,token)
  if expected:
   if status!=200 or len(json.loads(b).get('data',[]))!=1:raise RuntimeError('Expected DataPage access missing: '+r['kind'])
  elif not (status in (403,404) or status==200 and json.loads(b).get('data')==[]):raise RuntimeError('Unexpected DataPage response (possible exposure): '+r['kind'])
  counts[0 if expected else 1]+=1
 print('PASS native ID/DataPage reads:',counts[0],'allowed,',counts[1],'denied for',login)
 if not all(counts):print('NOTE: this account did not exercise both positive and negative access cases')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['export','apply','verify']);p.add_argument('--plan',required=True,type=Path);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--user',action='append',default=[]);p.add_argument('--native-workflow',action='store_true',help='Use native Rules and protected ACL input; requires native-mode sandbox package');p.add_argument('--confirm-sandbox',action='store_true');p.add_argument('--confirm-maintenance',action='store_true');a=p.parse_args()
 if not a.confirm_sandbox or not a.confirm_maintenance:p.error('Both --confirm-sandbox and --confirm-maintenance required; stop all normal writers and back up data')
 if a.action=='verify' and (not a.user or len({x.casefold() for x in [a.admin,*a.user]})!=len(a.user)+1):p.error('Specify distinct non-admin test users with --user')
 c=Client(a.url)
 try:
  token=c.login(a.admin)
  if a.action=='export':
   rows=inventory(c,token)
   with os.fdopen(os.open(a.plan,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump({'schema':1,'url':c.base,'rows':rows},f,ensure_ascii=False,indent=2);f.write('\n')
   print('Exported',len(rows),'rows. Explicitly replace every readers:null. Review access across all associated rows and historical revisions. Do not share the plan publicly.');return
  plan=json.loads(a.plan.read_text())
  if plan.get('schema')!=1 or plan.get('url')!=c.base:raise ValueError('Plan schema or target mismatch')
  rows=plan['rows'];validate(rows);check_metadata(c,token,a.native_workflow);exact(rows,inventory(c,token),a.action=='apply')
  if a.action=='apply':
   if a.native_workflow and any(',' in x or x.strip()!=x for r in rows for x in r['readers']):raise ValueError('Native comma-separated reader list cannot represent this login safely')
   if input('Type APPLY to replace reader labels on all reviewed rows: ')!='APPLY':raise ValueError('Cancelled')
   for pos in range(0,len(rows),100):
    batch=rows[pos:pos+100];status,b=c.call(ENDPOINT+'/apply',token,{'rows':batch,'nativeWorkflow':True} if a.native_workflow else {'rows':batch})
    if status!=200 or json.loads(b).get('updated')!=len(batch) or (a.native_workflow and json.loads(b).get('nativeWorkflow') is not True):raise RuntimeError('Batch failed at row '+str(pos)+' HTTP '+str(status)+'. Earlier batches may have committed; keep maintenance active, export fresh inventory and review.')
    print('Applied',pos+len(batch),'/',len(rows),flush=True)
   print('Label updates complete. Do not reopen access until native read/write and revocation tests pass.')
  else:
   for login in a.user:verify(c,token,rows,login,c.login(login))
 finally:c.close()
if __name__=='__main__':
 try:main()
 except Exception as e:print('FAIL:',str(e) if isinstance(e,(RuntimeError,ValueError,OSError)) else type(e).__name__,file=sys.stderr);sys.exit(1)
