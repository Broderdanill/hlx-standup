import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
const web=process.argv[2];
if(!web) throw Error('Usage: node tools/check-angular-template.mjs <SDK webapp directory> [--if-available]');
const root=fileURLToPath(new URL('../app/src/view-components/hlx-standup/',import.meta.url));
const req=createRequire(path.join(path.resolve(web),'package.json'));
let compiler;
try { compiler=req.resolve('@angular/compiler'); } catch(e) {
 if(process.argv[3]==='--if-available' && e.code==='MODULE_NOT_FOUND'){console.log('[HS] Angular compiler not installed yet; will check after build');process.exit(0);} throw e;
}
const {parseTemplate}=await import(pathToFileURL(compiler).href);
if(typeof parseTemplate!=='function')throw Error('SDK Angular compiler does not export parseTemplate');
const walk=d=>fs.readdirSync(d,{withFileTypes:true}).flatMap(x=>x.isDirectory()?walk(path.join(d,x.name)):x.name.endsWith('.html')?[path.join(d,x.name)]:[]);
const files=walk(root);if(!files.length)throw Error('No Angular templates found');
let errors=0;
for(const f of files){const result=parseTemplate(fs.readFileSync(f,'utf8'),f);for(const e of result.errors||[]){console.error(String(e));errors++;}}
if(errors)process.exit(1);
console.log('[HS] SDK Angular template parser PASS ('+files.length+' templates)');
