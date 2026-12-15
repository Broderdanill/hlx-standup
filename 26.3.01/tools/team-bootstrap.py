"""Native Current User team bootstrap; no general submit access to protected fields."""
import copy,json,re,uuid
COMMON={8:'description',536870913:'key',536870914:'name',536870915:'category',536870916:'scope',536870919:'enabled'}
PRIVATE={536870918:'version',536871000:'revision',536871090:'readers'}
OUTPUTS={
 'Team':{**COMMON,**PRIVATE,536871001:'count1',536871057:'teamDescription'},
 'Team Member':{**COMMON,**PRIVATE,536871016:'team',536871017:'profile',536871037:'memberId',536871038:'fullName',536871039:'memberLogin',536871040:'position'},
 'Profile':{**COMMON,**PRIVATE,536871016:'team',536871001:'count1',536871002:'count2',536871003:'count3',536871004:'template',536871005:'custom',536871006:'timer',536871007:'limit',536871008:'warning',536871009:'random',536871010:'reorder',536871013:'hasInactive'},
 'Directory':COMMON}
SUBMIT={'Team':{2,8,536870913,536870914,536871057},'Team Member':{2,8,536870916},'Profile':{2,8,536870916,536870914},'Directory':{2,8,536870913}}
MARKER='Native team bootstrap'
def materialize(db,g):
 S,N,NS,PREFIX=g['S'],g['N'],g['NS'],g['PREFIX']; container=db/'container/com.hlx.standup.def';text=container.read_text();count=int(re.search(r'num-references : (\d+)',text).group(1));assert text.endswith('end\n');text=text[:-4]
 rule_raw=(db/'rule'/'Membership - validate on create.def').read_text();base=S['parse'](rule_raw)
 for kind,outputs in OUTPUTS.items():
  p=db/'record'/(PREFIX+kind+'.def');raw=p.read_text();d=S['parse'](raw)
  for f in d['fieldDefinitions']:
   if f['id'] in SUBMIT[kind]:f['anyUserAllowedToSubmit']=True
   if f['id'] in outputs and f['id']>=536870912 and f['id'] not in SUBMIT[kind]:f.update(fieldOption='OPTIONAL',defaultValue=None)
  if kind=='Team Member':d['indexDefinitions'].append({'indexName':'HS_BOOT_MEMBER_KEY_IX','unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False})
  p.write_text(N['wrap'](raw,d));names={f['id']:f['name'] for f in d['fieldDefinitions']}
  short=kind+' - validate bootstrap';full=NS+short;obj=copy.deepcopy(base)
  obj.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Current User initial team publication: derive ownership, initial self roster, initial profile, and public directory metadata. No elevated action.',recordDefinitionNames=[d['name']]);obj['triggerEvent'].update(eventTypes=['ON_CREATE'],executionOrder=430);obj['qualification']['expression']='1 = 1'
  obj['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Prepare Own Standup Team Bootstrap Row','actionTypeName':NS+'Prepare Own Standup Team Bootstrap Row','inputMap':[{'assignTarget':'Bootstrap Record','expression':r'$\ENTRY$'}],'outputMap':[{'assignTarget':names[f],'expression':'${actionResult.output.field'+prop[0].upper()+prop[1:]+'}'} for f,prop in outputs.items()],'runAsUser':True}]
  (db/'rule'/(short+'.def')).write_text(N['wrap'](rule_raw.replace(base['name'],full,1),obj))
  for t,v in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
   text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 # The old admin-only catalog publication remains for admin-created records. The
 # bootstrap path publishes its verified projection explicitly after private writes.
 path=db/'rule'/'Directory - publish on create.def';raw=path.read_text();d=S['parse'](raw)
 d['qualification']['expression']+=' AND ((${ruleContext.8} = $\\NULL$) OR (${ruleContext.8} != '+json.dumps(MARKER)+'))'
 path.write_text(N['wrap'](raw,d))
 container.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
