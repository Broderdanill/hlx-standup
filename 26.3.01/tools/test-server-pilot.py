#!/usr/bin/env python3
"""0.10.69 server transaction acceptance test, RX login variant.
Sandbox only. Creates isolated PILOT records; successful and failed test scopes may remain.
Does not mutate normal meetings, memberships, ACLs or definitions.
No logout call: sessions expire according to Helix policy.
"""
import argparse, concurrent.futures, getpass, http.cookiejar, json, os, re, sys, threading, uuid
import urllib.parse as u, urllib.request as req, urllib.error
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'))
p.add_argument('--user',required=True)
p.add_argument('--confirm-sandbox',action='store_true')
a=p.parse_args()
if not a.confirm_sandbox:sys.exit('Use --confirm-sandbox only with disposable synthetic data')
base=a.url.rstrip('/')
if not (base.startswith('https://') or base=='http://ars.sandbox:8008'):sys.exit('HTTPS required except known sandbox URL')
if a.admin.casefold()==a.user.casefold():sys.exit('Use two different accounts')
secrets=set()
responses=threading.local()
class NoRedirect(req.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
class Session:
 def __init__(self):
  self.jar=http.cookiejar.CookieJar()
  self.opener=req.build_opener(req.ProxyHandler({}),NoRedirect(),req.HTTPCookieProcessor(self.jar))
  self.token=None

def call(path,token=None,data=None,method=None):
 responses.last=None
 session=token if token is not None else Session()
 h={'Accept':'application/json','X-Requested-By':'XMLHttpRequest'}
 if session.token and not any(c.name=='AR-JWT' and c.value==session.token for c in session.jar):
  h['Cookie']='AR-JWT='+session.token
 body=None
 if data is not None:
  body=json.dumps(data).encode('utf-8');h['Content-Type']='application/json;charset=UTF-8'
 r=req.Request(base+path,data=body,headers=h,method=method)
 try:
  with session.opener.open(r,timeout=60) as f:code,raw,ctype=f.status,f.read(2_000_000),f.headers.get('Content-Type','')
 except urllib.error.HTTPError as e:code,raw,ctype=e.code,e.read(2_000_000),e.headers.get('Content-Type','')
 if not path.startswith('/api/rx/authentication/'):
  responses.last=(r.get_method(),path,code,raw,ctype)
  print(f'HTTP {code} {r.get_method()} {path.split(chr(63),1)[0]}',flush=True)
 return code,raw

def error_numbers(body):
 # Only expose numeric Helix error codes, never raw bodies or credentials.
 try:
  obj=json.loads(body)
 except (ValueError,UnicodeError):return ''
 rows=obj if isinstance(obj,list) else [obj]
 codes=[]
 for row in rows:
  if isinstance(row,dict):
   for name in ('messageNumber','messageNum','errorCode'):
    val=row.get(name)
    if isinstance(val,int) and not isinstance(val,bool):codes.append(str(val))
 return ' (Helix codes: '+', '.join(codes)+')' if codes else ''
def redact(value):
 s=str(value)
 for secret in sorted(secrets,key=len,reverse=True):
  if secret:s=s.replace(secret,'[REDACTED]')
 s=re.sub(r'[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+','[REDACTED JWT]',s)
 s=re.sub(r'(?i)(password|passwd|authorization|cookie|token|secret|credential)\s*[:=]\s*[^,;\s]+',r'\1=[REDACTED]',s)
 return ' '.join(s.split())[:600]
def diagnose():
 if getattr(responses,"last",None) is None:return
 method,path,code,raw,ctype=responses.last
 print(f'DIAG: HTTP {code} {method} {path.split(chr(63),1)[0]} ({redact(ctype)}; {len(raw)} bytes)',file=sys.stderr,flush=True)
 if 200<=code<300:return
 try:obj=json.loads(raw)
 except (ValueError,UnicodeError):
  print('DIAG: Non-JSON response; body omitted. Check server logs at the time of this request.',file=sys.stderr);return
 wanted={'messagenumber','messagenum','errorcode','statuscode','messagetext','message','messageappendedtext','appendedtext','errormessage','detail','title','error','reason'}
 def walk(x,depth=0):
  if depth>5:return
  if isinstance(x,list):
   for item in x[:10]:yield from walk(item,depth+1)
  elif isinstance(x,dict):
   for k,v in x.items():
    if k.casefold() in wanted and isinstance(v,(str,int)) and not isinstance(v,bool):yield k,v
    elif isinstance(v,(dict,list)):yield from walk(v,depth+1)
 found=list(walk(obj))[:12]
 for k,v in found:print('DIAG: '+k+'='+redact(v),file=sys.stderr)
 if not found:print('DIAG: No recognized error fields in JSON response; body omitted.',file=sys.stderr)
def denied(code, body, allowed=(403,404), *, custom_probe_read=False):
 # Authenticated sessions must not pass a denial test merely because login expired (401).
 # Accept only exact Helix wrappers, and wrapped 404 only on our known custom GET.
 if code in allowed and code in (403,404):return True
 if code!=500:return False
 try:obj=json.loads(body)
 except (ValueError,UnicodeError):return False
 if not (isinstance(obj,list) and len(obj)==1 and isinstance(obj[0],dict)):
  return False
 row=obj[0]
 if row.get('messageType')!='ERROR' or row.get('messageNumber')!=8790:return False
 if 403 in allowed and row.get('appendedText')=='HTTP 403 Forbidden':
  print('DIAG: ARERR 8790 wraps HTTP 403 (expected denial)',flush=True)
  return True
 if custom_probe_read and 404 in allowed and row.get('appendedText')=='HTTP 404 Not Found':
  print('DIAG: ARERR 8790 wraps HTTP 404 (custom probe read; expected denial)',flush=True)
  return True
 return False
def check(condition,label):
 if not condition:
  diagnose();raise RuntimeError('FAIL: '+label)
 print('PASS:',label,flush=True)
def login(user):
 session=Session()
 print('Authenticating '+user+' at '+base+'/api/rx/authentication/loginrequest',flush=True)
 password=getpass.getpass('Password for '+user+': ');secrets.add(password)
 code,b=call('/api/rx/authentication/loginrequest',session,{'userName':user,'password':password,'locale':'en-us'},method='POST')
 del password
 if not 200<=code<300:raise RuntimeError('Authentication failed for '+user+': HTTP '+str(code)+error_numbers(b))
 # Some versions return the JWT as body, others also set AR-JWT as a cookie.
 cookies=[c.value for c in session.jar if c.name=='AR-JWT' and c.value]
 if cookies:
  if len(set(cookies))!=1:raise RuntimeError('Ambiguous AR-JWT cookies for '+user)
 else:
  try:
   raw=b.decode('utf-8').strip()
   if raw.startswith('"'):raw=json.loads(raw)
  except (ValueError,UnicodeError):raw=''
  if not isinstance(raw,str) or not re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',raw):raise RuntimeError('No valid AR-JWT cookie or JWT body for '+user)
  session.token=raw
 secrets.update(c.value for c in session.jar if c.value)
 if session.token:secrets.add(session.token)
 print('PASS: Innovation Studio login for '+user+' (HTTP '+str(code)+')',flush=True)
 return session

def exact_status(code, body, expected):
 if code == expected:return True
 if code != 500:return False
 suffix={400:'Bad Request',403:'Forbidden',409:'Conflict'}.get(expected)
 if suffix is None:return False
 try:rows=json.loads(body)
 except (ValueError,UnicodeError):return False
 return (isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict)
   and rows[0].get('messageType')=='ERROR' and rows[0].get('messageNumber')==8790
   and rows[0].get('appendedText')==f'HTTP {expected} {suffix}')

def assert_(v,label):check(v,label)
def obj(b):return json.loads(b)
request=call
admin=user=None
try:
 admin=login(a.admin);user=login(a.user)
 for session,login_name,admin_expected in ((admin,a.admin,True),(user,a.user,False)):
  code,b=request('/api/com.hlx.standup/server-access/context',session)
  assert_(code==200,'Context available for '+login_name);ctx=obj(b)
  assert_(ctx.get('release')=='0.10.69' and ctx.get('nativeAdmin') is admin_expected and ctx.get('identityResolved') is True and ctx.get('nativeLogin')==login_name and ctx.get('identitySource')=='ExpressionService:$USER$','Correct verified 0.10.69 context for '+login_name)
 scope='PILOT-'+uuid.uuid4().hex;path='/api/com.hlx.standup/server-pilot/'+scope
 print('Synthetic scope (retained for diagnostics): '+scope,flush=True)
 def command(t,ver,payload=None):return {'commandId':uuid.uuid4().hex,'expectedVersion':ver,'type':t,'payload':payload or {}}
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==0,'Fresh synthetic scope')
 start=command('start',0,{'name':'Synthetic test','members':[{'id':'one','name':'Speaker One'},{'id':'two','name':'Speaker Two'}],'questions':['Synthetic question'],'reorder':True})
 code,b=request(path+'/command',admin,start);assert_(200<=code<300 and obj(b)['version']==1,'Server start')
 code,b=request(path+'/command',admin,start);assert_(200<=code<300 and obj(b)['version']==1 and obj(b)['replayed'],'Idempotent retry')
 forged=dict(start,payload=dict(start['payload'],name='changed'));code,b=request(path+'/command',admin,forged);assert_(exact_status(code,b,409),'Changed payload rejected for same command ID')
 code,b=request(path,user);assert_(exact_status(code,b,403),'Normal user denied server read')
 code,b=request(path+'/command',user,command('next',1));assert_(exact_status(code,b,403),'Normal user denied server write')
 # Verify the same protected scope using the native data page API, not only custom REST.
 def native_rows(token,kind,field,value):
  q=u.urlencode({'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':'com.hlx.standup:Helix Standup Server Pilot '+kind,'queryExpression':f"'{field}' = \"{value}\"",'propertySelection':'379','pageSize':'100','startIndex':'0'})
  return request('/api/rx/application/datapage?'+q,token)
 code,b=native_rows(admin,'State',536870916,scope);assert_(code==200 and len(obj(b)['data'])==1,'Admin native read sees pilot record')
 code,b=native_rows(user,'State',536870916,scope);assert_(code==403 or code==200 and isinstance(obj(b).get('data'),list) and len(obj(b)['data'])==0,'Normal user denied native data page')
 commands=[command('next',1),command('next',1)]
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex: replies=list(ex.map(lambda c:request(path+'/command',admin,c),commands))
 assert_(sum(200<=code<300 for code,_ in replies)==1,'Exactly one simultaneous command accepted')
 loser=next(c['commandId'] for c,(status,_) in zip(commands,replies) if not 200<=status<300)
 for kind,field in (('State',536870913),('Speaker',536870916),('Question',536870916),('Topic',536870916)):
  code,b=native_rows(admin,kind,field,loser);assert_(code==200 and isinstance(obj(b).get('data'),list) and len(obj(b)['data'])==0,'No losing-command '+kind+' rows')
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==2,'No duplicate version after race')
 # Exercise actual persisted snapshots, including continuous time, roster, topic and restart.
 def step(t,ver,payload=None):
  code,b=request(path+'/command',admin,command(t,ver,payload));assert_(200<=code<300 and obj(b)['version']==ver+1,'Server command: '+t)
  state=obj(b)['state'];code,b=request(path,admin);assert_(code==200 and obj(b)['state']==state,'Readback: '+t);return state
 stale=command('next',1);code,b=request(path+'/command',admin,stale);assert_(exact_status(code,b,409),'Stale version rejected')
 code,b=request(path+'/command',admin,command('next',2,{'actor':'forged'}));assert_(exact_status(code,b,400),'Unexpected actor field rejected')
 for disabled in ('pause','resume'):
  code,b=request(path+'/command',admin,command(disabled,2));assert_(exact_status(code,b,400),'Unsupported '+disabled+' rejected')
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==2 and not obj(b)['state']['paused'],'Timer continues without a new revision')
 added=step('add',2,{'member':{'id':'guest','name':'Synthetic guest'}});assert_(len(added['speakers'])==3,'Late guest stored')
 absent=step('absent',3,{'id':'guest'});assert_(any(x['id']=='guest' and x['status']=='absent' for x in absent['speakers']),'Absence stored')
 returned=step('return',4,{'id':'guest'});assert_(any(x['id']=='guest' and x['status']=='waiting' for x in returned['speakers']),'Return stored')
 # Simultaneous retries of exactly the same ID: one stored revision, every successful reply same receipt.
 same=command('topic',5,{'kind':'help','speakerId':'two','text':'Synthetic help','quick':True})
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex: replies=list(ex.map(lambda _:request(path+'/command',admin,same),range(2)))
 assert_(any(200<=c<300 for c,_ in replies),'Same-ID concurrent request committed')
 committed=[obj(raw) for status,raw in replies if 200<=status<300]
 assert_(all(r.get('version')==6 and r.get('state')==committed[0].get('state') for r in committed),'All successful same-ID replies agree')
 code,b=request(path+'/command',admin,same);assert_(200<=code<300 and obj(b)['replayed'] and obj(b)['version']==6,'Same-ID retry returns original receipt')
 code,b=request(path,admin);assert_(code==200 and obj(b)['version']==6 and len(obj(b)['state']['topics'])==1,'Same-ID race stored one topic/revision')
 resolved=step('resolve',6,{'id':same['commandId'],'done':True});assert_(resolved['topics'][0]['done'] and not any(x['help'] for x in resolved['speakers']),'Help resolved')
 ended=step('end',7);assert_(ended['ended'] is not None and ended['activeSince'] is None,'End persisted')
 restarted=step('start',8,start['payload']);assert_(restarted['meeting']!=ended['meeting'] and not restarted['topics'],'Restart creates clean meeting')
 step('end',9)
 rollback_scope='PILOT-rollback-'+uuid.uuid4().hex;rp='/api/com.hlx.standup/server-pilot/'+rollback_scope
 print('Synthetic rollback scope: '+rollback_scope,flush=True)
 rid=rollback_scope+'-receipt'
 code,b=request(rp,admin);assert_(code==200 and obj(b)['version']==0,'Fresh rollback scope')
 for kind,field,value in [('State',536870913,rid),('Speaker',536870916,rid),('Question',536870916,rid),('Topic',536870916,rid)]:
  code,b=native_rows(admin,kind,field,value);assert_(code==200 and isinstance(obj(b).get('data'),list) and len(obj(b)['data'])==0,'Fresh rollback '+kind+' rows')
 code,b=request(rp+'/rollback-probe',admin,{})
 assert_(exact_status(code,b,409),'Rollback probe reached explicit failure after write')
 code,b=request(rp,admin);assert_(code==200 and obj(b)['version']==0,'Header rolled back')
 for kind,field,value in [('State',536870913,rid),('Speaker',536870916,rid),('Question',536870916,rid),('Topic',536870916,rid)]:
  code,b=native_rows(admin,kind,field,value);assert_(code==200 and isinstance(obj(b).get('data'),list) and len(obj(b)['data'])==0,'No orphan '+kind+' rows after rollback')
 print('PASS: all server pilot acceptance tests; synthetic scope retained:',scope)
except Exception as e:
 # Do not expose HTTP bodies, token strings or passwords.
 print(redact(str(e)) if isinstance(e,RuntimeError) else 'FAIL: '+type(e).__name__,file=sys.stderr);sys.exit(1)
finally:
 for session in (admin,user):
  if session is not None:
   session.jar.clear();session.token=None
 secrets.clear()
