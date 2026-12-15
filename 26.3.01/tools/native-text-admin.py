#!/usr/bin/env python3
"""Generate native admin-only Text Value views and independent text rows for fresh installs.

View component/action property shapes follow native BMC exports. Runtime import
and save behavior must be verified with the actual target SDK/server.
"""
import copy, json, re, uuid
from pathlib import Path

CATEGORY='UI_TEXT'
SCOPE='GLOBAL'
REVISION='UI-TEXT-NATIVE'
GRID='Helix Standup Text Administration'
EDITOR='Helix Standup Edit Text'
NS='com.hlx.standup:'
TEXT='Helix Standup Text Value'
ACL=536871090
# Global UI strings are intentionally readable to every authenticated user.
# Do not expose owner, ACL or revision fields, or grant ordinary writes.
PUBLIC_TEXT_FIELDS={1,379,536870915,536870916,536870919,536871042,536871043}
PERM=[{'ownerId':{'value':1,'type':'GROUP','name':'Administrator'},'type':'VISIBLE'}]

def catalogue(root):
    s=(root/'app/src/shared/ui-texts.ts').read_text()
    m=re.search(r'export const UI_TEXTS:.*?=\s*(\[.*?\]);',s,re.S)
    rows=json.loads(re.sub(r',\s*\]$',']',m.group(1)))
    assert 0<len(rows)<=1000 and len({r['key'] for r in rows})==len(rows)
    assert all(r['key'].split(':',1)[0] in ('sv','en') and r['key'].split(':',1)[1]==r['label'] and len(r['key'])<=500 and len(r['label'])<=254 for r in rows)
    return rows

def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,NS+'native-text-admin/'+label))

def layout(children, row_actions=False):
    outs=[{'name':'DEFAULT','columns':[{'children':[c['guid'] for c in children]}]}]
    if row_actions:outs.append({'name':'ROW_ACTIONS','columns':[{'children':[]}]})
    return json.dumps({'outlets':outs},separators=(',',':'))

def component(label,typ,props,children=(),layout_children=None,container=True,row_actions=False):
    ident=uid(label)
    obj={'resourceType':'com.bmc.arsys.rx.services.view.domain.'+('ContainerViewComponentDefinition' if container else 'ViewComponentDefinition'),
         'lastUpdateTime':1794830000000,'lastChangedBy':'ARSERVER','owner':'com.hlx','name':label,
         'tags':None,'description':None,'overlayGroupId':'1','internal':False,'guid':ident,
         'type':typ,'propertiesByName':props,'permissions':copy.deepcopy(PERM)}
    if container:
        obj['layout']=layout(layout_children,row_actions) if layout_children is not None else None
        obj['componentDefinitions']=list(children)
    return obj

def action(label,kind,index,**props):
    return component(label,'rx-action',{'name':kind,'$condition$':None,'index':str(index),**props})

def button(label,title,actions,disabled='0',style='primary'):
    return component(label,'rx-action-button',{'availableOnDevices':'["desktop","tablet","mobile"]','hidden':'0',
        'recordDefinitionName':None,'tooltip':'','icon':None,'label':title,'displayMode':'standard','iconAlignment':'left',
        'size':'default','recordInstance':None,'style':style,'disabled':disabled,'styles':None,'fieldId':None},actions,[])

def column(label,title,field,index,visible=True):
    return component(label,'rx-record-grid-column',{'filterable':'true','visible':'true' if visible else 'false',
        'index':str(index),'sortable':'true','title':title,'searchable':'true','cellDisplayProperties':None,
        'width':None,'alignment':'false','filterType':None,'wrapText':'true','additionalQueryCriteria':None,
        'fieldId':str(field),'typeaheadKeystrokeCount':'1'})

def view(base,label,components,params=()):
    obj=copy.deepcopy(base)
    obj.update(name=NS+label,description=label,guid=uid(label),permissions=copy.deepcopy(PERM),
               componentDefinitions=list(components),layout=layout(components),inputParams=[{'name':p} for p in params],outputParams=[])
    return obj

def field(label,typ,title,fid,disabled='0'):
    props={'availableOnDevices':'["desktop","tablet","mobile"]','hidden':'0','tooltip':None,'disabled':disabled,
           'label':title,'value':None,'fieldId':str(fid)}
    if typ=='rx-character-field':props.update(enableMultiSelection=None,additionalQueryCriteria=None)
    return component(label,typ,props,container=False)

def write_view(db,G,raw,base,name,children,params=()):
    d=view(base,name,children,params)
    path=db/'view'/(name+'.def')
    path.write_text(G['N']['wrap'](raw.replace(NS+'Helix Standup Administration',NS+name,1),d))
    return d

def create_views(db,G):
    parse=G['S']['parse'];wrap=G['N']['wrap'];viewdir=db/'view'
    raw=(viewdir/'Helix Standup Administration.def').read_text();base=parse(raw)
    record=parse((db/'record'/(TEXT+'.def')).read_text())['guid']
    gridid=uid('UI text grid');editorid=uid('UI text editor')
    edref='${view.components.'+editorid
    original=field('UI text original','rx-character-field','Textnyckel / språk',536871042,'1')
    default=field('UI text default','rx-textarea-field','Standardtext',8,'1')
    value=field('UI text override','rx-textarea-field','Egen text (tomt = standard)',536871043)
    save=button('UI text save','Spara',[action('UI text save action','rxSaveAction',0,
        targetApi=edref+'.api}',viewApi='${view.api}',closeAfterSave='true')],
        'NOT ('+edref+'.canSave} AND '+edref+'.isValid})')
    cancel=button('UI text cancel','Avbryt',[action('UI text cancel action','rxCloseViewAction',0,
        viewApi='${view.api}',actAsCancel='true')],style='secondary')
    fields=[original,default,value,save,cancel]
    editor=component('UI text editor','rx-record-editor',{'mode':'EDIT','recordInstanceId':'${view.inputParams.Text Row ID}',
        'availableOnDevices':'["desktop","tablet","mobile"]','recordDefinitionName':record,'allowEdit':'1'},fields,fields)
    edit=write_view(db,G,raw,base,EDITOR,[editor],['Text Row ID'])
    selected='${view.components.'+gridid+'.firstSelectedRow.379}'
    open_props={'presentation.title':'Redigera text','presentation.modalSize':'rx-md','presentation.type':'dockedRightModal',
        'presentation.launchBehavior':'sameWindow','viewDefinitionName':edit['guid'],'viewParams.Text Row ID':selected}
    open_btn=button('UI text edit selected','Redigera',[action('UI text open editor','rxOpenViewAction',0,**open_props),
        action('UI text refresh after editor','rxRefreshAction',1,component='${view.components.'+gridid+'.api}')],selected+' = NULL')
    refresh_btn=button('UI text refresh button','Uppdatera',[action('UI text refresh action','rxRefreshAction',0,
        component='${view.components.'+gridid+'.api}')],style='secondary')
    columns=[column('UI text col key','Textnyckel / språk',536871042,0),column('UI text col default','Standardtext',8,1),column('UI text col value','Egen text',536871043,2),column('UI text col id','ID',379,3,False)]
    buttons=[open_btn,refresh_btn]
    grid=component('UI text grid','rx-record-grid',{'associatedRecordNodeSide':None,'requiredFilters':'0','striped':'false',
        'availableOnDevices':'["desktop","tablet","mobile"]','showDataForAllLocales':'false','defaultFilterPreset':None,
        'recordDefinitionName':record,'enableFiltering':'true','enableRowSelection':'single','viewPresetSelector':None,
        'distinct':'false','bordered':'true','filters':None,'associatedRecordId':None,'getDataForHiddenColumns':'true',
        'associationDefinitionName':None,'cardLayoutWidth':None,
        'filterExpression':"'536870915' = \"UI_TEXT\" AND '536870916' = \"GLOBAL\" AND '536870919' = \"Y\"",
        'enableAdvancedFiltering':'true','styles':'rx-auto-fill rx-auto-scroll','associatedRoleName':None,'fitColumns':'true',
        'enableFilterPresets':'false'},columns,[],row_actions=True)
    # Use the platform tab components (26.3.01 Data Connector export, Job details).
    # The only auxiliary View is the text editor, opened in a modal. No separate shell menu.
    old=base['componentDefinitions'][0]['componentDefinitions'][0]
    def embedded(label,mode):
        c=copy.deepcopy(old)
        c.update(guid=uid(label),name=uid(label))
        c['propertiesByName'].update(mode=mode,fullPage='false')
        return c
    def tab(label,title,child):
        return component(label,'rx-tab-container',{'badgeColor':'secondary','availableOnDevices':'["desktop","tablet","mobile"]',
            'rowWrap':'sm','enableLazyLoading':'true','hidden':'0','icon':None,'iconPosition':'start',
            'styles':None,'columnCount':'1','label':title,'badgeText':None},child if isinstance(child,list) else [child],child if isinstance(child,list) else [child])
    tabs=[tab('Admin statistics tab','Statistik',embedded('Admin statistics component','admin-stats')),
          tab('Admin templates tab','Frågemallar',embedded('Admin templates component','admin-templates')),
          tab('Admin texts tab','Texter',[open_btn,refresh_btn,grid])]
    panel=component('Admin native tabs','rx-tab-panel',{'availableOnDevices':'["desktop","tablet","mobile"]','style':'secondary','styles':None,'hidden':'0'},tabs,tabs)
    base['componentDefinitions']=[panel];base['layout']=layout([panel]);(viewdir/'Helix Standup Administration.def').write_text(wrap(raw,base))
    # Match the existing native view registration triple (type 16 / 32849).
    c=db/'container/com.hlx.standup.def';text=c.read_text();assert text.endswith('end\n');text=text[:-4]
    count=int(re.search(r'num-references : (\d+)',text).group(1))
    full=edit['name']
    for typ,val in ((32839,'2\\2\\'),(32849,'0\\'),(16,f'4\\{len(full)}\\{full}\\')):
        text+=f'reference {{\n   type           : {typ}\n   datatype       : 1\n   value          : {val}\n}}\n';count+=1
    c.write_text(re.sub(r'num-references : \d+',f'num-references : {count}',text,count=1)+'end\n')

def materialize(db,manifest,G):
    root=G['R'];rows=catalogue(root);rec=db/'record';ET=G['ET'];AR=G['AR'];XSI=G['XSI']
    definition_path=rec/(TEXT+'.def'); raw=definition_path.read_text(); d=G['S']['parse'](raw)
    for field in d['fieldDefinitions']:
        if field['id'] in PUBLIC_TEXT_FIELDS:
            for prop in ('permissions','explicitPermissions'):
                assert not any(p['ownerId']['value']==0 for p in field[prop])
                field[prop].append(G['S']['perm'](0,'Public','VIEW'))
    # The generated record contains global UI strings only; public read access is
    # a native field policy, not a bypass of private team/member/meeting labels.
    d['indexDefinitions'].append({'indexName':'HS_UI_TEXT_KEY_IX','unique':True,'indexFieldIds':[536870913],'ignoreBlankValues':False})
    definition_path.write_text(G['N']['wrap'](raw,d))
    source=(rec/'Helix Standup Team.data').read_text();mapping=ET.fromstring(G['part'](source,'data-mapping'))
    form=next(x for x in mapping.iter() if x.tag==f'{{{AR}}}form');form.set('formName',NS+TEXT)
    entry=next(x for x in mapping.iter() if x.tag==f'{{{AR}}}element' and x.get('name')=='entryItem')
    initial=G['mapped'](mapping);keep={1,2,3,5,6,7,8,16,379,536870913,536870914,536870915,536870916,536870918,536870919,536871000,ACL}
    for x in list(entry):
        if initial[x.get('name')] not in keep:entry.remove(x)
    for name,fid,typ in (('f536871040_Position',536871040,'int'),('f536871042_Text_Key',536871042,'string'),('f536871043_Text_Value',536871043,'string')):
        G['add_mapping'](mapping,name,fid,typ)
    fields=G['mapped'](mapping);data=ET.Element('entryList')
    for i,r in enumerate(rows):
        rid=G['guid'](NS+TEXT+':'+r['key']);readers=G['ACCOUNTS'].copy();row=ET.SubElement(data,'entryItem')
        values={1:str(i+1).zfill(15),379:rid,2:'Demo',3:'2026-11-27T09:00:00+00:00',5:'Demo',6:'2026-11-27T09:00:00+00:00',7:'New',8:r['label'],16:'Not Listening',536870913:rid,536870914:'UI text',536870915:CATEGORY,536870916:SCOPE,536870918:'1',536870919:'Y',536871000:REVISION,536871040:str(i),536871042:r['key'],536871043:None,ACL:','.join(readers)}
        assert set(fields.values())==set(values),(set(fields.values())^set(values))
        for tag,f in fields.items():
            el=ET.SubElement(row,tag);v=values[f]
            if v is None:el.set(f'{{{XSI}}}nil','true')
            else:el.text=v
        manifest.append({'kind':'Text Value','id':rid,'key':rid,'scope':SCOPE,'readers':readers})
    p=rec/(TEXT+'.data');p.write_text(source.split('   data-mapping',1)[0].replace(NS+'Helix Standup Team',NS+TEXT)+G['chunks']('data-mapping',G['xmltext'](mapping))+G['chunks']('data',G['xmltext'](data))+'end\n')
    p.with_suffix('.options').write_text((rec/'Helix Standup Team.options').read_text().replace('Helix Standup Team',TEXT))
    assert len(G['seed_signature'](p.read_text())[2])==len(rows)
    create_views(db,G)
