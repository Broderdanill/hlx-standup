import {Component,Input,ChangeDetectorRef,ChangeDetectionStrategy,OnDestroy} from '@angular/core';
import {CommonModule} from '@angular/common';
import {HlxStandupDesignModel} from './hlx-standup-design.model';
import {THEME_COLORS,ThemeColorKey,ThemeProperty,themeProperties,validThemeColor} from '../hlx-standup.types';
@Component({standalone:true,selector:'com-hlx-standup-app-design',imports:[CommonModule],changeDetection:ChangeDetectionStrategy.OnPush,templateUrl:'./hlx-standup-design.component.html',styleUrls:['./hlx-standup-design.component.scss']})
export class HlxStandupDesignComponent implements OnDestroy {
 private subscriptions:{unsubscribe():void}[]=[];
 private values:Partial<Record<ThemeProperty,string>>={};
 private currentModel?:HlxStandupDesignModel;
 readonly colors=THEME_COLORS;
 dark=false;
 constructor(private cdr:ChangeDetectorRef){}
 @Input() set model(value:HlxStandupDesignModel){if(value===this.currentModel)return;this.release();this.currentModel=value;this.values={};if(value)for(const property of themeProperties){const sub=value.observeProperty(property).subscribe(v=>{this.values[property]=typeof v==='string'?v:'';this.cdr.markForCheck();});this.subscriptions.push(sub);}this.cdr.markForCheck();}
 get model(){return this.currentModel!;}
 color(key:ThemeColorKey){return validThemeColor(this.values[`theme${this.dark?'Dark':'Light'}${key}`]);}
 private release(){for(const sub of this.subscriptions)sub.unsubscribe();this.subscriptions=[];}
 ngOnDestroy(){this.release();}
}
