import {Component,Input,ChangeDetectionStrategy} from '@angular/core';
import {HlxStandupDesignModel} from './hlx-standup-design.model';
@Component({standalone:true,selector:'com-hlx-standup-design',changeDetection:ChangeDetectionStrategy.OnPush,template:'<section><strong>Helix Standup</strong><p>Bind application-owned Team, Template, Profile and Event records in Inspector.</p></section>'})
export class HlxStandupDesignComponent {@Input() model!:HlxStandupDesignModel;}
