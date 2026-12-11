#!/usr/bin/env python3
"""Run only against a disposable sandbox. Writes synthetic PILOT records, never real meetings.
Uses two independent authenticated sessions and checks live concurrency and rollback.
No credential or response body is printed."""
import argparse, concurrent.futures, getpass, json, os, sys, urllib.parse, urllib.request, urllib.error, uuid
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--user',required=True,help='A normal (non-administrator) test account');p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
if not a.confirm_sandbox:sys.exit('Use --confirm-sandbox only with disposable synthetic data')
base=a.url.rstrip('/')
if not (base.startswith('https://') or base=='http://ars.sandbox:8008'):sys.exit('HTTPS required except the known sandbox URL')
if a.admin==a.user:sys.exit('Use two different accounts')
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect())
def request(path,token=None,data=None,method=None):
 headers={'Accept':'application/json','X-Requested-By':'HelixStandupPilot'}
 if token:headers['Authorization']='AR-JWT '+token
 body=None
 if data is not None:
  if isinstance(data,bytes):body=data;headers['Content-Type']='application/x-www-form-urlencoded'
  else:body=json.dumps(data).encode();headers['Content-Type']='application/json'
 req=urllib.request.Request(base+path,data=body,headers=headers,method=method)
 try:
  with opener.open(req,timeout=60) as r:return r.status,r.read(2_000_000)
 except urllib.error.HTTPError as e:return e.code,e.read(2_000_000)
def login(user):
 code,b=request('/api/jwt/login',data=urllib.parse.urlencode({'username':user,'password':getpass.getpass('Password for '+user+': ')}).encode())
 if code!=200:raise RuntimeError('Authentication failed: HTTP '+str(code))
 token=b.decode().strip()
 if not token or any(x.isspace() for x in token):raise RuntimeError('Unexpected token response')
 return token
def assert_(v,label):
 if not v:raise RuntimeError('FAIL: '+label)
 print('PASS:',label,flush=True)
def obj(b):return json.loads(b)
admin=user=None
try:
 admin=login(a.admin);user=login(a.user);scope='PILOT-'+uuid.uuid4().hex;path='/api/com.hlx.standup/server-pilot/'+scope
 def command(t,ver,payload=None):return {'commandId':uuid.uuid4().hex,'expectedVersion':ver,'type':t,'payload':payload or {}}
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==0,'Fresh synthetic scope')
 start=command('start',0,{'name':'Synthetic test','members':[{'id':'one','name':'Speaker One'},{'id':'two','name':'Speaker Two'}],'questions':['Synthetic question'],'reorder':True})
 code,b=request(path+'/command',admin,start);assert_(200<=code<300 and obj(b)['version']==1,'Server start')
 code,b=request(path+'/command',admin,start);assert_(200<=code<300 and obj(b)['version']==1 and obj(b)['replayed'],'Idempotent retry')
 forged=dict(start,payload=dict(start['payload'],name='changed'));code,_=request(path+'/command',admin,forged);assert_(code==409,'Changed payload rejected for same command ID')
 code,_=request(path,user);assert_(code in (401,403),'Normal user denied server read')
 code,_=request(path+'/command',user,command('next',1));assert_(code in (401,403),'Normal user denied server write')
 # Verify the same protected scope using the native data page API, not only custom REST.
 def native_rows(token,kind,field,value):
  q=urllib.parse.urlencode({'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':'com.hlx.standup:Helix Standup Server Pilot '+kind,'queryExpression':f"'{field}' = \"{value}\"",'propertySelection':'379','pageSize':'100','startIndex':'0'})
  return request('/api/rx/application/datapage?'+q,token)
 code,b=native_rows(admin,'State',536870916,scope);assert_(code==200 and len(obj(b)['data'])==1,'Admin native read sees pilot record')
 code,b=native_rows(user,'State',536870916,scope);assert_(code in (401,403) or code==200 and len(obj(b)['data'])==0,'Normal user denied native data page')
 commands=[command('next',1),command('next',1)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex: replies=list(ex.map(lambda c:request(path+'/command',admin,c),commands))
 assert_(sum(200<=code<300 for code,_ in replies)==1,'Exactly one simultaneous command accepted')
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==2,'No duplicate version after race')
 # Exercise actual persisted snapshots, including paused time, roster, topic and restart.
 def step(t,ver,payload=None):
  code,b=request(path+'/command',admin,command(t,ver,payload));assert_(200<=code<300 and obj(b)['version']==ver+1,'Server command: '+t)
  state=obj(b)['state'];code,b=request(path,admin);assert_(code==200 and obj(b)['state']==state,'Readback: '+t);return state
 stale=command('next',1);code,_=request(path+'/command',admin,stale);assert_(code==409,'Stale version rejected')
 code,_=request(path+'/command',admin,command('next',2,{'actor':'forged'}));assert_(code==400,'Unexpected actor field rejected')
 paused=step('pause',2);assert_(paused['paused'] and paused['activeSince'] is None,'Timer paused')
 resumed=step('resume',3);assert_(not resumed['paused'] and resumed['activeSince'] is not None and resumed['speakers']==paused['speakers'],'Pause excluded from committed time')
 added=step('add',4,{'member':{'id':'guest','name':'Synthetic guest'}});assert_(len(added['speakers'])==3,'Late guest stored')
 absent=step('absent',5,{'id':'guest'});assert_(any(x['id']=='guest' and x['status']=='absent' for x in absent['speakers']),'Absence stored')
 returned=step('return',6,{'id':'guest'});assert_(any(x['id']=='guest' and x['status']=='waiting' for x in returned['speakers']),'Return stored')
 # Simultaneous retries of exactly the same ID: one stored revision, every successful reply same receipt.
 same=command('topic',7,{'kind':'help','speakerId':'two','text':'Synthetic help','quick':True})
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex: replies=list(ex.map(lambda _:request(path+'/command',admin,same),range(2)))
 assert_(any(200<=c<300 for c,_ in replies),'Same-ID concurrent request committed')
 code,b=request(path+'/command',admin,same);assert_(200<=code<300 and obj(b)['replayed'] and obj(b)['version']==8,'Same-ID retry returns original receipt')
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==8 and len(obj(b)['state']['topics'])==1,'Same-ID race stored one topic/revision')
 resolved=step('resolve',8,{'id':same['commandId'],'done':True});assert_(resolved['topics'][0]['done'] and not any(x['help'] for x in resolved['speakers']),'Help resolved')
 ended=step('end',9);assert_(ended['ended'] is not None and ended['activeSince'] is None,'End persisted')
 restarted=step('start',10,start['payload']);assert_(restarted['meeting']!=ended['meeting'] and not restarted['topics'],'Restart creates clean meeting')
 step('end',11)
 rollback_scope='PILOT-rollback-'+uuid.uuid4().hex;rp='/api/com.hlx.standup/server-pilot/'+rollback_scope
 code,b=request(rp+'/rollback-probe',admin,{});assert_(code==409 and obj(b).get('rollbackProbe') is True,'Rollback probe reached explicit failure after write')
 rid=obj(b)['commandId'];code,b=request(rp,admin);assert_(code==200 and obj(b)['version']==0,'Header rolled back')
 for kind in ('Speaker','Question','Topic'):
  code,b=native_rows(admin,kind,536870916,rid);assert_(code==200 and len(obj(b)['data'])==0,'No orphan '+kind+' rows after rollback')
 print('PASS: all server pilot acceptance tests; synthetic scope retained:',scope)
except Exception as e:
 # Do not expose HTTP bodies, token strings or passwords.
 print(str(e) if isinstance(e,RuntimeError) else 'FAIL: '+type(e).__name__,file=sys.stderr);sys.exit(1)
finally:
 for token in (admin,user):
  if token:
   try:request('/api/jwt/logout',token,method='POST')
   except Exception:pass
