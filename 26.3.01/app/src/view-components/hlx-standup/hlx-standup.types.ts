import {IRxStandardProps} from '@helix/platform/view/api';
export const THEME_COLORS = [
 {key:'Primary',label:'Primary button'}, {key:'PrimaryText',label:'Primary button text'},
 {key:'PrimaryHover',label:'Primary button hover'}, {key:'Page',label:'Page background'},
 {key:'Surface',label:'Card / navigation background'}, {key:'Text',label:'Text'},
 {key:'Muted',label:'Secondary text'}, {key:'Border',label:'Borders'},
 {key:'Soft',label:'Secondary surface'}, {key:'Focus',label:'Focus indicator'},
 {key:'Success',label:'Completed / success text'}, {key:'Warning',label:'Help / warning text'}, {key:'Danger',label:'Error / destructive text'},
 {key:'ActionHover',label:'Action icon hover background'}, {key:'ActionHoverText',label:'Action icon hover foreground'}
] as const;
export type ThemeColorKey = typeof THEME_COLORS[number]['key'];
export type ThemeProperty = `theme${'Light'|'Dark'}${ThemeColorKey}`;
export const themeProperties:ThemeProperty[]=(['Light','Dark'] as const).flatMap(mode=>THEME_COLORS.map(c=>`theme${mode}${c.key}` as ThemeProperty));
export function validThemeColor(value:unknown):string|null {
 return typeof value==='string' && /^#[0-9a-f]{6}$/i.test(value.trim()) ? value.trim() : null;
}
export interface IHlxStandupProperties extends IRxStandardProps, Partial<Record<ThemeProperty,string>> {name:string;teamRecord:string;templateRecord:string;profileRecord:string;eventRecord:string;preferredLanguage:string;userRecord?:string;userLoginField?:string;userNameField?:string;mode?:string;fullPage?:string;textRecord?:string;currentUser?:string;reportingMode?:string;replayCheckpoints?:string;autoMeetingResults?:string;meetingCommandQueue?:string;directTestEnabled?:string;meetingArchiveRecord?:string;participantArchiveRecord?:string;helpArchiveRecord?:string;api?:any}
