import {NgModule} from '@angular/core';
import {RX_STANDARD_PROPS_DESC,RxViewComponentRegistryService,ViewComponentPropertyType} from '@helix/platform/view/api';
import {HlxStandupComponent} from './runtime/hlx-standup.component';
import {HlxStandupDesignComponent} from './design/hlx-standup-design.component';
import {themeProperties} from './hlx-standup.types';
import {HlxStandupDesignModel} from './design/hlx-standup-design.model';
@NgModule()
export class HlxStandupRegistrationModule {constructor(registry:RxViewComponentRegistryService){registry.register({type:'com-hlx-standup-app-meeting',name:'Helix Standup Meeting',group:'Helix Standup',icon:'wall',component:HlxStandupComponent,designComponent:HlxStandupDesignComponent,designComponentModel:HlxStandupDesignModel,properties:[...['name','teamRecord','templateRecord','profileRecord','eventRecord','userRecord','userLoginField','userNameField','preferredLanguage','mode','textRecord','fullPage','reportingMode','replayCheckpoints','autoMeetingResults','meetingCommandQueue','directTestEnabled','meetingArchiveRecord','participantArchiveRecord','helpArchiveRecord',...themeProperties].map(name=>({name,type:ViewComponentPropertyType.String,enableExpressionEvaluation:false})),{name:'currentUser',type:ViewComponentPropertyType.String,enableExpressionEvaluation:false},{name:'api',type:ViewComponentPropertyType.Object},...RX_STANDARD_PROPS_DESC]});}}
