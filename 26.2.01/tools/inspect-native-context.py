#!/usr/bin/env python3
"""Read-only inspection of installed SDK service/context signatures."""
import os,re,subprocess,zipfile
from pathlib import Path
sdk=Path(__file__).resolve().parents[1].joinpath('config/sdk-target.txt').read_text().strip()
root=Path(os.environ.get('HS_SDK_HOME') or os.environ.get('RX_SDK_HOME') or str(Path.home()/'bmc/sdk'/('com.bmc.arsys.rx.sdk-'+sdk)))
if not root.is_dir():raise SystemExit('SDK path not found: '+str(root))
seen=set()
for jar in sorted(root.rglob('*.jar')):
 try:
  with zipfile.ZipFile(jar) as z:
   for name in z.namelist():
    if not name.startswith('com/bmc/arsys/rx/') or not name.endswith('.class') or '$' in name:continue
    base=name.rsplit('/',1)[-1][:-6]
    if base not in ('SessionService','AuthenticationService','ExpressionService','AccessControlledMethod') and not re.search(r'(?:User|Security|Session|Authentication|Request|Service|Thread|Execution|Runtime)Context$',base):continue
    cls=name[:-6].replace('/','.')
    if cls in seen:continue
    seen.add(cls)
    p=subprocess.run(['javap','-public','-classpath',str(jar),cls],capture_output=True,text=True)
    if p.returncode==0:print('\n'+cls+'\n'+p.stdout)
 except (OSError,zipfile.BadZipFile):pass
print('Classes inspected:',len(seen))
