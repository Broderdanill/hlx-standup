"""Isolated sandbox direct start: explicit process -> native create -> own-context rules -> native children.
Only fixed input fields are submittable. Rule outputs are server-calculated; no generic writer.
This is not yet a full lifecycle or a cross-record atomic transaction.
"""
import copy,json,re,uuid
NS='com.hlx.standup:'; PREFIX='Helix Standup '
KINDS=('Direct Meeting','Direct Participant','Direct Question')
BASE=[536870913,536870914,536870915,536870916,536871016,536871017,536871019,536871000,536870918,536870919]
HEADER=BASE+[536871023,536871045,536871044,536871060,536871010,536871001,536871003,536871002,536871046,536871064,536871047,536871065,536871048,536871066,536871063,536871067,536871055,536871058,536871061,536871068,536871090]
PARTICIPANT=BASE+[536871040,536871037,536871038,536871039,536871050,536871062,536871051,536871052,536871090]
QUESTION=BASE+[536871040,536871041,536871090]
SUBMIT=[{2,8,536871017,536871019},{2,8,536870916,536871040},{2,8,536870916,536871040}]
def materialize(db,g):
 S,N=g['S'],g['N']; parse=S['parse'];wrap=N['wrap'];ref=[];defs={}
 def fullname(k):return NS+PREFIX+k
 def uid(label):return 'rx-'+str(uuid.uuid5(uuid.NAMESPACE_URL,NS+'Sandbox direct start:'+label))
 def save(path,raw,obj,old):path.write_text(wrap(raw.replace(old,obj['name'],1),obj))
 def arg(k,v):return {'assignTarget':k,'expression':v}
 def index(name,fields):return dict(indexName=name,unique=True,indexFieldIds=fields,ignoreBlankValues=False)
 schema=g['R']/'app/direct-native-schema'
 for i,(kind,template,ids) in enumerate(zip(KINDS,('Meeting','Meeting Participant Result','Meeting Question'),(HEADER,PARTICIPANT,QUESTION))):
  raw=(schema/(PREFIX+template+'.def')).read_text();d=parse(raw);old=d['name'];name=fullname(kind)
  d.update(name=name,guid=g['guid'](name),description='Isolated sandbox direct start only. Not the production meeting lifecycle.')
  fields={x['id']:x for x in d['fieldDefinitions']}
  if i==0:
   for fid,label in ((536871058,'Source Team Revision'),(536871061,'Direct Snapshot Digest'),(536871068,'Publication Request')):
    f=copy.deepcopy(fields[536871001 if fid==536871068 else 536871055]);f.update(id=fid,name=label,description='Protected direct meeting start field',defaultValue=None)
    if fid!=536871068:f['maxLength']=max(64,f.get('maxLength') or 0)
    fields[fid]=f
   fields[536871055]['name']='Source Profile Revision'
  d['fieldDefinitions']=[fields[f] for f in [1,2,3,4,5,6,7,8,16,379]+ids]
  for f in d['fieldDefinitions']:
   fid=f['id'];f['anyUserAllowedToSubmit']=fid in SUBMIT[i]
   if fid>=536870912:f.update(fieldOption='OPTIONAL',defaultValue=None)
   if fid==536871068:
    f['permissions']=[S['perm'](1,'Administrator','CHANGE'),S['perm'](60020,'Standup Readers','CHANGE')];f['explicitPermissions']=copy.deepcopy(f['permissions'])
  d['indexDefinitions']=[index('HS_DS_'+str(i)+'_KEY',[536870913]),index('HS_DS_'+str(i)+'_SCOPE',[536870916] if i==0 else [536870916,536871040])]
  d['displayFieldIdInAssociation']=536870914
  defs[kind]=d;save(db/'record'/(PREFIX+kind+'.def'),raw,d,old);ref.append((name,14,32847,True))
 # A separate, fixed native association for each child type.
 for kind,filename in zip(KINDS[1:],('Helix Standup Direct Meeting to Participants.def','Helix Standup Direct Meeting to Questions.def')):
  raw=(schema/filename).read_text();d=parse(raw);d.update(nodeAId=fullname(KINDS[0]),nodeBId=fullname(kind),description='Stable isolated direct-start relation.');save(db/'association'/filename,raw,d,d['name']);ref.append((d['name'],11,32844,False))
 # Reuse shared label assignment. No ordinary caller may set ACL fields.
 for suffix in ('replace','clear','replace on update','clear on update'):
  path=db/'rule'/('RLS - Ordinary View '+suffix+'.def');raw=path.read_text();d=parse(raw);d['recordDefinitionNames'] += [fullname(k) for k in KINDS];path.write_text(wrap(raw,d))
 rule_raw=(db/'rule'/'Meeting Command - validate.def').read_text();base=parse(rule_raw)
 def rule(short,kind,event,expression,action,order=440):
  d=copy.deepcopy(base);name=NS+short;d.update(name=name,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,name).hex[:28].upper(),description='Isolated direct start; trusted validation before native writes.',recordDefinitionNames=[fullname(kind)])
  d['triggerEvent'].update(eventTypes=[event],executionOrder=order);d['qualification']['expression']=expression;d['actions']=[action]
  save(db/'rule'/(short+'.def'),rule_raw,d,base['name']);ref.append((name,15,32848,True))
 for i,(kind,fields) in enumerate(zip(KINDS,(HEADER,PARTICIPANT,QUESTION))):
  names={f['id']:f['name'] for f in defs[kind]['fieldDefinitions']}
  action='Prepare Direct Meeting Start' if i==0 else 'Prepare Direct Meeting Child'
  rule(kind+' - validate',kind,'ON_CREATE','1 = 1',{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':action,'actionTypeName':NS+action,'inputMap':[arg('Meeting Record' if i==0 else 'Child Record',r'$\ENTRY$')],'outputMap':[arg(names[f],'${actionResult.output.f'+str(f)+'}') for f in fields],'runAsUser':True})
 rule('Direct Meeting - publish',KINDS[0],'ON_UPDATE',g['changed'](536871068),{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Confirm Direct Meeting Publication','actionTypeName':NS+'Confirm Direct Meeting Publication','inputMap':[arg('Meeting Record',r'$\ENTRY$')],'outputMap':[arg('Meeting Status','${actionResult.output}')],'runAsUser':True})
 # Native synchronous process. All actions run as Current User, including creates.
 raw=(db/'process'/'Process admitted meeting command.def').read_text();p=parse(raw);old=p['name'];name=NS+'Start Meeting';pguid=uid('process')
 elements=p['flowElements'];start=copy.deepcopy(elements[0]);template=copy.deepcopy(elements[1]);end=copy.deepcopy(next(x for x in elements if x['resourceType'].endswith('EndEventDefinition')));flow=next(x for x in elements if x['resourceType'].endswith('SequenceFlowDefinition'));loopTemplate=next(x for x in elements if x['resourceType'].endswith('SubProcessDefinition'))
 start['guid']=uid('start');end['guid']=uid('end')
 def task(label,action,inputs):
  d=copy.deepcopy(template);d.update(guid=uid(label),name=label,actionTypeName=action,inputMap=inputs,outputMap=[],runAsUser=True,multiInstanceLoopDefinition=None);return d
 def out(n,field):return '${activityResults.'+n['guid']+'.output.'+field+'}'
 def chain(nodes,tag):
  a=[]
  for i,(x,y) in enumerate(zip(nodes,nodes[1:])):
   z=copy.deepcopy(flow);z.update(guid=uid(tag+':'+str(i)),sourceNode=x['guid'],targetNode=y['guid']);a.append(z)
  return a
 def cell(n,x,y,w,h,t,**kw):return dict(id=n['guid'][3:],position=dict(x=x,y=y),size=dict(width=w,height=h),type=t,z=10,**kw)
 def step(n,x,y,**kw):
  typ=n['resourceType'].split('.')[-1]
  if typ in ('StartEventDefinition','EndEventDefinition'):return cell(n,x,y+15,30,30,'rx.'+typ.removesuffix('Definition'),attrs={'.label':{'text':''}},**kw)
  return cell(n,x,y,132,60,'rx.ProcessActions.'+n['actionTypeName'] if n['actionTypeName'] in ('createRecord','updateRecord') else 'rx.ProcessAction',content=n['name'],**kw)
 def link(n,**kw):return dict(id=n['guid'][3:],flowType='normal',labels=[{'attrs':{'text':{'text':''}},'position':'0.5'}],source={'id':n['sourceNode'][3:]},target={'id':n['targetNode'][3:]},type='rx.SequenceFlow',z=11,**kw)
 profile='${processContext.536870912}';meeting='${processContext.536870913}'
 validate=task('Validate meeting start',NS+'Validate Direct Meeting Input',[arg('Profile ID',profile),arg('Meeting ID',meeting)])
 create=task('Create meeting header','createRecord',[arg('recordDefinitionName',json.dumps(defs[KINDS[0]]['guid'])),arg('values["2"]',out(validate,'actor')),arg('values["8"]',json.dumps('Direct meeting sandbox')),arg('values["536871017"]',profile),arg('values["536871019"]',meeting)])
 read=task('Read prepared meeting',NS+'Read Direct Meeting By Identity',[arg('Profile ID',profile),arg('Meeting ID',meeting)])
 mid=out(read,'recordId')
 nodes=[start,validate,create,read];cells=[step(start,40,120),step(validate,120,120),step(create,290,120),step(read,460,120)];local=[]
 for i,(kind,prop) in enumerate(zip(KINDS[1:],('participants','questions'))):
  fid=536870920+i;v=copy.deepcopy(p['inputParams'][0]);v.update(name='Position '+prop,id=fid,fieldOption='OPTIONAL',maxLength=0);local.append(v)
  loop=copy.deepcopy(loopTemplate);loop.update(guid=uid('loop '+kind),name='Create '+prop)
  st=copy.deepcopy(start);en=copy.deepcopy(end);st['guid']=uid(kind+':start');en['guid']=uid(kind+':end')
  cr=task('Create '+kind,'createRecord',[arg('recordDefinitionName',json.dumps(defs[kind]['guid'])),arg('values["2"]',out(read,'actor')),arg('values["8"]',json.dumps('Direct meeting sandbox')),arg('values["536870916"]',out(read,'key')),arg('values["536871040"]','${processContext.'+str(fid)+'}')])
  inside=[st,cr,en];flows=chain(inside,kind);x=630+i*310;y=60;parent=loop['guid'][3:]
  inn=[step(n,x+xx,y+75,parent=parent) for n,xx in zip(inside,(15,70,230))]+[link(f,parent=parent) for f in flows]
  loop.update(flowElements=inside+flows,layout=json.dumps({'cells':inn},separators=(',',':')),multiInstanceLoopDefinition={'isSequential':True,'loopDataInputRef':out(read,prop),'inputDataItem':v['name'],'completionCondition':None})
  nodes.append(loop);cells.append(cell(loop,x,y,280,180,'rx.SubProcess',collapsedSize={'width':90,'height':60},content=loop['name'],expanded=True))
 publish=task('Publish prepared meeting','updateRecord',[arg('recordDefinitionName',json.dumps(defs[KINDS[0]]['guid'])),arg('recordID',mid),arg('values["536871068"]','1')]);nodes.extend([publish,end]);flows=chain(nodes,'main');cells.extend([step(publish,1260,120),step(end,1440,120)]);cells.extend(link(f) for f in flows)
 p.update(name=name,guid=pguid,description='Explicit native process launch, sandbox only. Current User validates and creates header, children and publication; no AFTER_CREATE dispatch.',synchronous=True,runAsUser=True,flowElements=nodes+flows,layout=json.dumps({'cells':cells},separators=(',',':')),contextKeyParam='Profile ID',localVariables=local);p['inputParams'][0]['name']='Profile ID';v=copy.deepcopy(p['inputParams'][0]);v.update(name='Meeting ID',id=536870913);p['inputParams'].append(v)
 save(db/'process'/'Start Meeting.def',raw,p,old);ref.append((name,13,32846,True))
 container=db/'container/com.hlx.standup.def';text=container.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 for name,typ,meta,scope in ref:
  pairs=([(32839,'2\\2\\')] if scope else [])+[(meta,'0\\'),(typ,f'4\\{len(name)}\\{name}\\')]
  for t,v in pairs:text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 container.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
