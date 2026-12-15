#!/usr/bin/env python3
"""Convert 0.10.60 team-policy preview to an explicit maintenance migration plan.
No network calls or writes to Helix. Unmapped records remain null; apply refuses them.
"""
import argparse, json, os, runpy
from pathlib import Path
A=runpy.run_path(str(Path(__file__).with_name('rls-admin.py')))
def convert(doc):
 if doc.get('schema')!='team-policy-preview-1' or doc.get('applyAllowed') is not False or not isinstance(doc.get('url'),str):raise ValueError('Not a team policy preview')
 rows=[]
 for r in doc['rows']:
  if set(r)!=A['FIELDS']|{'proposedReaders','reason'}:raise ValueError('Unexpected row schema')
  rows.append({**{k:r[k] for k in A['FIELDS']},'readers':r['proposedReaders']})
 A['validate'](rows,False)
 return {'schema':1,'url':doc['url'],'rows':rows}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('preview',type=Path);p.add_argument('plan',type=Path);a=p.parse_args();doc=convert(json.loads(a.preview.read_text()))
 with os.fdopen(os.open(a.plan,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump(doc,f,indent=2,ensure_ascii=False);f.write('\n')
 print('Prepared',len(doc['rows']),'rows;',sum(r['readers'] is None for r in doc['rows']),'unmapped. Review every row. Explicit [] means admin-only; null blocks apply. No Helix writes.')
if __name__=='__main__':main()
