"""Explicit Current User process for the normal Event lifecycle.
The caller supplies only an admitted private command key and bounded position.
Unconditional native ON_CREATE Rules derive protected fields and reader labels.
The unique Event claim arbitrates competing commands; distinct child revisions
prevent the losing command from contaminating the winning header.
"""
import copy,json,uuid,re
NS='com.hlx.standup:'
PREFIX=NS+'Helix Standup '
# Explicit allowlists: fields produced by MeetingEventRows, not a generic record writer.
COMMON=[8,536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871017,536871019]
CHILD=COMMON+[536871040]
KINDS=[('Meeting Participant','participants',CHILD+[536871037,536871038,536871039]),('Meeting Question','questions',CHILD+[536871041]),('Meeting Inactive Member','inactive',CHILD+[536871037]),('Meeting Reorder Item','reorder',CHILD+[536871037])]
FIELD_PROPERTIES={2: 'fieldCreatedBy', 8: 'fieldDescription', 536870913: 'fieldKey', 536870914: 'fieldName', 536870915: 'fieldCategory', 536870916: 'fieldScopeKey', 536870918: 'fieldVersion', 536870919: 'fieldEnabled', 536871000: 'fieldNativeRevision', 536871001: 'fieldParticipantOrReorderCount', 536871002: 'fieldQuestionCount', 536871003: 'fieldInactiveMemberCount', 536871004: 'fieldTemplateId', 536871005: 'fieldUseCustomQuestions', 536871006: 'fieldLegacyTimerMode', 536871007: 'fieldLegacyTimerLimit', 536871008: 'fieldLegacyTimerWarning', 536871009: 'fieldRandomizeSpeakers', 536871010: 'fieldAllowReordering', 536871011: 'fieldLegacyLayout', 536871012: 'fieldLegacySound', 536871013: 'fieldHasInactiveList', 536871016: 'fieldTeamId', 536871017: 'fieldProfileId', 536871019: 'fieldMeetingId', 536871020: 'fieldActorLogin', 536871021: 'fieldEventType', 536871022: 'fieldBaseRevision', 536871023: 'fieldStandupName', 536871024: 'fieldTeamName', 536871025: 'fieldMeetingLeaderName', 536871026: 'fieldSpeakerId', 536871027: 'fieldHelpText', 536871028: 'fieldHelpType', 536871029: 'fieldSpeakerName', 536871030: 'fieldQuickFlag', 536871031: 'fieldPeople', 536871032: 'fieldPreviousHelpId', 536871033: 'fieldPreviousHelpText', 536871034: 'fieldResolved', 536871035: 'fieldTargetId', 536871036: 'fieldTargetLogin', 536871037: 'fieldMemberId', 536871038: 'fieldFullName', 536871039: 'fieldMemberLogin', 536871040: 'fieldPosition', 536871041: 'fieldQuestion'}
EVENT=COMMON+[2,536871016,*range(536871020,536871040),*range(536871001,536871014)]
SUBMIT={k:{2,8,536870916,536871040} for k,_,_ in KINDS}
SUBMIT['Event']={2,8,536870913}
PUBLICATION_DESCRIPTION='Native meeting publication'
FIELD_PROPERTIES[536871090]='fieldRlsReadersInput'

def materialize(db,g):
 S,N=g['S'],g['N']; path=db/'process/Process admitted meeting command.def'; raw=path.read_text(); p=S['parse'](raw)
 start,guard,old,end,first,_,_=p['flowElements']; template=copy.deepcopy(old)
 # Keep all RLS field permissions unchanged. Only the minimal native submit
 # surface is enabled, and an unconditional ON_CREATE rule derives the real row.
 # Admin maintenance uses the same rule with an explicit native admin check.
 rule_raw=(db/'rule'/'Meeting Command - validate.def').read_text();rule_base=S['parse'](rule_raw)
 container=db/'container/com.hlx.standup.def';text=container.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 for kind,fields in [('Event',EVENT)]+[(k,f) for k,_,f in KINDS]:
  rp=db/'record'/('Helix Standup '+kind+'.def');rd=rp.read_text();d=S['parse'](rd)
  for f in d['fieldDefinitions']:
   f['anyUserAllowedToSubmit']=f['id'] in SUBMIT[kind]
   if f['id']>=536870912 and f['id'] not in SUBMIT[kind]:f.update(fieldOption='OPTIONAL',defaultValue=None)
  if kind=='Event':d['indexDefinitions'].append({'indexName':'HS_EVENT_REQUEST_IX','unique':True,'indexFieldIds':[536871000],'ignoreBlankValues':False})
  else:d['indexDefinitions'].append({'indexName':'HS_PUB_'+str([k for k,_,_ in KINDS].index(kind))+'_IX','unique':True,'indexFieldIds':[536870916,536871000,536871040],'ignoreBlankValues':False})
  rp.write_text(N['wrap'](rd,d))
  names={f['id']:f['name'] for f in d['fieldDefinitions']}
  short=kind+' - validate publication';full=NS+short;rule=copy.deepcopy(rule_base)
  rule.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Current User native publication. Derive fields and ACL only from an admitted own command.',recordDefinitionNames=[d['name']])
  rule['triggerEvent'].update(eventTypes=['ON_CREATE'],executionOrder=440);rule['qualification']['expression']='1 = 1'
  rule['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Prepare Own Meeting Publication Row','actionTypeName':NS+'Prepare Own Meeting Publication Row','inputMap':[{'assignTarget':'Publication Record','expression':r'$\ENTRY$'}],'outputMap':[{'assignTarget':names[f],'expression':'${actionResult.output.'+FIELD_PROPERTIES[f]+'}'} for f in fields+[536871090] if f!=2],'runAsUser':True}]
  (db/'rule'/(short+'.def')).write_text(N['wrap'](rule_raw.replace(rule_base['name'],full,1),rule))
  for t,v in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
   text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 container.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
 def uid(s):return 'rx-'+str(uuid.uuid5(uuid.NAMESPACE_URL,NS+'Native meeting publication:'+s))
 def arg(k,v):return {'assignTarget':k,'expression':v}
 def out(n,field=None):return '${activityResults.'+n['guid']+'.output'+('' if field is None else '.'+field)+'}'
 def service(label,action,inputs):
  a=copy.deepcopy(template);a.update(guid=uid(label),name=label,actionTypeName=action,inputMap=inputs,outputMap=[],runAsUser=True,multiInstanceLoopDefinition=None);return a
 def chain(nodes,tag):
  fs=[]
  for i,(a,b) in enumerate(zip(nodes,nodes[1:])):
   x=copy.deepcopy(first);x.update(guid=uid(tag+':flow:'+str(i)),sourceNode=a['guid'],targetNode=b['guid']);fs.append(x)
  return fs
 def cell(n,x,y,w,h,t,**kw):return dict(id=n['guid'][3:],position=dict(x=x,y=y),size=dict(width=w,height=h),type=t,z=10,**kw)
 def link(n,**kw):return dict(id=n['guid'][3:],flowType='normal',labels=[{'attrs':{'text':{'text':''}},'position':'0.5'}],source={'id':n['sourceNode'][3:]},target={'id':n['targetNode'][3:]},type='rx.SequenceFlow',z=11,**kw)
 def step_cell(n,x,y,**kw):
  typ=n['resourceType'].split('.')[-1]
  if typ in ('StartEventDefinition','EndEventDefinition'):
   return cell(n,x,y+15,30,30,'rx.'+typ.removesuffix('Definition'),attrs={'.label':{'text':''}},**kw)
  return cell(n,x,y,132,60,'rx.ProcessActions.'+n['actionTypeName'] if n['actionTypeName']=='createRecord' else 'rx.ProcessAction',content=n['name'],**kw)
 def guid(kind):return S['parse']((db/'record'/('Helix Standup '+kind+'.def')).read_text())['guid']
 command='${processContext.536870912}'
 p['inputParams'][0]['name']='Command Key';p['contextKeyParam']='Command Key'
 plan=service('Plan own meeting publication',NS+'Plan Own Meeting Publication',[arg('Command Key',command)])
 def create(kind,position=None):
  inputs=[arg('recordDefinitionName',json.dumps(guid(kind))),arg('values["2"]',out(plan,'actor')),arg('values["8"]',json.dumps(PUBLICATION_DESCRIPTION))]
  inputs += [arg('values["536870913"]',command)] if position is None else [arg('values["536870916"]',command),arg('values["536871040"]',position)]
  return service('Create '+kind,'createRecord',inputs)
 nodes=[start,plan];locals=[];outer_cells=[]
 for index,(kind,prop,fields) in enumerate(KINDS):
  fid=536870920+index;var=copy.deepcopy(p['inputParams'][0]);var.update(name='Position '+prop,id=fid,fieldOption='OPTIONAL',maxLength=0);locals.append(var)
  loop_guid=uid('Loop '+kind);st=copy.deepcopy(start);en=copy.deepcopy(end);st['guid']=uid(kind+':start');en['guid']=uid(kind+':end')
  cr=create(kind,'${processContext.'+str(fid)+'}');inner=[st,cr,en];flows=chain(inner,kind)
  x=310+index*310;y=60;parent=loop_guid[3:]
  cells=[step_cell(n,x+xx,y+75,parent=parent) for n,xx in zip(inner,(15,70,230))]+[link(f,parent=parent) for f in flows]
  loop={k:copy.deepcopy(v) for k,v in template.items() if k not in ('actionTypeName','inputMap','outputMap','runAsUser')}
  loop.update(resourceType='com.bmc.arsys.rx.services.process.domain.SubProcessDefinition',guid=loop_guid,name='Loop '+kind,flowElements=inner+flows,layout=json.dumps({'cells':cells},separators=(',',':')),artifacts=[],multiInstanceLoopDefinition={'isSequential':True,'loopDataInputRef':out(plan,prop),'inputDataItem':var['name'],'completionCondition':None})
  nodes.append(loop);outer_cells.append(cell(loop,x,y,280,180,'rx.SubProcess',collapsedSize={'width':90,'height':60},content=loop['name'],expanded=True))
 publish=create('Event');nodes.extend([publish,end]);flows=chain(nodes,'main')
 outer_cells=[step_cell(start,40,120),step_cell(plan,120,120)]+outer_cells+[step_cell(publish,1550,120),step_cell(end,1740,120)]+[link(f) for f in flows]
 p.update(description='Explicit Current User process for admitted meeting commands. Native ON_CREATE Rules derive all protected fields, and publish Event only after exact command-scoped children exist. No AFTER_CREATE or administrative write task.',flowElements=nodes+flows,localVariables=locals,layout=json.dumps({'cells':outer_cells},separators=(',',':')))
 path.write_text(N['wrap'](raw,p))
