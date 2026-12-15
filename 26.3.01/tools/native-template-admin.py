"""Native administrator question template grid and record editors (fresh installs)."""
import copy,json,re,runpy,uuid

def materialize(db,G):
 A=runpy.run_path(str(G['R']/'tools/native-text-admin.py'));parse=G['S']['parse'];wrap=G['N']['wrap'];NS=G['NS'];uid=A['uid'];component=A['component'];action=A['action'];button=A['button'];column=A['column'];field=A['field'];write_view=A['write_view'];layout=A['layout']
 vd=db/'view';p=vd/'Helix Standup Administration.def';raw=p.read_text();base=parse(raw)
 record=parse((db/'record/Helix Standup Template.def').read_text());guid=record['guid'];gridid=uid('Template native grid');gridref='${view.components.'+gridid+'.api}'
 editor_names=['Helix Standup Edit Template','Helix Standup Create Template'];views=[]
 for mode,name in zip(('EDIT','CREATE'),editor_names):
  label='Template native '+mode;ref='${view.components.'+uid(label)
  fields=[field(label+' name','rx-character-field','Namn',536870914 if mode=='EDIT' else 8),field(label+' questions','rx-textarea-field','Frågor (en fråga per rad)',536871092),button(label+' save','Spara',[action(label+' save action','rxSaveAction',0,targetApi=ref+'.api}',viewApi='${view.api}',closeAfterSave='true')],'NOT ('+ref+'.canSave} AND '+ref+'.isValid})'),button(label+' cancel','Avbryt',[action(label+' cancel action','rxCloseViewAction',0,viewApi='${view.api}',actAsCancel='true')],style='secondary')]
  editor=component(label,'rx-record-editor',{'mode':mode,'recordInstanceId':'${view.inputParams.Template Row ID}' if mode=='EDIT' else None,'availableOnDevices':'["desktop","tablet","mobile"]','recordDefinitionName':guid,'allowEdit':'1'},fields,fields)
  views.append(write_view(db,G,raw,base,name,[editor],['Template Row ID'] if mode=='EDIT' else []))
 selected='${view.components.'+gridid+'.firstSelectedRow.379}'
 def opener(label,title,view,selected_row=None):
  props={'presentation.title':title,'presentation.modalSize':'rx-md','presentation.type':'dockedRightModal','presentation.launchBehavior':'sameWindow','viewDefinitionName':view['guid']}
  if selected_row:props['viewParams.Template Row ID']=selected_row
  return button(label,title,[action(label+' open','rxOpenViewAction',0,**props),action(label+' refresh','rxRefreshAction',1,component=gridref)],selected_row+' = NULL' if selected_row else '0')
 buttons=[opener('Template edit selected','Redigera',views[0],selected),opener('Template create','Ny frågemall',views[1]),button('Template refresh','Uppdatera',[action('Template refresh action','rxRefreshAction',0,component=gridref)],style='secondary')]
 textgrid=next(c for c in base['componentDefinitions'][0]['componentDefinitions'][2]['componentDefinitions'] if c['type']=='rx-record-grid')
 props=copy.deepcopy(textgrid['propertiesByName']);props.update(recordDefinitionName=guid,filterExpression="'536870915' = \"TEMPLATE\" AND '536870916' = \"GLOBAL\" AND '536870919' = \"Y\"")
 cols=[column('Template col name','Namn',536870914,0),column('Template col questions','Frågor',536871092,1),column('Template col id','ID',379,2,False)]
 grid=component('Template native grid','rx-record-grid',props,cols,[],row_actions=True)
 panel=base['componentDefinitions'][0];tab=panel['componentDefinitions'][1];tab['componentDefinitions']=buttons+[grid];tab['layout']=layout(buttons+[grid]);p.write_text(wrap(raw,base))
 c=db/'container/com.hlx.standup.def';text=c.read_text();assert text.endswith('end\n');text=text[:-4];count=int(re.search(r'num-references : (\d+)',text).group(1))
 def register(full,typ,aux):
  nonlocal text,count
  for t,v in ((32839,'2\\2\\'),(aux,'0\\'),(typ,f'4\\{len(full)}\\{full}\\')):
   text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 for v in views:register(v['name'],16,32849)
 source=(db/'rule'/'Profile - validate template selection.def').read_text();rule=parse(source);fields={f['id']:f['name'] for f in record['fieldDefinitions']}
 specs=[('Template - initialize native editor','ON_CREATE','(${ruleContext.536870913} = $\\NULL$) OR (${ruleContext.536870913} = "")','Prepare Standup Template',{8:'Description',536870913:'Key',536870914:'Name',536870915:'Category',536870916:'Scope',536870918:'Version',536870919:'Enabled',536871000:'Revision',536871001:'Count'}),('Template - validate native editor','ON_UPDATE',' OR '.join(G['changed'](f) for f in (536870914,536871092)),'Validate Standup Template Text',{})]
 for short,event,qual,act,outputs in specs:
  full=NS+short;d=copy.deepcopy(rule);d.update(name=full,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,full).hex[:28].upper(),description='Administrator-only native template editor; no private record access.',recordDefinitionNames=[record['name']]);d['triggerEvent'].update(eventTypes=[event],executionOrder=430);d['qualification']['expression']=qual
  d['actions']=[{'resourceType':'com.bmc.arsys.rx.services.rule.domain.CustomRuleAction','name':act,'actionTypeName':NS+act,'inputMap':[{'assignTarget':'Template Record','expression':r'$\ENTRY$'}],'outputMap':[{'assignTarget':fields[f],'expression':'${actionResult.output.field'+prop+'}'} for f,prop in outputs.items()],'runAsUser':True}]
  (db/'rule'/(short+'.def')).write_text(wrap(source.replace(rule['name'],full,1),d));register(full,15,32848)
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
