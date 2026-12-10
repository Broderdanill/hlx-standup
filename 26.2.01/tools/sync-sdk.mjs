import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
const root=path.join(fileURLToPath(new URL('..',import.meta.url)),'app');
if(!process.argv[2])throw Error('Usage: node tools/sync-sdk.mjs <absolute path to official BMC SDK application>');
const sdk=path.resolve(process.argv[2]);if(!fs.existsSync(path.join(sdk,'pom.xml')))throw Error('SDK application Maven project not found: '+sdk);
const libs=path.join(sdk,'bundle/src/main/webapp/libs');
const moduleFiles=[];
for(const ent of fs.readdirSync(libs,{withFileTypes:true})){
 if(!ent.isDirectory())continue;
 const dir=path.join(libs,ent.name,'src/lib');if(!fs.existsSync(dir))continue;
 for(const f of fs.readdirSync(dir).filter(x=>x.endsWith('.module.ts'))){const file=path.join(dir,f);const content=fs.readFileSync(file,'utf8');
  if(/@NgModule\s*\(/.test(content)&&/export class \w+Module/.test(content))moduleFiles.push({file,dir});}
}
if(moduleFiles.length!==1)throw Error('Expected one generated BMC SDK application module, got '+moduleFiles.length);
const {file,dir}=moduleFiles[0];
const src=path.join(root,'src/view-components/hlx-standup');const dest=path.join(dir,'view-components/hlx-standup');
fs.cpSync(src,dest,{recursive:true,force:true});fs.mkdirSync(path.join(dir,'shared'),{recursive:true});
fs.cpSync(path.join(root,'src/shared'),path.join(dir,'shared'),{recursive:true,force:true});
let code=fs.readFileSync(file,'utf8');const cls='HlxStandupRegistrationModule';
const imp=`import {${cls}} from './view-components/hlx-standup/hlx-standup-registration.module';`;
if(!code.includes(imp))code=code.replace('@NgModule',imp+'\n@NgModule');
const at=code.indexOf('@NgModule');const found=/\bimports\s*:\s*\[/.exec(code.slice(at));if(!found)throw Error('SDK generated main module has no imports array');
const start=at+found.index+found[0].lastIndexOf('[');let depth=0,end=-1;
for(let i=start;i<code.length;i++){if(code[i]==='[')depth++;else if(code[i]===']'&&--depth===0){end=i;break;}}
if(end<0)throw Error('Malformed SDK NgModule imports');
const inner=code.slice(start+1,end).trim();
if(!new RegExp('\\b'+cls+'\\b').test(inner)){
 const prefix=inner&&(inner.trimEnd().endsWith(',')?'':',');code=code.slice(0,end)+prefix+'\n    '+cls+'\n'+code.slice(end);
}
fs.writeFileSync(file,code);
// Native SDK will produce and own its own Module Federation remote and manifest. No custom federation override.
for(const p of [dest,path.join(dir,'shared/standup-core.ts')])if(!fs.existsSync(p))throw Error('Missing SDK synchronized input: '+p);
console.log('Helix Standup SDK component synchronized:',dest);
