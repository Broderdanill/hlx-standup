#!/usr/bin/env python3
"""Stage strict native read-only RLS in an isolated generated upgrade tree."""
import argparse, copy, json, re
from pathlib import Path
PREFIX='Helix Standup '
KINDS=('Event','Help','Meeting','Meeting Inactive Member','Meeting Participant','Meeting Participant Result','Meeting Question','Meeting Reorder Item','Membership Request','Personal Selection','Profile','Profile Inactive Member','Profile Question','Replay Checkpoint','Team','Team Member','Template','Template Question','Text','Text Value','User Profile')
LABEL='Standup Readers'
LABEL_ID=60020

def parse(text):
 return json.loads('\n'.join(re.findall(r'^   definition     : (.*)$',text,re.M)))
def perm(group,name,typ): return {'ownerId':{'value':group,'type':'GROUP','name':name},'type':typ}
def strict(d,probe):
 d=copy.deepcopy(d)
 if d.get('securityLabels'): raise ValueError('Unexpected pre-existing labels: '+d['name'])
 label=copy.deepcopy(probe['securityLabels'][0]);label.update(name=LABEL,id=LABEL_ID)
 d['securityLabels']=[label]
 d['permissions']=d['fullPermissions']=[perm(1,'Administrator','VISIBLE'),perm(0,'Public','VISIBLE')]
 d['allowNonAdminToDeleteRecordInstances']=False
 d['allowPermissionsOverlay']=False
 for f in d['fieldDefinitions']:
  # Match administrator rights from the isolated probe on core fields; all app data is admin-change only.
  typ='VIEW' if f['fieldOption']=='SYSTEM' or f['id']==2 else 'CHANGE'
  f['permissions']=f['explicitPermissions']=[perm(1,'Administrator',typ),perm(LABEL_ID,LABEL,'VIEW')]
  f['anyUserAllowedToSubmit']=False
  f['allowPermissionsOverlay']=False
  f['allowPermissionsEdit']=False
 return d

def stage(db):
 record=db/'record';paths={p.stem:p for p in record.glob('*.def')};expected={PREFIX+k for k in KINDS};ordinary={n for n in paths if not n.startswith(PREFIX+'Server Pilot ')}
 if ordinary!=expected: raise ValueError('Record coverage mismatch: '+str(ordinary^expected))
 if list(record.glob('*.data')) or list(record.glob('*.options')): raise ValueError('Strict RLS must omit seeds; use an upgrade tree')
 probe=parse(paths[PREFIX+'Server Pilot Security'].read_text());updates=[]
 for name in sorted(expected):
  p=paths[name];raw=p.read_text();d=strict(parse(raw),probe)
  body='\n'.join('   definition     : '+line for line in json.dumps(d,ensure_ascii=False,indent=2).splitlines())
  new,n=re.subn(r'^   definition     : .*?(?=^end\s*$)',lambda _:body+'\n',raw,count=1,flags=re.M|re.S)
  if n!=1 or parse(new)!=d: raise ValueError('Invalid definition wrapper')
  updates.append((p,new))
 for p,new in updates:p.write_text(new)
 print('[HS] Strict native read-only RLS staged on',len(updates),'record definitions; no seed data')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);a=p.parse_args()
 try: stage(a.db)
 except (ValueError,KeyError,OSError) as exc:p.error(str(exc))
