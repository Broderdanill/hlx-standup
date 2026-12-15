// Offline structural checks only. These are not BMC SDK typings or an Angular template compiler.
declare module '@angular/common' {export class CommonModule {}}
declare module '@angular/core' {export function Component(x:any):ClassDecorator;export function NgModule(x?:any):ClassDecorator;export function Input():PropertyDecorator;export enum ChangeDetectionStrategy{OnPush}export class ChangeDetectorRef{markForCheck():void}export class Injector{} export class ElementRef<T>{nativeElement:T} export interface OnInit{ngOnInit():void}export interface OnDestroy{ngOnDestroy():void}}
declare module 'rxjs' {export interface Observable<T>{pipe(...ops:any[]):Observable<T>;subscribe(f:(v:T)=>void):any}export function firstValueFrom<T>(x:Observable<T>):Promise<T>}
declare module 'rxjs/operators' {export function takeUntil(x:any):any;export function timeout(x:number):any;}
declare module '@helix/platform/shared/api' {export interface IDataPageParams{} export class RxCurrentUserService{get():{loginName:string}|undefined}}
declare module '@helix/platform/record/api' {import {Observable} from 'rxjs';interface RecordInstance{getFieldValue(id:number):any;setFieldValue(id:number,v:any):void}export class RxRecordInstanceDataPageService{get(x:any):Observable<any>}export class RxRecordInstanceService{get(n:string,id:string):Observable<RecordInstance>;getNew(n:string):Observable<RecordInstance>;create(r:RecordInstance):Observable<any>;save(r:RecordInstance):Observable<any>}}
declare module '@helix/platform/view/api' {export function RxViewComponent(x:any):ClassDecorator;export interface IRxStandardProps{hidden?:boolean}export const RX_STANDARD_PROPS_DEFAULT_VALUES:IRxStandardProps;export const RX_STANDARD_PROPS_DESC:any[];export interface IViewDesignerComponentModel<T>{}export enum ViewComponentPropertyType{String,Object}export class RxViewComponentRegistryService{register(x:any):void}}
declare module '@helix/platform/view/runtime' {import {Observable} from 'rxjs';export interface IViewComponent{}export class BaseViewComponent{destroyed$:Observable<any>;isHidden:boolean;ngOnInit():void;ngOnDestroy():void;notifyPropertyChanged(n:string,v:any):void}}
declare module '@helix/platform/view/designer' {import {Observable} from 'rxjs';export interface IViewComponentDesignSandbox{destroyed$:Observable<any>;updateInspectorConfig(x:any):void;getComponentPropertyValue(n:string):Observable<any>;setCommonDataDictionary(x:any):void}export class ViewDesignerComponentModel{constructor(a:any,b:any);getExpressionForProperty(k:string):string}}
declare module '@helix/platform/shared/components' {export class TextFormControlComponent{} export class RxDefinitionPickerComponent{} export enum RxDefinitionPickerType{RegularRecord}}

declare module '@angular/forms' {export class FormsModule {}}

declare module '@angular/common/http' {import {Observable} from 'rxjs';export class HttpClient{get<T>(url:string,options?:any):Observable<T>;post<T>(url:string,body:any,options?:any):Observable<T>}}

declare module '@helix/platform/view/actions' {import {Observable} from 'rxjs';export class RxLaunchProcessViewActionService {execute(p:{processDefinitionName:string;waitForProcessCompletion:boolean;actionProcessInputParams:Record<string,string>}):Observable<any>}}
