#!/usr/bin/env python3
"""Generate ordinary native Rule RLS definitions in a seed-free sandbox upgrade tree.
Admin-only ACL input, normal users read-only. No automatic membership recomputation yet.
"""
import argparse, copy, json, re, runpy, uuid
from pathlib import Path
S=runpy.run_path(str(Path(__file__).with_name('stage-rls.py')))
FIELD=536871090
FIELD_NAME='RLS Readers Input'
NS='com.hlx.standup:'
RULES=('RLS - Ordinary readers replace','RLS - Ordinary readers clear')
def wrap(raw,d):
 body='\n'.join('   definition     : '+line for line in json.dumps(d,ensure_ascii=False,indent=2).splitlines())
 new,n=re.subn(r'^   definition     : .*?(?=^end\s*$)',lambda _:body+'\n',raw,count=1,flags=re.M|re.S)
 if n!=1 or S['parse'](new)!=d:raise ValueError('Invalid native definition wrapper')
 return new

def stage(db):
 # Reuse the already-defined strict metadata, then protect the new input field even from readers.
 S['stage'](db)
 for kind in S['KINDS']:
  p=db/'record'/(S['PREFIX']+kind+'.def');raw=p.read_text();d=S['parse'](raw)
  if any(f['id']==FIELD or f['name']==FIELD_NAME for f in d['fieldDefinitions']):raise ValueError('ACL input collision')
  f=copy.deepcopy(next(f for f in d['fieldDefinitions'] if f['id']==536870914))
  f.update(id=FIELD,name=FIELD_NAME,description='Administrator-only comma-separated native reader logins. Blank clears all. Never set by client.',fieldOption='OPTIONAL',maxLength=32767,defaultValue=None,permissions=[S['perm'](1,'Administrator','CHANGE')],explicitPermissions=[S['perm'](1,'Administrator','CHANGE')],anyUserAllowedToSubmit=False)
  d['fieldDefinitions'].append(f);p.write_text(wrap(raw,d))
 # Use exactly the tested native actions/wrapper. One rule pair per record avoids cross-record expression ambiguity.
 c=db/'container/com.hlx.standup.def';s=c.read_text();count=int(re.search(r'num-references : (\d+)',s).group(1));assert s.endswith('end\n');s=s[:-4]
 for kind in S['KINDS']:
  for i,base in enumerate(RULES):
   grant=i==0;name=base+' - '+kind;full=NS+name
   template=db/'rule'/('RLS - Native rule probe '+('grant' if grant else 'revoke')+'.def');d=S['parse'](template.read_text())
   d.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Native ACL assignment from administrator-only field on ordinary records; no client-supplied ACL.',recordDefinitionNames=[NS+S['PREFIX']+kind])
   d['triggerEvent']['eventTypes']=['ON_CREATE','ON_UPDATE'];d['triggerEvent']['executionOrder']=500+i*10
   ref='${ruleContext.'+str(FIELD)+'}';null='$'+chr(92)+'NULL$'
   d['qualification']={'name':None,'expression':f'({ref} != {null}) AND ({ref} != "")' if grant else f'({ref} = {null}) OR ({ref} = "")'}
   m=d['actions'][0]['inputMap'];next(x for x in m if x['assignTarget']=='securityLabel')['expression']=json.dumps(S['LABEL'])
   if grant:next(x for x in m if x['assignTarget']=='userNames')['expression']=ref
   raw=template.read_text().replace(NS+template.stem,full,1);(db/'rule'/(name+'.def')).write_text(wrap(raw,d))
   for typ,val in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
    s+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',s,count=1)+'end\n')
 print('[HS] Native rules staged on',len(S['KINDS']),'ordinary records; normal users read-only')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);a=p.parse_args();stage(a.db)
