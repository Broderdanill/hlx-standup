import {Injector} from '@angular/core';
import {IViewDesignerComponentModel,RX_STANDARD_PROPS_DEFAULT_VALUES} from '@helix/platform/view/api';
import {IViewComponentDesignSandbox,ViewDesignerComponentModel} from '@helix/platform/view/designer';
import {TextFormControlComponent} from '@helix/platform/shared/components';
import {IHlxStandupProperties} from '../hlx-standup.types';
const defaults:IHlxStandupProperties={...RX_STANDARD_PROPS_DEFAULT_VALUES,name:'Helix Standup',teamRecord:'',templateRecord:'',profileRecord:'',eventRecord:'',userRecord:'ARS:User',userLoginField:'101',userNameField:'8',preferredLanguage:'sv',mode:'meeting',textRecord:'',fullPage:'true'};
export class HlxStandupDesignModel extends ViewDesignerComponentModel implements IViewDesignerComponentModel<IHlxStandupProperties>{constructor(protected injector:Injector,protected sandbox:IViewComponentDesignSandbox){super(injector,sandbox);sandbox.updateInspectorConfig({inspectorSectionConfigs:[{label:'Application record mapping',controls:['name','teamRecord','templateRecord','profileRecord','eventRecord','userRecord','userLoginField','userNameField','preferredLanguage','mode','textRecord','fullPage'].map(name=>({name,component:TextFormControlComponent,options:{label:name}}))}]});}static getInitialProperties(input?:IHlxStandupProperties){return {...defaults,...input};}}
