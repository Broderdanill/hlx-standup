#!/usr/bin/env python3
"""Three-account RLS acceptance test. Only synthetic RLS probe rows are created, updated and deleted.
Read-only checks on optional existing native Profile IDs. No password or response body printed.
A green result is specific to the tested record/server, NOT a certification of production RLS.
"""
import argparse, getpass, json, os, sys, urllib.parse as u, urllib.request as req, urllib.error, uuid
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'))
p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'))
p.add_argument('--member',required=True);p.add_argument('--outsider',required=True)
p.add_argument('--profile',help='Optional native profile key where member belongs and outsider does not (read only)')
p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
if not a.confirm_sandbox:sys.exit('Use --confirm-sandbox only in a disposable sandbox')
base=a.url.rstrip('/')
if not (base.startswith('https://') or base=='http://ars.sandbox:8008'):sys.exit('HTTPS required except known sandbox URL')
if len({a.admin.casefold(),a.member.casefold(),a.outsider.casefold()})!=3:sys.exit('Three distinct accounts required')
class NoRedirect(req.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=req.build_opener(NoRedirect())
def call(path,token=None,data=None,method=None):
 h={'Accept':'application/json','X-Requested-By':'HelixStandupRLS'}
 if token:h['Authorization']='AR-JWT '+token
 body=None
 if data is not None:
  if isinstance(data,bytes):body=data;h['Content-Type']='application/x-www-form-urlencoded'
  else:body=json.dumps(data).encode();h['Content-Type']='application/json'
 r=req.Request(base+path,data=body,headers=h,method=method)
 try:
  with opener.open(r,timeout=60) as f:return f.status,f.read(2_000_000)
 except urllib.error.HTTPError as e:return e.code,e.read(2_000_000)
def check(condition,label):
 if not condition:raise RuntimeError('FAIL: '+label)
 print('PASS:',label,flush=True)
def login(user):
 code,b=call('/api/jwt/login',data=u.urlencode({'username':user,'password':getpass.getpass('Password for '+user+': ')}).encode())
 if code!=200:raise RuntimeError('Authentication failed: HTTP '+str(code))
 token=b.decode().strip()
 if not token or any(x.isspace() for x in token):raise RuntimeError('Unexpected token response')
 return token
record='com.hlx.standup:Helix Standup Server Pilot Security';key='RLS-'+uuid.uuid4().hex;path='/api/com.hlx.standup/server-access/probe/'+key
admin=member=outsider=None;created=False;exitcode=0
try:
 admin=login(a.admin);member=login(a.member);outsider=login(a.outsider)
 # Both normal test accounts must be denied administrator-only resource access.
 for token in (member,outsider):
  code,_=call('/api/com.hlx.standup/server-pilot/security-audit',token);check(code in (401,403),'Normal account is not administrator')
 code,b=call(path,admin,{'reader':a.member});created=True;check(200<=code<300,'Admin creates synthetic security label probe');rid=json.loads(b)['id'];check(isinstance(rid,str) and bool(rid),'Native record ID returned')
 native='/api/rx/application/record/recordinstance/'+u.quote(record,safe='')+'/'+u.quote(rid,safe='')
 def rows(token):
  q=u.urlencode({'dataPageType':'com.bmc.arsys.rx.application.record.datapage.RecordInstanceDataPageQuery','recorddefinition':record,'queryExpression':f"'536870913' = \"{key}\"",'propertySelection':'379,536870913,8','pageSize':'10','startIndex':'0'})
  code,b=call('/api/rx/application/datapage?'+q,token)
  return code,json.loads(b).get('data',[]) if code==200 else []
 def allow(token,who):
  code,b=call(native,token);check(code==200,who+' can read native by ID');obj=json.loads(b);check(obj.get('id')==rid or str(obj.get('fieldInstances',{}).get('379',{}).get('value'))==rid,who+' reads correct record ID')
  code,rr=rows(token);check(code==200 and len(rr)==1,who+' can find probe in native data page')
  code,b=call(path,token);check(code==200 and json.loads(b).get('id')==rid,who+' can read via server resource');return obj
 def deny(token,who):
  code,_=call(native,token);check(code in (401,403,404),who+' denied native ID read')
  code,rr=rows(token);check(code in (401,403,404) or code==200 and not rr,who+' denied native query')
  code,_=call(path,token);check(code in (401,403,404),who+' denied custom resource read')
 original=allow(admin,'Admin');allow(member,'Member');deny(outsider,'Outsider')
 # Positive control: same native PUT route and a valid full record body. Only synthetic data.
 original['fieldInstances']['8']['value']='Administrator write control';code,_=call(native,admin,original,method='PUT');check(200<=code<300,'Admin can write same native record')
 code,b=call(native,admin);check(code==200 and json.loads(b)['fieldInstances']['8']['value']=='Administrator write control','Admin write persisted')
 m=allow(member,'Member after admin write');m['fieldInstances']['8']['value']='Unprivileged write attempt';code,_=call(native,member,m,method='PUT');check(code in (400,401,403,404),'Member denied direct write')
 code,b=call(native,admin);check(code==200 and json.loads(b)['fieldInstances']['8']['value']=='Administrator write control','Read-only probe remained unchanged')
 code,_=call(path+'/revoke',member,{});check(code in (401,403),'Member denied ACL change')
 code,_=call(path+'/revoke',admin,{});check(200<=code<300,'Admin revokes user label without deleting row');allow(admin,'Admin after revocation');deny(member,'Former member');deny(outsider,'Outsider after revocation')
 if a.profile:
  endpoint='/api/com.hlx.standup/server-access/membership/'+u.quote(a.profile,safe='')
  for token,expected in [(member,True),(outsider,False)]:
   code,b=call(endpoint,token);check(code==200 and json.loads(b).get('member') is expected,'Existing native membership evaluation matches expected')
 print('PASS: isolated native security-label acceptance tests')
except Exception as e:
 print(str(e) if isinstance(e,RuntimeError) else 'FAIL: '+type(e).__name__,file=sys.stderr);exitcode=1
finally:
 if admin and created:
  try:
   code,_=call(path,admin,method='DELETE')
   if code not in (200,204):raise RuntimeError('cleanup')
   print('Synthetic RLS probe removed')
  except Exception:
   print('WARNING: synthetic probe cleanup failed; key='+key,file=sys.stderr);exitcode=1
 for t in (admin,member,outsider):
  if t:
   try:call('/api/jwt/logout',t,method='POST')
   except Exception:pass
sys.exit(exitcode)
