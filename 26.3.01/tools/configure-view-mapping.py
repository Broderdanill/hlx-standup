#!/usr/bin/env python3
"""Set User mapping in staged native view, preserving record names and native metadata."""
import json, os, re, sys
from pathlib import Path
root=Path(sys.argv[1]); mapping={"userRecord":"HS_USER_RECORD","userLoginField":"HS_USER_LOGIN_FIELD","userNameField":"HS_USER_NAME_FIELD"}
archive={"meetingArchiveRecord":"HS_MEETING_ARCHIVE_RECORD","participantArchiveRecord":"HS_PARTICIPANT_ARCHIVE_RECORD","helpArchiveRecord":"HS_HELP_ARCHIVE_RECORD","reportingMode":"HS_REPORTING_MODE","replayCheckpoints":"HS_REPLAY_CHECKPOINTS","autoMeetingResults":"HS_AUTO_MEETING_RESULTS"}
values={k:os.environ[v].strip() for k,v in {**mapping,**archive}.items() if v in os.environ}
if not values: sys.exit(0)
for k,v in values.items():
 if (not v and k in mapping) or len(v)>255 or any(ord(c)<32 for c in v): raise SystemExit("Invalid "+({**mapping,**archive}[k]))
 if k in ("userLoginField","userNameField") and (not re.fullmatch(r"[0-9]+",v) or not 0<int(v)<2**31): raise SystemExit("Invalid field ID "+mapping[k])
if 'reportingMode' in values and values['reportingMode'] not in ('events','native'): raise SystemExit('Invalid reporting mode')
if 'autoMeetingResults' in values and values['autoMeetingResults'] not in ('true','false'): raise SystemExit('Invalid automatic report setting')
if 'replayCheckpoints' in values and values['replayCheckpoints'] not in ('true','false'): raise SystemExit('Invalid replay checkpoint setting')
if values.get('replayCheckpoints')=='true' and values.get('reportingMode')!='native': raise SystemExit('Set HS_REPORTING_MODE=native explicitly for checkpoint mode')
keys=['meetingArchiveRecord','participantArchiveRecord','helpArchiveRecord']
if any(k in values for k in keys) and (not all(k in values for k in keys) or (any(values[k] for k in keys) and not all(values[k] for k in keys))): raise SystemExit('Configure all three archive records together (or all blank)')
files=list(root.glob("db/view/Helix Standup Dashboard.def"))
if len(files)!=1: raise SystemExit("Dashboard definition not found in staging")
if any(k in archive for k in values): files+=list(root.glob("db/view/Helix Standup Administration.def"))
for f in files:
 text=f.read_text()
 for k,v in values.items():
  if f.stem.endswith("Administration") and k in mapping: continue
  pattern=r'("'+re.escape(k)+r'"\s*:\s*)"(?:[^"\\]|\\.)*"'
  text,n=re.subn(pattern,lambda m:m.group(1)+json.dumps(v,ensure_ascii=False),text)
  if n!=1: raise SystemExit("Expected one property "+k+" in "+str(f))
 f.write_text(text)
 print("[HS] Staged User mapping:",", ".join(values))
