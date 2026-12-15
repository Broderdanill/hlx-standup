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
# Deliberately separate load-test fixtures, so the four functional teams keep their exact rosters.
SCALE_TEAMS=120
SCALE_MEMBER_IDS={}
for i in range(1,SCALE_TEAMS+1):
 team=f'LOAD-{i:03d}'
 logins=(['test_user'] if i<=60 else ['test_user2'] if i<=90 else ACCOUNTS.copy() if i<=110 else [])
 TEAM_LOGINS[team]=logins
 for j,login in enumerate(logins,1):
  member=f'{team}-{j}'
  MEMBER_LOGINS[member]=login
  SCALE_MEMBER_IDS[member]=login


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
 elif kind in ('Template','Template Question','Text Value'):return ACCOUNTS.copy()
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
EDIT_FIELDS={'Team':{536870919,536870914,536871057,536871015},'Profile':{536870919,536870914,536871004,536871005,536871009,536871010,536871092},'Profile Question':{536871041}}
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
 ('Template',536871004,('Template Question',)),
 ('Team',536871016,('Profile','Meeting','Meeting Participant Result','Help')),
 ('Profile',536871017,('Event','Meeting Participant','Meeting Question','Meeting Inactive Member','Meeting Reorder Item')),
)
def inherit_workflow(db):
 c=db/'container/com.hlx.standup.def';text=c.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 # The original indexes on Key were non-unique. A fresh install can enforce
 # a single authoritative parent; copying the first of duplicate rows is unsafe.
 for kind in ('Team','Profile','Template'):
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
def template_selection_workflow(db):
 # Only a single scalar template reference is editable by an existing team reader.
 # No custom-question children, revision, or ACL fields are granted.
 c=db/'container/com.hlx.standup.def';text=c.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 source=(db/'rule'/'RLS - Ordinary View replace.def').read_text();obj=S['parse'](source);old=obj['name'];short='Profile - validate template selection';full=NS+short
 obj.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Validate exclusive template or complete custom question list in the current user context; no writes or ACL changes.',recordDefinitionNames=[NS+PREFIX+'Profile'])
 obj['triggerEvent'].update(eventTypes=['ON_UPDATE'],executionOrder=440)
 obj['qualification']['expression']=' OR '.join(changed(f) for f in (536871004,536871005,536871092))
 obj['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Validate Standup Template Selection','actionTypeName':NS+'Validate Standup Template Selection','inputMap':[{'assignTarget':'Profile Record','expression':'$\\ENTRY$'}],'outputMap':[],'runAsUser':True}]
 (db/'rule'/(short+'.def')).write_text(N['wrap'](source.replace(old,full,1),obj))
 for typ,val in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
  text+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')

def question_text_workflow(db):
 # Only the current question text is editable by an existing team reader.
 # No revision, position, relationship, count or ACL fields are granted.
 c=db/'container/com.hlx.standup.def';text=c.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 source=(db/'rule'/'RLS - Ordinary View replace.def').read_text();obj=S['parse'](source);old=obj['name'];short='Profile Question - validate text change';full=NS+short
 obj.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Validate current custom question text in the current user context; no writes or ACL changes.',recordDefinitionNames=[NS+PREFIX+'Profile Question'])
 obj['triggerEvent'].update(eventTypes=['ON_UPDATE'],executionOrder=440)
 obj['qualification']['expression']=changed(536871041)
 obj['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Validate Standup Profile Question Text','actionTypeName':NS+'Validate Standup Profile Question Text','inputMap':[{'assignTarget':'Question Record','expression':'$\\ENTRY$'}],'outputMap':[],'runAsUser':True}]
 (db/'rule'/(short+'.def')).write_text(N['wrap'](source.replace(old,full,1),obj))
 for typ,val in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
  text+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')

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
          536871027:'Command Text',536871055:'Expected Profile Revision',536871058:'Expected Team Revision',
          536871091:'Command List Payload'}
 scalar_ids=(536871026,536871028,536871030,536871031,536871032,536871033,536871034,536871035,536871036,536871037,536871038,536871039)
 retained={2,8,536870913,536870914,536870915,536870916,536870918,536870919,536871000,
           536871016,536871017,536871018,FIELD}
 command['fieldDefinitions']=[f for f in command['fieldDefinitions'] if f['id']<536870000 or f['id'] in retained]
 prototypes={f['id']:f for f in event['fieldDefinitions']}
 key_field=next(f for f in command['fieldDefinitions'] if f['id']==536870913)
 for fid,label in aliases.items():
  field=copy.deepcopy(key_field)
  if fid in prototypes:field['maxLength']=prototypes[fid].get('maxLength',90)
  field.update(id=fid,name=label,fieldOption='OPTIONAL',defaultValue=None,anyUserAllowedToSubmit=True)
  if fid==536871091:field['maxLength']=32767
  command['fieldDefinitions'].append(field)
 # Reuse actual Event field types and lengths; never copy its security labels.
 for fid in scalar_ids:
  field=copy.deepcopy(prototypes[fid]);field.update(fieldOption='OPTIONAL',defaultValue=None,anyUserAllowedToSubmit=True,permissions=copy.deepcopy(key_field['permissions']),explicitPermissions=copy.deepcopy(key_field['explicitPermissions']))
  command['fieldDefinitions'].append(field)
 for f in command['fieldDefinitions']:
  if f['id']!=FIELD:
   f['permissions']=[p for p in f['permissions'] if p['ownerId']['value'] in (1,3)]
   f['explicitPermissions']=copy.deepcopy(f['permissions'])
  # Workflow owns receipt status and technical initialization fields.
  f['anyUserAllowedToSubmit']=f['id'] in (retained-{FIELD,536870918,536870919,536871000,536871018})|aliases.keys()|set(scalar_ids)
 next(f for f in command['fieldDefinitions'] if f['id']==536871018)['maxLength']=90
 command['indexDefinitions']=[
  {'indexName':'HS_MEETING_COMMAND_KEY_IX','unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False},
  {'indexName':'HS_MEETING_PENDING_IX','unique':False,'indexFieldIds':[536871018,536870915],'ignoreBlankValues':False}]
 (record/(PREFIX+'Meeting Command.def')).write_text(N['wrap'](original.replace(request['name'],name,1),command))
 source=(rules/'Membership - validate on create.def').read_text();template=S['parse'](source)
 specs=[
  ('Meeting Command - validate',template['triggerEvent'],'1 = 1','Validate Standup Meeting Command','RLS Readers Input',True),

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
  if short=='Meeting Command - validate':
   # Built-in native Update Record on the current ON_CREATE transaction entry.
   # Modelled on BMC Data Connector 26.3.01 'Set Friendly Name'. No Java setter.
   rule['description']='Initialize workflow-owned fields, then validate the authenticated command.'
   rule['actions'].insert(0,{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction',
       'name':'Initialize Command','actionTypeName':'updateRecord','inputMap':[
           {'assignTarget':'record','expression':r'$\ENTRY$'},
           {'assignTarget':'values["536870918"]','expression':'1'},
           {'assignTarget':'values["536870919"]','expression':'"Y"'},
           {'assignTarget':'values["536871000"]','expression':'${ruleContext.536870913}'},
           {'assignTarget':'values["536871018"]','expression':'"pending"'}],
       'outputMap':[],'runAsUser':None})
  (rules/(short+'.def')).write_text(N['wrap'](source.replace(template['name'],full,1),rule))
  refs.append((full,15,32848))
 process={'version': None, 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'com.hlx', 'tags': None, 'description': 'Application-internal processing of a persisted, admitted meeting command.', 'overlayGroupId': '1', 'scope': 'BUNDLE', 'internal': False, 'artifacts': [], 'runAsUser': False, 'synchronous': False, 'overlayDescriptor': None, 'allowOverlay': False, 'localizableStrings': None, 'name': 'com.hlx.standup:Process admitted meeting command', 'guid': 'rx-cb07c7d8-70dc-5d8d-9699-31953e0f1819', 'permissions': [], 'isEnabled': False, 'outputParams': [], 'localVariables': [], 'contextKeyParam': 'Command ID', 'flowElements': [{'resourceType': 'com.bmc.arsys.rx.services.process.domain.StartEventDefinition', 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'ARSERVER', 'name': 'Start', 'tags': None, 'description': None, 'overlayGroupId': None, 'internal': False, 'guid': 'rx-15e31475-ddc3-54ca-9a76-dc5231dfdfd4'}, {'resourceType': 'com.bmc.arsys.rx.services.process.domain.ServiceTaskDefinition', 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'ARSERVER', 'name': 'Process admitted meeting command', 'tags': None, 'description': None, 'overlayGroupId': None, 'internal': False, 'guid': 'rx-6e9d58ae-1dff-5737-b6eb-9ceefddf2ae1', 'multiInstanceLoopDefinition': None, 'actionTypeName': 'com.hlx.standup:Verify Own Standup Meeting Command', 'inputMap': [{'assignTarget': 'Command ID', 'expression': '${processContext.536870912}'}], 'outputMap': [], 'runAsUser': False}, {'resourceType': 'com.bmc.arsys.rx.services.process.domain.EndEventDefinition', 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'ARSERVER', 'name': 'End', 'tags': None, 'description': None, 'overlayGroupId': None, 'internal': False, 'guid': 'rx-ffe5fc3e-0820-548a-ad57-27aef7210745', 'event': None}, {'resourceType': 'com.bmc.arsys.rx.services.process.domain.SequenceFlowDefinition', 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'ARSERVER', 'name': 'Sequence Flow', 'tags': None, 'description': None, 'overlayGroupId': None, 'internal': False, 'guid': 'rx-5cfbb35d-1251-5957-90ec-477b3e60cc33', 'sourceNode': 'rx-15e31475-ddc3-54ca-9a76-dc5231dfdfd4', 'targetNode': 'rx-6e9d58ae-1dff-5737-b6eb-9ceefddf2ae1', 'condition': ''}, {'resourceType': 'com.bmc.arsys.rx.services.process.domain.SequenceFlowDefinition', 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'ARSERVER', 'name': 'Sequence Flow', 'tags': None, 'description': None, 'overlayGroupId': None, 'internal': False, 'guid': 'rx-3eec0b53-0267-585a-81ae-14c24a4d8688', 'sourceNode': 'rx-6e9d58ae-1dff-5737-b6eb-9ceefddf2ae1', 'targetNode': 'rx-ffe5fc3e-0820-548a-ad57-27aef7210745', 'condition': ''}], 'inputParams': [{'resourceType': 'com.bmc.arsys.rx.standardlib.record.CharacterFieldDefinition', 'lastUpdateTime': 1794830000000, 'lastChangedBy': 'ARSERVER', 'owner': 'com.hlx', 'name': 'Command ID', 'tags': None, 'description': '', 'overlayGroupId': None, 'internal': False, 'id': 536870912, 'fieldOption': 'REQUIRED', 'permissions': None, 'storageTypeClass': 'com.bmc.arsys.rx.services.record.domain.CharacterFieldStorageType', 'fieldTypeName': 'com.bmc.arsys.rx.services.record.domain.DefaultFieldType', 'isInherited': False, 'explicitPermissions': None, 'overlayDescriptor': None, 'fieldMapping': None, 'allowPermissionsOverlay': True, 'allowOtherPropertiesOverlay': True, 'auditOption': None, 'allowPermissionsEdit': False, 'maxLength': 90, 'defaultValue': None, 'searchDefinition': None, 'namedListDefinition': None, 'shouldPersistEncrypted': False, 'shouldPersistHashed': False, 'associationGuid': None, 'pattern': None, 'indirectLocalizableDefinition': None, 'anyUserAllowedToSubmit': False}], 'layout': '{"cells":[{"id":"15e31475-ddc3-54ca-9a76-dc5231dfdfd4","position":{"x":100,"y":115},"size":{"width":30,"height":30},"type":"rx.StartEvent","z":10,"attrs":{".label":{"text":""}}},{"id":"6e9d58ae-1dff-5737-b6eb-9ceefddf2ae1","position":{"x":220,"y":100},"size":{"width":90,"height":60},"type":"rx.ProcessAction","z":10,"content":"Process admitted meeting command"},{"id":"ffe5fc3e-0820-548a-ad57-27aef7210745","position":{"x":400,"y":115},"size":{"width":30,"height":30},"type":"rx.EndEvent","z":10,"attrs":{".label":{"text":""}}},{"id":"5cfbb35d-1251-5957-90ec-477b3e60cc33","flowType":"normal","labels":[{"attrs":{"text":{"text":""}},"position":"0.5"}],"source":{"id":"15e31475-ddc3-54ca-9a76-dc5231dfdfd4"},"target":{"id":"6e9d58ae-1dff-5737-b6eb-9ceefddf2ae1"},"type":"rx.SequenceFlow","z":11},{"id":"3eec0b53-0267-585a-81ae-14c24a4d8688","flowType":"normal","labels":[{"attrs":{"text":{"text":""}},"position":"0.5"}],"source":{"id":"6e9d58ae-1dff-5737-b6eb-9ceefddf2ae1"},"target":{"id":"ffe5fc3e-0820-548a-ad57-27aef7210745"},"type":"rx.SequenceFlow","z":12}]}'}
 # Direct guarded process. Process permission is Execute only, not definition Read or any record permission.
 process.update(description='Synchronous authenticated command processing; verify ownership as Current User before the protected Service Task.',runAsUser=True,synchronous=True,isEnabled=True,permissions=[S['perm'](0,'Public','EXECUTE')])
 nodes=process['flowElements'];start,worker,end,first,last=nodes
 guard=copy.deepcopy(worker)
 guard.update(guid='rx-'+str(uuid.uuid5(uuid.NAMESPACE_URL,NS+'Guard admitted meeting command')),name='Verify own admitted command',actionTypeName=NS+'Verify Own Standup Meeting Command',runAsUser=True,inputMap=[{'assignTarget':'Command ID','expression':'${processContext.536870912}'}],outputMap=[])
 worker['inputMap']=[{'assignTarget':'Command ID','expression':'${activityResults.'+guard['guid']+'.output}'}]
 middle=copy.deepcopy(first);middle.update(guid='rx-'+str(uuid.uuid5(uuid.NAMESPACE_URL,NS+'Guard to meeting worker')),sourceNode=guard['guid'],targetNode=worker['guid'])
 first['targetNode']=guard['guid']
 process['flowElements']=[start,guard,worker,end,first,middle,last]
 layout=json.loads(process['layout']);cells=layout['cells'];by_id={x['id']:x for x in cells}
 guard_cell=copy.deepcopy(by_id[worker['guid'][3:]]);guard_cell.update(id=guard['guid'][3:],position={'x':220,'y':100},content='Verify own admitted command')
 by_id[worker['guid'][3:]]['position']['x']=380;by_id[end['guid'][3:]]['position']['x']=560
 first_cell=by_id[first['guid'][3:]];first_cell['target']['id']=guard['guid'][3:]
 middle_cell=copy.deepcopy(first_cell);middle_cell.update(id=middle['guid'][3:],source={'id':guard['guid'][3:]},target={'id':worker['guid'][3:]},z=13)
 layout['cells']=cells+[guard_cell,middle_cell];process['layout']=json.dumps(layout,separators=(',',':'))
 processdir=db/'process';processdir.mkdir(exist_ok=True)
 wrapper='begin process definition\n   name           : '+process['name']+'\n   definition     : {}\nend\n'
 (processdir/'Process admitted meeting command.def').write_text(N['wrap'](wrapper,process))
 refs.append((process['name'],13,32846))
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
 for kind in ('Team','Profile','Template'):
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

GLOBAL_TEMPLATE_READ_FIELDS={'Template': [1, 379, 536870913, 536870914, 536870915, 536870916, 536870918, 536870919, 536871000, 536871001,536871092], 'Template Question': [1, 379, 536870913, 536870914, 536870915, 536870916, 536870918, 536870919, 536871000, 536871004, 536871040, 536871041]}
def grant_global_template_reads(db):
 # Global administrator-authored templates are intentionally shared presentation data.
 # Only the fields required to read their names/questions/revisions are public VIEW.
 # No submit/change grants and no audit or ACL input fields are made public.
 for kind,fields in GLOBAL_TEMPLATE_READ_FIELDS.items():
  p=db/'record'/(PREFIX+kind+'.def');raw=p.read_text();d=S['parse'](raw)
  assert set(fields)<={f['id'] for f in d['fieldDefinitions']}
  for f in d['fieldDefinitions']:
   if f['id'] in fields:
    for prop in ('permissions','explicitPermissions'):f[prop].append(S['perm'](0,'Public','VIEW'))
  p.write_text(N['wrap'](raw,d))

def add_scale_rows(kind, data, fields):
 # Clone the matching BMC data schema, not the live system. Keep exact field order,
 # generate deterministic distinct identifiers, and let the existing ACL import logic run.
 if kind not in ('Team','Profile','Team Member'):return
 model=copy.deepcopy(data[0]);by_id={fid:tag for tag,fid in fields.items()}
 def append(values):
  row=copy.deepcopy(model)
  for fid,value in {1:str(len(data)+1).zfill(15),**values}.items():
   el=row.find(by_id[fid]);assert el is not None,(kind,fid)
   el.attrib.clear();el.text=str(value) if value is not None else None
   if value is None:el.set(f'{{{XSI}}}nil','true')
  data.append(row)
 for i in range(1,SCALE_TEAMS+1):
  team=f'LOAD-{i:03d}';profile=team+'-DAILY';name=f'Lasttest Team {i:03d}';logins=TEAM_LOGINS[team]
  if kind=='Team':
   append({379:guid(NS+kind+team),8:name,536870913:team,536870914:name,536871000:'SEED-'+team,536871001:max(1,len(logins))})
  elif kind=='Profile':
   append({379:guid(NS+kind+profile),8:'Daglig standup',536870913:profile,536870914:'Daglig standup',536870916:team,536871000:'SEED-'+profile,536871016:team})
  else:
   for pos,login in enumerate(logins or ['']):
    member=f'{team}-{pos+1}';rid=guid(NS+kind+member)
    append({379:rid,536870913:rid,536870916:team,536871000:'SEED-'+team,536871037:member,536871038:login or f'Lasttest Gäst {i:03d}',536871040:pos,536871016:team})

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
 # Native question list is independent of historical question children.
 template_path=record/(PREFIX+'Template.def');raw=template_path.read_text();d=S['parse'](raw)
 for f in d['fieldDefinitions']:
  if f['id'] in (536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871001):f.update(fieldOption='OPTIONAL',defaultValue=None)
 template_path.write_text(N['wrap'](raw,d))
 grant_global_template_reads(db)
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
 template_selection_workflow(db)
 question_text_workflow(db)
 directory_workflow(db)
 runpy.run_path(str(R/'tools/team-bootstrap.py'))['materialize'](db,globals())
 meeting_command_workflow(db)
 runpy.run_path(str(R/'tools/configuration-command.py'))['materialize'](db,globals())
 dashboard=db/'view/Helix Standup Dashboard.def'
 view=dashboard.read_text()
 marker='   definition     :             "replayCheckpoints": "false",'
 assert view.count(marker)==1
 view=view.replace(marker,marker+chr(10)+'   definition     :             "meetingCommandQueue": "true",')
 dashboard.write_text(view)
 ET.register_namespace('',AR);ET.register_namespace('xsi',XSI)
 manifest=[]
 _,_,question_rows=seed_signature(seedfiles[PREFIX+'Template Question.data'].decode());template_prompts={}
 for q in question_rows:template_prompts.setdefault(q[536870916],[]).append((int(q[536871040]),q[536871041]))
 for name,raw in sorted(seedfiles.items()):
  p=record/name
  if p.suffix=='.options':
   text=raw.decode();assert options_signature(text)['IgnoreRuleExecution']=='false';p.write_bytes(raw);continue
  kind=p.stem.removeprefix(PREFIX);text=raw.decode();mapping=ET.fromstring(part(text,'data-mapping'));data=ET.fromstring(part(text,'data'));fields=mapped(mapping)
  add_scale_rows(kind,data,fields)
  acltag='f536871090_RLS_Readers_Input';add_mapping(mapping,acltag,FIELD)
  logintag='f536871039_Member_Login'
  if kind=='Team Member':add_mapping(mapping,logintag,536871039)
  # NULL denotes inherited team roster; zero denotes an explicit empty roster.
  # Map and emit the field even when NULL to prevent stale override counts on merge.
  counttag='f536871003_Member_Count'
  if kind=='Profile':add_mapping(mapping,counttag,536871003,'int')
  if kind=='Template':add_mapping(mapping,'f536871092_Template_Questions',536871092)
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
   if kind=='Template':ET.SubElement(row,'f536871092_Template_Questions').text='\n'.join(q for _,q in sorted(template_prompts[old['536870913']]))
   manifest.append({'kind':kind,'id':old['379'],'key':old['536870913'],'scope':old['536870916'],'readers':readers})
  # Preserve BMC data wrapper and original field mapping, adding only trusted seed fields.
  header=text.split('   data-mapping',1)[0]
  p.write_text(header+chunks('data-mapping',xmltext(mapping))+chunks('data',xmltext(data).replace('\n','&#10;'))+'end\n')
  assert len(seed_signature(p.read_text())[2])==len(data)
 directory_seeds(record)
 admin=runpy.run_path(str(R/'tools/native-text-admin.py'))
 admin['materialize'](db,manifest,globals())
 runpy.run_path(str(R/'tools/native-template-admin.py'))['materialize'](db,globals())
 runpy.run_path(str(R/'tools/native-retirement.py'))['materialize'](db,globals())
 runpy.run_path(str(R/'tools/native-meeting-dispatch.py'))['materialize'](db,globals())
 runpy.run_path(str(R/'tools/direct-meeting-start.py'))['materialize'](db,globals())
 prefix_workflow_names(db)
 return sorted(manifest,key=lambda x:(x['kind'],x['key']))
def prefix_workflow_names(db):
 # Definitions are generated from unmodified reference templates. The final install
 # uses consistent workspace names while preserving GUIDs and action names.
 container=db/'container/com.hlx.standup.def'; text=container.read_text()
 for folder in ('rule','process'):
  for path in sorted((db/folder).glob('*.def')):
   raw=path.read_text(); d=S['parse'](raw); old=d['name']; new=NS+PREFIX+old.removeprefix(NS)
   assert old.startswith(NS) and not old.startswith(NS+PREFIX)
   if not re.fullmatch(r'[A-Za-z0-9 _-]+',new.removeprefix(NS)):raise ValueError('Invalid workflow name: '+new)
   oldref=f'4\\{len(old)}\\{old}\\'; newref=f'4\\{len(new)}\\{new}\\'
   assert text.count(oldref)==1,old
   text=text.replace(oldref,newref); d['name']=new
   target=path.with_name(PREFIX+path.name); assert not target.exists()
   target.write_text(N['wrap'](raw.replace(old,new,1),d));path.unlink()
 container.write_text(text)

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
 print('[HS] Full native RLS definitions:',len(S['KINDS']),'protected record types, 40 rules,',len(rows),'demo and UI text records +', 13+2*SCALE_TEAMS,'public directory records; no server changes')
if __name__=='__main__':main()
