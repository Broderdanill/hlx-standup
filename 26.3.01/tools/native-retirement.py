"""Validate logical retirement in Current User before existing RLS/directory reconciliation."""
import copy,re,uuid

def materialize(db,G):
 parse=G['S']['parse'];wrap=G['N']['wrap'];NS=G['NS'];PREFIX=G['PREFIX']
 source=(db/'rule'/'Profile - validate template selection.def').read_text();rule=parse(source);short='Team Profile - validate retirement';full=NS+short;d=copy.deepcopy(rule)
 d.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Current User authorizes logical removal; no elevated action or ACL inputs in this rule.',recordDefinitionNames=[NS+PREFIX+'Team',NS+PREFIX+'Profile']);d['triggerEvent'].update(eventTypes=['ON_UPDATE'],executionOrder=435);d['qualification']['expression']=G['changed'](536870919)
 d['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':'Validate Standup Retirement','actionTypeName':NS+'Validate Standup Retirement','inputMap':[{'assignTarget':'Parent Record','expression':r'$\ENTRY$'}],'outputMap':[],'runAsUser':True}]
 (db/'rule'/(short+'.def')).write_text(wrap(source.replace(rule['name'],full,1),d));c=db/'container/com.hlx.standup.def';text=c.read_text();assert text.endswith('end\n');text=text[:-4];count=int(re.search(r'num-references : (\d+)',text).group(1))
 for t,v in ((32839,'2\\2\\'),(32848,'0\\'),(15,f'4\\{len(full)}\\{full}\\')):
  text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
