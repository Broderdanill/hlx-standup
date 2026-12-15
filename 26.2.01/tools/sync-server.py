#!/usr/bin/env python3
"""Copy the app-owned Java source into the generated SDK bundle; register the isolated pilot.
Never change an unknown activator or copy Java into the library tree."""
from pathlib import Path
import sys,shutil,re
root=Path(__file__).resolve().parents[1];sdk=Path(sys.argv[1]).resolve();java=sdk/'bundle/src/main/java';dest=java/'com/hlx/standup/server';src=root/'app/server/com/hlx/standup/server'
activators=[p for p in java.rglob('*.java') if p.name=='MyApplication.java' and re.search(r'class\s+MyApplication\s+extends\s+RxBundle\b',p.read_text())]
if len(activators)!=1:raise SystemExit('Expected one official SDK MyApplication activator')
a=activators[0];s=a.read_text()
for resource in ('PilotResource','AccessResource','RlsResource'):
    line='registerRestfulResource(new com.hlx.standup.server.'+resource+'());'
    if line not in s:
        m=list(re.finditer(r'protected\s+void\s+register\s*\(\s*\)\s*\{',s))
        if len(m)!=1:raise SystemExit('Unknown SDK activator register method')
        s=s[:m[0].end()]+'\n        '+line+s[m[0].end():]
    if s.count(line)!=1:raise SystemExit('Duplicate resource registration: '+resource)
for service in ('TeamAclService','DirectoryService','MeetingCommandService','DirectMeetingStartService','TeamBootstrapService','ConfigurationCommandService'):
    line='registerService(new com.hlx.standup.server.'+service+'());'
    if line not in s:
        m=list(re.finditer(r'protected\s+void\s+register\s*\(\s*\)\s*\{',s))
        if len(m)!=1:raise SystemExit('Unknown SDK activator register method')
        s=s[:m[0].end()]+'\n        '+line+s[m[0].end():]
    if s.count(line)!=1:raise SystemExit('Duplicate service registration: '+service)
# Validate the source namespace before touching the generated Java files.
expected={'26.2.01':'javax','26.3.01':'jakarta'}[(root/'config/sdk-target.txt').read_text().strip()]
for name in ('PilotResource','AccessResource','RlsResource'):
    source=(src/(name+'.java')).read_text()
    imports=re.findall(r'^import (javax|jakarta)\.ws\.rs\.',source,re.M)
    if imports!=[expected,expected]:raise SystemExit('Wrong REST API namespace in '+name+' for this SDK: '+str(imports))
# Only remove explicitly retired app-owned sources; never delete arbitrary SDK files.
s=s.replace('registerService(new com.hlx.standup.server.WorkflowProbeService());','')
for retired in ('WorkflowProbeService.java','NativeMeetingEventWriter.java'):
    (dest/retired).unlink(missing_ok=True)
dest.mkdir(parents=True,exist_ok=True)
for p in src.glob('*.java'):shutil.copy2(p,dest/p.name)
a.write_text(s)
print('[HS] Server pilot synchronized to application bundle:',dest)
