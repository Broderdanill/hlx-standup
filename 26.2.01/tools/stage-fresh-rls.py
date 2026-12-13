#!/usr/bin/env python3
"""Deterministically materialize full native-RLS INSTALL definitions and demo data.
No server access. Existing fixture definitions are never modified. Demo accounts
are intentionally fixed to the sandbox accounts used in the acceptance tests.
"""
import argparse, copy, json, re, runpy, shutil, tempfile, uuid
from pathlib import Path
import xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[1]
N=runpy.run_path(str(Path(__file__).with_name('stage-native-rls.py')))
S=N['S']; FIELD=N['FIELD']; NS=N['NS']; PREFIX=S['PREFIX']
AR='urn:remedy:schemas:ars'; XSI='http://www.w3.org/2001/XMLSchema-instance'
TEAM_LOGINS={'ATLAS':['test_user'],'ORION':['test_user2'],'NOVA':['test_user','test_user2'],'FLUX':[]}
MEMBER_LOGINS={'ATLAS-1':'test_user','ORION-1':'test_user2','NOVA-1':'test_user','NOVA-2':'test_user2'}
ACCOUNTS=['test_user','test_user2']

def part(text, name):
 return ''.join(re.findall(r'^   '+name+r'\s+: (.*)$',text,re.M)).replace('\x01','\n')
def mapped(mapping):
 return {x.attrib['name']:int(y.attrib['arFieldId']) for x in mapping.iter() if x.tag==f'{{{AR}}}element' and 'name' in x.attrib for y in x if y.tag==f'{{{AR}}}fieldMapping'}
def seed_signature(text):
 mapping=ET.fromstring(part(text,'data-mapping')); rows=ET.fromstring(part(text,'data')); fields=mapped(mapping)
 return (next(x.attrib['formName'] for x in mapping.iter() if x.tag==f'{{{AR}}}form'),fields,[{fields[x.tag]:x.text for x in row} for row in rows])
def options_signature(text):
 return {k:v for line in text.splitlines() if '=' in line and not line.startswith(('#','!')) for k,v in [line.split('=',1)] if k in ('IgnoreRuleExecution','DuplicateDataActionType','Name','ImportOrder')}
def acl(kind,row):
 if kind=='Team':team=row['536870913']
 elif kind in ('Profile','Team Member'):team=row['536870916']
 elif kind in ('Template','Template Question'):return ACCOUNTS.copy()
 else:raise ValueError('Unmapped seed kind '+kind)
 return TEAM_LOGINS[team].copy()
def add_mapping(mapping, name, field, datatype="string"):
 if field in mapped(mapping).values():raise ValueError('Seed field already mapped')
 entry=next(x for x in mapping.iter() if x.tag==f'{{{AR}}}element' and x.get('name')=='entryItem')
 elem=ET.SubElement(entry,f'{{{AR}}}element',{'dataType':datatype,'name':name})
 ET.SubElement(elem,f'{{{AR}}}fieldMapping',{'arFieldId':str(field)})
def xmltext(e):
 return '<?xml version="1.0" encoding="utf-8"?>'+ET.tostring(e,encoding='unicode',short_empty_elements=True)
def chunks(name,text):
 return ''.join(f'   {name:<15}: {text[i:i+135]}\n' for i in range(0,len(text),135))
# Same verified ACL input on all 21 records. Share the workflow instead of 42 copies.
# Limit the Edit label to fields that are not identifiers, revisions, ACLs or memberships.
EDIT_LABEL='Standup Edit'; EDIT_ID=60021
EDIT_FIELDS={'Team':{536870914,536871057,536871015},'Profile':{536870914,536871009,536871010}}
def compact_workflow(db):
 c=db/'container/com.hlx.standup.def';text=c.read_text();rules=db/'rule';old=sorted(rules.glob('RLS - Ordinary *.def'))
 assert len(old)==42
 # The generator appends exactly 3 container references per rule at the end.
 first=text.index('reference {',text.index('num-references'))
 blocks=list(re.finditer(r'reference \{\n.*?\n\}\n',text,re.S));remove=[]
 for i,m in enumerate(blocks):
  if 'com.hlx.standup:RLS - Ordinary ' in m.group():
   assert i>=2 and '32839' in blocks[i-2].group() and '32848' in blocks[i-1].group()
   remove.extend([blocks[i-2],blocks[i-1],m])
 assert len(remove)==126
 for m in sorted(remove,key=lambda x:x.start(),reverse=True):text=text[:m.start()]+text[m.end():]
 count=int(re.search(r'num-references : (\d+)',text).group(1))-len(remove)
 text=text[:-4]
 for kind,fields in EDIT_FIELDS.items():
  p=db/'record'/(PREFIX+kind+'.def');raw=p.read_text();data=S['parse'](raw);label=copy.deepcopy(data['securityLabels'][0]);label.update(name=EDIT_LABEL,id=EDIT_ID);data['securityLabels'].append(label)
  for f in data['fieldDefinitions']:
   if f['id'] in fields:
    for key in ('permissions','explicitPermissions'):f[key].append(S['perm'](EDIT_ID,EDIT_LABEL,'CHANGE'))
  p.write_text(N['wrap'](raw,data))
 for suffix,kinds,label,order in [('View',S['KINDS'],S['LABEL'],500),('Edit',tuple(EDIT_FIELDS),EDIT_LABEL,520)]:
  for i,base in enumerate(N['RULES']):
   raw=(rules/(base+' - Team.def')).read_text();rule=S['parse'](raw);short='RLS - Ordinary '+suffix+' '+('replace' if i==0 else 'clear');full=NS+short
   rule.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),recordDefinitionNames=[NS+PREFIX+k for k in kinds],description='Shared native ACL from administrator-only input. Never trust client ACL values.')
   rule['triggerEvent']['executionOrder']=order+10*i
   next(x for x in rule['actions'][0]['inputMap'] if x['assignTarget']=='securityLabel')['expression']=json.dumps(label)
   # Keep import unconditional on OPERATION (SDK import paths can differ).
   for updating in (False,True):
    obj=copy.deepcopy(rule);short2=short+(' on update' if updating else '');full2=NS+short2
    obj.update(name=full2,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full2).hex[:28].upper())
    obj['triggerEvent']['eventTypes']=['ON_UPDATE'] if updating else ['ON_CREATE','ON_IMPORT']
    if not updating and suffix=='View':obj['recordDefinitionNames'].remove(NS+PREFIX+'Membership Request')
    if updating:
     ref='${ruleContext.'+str(FIELD)+'}'
     obj['qualification']['expression']=changed(FIELD)+' AND ('+obj['qualification']['expression']+')'
    (rules/(short2+'.def')).write_text(N['wrap'](raw.replace(NS+base+' - Team',full2,1),obj))
    for typ,val in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full2)}\\{full2}\\')):
     text+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
 for p in old:p.unlink()
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
# Read-only parent lookup, following the BMC Data Connector exported native
# "Set Interval Details" Rule (getRecordsByQuery, outputMap to current record).
# Only ON_CREATE: existing ACL values are not overwritten and membership changes
# are NOT a full ACL reconciliation. No run-as/elevation or public field grants.
# Parent IDs are immutable/admin-only in this release. Blank/missing parents never
# supply a new grant. The referenced parent key has a unique native index.
# Roster and profile children are staged before the parent revision commits.
# TeamAclService grants access to the selected revision during parent publication.
INHERIT_RULES=(
 ('Team',536871016,('Profile','Meeting','Meeting Participant Result','Help')),
 ('Profile',536871017,('Event','Meeting Participant','Meeting Question','Meeting Inactive Member','Meeting Reorder Item')),
)
def inherit_workflow(db):
 c=db/'container/com.hlx.standup.def';text=c.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 # The original indexes on Key were non-unique. A fresh install can enforce
 # a single authoritative parent; copying the first of duplicate rows is unsafe.
 for kind in ('Team','Profile'):
  path=db/'record'/(PREFIX+kind+'.def');raw=path.read_text();d=S['parse'](raw)
  indexes=[i for i in d['indexDefinitions'] if i['indexFieldIds']==[536870913]];assert len(indexes)==1
  indexes[0]['unique']=True;path.write_text(N['wrap'](raw,d))
 source=(db/'rule'/'RLS - Ordinary View replace.def').read_text();base=S['parse'](source)
 for parent,link,kinds in INHERIT_RULES:
  short='RLS - Ordinary inherit '+parent+' on create';full=NS+short;obj=copy.deepcopy(base)
  parent_def=S['parse']((db/'record'/(PREFIX+parent+'.def')).read_text())
  ref='${ruleContext.'+str(FIELD)+'}';relation='${ruleContext.'+str(link)+'}'
  obj.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Copy existing trusted parent reader list on create, before native View/Edit rules. No membership recalculation or privilege elevation.',recordDefinitionNames=[NS+PREFIX+k for k in kinds])
  obj['triggerEvent'].update(eventTypes=['ON_CREATE'],executionOrder=450)
  obj['qualification']['expression']='(('+ref+' = $\\NULL$) OR ('+ref+' = "")) AND ('+relation+' != $\\NULL$) AND ('+relation+' != "")'
  obj['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Read parent ACL','actionTypeName':'getRecordsByQuery','inputMap':[
   {'assignTarget':'queryExpression','expression':"'536870913' = "+relation+" AND '536870919' = \"Y\" AND '536870915' = \""+parent.upper()+"\""},
   {'assignTarget':'recordDefinitionName','expression':json.dumps(parent_def['guid'])},
   {'assignTarget':'fieldIDs','expression':json.dumps('379,'+str(FIELD))}],
   'outputMap':[{'assignTarget':'RLS Readers Input','expression':'${actionResult.output[0].RLS Readers Input}'}],'runAsUser':None}]
  (db/'rule'/(short+'.def')).write_text(N['wrap'](source.replace(base['name'],full,1),obj))
  for typ,val in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
   text+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
# Reuse BMC Data Connector's exported custom Rule Action format: a registered
# Service receives $ENTRY$. The action computes the protected input and updates
# related inputs; the existing native label Rules perform actual label changes.
def changed(field):
 ref='${ruleContext.'+str(field)+'}';old='OLDVALUE('+ref+')';new='NEWVALUE('+ref+')';null='$\\NULL$'
 return f'(({old} != {new}) OR ({old} = {null} AND {new} != {null}) OR ({old} != {null} AND {new} = {null}))'
def recalculate_workflow(db):
 c=db/'container/com.hlx.standup.def';text=c.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 source=(db/'rule'/'RLS - Ordinary View replace.def').read_text();base=S['parse'](source)
 specs=[('Team on update','Team',['ON_UPDATE'],[536871000,536870919,536871001]),('Profile on update','Profile',['ON_UPDATE'],[536871000,536870919,536871003]),('Profile on create','Profile',['ON_CREATE'],[])]
 for suffix,kind,events,fields in specs:
  short='RLS - Ordinary recalculate '+suffix;full=NS+short;obj=copy.deepcopy(base)
  obj.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Sandbox: recalculate team ACL from the prospective parent and current native roster. Administrator context only. Shared Rules set native labels.',recordDefinitionNames=[NS+PREFIX+kind])
  obj['triggerEvent'].update(eventTypes=events,executionOrder=470)
  # Clean-import seed Profiles inherit the team roster and ON_IMPORT is not a
  # trigger. UI creation of a meeting always stages an explicit first member.
  obj['qualification']['expression']=' OR '.join(changed(f) for f in fields) if fields else '(${ruleContext.536871003} != $\\NULL$)'
  obj['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Recalculate Standup Team Access','actionTypeName':NS+'Recalculate Standup Team Access','inputMap':[{'assignTarget':'Parent Record','expression':'$\\ENTRY$'}],'outputMap':[{'assignTarget':'RLS Readers Input','expression':'${actionResult.output}'}],'runAsUser':None}]
  (db/'rule'/(short+'.def')).write_text(N['wrap'](source.replace(base['name'],full,1),obj))
  for typ,val in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
   text+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')

# Separate, intentionally public discovery projection. No roster, ACL, notes, avatar,
# personal data or meeting results are stored here. Submitter is the only initial
# ordinary reader of an application; native reconciliation may add team readers.
DIRECTORY='Directory'
DIR_FIELDS={1,379,536870913,536870914,536870915,536870916,536870919}
JOIN_SUBMIT={2,8,536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871014,536871038,536871018,536871016,536871017}
def guid(s):return uuid.uuid5(uuid.NAMESPACE_URL,s).hex.upper().translate(str.maketrans('0123456789ABCDEF','ABCDEFGHIJKLMNOP'))[:31]
def directory_workflow(db):
 c=db/'container/com.hlx.standup.def';text=c.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 def ref(full,typ,aux):
  nonlocal text,count
  for t,v in ((32839,'2\\2\\'),(aux,'0\\'),(typ,f'4\\{len(full)}\\{full}\\')):
   text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 record=db/'record';raw=(record/(PREFIX+'Team.def')).read_text();d=S['parse'](raw);full=NS+PREFIX+DIRECTORY
 d.update(name=full,guid=guid(full),description='Public authenticated directory: team/meeting names and keys only.',securityLabels=[],indexDefinitions=[{'indexName':'HS_DIR_01_IX','unique':True,'indexFieldIds':[536870915,536870913],'ignoreBlankValues':False},{'indexName':'HS_DIR_02_IX','unique':False,'indexFieldIds':[536870916],'ignoreBlankValues':False}])
 d['fieldDefinitions']=[f for f in d['fieldDefinitions'] if f['id']<536870000 or f['id'] in DIR_FIELDS]
 for f in d['fieldDefinitions']:
  permissions=[p for p in f['permissions'] if p['ownerId']['value']==1]
  if f['id'] in DIR_FIELDS:permissions.append(S['perm'](0,'Public','VIEW'))
  f.update(permissions=permissions,explicitPermissions=copy.deepcopy(permissions),anyUserAllowedToSubmit=False)
 (record/(PREFIX+DIRECTORY+'.def')).write_text(N['wrap'](raw.replace(NS+PREFIX+'Team',full,1),d));ref(full,14,32847)
 # Only this record supports ordinary submit. Never expose the protected ACL input,
 # and do not give Submitter any CHANGE. Helix requires Submit on Created By;
 # the unconditional native rule checks the value against the authenticated session.
 p=record/(PREFIX+'Membership Request.def');raw=p.read_text();d=S['parse'](raw)
 for f in d['fieldDefinitions']:
  if f['id']!=FIELD:
   f['permissions'].append(S['perm'](3,'Submitter','VIEW'));f['explicitPermissions']=copy.deepcopy(f['permissions'])
  f['anyUserAllowedToSubmit']=f['id'] in JOIN_SUBMIT
 d['indexDefinitions'].append({'indexName':'HS_JOIN_KEY_IX','unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False})
 p.write_text(N['wrap'](raw,d))
 source=(db/'rule'/'RLS - Ordinary View replace.def').read_text();base=S['parse'](source)
 specs=[('Directory - publish on create',('Team','Profile'),['ON_CREATE'],540,'(${ruleContext.536870913} != $\\NULL$)','Publish Standup Directory','Parent Record'),
        ('Directory - publish on update',('Team','Profile'),['ON_UPDATE'],540,' OR '.join(changed(f) for f in (536870914,536870919)),'Publish Standup Directory','Parent Record'),
        ('Directory - remove on delete',('Team','Profile'),['ON_DELETE'],540,'(${ruleContext.536870913} != $\\NULL$)','Remove Standup Directory','Parent Record'),
        ('Membership - validate on create',('Membership Request',),['ON_CREATE'],440,'1 = 1','Validate Standup Membership Request','Request Record')]
 for short,kinds,events,order,qual,action,param in specs:
  full=NS+short;obj=copy.deepcopy(base);obj.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Native discovery/request workflow. No public private-record access.',recordDefinitionNames=[NS+PREFIX+k for k in kinds]);obj['triggerEvent'].update(eventTypes=events,executionOrder=order);obj['qualification']['expression']=qual
  obj['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':action,'actionTypeName':NS+action,'inputMap':[{'assignTarget':param,'expression':'$\\ENTRY$'}],'outputMap':[],'runAsUser':None}]
  (db/'rule'/(short+'.def')).write_text(N['wrap'](source.replace(base['name'],full,1),obj));ref(full,15,32848)
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
def meeting_command_workflow(db):
 record=db/'record';rules=db/'rule';container=db/'container/com.hlx.standup.def'
 original=(record/(PREFIX+'Membership Request.def')).read_text();request=S['parse'](original)
 event=S['parse']((record/(PREFIX+'Event.def')).read_text())
 name=NS+PREFIX+'Meeting Command'
 command=copy.deepcopy(request)
 command.update(name=name,guid=guid(name),description='Private submitter command and receipt.',securityLabels=[])
 aliases={536871021:'Command Type',536871019:'Meeting Key',536871022:'Control Revision',
          536871027:'Command Payload',536871055:'Expected Profile Revision',536871058:'Expected Team Revision'}
 retained={2,8,536870913,536870914,536870915,536870916,536870918,536870919,536871000,
           536871016,536871017,536871018,FIELD}
 command['fieldDefinitions']=[f for f in command['fieldDefinitions'] if f['id']<536870000 or f['id'] in retained]
 prototypes={f['id']:f for f in event['fieldDefinitions']}
 key_field=next(f for f in command['fieldDefinitions'] if f['id']==536870913)
 for fid,label in aliases.items():
  field=copy.deepcopy(key_field)
  if fid in prototypes:field['maxLength']=prototypes[fid].get('maxLength',90)
  field.update(id=fid,name=label,fieldOption='OPTIONAL',defaultValue=None,anyUserAllowedToSubmit=True)
  if fid==536871027:field['maxLength']=32767
  command['fieldDefinitions'].append(field)
 for f in command['fieldDefinitions']:
  if f['id']!=FIELD:
   f['permissions']=[p for p in f['permissions'] if p['ownerId']['value'] in (1,3)]
   f['explicitPermissions']=copy.deepcopy(f['permissions'])
  f['anyUserAllowedToSubmit']=f['id'] in (retained-{FIELD})|aliases.keys()
 next(f for f in command['fieldDefinitions'] if f['id']==536871018)['maxLength']=90
 command['indexDefinitions']=[
  {'indexName':'HS_MEETING_COMMAND_KEY_IX','unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False},
  {'indexName':'HS_MEETING_PENDING_IX','unique':False,'indexFieldIds':[536871018,536870915],'ignoreBlankValues':False}]
 (record/(PREFIX+'Meeting Command.def')).write_text(N['wrap'](original.replace(request['name'],name,1),command))
 source=(rules/'Membership - validate on create.def').read_text();template=S['parse'](source)
 specs=[
  ('Meeting Command - validate',template['triggerEvent'],'1 = 1','Validate Standup Meeting Command','RLS Readers Input',True),
  ('Meeting Command - execute',{'resourceType':'com.bmc.arsys.rx.services.rule.domain.TimerTriggerEvent','poolNumber':1,
    'timeCriteria':{'resourceType':'com.bmc.arsys.rx.services.rule.domain.IntervalTime','days':0,'hours':0,'minutes':0,'seconds':5}},
    '${ruleContext.536870915} = "COMMAND" AND ${ruleContext.536871018} = "pending"',
    'Execute Standup Meeting Command','Request Status',False),
 ]
 refs=[(name,14,32847)]
 for short,trigger,qualification,action,target,run_as in specs:
  rule=copy.deepcopy(template);full=NS+short
  rule.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),
              recordDefinitionNames=[name],description='Native submit and transaction processing for protected meeting events.')
  rule['triggerEvent']=trigger
  rule['qualification']['expression']=qualification
  rule['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction',
                    'name':action,'actionTypeName':NS+action,'inputMap':[{'assignTarget':'Command','expression':r'$\ENTRY$'}],
                    'outputMap':[{'assignTarget':target,'expression':'${actionResult.output}'}],'runAsUser':run_as}]
  (rules/(short+'.def')).write_text(N['wrap'](source.replace(template['name'],full,1),rule))
  refs.append((full,15,32848))
 text=container.read_text();assert text.endswith('end\n');text=text[:-4]
 count=int(re.search(r'num-references : (\d+)',text).group(1))
 for name,typ,aux in refs:
  for t,v in ((32839,'2\\2\\'),(aux,'0\\'),(typ,f'4\\{len(name)}\\{name}\\')):
   text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 container.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')

def directory_seeds(record):
 # Materialize the separate nine-row public catalog from the actual seed headers.
 # Only approved fields are copied; core metadata is synthetic, not source data.
 source=(record/(PREFIX+'Team.data')).read_text();mapping=ET.fromstring(part(source,'data-mapping'));entry=next(x for x in mapping.iter() if x.tag==f'{{{AR}}}element' and x.get('name')=='entryItem');fields=mapped(mapping)
 full=NS+PREFIX+DIRECTORY
 next(x for x in mapping.iter() if x.tag==f'{{{AR}}}form').set('formName',full)
 for e in list(entry):
  if fields[e.get('name')] not in DIR_FIELDS|{2,3,4,5,6,7,8,16}:entry.remove(e)
 fields=mapped(mapping);data=ET.Element('entryList');i=0
 for kind in ('Team','Profile'):
  _,_,rows=seed_signature((record/(PREFIX+kind+'.data')).read_text())
  for old in rows:
   i+=1;cat=old[536870915];key=old[536870913];row=ET.SubElement(data,'entryItem')
   values={1:str(i).zfill(15),379:guid(full+cat+key),2:'Demo',3:'2026-11-27T09:00:00+00:00',4:None,5:'Demo',6:'2026-11-27T09:00:00+00:00',7:'New',8:'Directory entry',16:'Not Listening',536870913:key,536870914:old[536870914],536870915:cat,536870916:old[536870916],536870919:'Y'}
   for tag,f in fields.items():
    e=ET.SubElement(row,tag);v=values[f]
    if v is None:e.set(f'{{{XSI}}}nil','true')
    else:e.text=v
 p=record/(PREFIX+DIRECTORY+'.data');p.write_text(source.split('   data-mapping',1)[0].replace(NS+PREFIX+'Team',full)+chunks('data-mapping',xmltext(mapping))+chunks('data',xmltext(data))+'end\n')
 opts=(record/(PREFIX+'Team.options')).read_text().replace(PREFIX+'Team',PREFIX+DIRECTORY);p.with_suffix('.options').write_text(opts)

def generate(out):
 shutil.copytree(R/'app/legacy-definitions',out)
 db=out/'db';record=db/'record'
 seedfiles={p.name:p.read_bytes() for p in record.iterdir() if p.suffix in ('.data','.options')}
 for name in seedfiles:(record/name).unlink()
 N['stage'](db)
 # ON_IMPORT is a documented native trigger; runtime package import behavior is
 # deliberately tested separately, not assumed from the existing submit test.
 for f in (db/'rule').glob('RLS - Ordinary *.def'):
  raw=f.read_text();d=S['parse'](raw);d['triggerEvent']['eventTypes'].append('ON_IMPORT');f.write_text(N['wrap'](raw,d))
 compact_workflow(db)
 inherit_workflow(db)
 # Permit idempotent native publication by reserving each command key once.
 # The rule applies only to clean installs, which have no legacy event rows.
 event=db/'record'/(PREFIX+'Event.def')
 raw=event.read_text()
 definition=S['parse'](raw)
 definition['indexDefinitions'].append({'indexName':'HS_EVENT_KEY_IX','unique':True,
                                         'indexFieldIds':[536870913],'ignoreBlankValues':False})
 event.write_text(N['wrap'](raw,definition))
 recalculate_workflow(db)
 directory_workflow(db)
 meeting_command_workflow(db)
 dashboard=db/'view/Helix Standup Dashboard.def'
 view=dashboard.read_text()
 marker='   definition     :             "replayCheckpoints": "false",'
 assert view.count(marker)==1
 view=view.replace(marker,marker+chr(10)+'   definition     :             "meetingCommandQueue": "true",')
 dashboard.write_text(view)
 ET.register_namespace('',AR);ET.register_namespace('xsi',XSI)
 manifest=[]
 for name,raw in sorted(seedfiles.items()):
  p=record/name
  if p.suffix=='.options':
   text=raw.decode();assert options_signature(text)['IgnoreRuleExecution']=='false';p.write_bytes(raw);continue
  kind=p.stem.removeprefix(PREFIX);text=raw.decode();mapping=ET.fromstring(part(text,'data-mapping'));data=ET.fromstring(part(text,'data'));fields=mapped(mapping)
  acltag='f536871090_RLS_Readers_Input';add_mapping(mapping,acltag,FIELD)
  logintag='f536871039_Member_Login'
  if kind=='Team Member':add_mapping(mapping,logintag,536871039)
  # NULL denotes inherited team roster; zero denotes an explicit empty roster.
  # Map and emit the field even when NULL to prevent stale override counts on merge.
  counttag='f536871003_Member_Count'
  if kind=='Profile':add_mapping(mapping,counttag,536871003,'int')
  for row in data:
   old={str(fields[x.tag]):x.text for x in row};readers=acl(kind,old)
   # Import data must follow the mapping order, including empty optional fields.
   field=ET.SubElement(row,acltag)
   if readers:field.text=','.join(readers)
   else:field.set(f'{{{XSI}}}nil','true')
   if kind=='Team Member':
    login=MEMBER_LOGINS.get(old['536871037'])
    field=ET.SubElement(row,logintag)
    if login:field.text=login
    else:field.set(f'{{{XSI}}}nil','true')
   if kind=='Profile':
    field=ET.SubElement(row,counttag);field.set(f'{{{XSI}}}nil','true')
   manifest.append({'kind':kind,'id':old['379'],'key':old['536870913'],'scope':old['536870916'],'readers':readers})
  # Preserve BMC data wrapper and original field mapping, adding only trusted seed fields.
  header=text.split('   data-mapping',1)[0]
  p.write_text(header+chunks('data-mapping',xmltext(mapping))+chunks('data',xmltext(data))+'end\n')
  assert len(seed_signature(p.read_text())[2])==len(data)
 directory_seeds(record)
 return sorted(manifest,key=lambda x:(x['kind'],x['key']))
def snapshot(path):return {str(p.relative_to(path)):p.read_bytes() for p in path.rglob('*') if p.is_file()}
def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--check',action='store_true');g.add_argument('--generate',action='store_true');a=p.parse_args()
 dest=R/'app/definitions';manifest=R/'app/demo/fresh-rls-seeds.json'
 with tempfile.TemporaryDirectory() as t:
  tmp=Path(t)/'definitions';rows=generate(tmp);expected=json.dumps({'schema':1,'accounts':ACCOUNTS,'teams':TEAM_LOGINS,'rows':rows},indent=2,ensure_ascii=False)+'\n'
  if a.check:
   if snapshot(tmp)!=snapshot(dest) or not manifest.is_file() or manifest.read_text()!=expected:raise SystemExit('Fresh native definitions/seed manifest out of sync; run --generate in source tree and review')
  else:
   if dest.exists():shutil.rmtree(dest)
   shutil.copytree(tmp,dest);manifest.write_text(expected)
 print('[HS] Full native RLS definitions:',len(S['KINDS']),'protected record types, 21 rules,',len(rows),'protected demo records + 9 public directory records; no server changes')
if __name__=='__main__':main()
