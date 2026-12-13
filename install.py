#!/usr/bin/env python3
"""Install reviewed dual SDK source without touching generated files or Git."""
from pathlib import Path
import sys, shutil, hashlib, tempfile, os, re
src=Path(__file__).resolve().parent
raw=Path(sys.argv[1]).expanduser()
if raw.is_symlink(): raise SystemExit('Destination is a symlink')
dst=raw.resolve()
if src==dst or src in dst.parents or dst in src.parents: raise SystemExit('Source and destination overlap')
files=[]
for line in (src/'SHA256SUMS').read_text().splitlines():
    h,n=line.split('  ',1); rel=Path(n)
    if rel.is_absolute() or '..' in rel.parts or '.git' in rel.parts or any(x in rel.parts for x in ('release','.sdk-build','target','node_modules','diagnostics')): raise SystemExit('Invalid source path: '+n)
    p=src/rel
    if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h: raise SystemExit('Checksum failure: '+n)
    files.append(n)
if len(files)!=len(set(files)): raise SystemExit('Duplicate manifest entries')
files.append('SHA256SUMS')
for target in ('26.2.01','26.3.01'):
    d=dst/target
    if d.exists() and not d.is_dir(): raise SystemExit('Expected SDK directory: '+str(d))
    if d.is_symlink(): raise SystemExit('SDK directory is symlink: '+str(d))
    if d.is_dir() and any(d.iterdir()):
        marker=d/'config/sdk-target.txt'; component=d/'library/src/view-components/hlx-standup/runtime/hlx-standup.component.ts'; common=d/'tools/common.sh'
        if not (marker.is_file() and marker.read_text().strip()==target and (component.is_file() or (d/'app/src/view-components/hlx-standup/runtime/hlx-standup.component.ts').is_file()) and common.is_file() and re.search(r'^VERSION=(?:0\.8\.[3456789]|0\.9\.0|0\.10\.(?:[0-9]|10|11|12|13|14|15|16|17|18|19|20|21|22|23|24|25|26|27|28|29|30|31|32|33|34))$',common.read_text(),re.M)): raise SystemExit('Unrecognized SDK source at '+str(d)+'; preserve it and use an empty SDK directory')
# Retire only the exact 0.10.27 generated rule paths, with backup.
retired=['26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Event.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Help.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Inactive Member.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Participant Result.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Participant.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Question.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Reorder Item.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Membership Request.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Personal Selection.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Profile Inactive Member.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Profile Question.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Profile.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Replay Checkpoint.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Team Member.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Team.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Template Question.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Template.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Text Value.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - Text.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers clear - User Profile.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Event.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Help.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Inactive Member.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Participant Result.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Participant.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Question.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Reorder Item.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Membership Request.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Personal Selection.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Profile Inactive Member.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Profile Question.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Profile.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Replay Checkpoint.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Team Member.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Team.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Template Question.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Template.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Text Value.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - Text.def', '26.2.01/app/definitions/db/rule/RLS - Ordinary readers replace - User Profile.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Event.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Help.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Inactive Member.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Participant Result.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Participant.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Question.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting Reorder Item.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Meeting.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Membership Request.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Personal Selection.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Profile Inactive Member.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Profile Question.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Profile.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Replay Checkpoint.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Team Member.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Team.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Template Question.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Template.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Text Value.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - Text.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers clear - User Profile.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Event.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Help.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Inactive Member.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Participant Result.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Participant.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Question.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting Reorder Item.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Meeting.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Membership Request.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Personal Selection.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Profile Inactive Member.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Profile Question.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Profile.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Replay Checkpoint.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Team Member.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Team.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Template Question.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Template.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Text Value.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - Text.def', '26.3.01/app/definitions/db/rule/RLS - Ordinary readers replace - User Profile.def']
retired=[n for n in retired if n not in files and (dst/n).exists()]
for n in files+retired:
    d=dst/n
    if any(q.is_symlink() for q in [d,*[q for q in d.parents if q!=dst and dst in q.parents]]): raise SystemExit('Symlink in destination: '+str(d))
    if d.exists() and not d.is_file(): raise SystemExit('Expected file: '+str(d))
dst.mkdir(parents=True,exist_ok=True)
existing=any((dst/n).exists() for n in files)
backup=Path(tempfile.mkdtemp(prefix=dst.name+'-source-backup-',dir=dst.parent)) if existing else None
replaced=[]
try:
    if backup:
        for n in files+retired:
            d=dst/n
            if d.exists():
                b=backup/n; b.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(d,b)
    for n in retired:
        (dst/n).unlink();replaced.append(n)
    for n in files:
        d=dst/n; d.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(prefix='.hs-install-',dir=d.parent);os.close(fd)
        try: shutil.copy2(src/n,tmp);os.replace(tmp,d);replaced.append(n)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
except BaseException:
    for n in reversed(replaced):
        d=dst/n
        if backup and (backup/n).exists(): shutil.copy2(backup/n,d)
        elif d.exists(): d.unlink()
    raise
if backup: print('Source backup:',backup)
if retired: print('Retired former generated rules (backed up):',len(retired))
if (dst/'tools/common.sh').exists(): print('Legacy root project retained; use SDK subdirectories only.')
print('Installed:',dst,'— existing builds, releases, unknown files and .git preserved. No Git or server commands.')
