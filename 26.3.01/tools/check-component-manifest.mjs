import fs from 'node:fs';import path from 'node:path';
const file=path.join(process.argv[2],'dist/apps/shell/com-hlx-standup.json');
const manifest=JSON.parse(fs.readFileSync(file,'utf8'));
if(!Array.isArray(manifest.viewComponents)||!JSON.stringify(manifest.viewComponents).includes('com-hlx-standup-app-meeting'))throw Error('Missing application-owned component in '+file);
console.log('[HS] Application component manifest PASS:',file);
