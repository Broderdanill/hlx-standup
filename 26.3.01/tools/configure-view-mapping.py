#!/usr/bin/env python3
"""Set User mapping in staged native view, preserving record names and native metadata."""
import json, os, re, sys
from pathlib import Path
root=Path(sys.argv[1]); mapping={"userRecord":"HS_USER_RECORD","userLoginField":"HS_USER_LOGIN_FIELD","userNameField":"HS_USER_NAME_FIELD"}
values={k:os.environ[v].strip() for k,v in mapping.items() if v in os.environ}
if not values: sys.exit(0)
for k,v in values.items():
 if not v or len(v)>255 or any(ord(c)<32 for c in v): raise SystemExit("Invalid "+mapping[k])
 if k!="userRecord" and (not re.fullmatch(r"[0-9]+",v) or not 0<int(v)<2**31): raise SystemExit("Invalid field ID "+mapping[k])
files=list(root.glob("db/view/Helix Standup Dashboard.def"))
if len(files)!=1: raise SystemExit("Dashboard definition not found in staging")
for f in files:
 text=f.read_text()
 for k,v in values.items():
  pattern=r'("'+re.escape(k)+r'"\s*:\s*)"(?:[^"\\]|\\.)*"'
  text,n=re.subn(pattern,lambda m:m.group(1)+json.dumps(v,ensure_ascii=False),text)
  if n!=1: raise SystemExit("Expected one property "+k+" in "+str(f))
 f.write_text(text)
 print("[HS] Staged User mapping:",", ".join(values))
