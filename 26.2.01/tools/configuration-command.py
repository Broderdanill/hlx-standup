"""Private configuration request, Current User guard and fixed protected worker."""
import copy,json,re,uuid

def materialize(db,g):
 S,N,NS,PREFIX=g['S'],g['N'],g['NS'],g['PREFIX']; full=NS+PREFIX+'Configuration Command'
 src=db/'record'/(PREFIX+'Meeting Command.def');raw=src.read_text();d=S['parse'](raw);old=d['name'];d.update(name=full,guid=g['guid'](full),description='Private submitter configuration request and receipt. No caller-supplied ACL.')
 # Clone the verified submitter-only command pattern. Keep a narrow input surface.
 keep={2,8,536870913,536870914,536870915,536870916,536870918,536870919,536871000,536871016,536871017,536871018,536871021,536871027,536871055,536871058,536871090,536871091}
 d['fieldDefinitions']=[f for f in d['fieldDefinitions'] if f['id']<536870000 or f['id'] in keep]
 stamp=next(f for f in d['fieldDefinitions'] if f['id']==536871090);stamp.update(name='Admission Actor',maxLength=150,anyUserAllowedToSubmit=False,defaultValue=None,fieldOption='OPTIONAL')
 d['indexDefinitions']=[{'indexName':'HS_CONFIG_COMMAND_KEY_IX','unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False}]
 (db/'record'/(PREFIX+'Configuration Command.def')).write_text(N['wrap'](raw.replace(old,full,1),d))
 # The old command's ON_CREATE initialization has been runtime verified.
 src=db/'rule'/'Meeting Command - validate.def';raw=src.read_text();r=S['parse'](raw);old=r['name'];rn=NS+'Configuration Command - admit';r.update(name=rn,guid='ID'+uuid.uuid5(uuid.NAMESPACE_URL,rn).hex[:28].upper(),description='Initialize protected receipt, verify actual member in Current User context, stamp admitted actor.',recordDefinitionNames=[full]);action=r['actions'][1];action.update(name='Admit Standup Configuration Command',actionTypeName=NS+'Admit Standup Configuration Command',outputMap=[{'assignTarget':'Admission Actor','expression':'${actionResult.output}'}],runAsUser=True)
 (db/'rule'/'Configuration Command - admit.def').write_text(N['wrap'](raw.replace(old,rn,1),r))
 # Clone the simple guarded process before native-meeting-dispatch expands it.
 src=db/'process'/'Process admitted meeting command.def';raw=src.read_text();p=S['parse'](raw);old=p['name'];pn=NS+'Process configuration command';p.update(name=pn,description='Current User validates the private configuration request. Only the fixed administrator task applies it; the requester never gains administrator rights.',guid='rx-'+str(uuid.uuid5(uuid.NAMESPACE_URL,pn)))
 nodes=p['flowElements'];start,guard,worker,end,first,middle,last=nodes
 mapping={n['guid']:'rx-'+str(uuid.uuid5(uuid.NAMESPACE_URL,pn+':'+n['guid'])) for n in nodes}
 for n in nodes:
  for prop in ('guid','sourceNode','targetNode'):
   if prop in n:n[prop]=mapping[n[prop]]
 p['inputParams'][0]['name']='Command Key';p['contextKeyParam']='Command Key'
 guard.update(name='Verify own configuration request',actionTypeName=NS+'Verify Own Standup Configuration Command',runAsUser=True,inputMap=[{'assignTarget':'Command Key','expression':'${processContext.536870912}'}],outputMap=[])
 worker.update(name='Apply admitted configuration',actionTypeName=NS+'Apply Admitted Standup Configuration',runAsUser=False,inputMap=[{'assignTarget':'Command ID','expression':'${activityResults.'+guard['guid']+'.output}'}],outputMap=[])
 layout=json.loads(p['layout']);ids={a[3:]:b[3:] for a,b in mapping.items()}
 for cell in layout['cells']:
  cell['id']=ids[cell['id']]
  for prop in ('source','target'):
   if prop in cell:cell[prop]['id']=ids[cell[prop]['id']]
  if cell['id']==guard['guid'][3:]:cell['content']=guard['name']
  if cell['id']==worker['guid'][3:]:cell['content']=worker['name']
 p['layout']=json.dumps(layout,separators=(',',':'))
 (db/'process'/'Process configuration command.def').write_text(N['wrap'](raw.replace(old,pn,1),p))
 c=db/'container/com.hlx.standup.def';text=c.read_text();assert text.endswith('end\n');text=text[:-4];count=int(re.search(r'num-references : (\d+)',text).group(1))
 for name,typ,aux in ((full,14,32847),(rn,15,32848),(pn,13,32846)):
  for t,v in ((32839,'2\\2\\'),(aux,'0\\'),(typ,f'4\\{len(name)}\\{name}\\')):
   text+=f'reference {{\n   type           : {t}\n   datatype       : 1\n   value          : {v}\n}}\n';count+=1
 c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')
