#!/usr/bin/env python3
"""Native Rule acceptance test. Only synthetic workflow probe rows are created, updated and deleted.
Read-only checks on optional existing native Profile IDs. RX login hotfix: independent cookie sessions; no server-side logout (sessions expire by policy). No authentication response body or credential headers printed. Selected error messages are redacted; review before sharing.
0.10.34: Native ON_CREATE/ON_UPDATE Security Label actions, no Java ACL writes.
A green result is specific to the tested record/server, NOT a certification of production RLS.
"""
import argparse, getpass, json, os, sys, http.cookiejar, re, urllib.parse as u, urllib.request as req, urllib.error, uuid
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'))
p.add_argument('--member',required=True);p.add_argument('--outsider',required=True)
p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
if not a.confirm_sandbox:sys.exit('Use --confirm-sandbox only in a disposable sandbox')
base=a.url.rstrip('/')
if not (base.startswith('https://') or base=='http://ars.sandbox:8008'):sys.exit('HTTPS required except known sandbox URL')
if len({a.admin.casefold(),a.member.casefold(),a.outsider.casefold()})!=3:sys.exit('Three distinct accounts required')
secrets=set()
last_response=None
class NoRedirect(req.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
class Session:
 def __init__(self):
  self.jar=http.cookiejar.CookieJar()
  self.opener=req.build_opener(req.ProxyHandler({}),NoRedirect(),req.HTTPCookieProcessor(self.jar))
  self.token=None

def call(path,token=None,data=None,method=None):
 global last_response
 last_response=None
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
  last_response=(r.get_method(),path,code,raw,ctype)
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
 if last_response is None:return
 method,path,code,raw,ctype=last_response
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
record='com.hlx.standup:Helix Standup Server Pilot Security'
key='RLS-'+uuid.uuid4().hex;path='/api/com.hlx.standup/server-access/workflow-probe/'+key
admin=member=outsider=None;created=False;exitcode=0
try:
 admin=login(a.admin);member=login(a.member);outsider=login(a.outsider)
 for session,login_name,is_admin in ((admin,a.admin,True),(member,a.member,False),(outsider,a.outsider,False)):
  code,b=call('/api/com.hlx.standup/server-access/context',session)
  check(code==200,'Context available for '+login_name);obj=json.loads(b)
  check(obj.get('release')=='0.10.34' and obj.get('nativeAdmin') is is_admin and obj.get('identityResolved') is True and obj.get('nativeLogin')==login_name,'Correct release and identity for '+login_name)
 print('Synthetic workflow probe key: '+key,flush=True)
 query_path='/api/com.hlx.standup/server-access/probe-query/'+key
 code,b=call(query_path,admin);check(code==200 and json.loads(b).get('count')==0,'Fresh key has no records')
 created=True
 code,b=call(path,admin,{'reader':a.member,'enabled':True},method='POST');check(code==200,'Admin creates test record without explicit ACL')
 obj=json.loads(b);rid=obj.get('id');check(isinstance(rid,str) and bool(rid) and obj.get('key')==key and obj.get('record')==record,'Correct native record returned')
 native='/api/rx/application/record/recordinstance/'+u.quote(record,safe='')+'/'+u.quote(rid,safe='')
 def rows(session):
  q=u.urlencode({'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':record,'queryExpression':f"'536870913' = \"{key}\"",'propertySelection':'379,536870913','pageSize':'10','startIndex':'0'})
  code,b=call('/api/rx/application/datapage?'+q,session)
  if code!=200:return code,None,b
  obj=json.loads(b);check(isinstance(obj,dict) and isinstance(obj.get('data'),list),'Native DataPage contains a data list');return code,obj['data'],b
 def allow(session,who):
  code,b=call(native,session);check(code==200,who+' can read native by ID');obj=json.loads(b)
  check(obj.get('id')==rid or str(obj.get('fieldInstances',{}).get('379',{}).get('value'))==rid,who+' reads correct record ID')
  code,rr,_=rows(session);check(code==200 and len(rr)==1,who+' can find probe in native DataPage');return obj
 def deny(session,who):
  code,b=call(native,session);check(denied(code,b),who+' denied native ID read')
  code,rr,b=rows(session);check(denied(code,b) or code==200 and rr==[],who+' denied native DataPage')
 def verify(reader,enabled):
  obj=allow(admin,'Administrator');fields=obj['fieldInstances']
  check(fields['536870914']['value']==reader and fields['536870919']['value']==('Y' if enabled else 'N') and fields['536870915']['value']=='NATIVE_RULE_PROBE','Business fields persisted on same synthetic record')
 def change(reader,enabled):
  code,b=call(path,admin,{'reader':reader,'enabled':enabled},method='PUT');check(code==200 and json.loads(b).get('id')==rid,'Admin updates business fields without explicit ACL operation');verify(reader,enabled)
 verify(a.member,True);m=allow(member,'Member after native ON_CREATE');deny(outsider,'Outsider after native ON_CREATE')
 # Test direct native field modification, not a malformed request.
 m['fieldInstances']['536870914']['value']=a.outsider
 code,b=call(native,member,m,method='PUT');check(denied(code,b),'Read-only member cannot change rule input')
 code,b=call(path,member,{'reader':a.outsider,'enabled':True},method='PUT');check(denied(code,b,(403,)),'Read-only member cannot invoke administrator workflow transport')
 verify(a.member,True);allow(member,'Member after denied update');deny(outsider,'Outsider after denied update')
 change(a.outsider,True);deny(member,'Former reader after native replacement');allow(outsider,'New reader after native replacement')
 change(a.outsider,False);deny(member,'First reader after native removal');deny(outsider,'Second reader after native removal')
 change(a.member,True);allow(member,'Member after native regrant');deny(outsider,'Outsider after native regrant')
 print('PASS: native Rule grant, replacement, removal and regrant acceptance')
except Exception as e:
 if not isinstance(e,RuntimeError):diagnose()
 print(str(e) if isinstance(e,RuntimeError) else 'FAIL: '+type(e).__name__,file=sys.stderr);exitcode=1
finally:
 if admin and created:
  try:
   code,_=call(path,admin,method='DELETE')
   if code not in (200,204):diagnose();raise RuntimeError('cleanup')
   code,b=call(query_path,admin);check(code==200 and json.loads(b).get('count')==0,'Synthetic workflow record removed')
  except Exception as e:
   print('WARNING: synthetic workflow cleanup failed; key='+key+'; '+type(e).__name__,file=sys.stderr);exitcode=1
 for t in (admin,member,outsider):
  if t:t.jar.clear();t.token=None
sys.exit(exitcode)
