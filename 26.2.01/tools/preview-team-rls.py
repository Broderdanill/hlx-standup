#!/usr/bin/env python3
"""Read-only ACL policy preview. No writes, never an apply-ready migration plan.
Use during maintenance if you require a consistent point-in-time inventory.
"""
import argparse, importlib.util, json, os, sys
from pathlib import Path
from collections import Counter
from urllib.parse import quote

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('rls_admin',HERE/'rls-admin.py')
admin=importlib.util.module_from_spec(spec);spec.loader.exec_module(admin)
EP='/api/com.hlx.standup/server-rls'

# Map historical meeting data through the persisted Profile -> Team relation,
# including disabled profiles. Never infer a grant from a display name or submitter.
HISTORY_CHILDREN={'Meeting Participant','Meeting Question','Meeting Inactive Member','Meeting Reorder Item','Meeting Participant Result','Help'}
CONFIG_CHILDREN={'Profile Question','Profile Inactive Member'}

def proposal(rows, teams):
    by_kind={k:{} for k in ('Team','Profile','Event','Meeting')}
    for r in rows:
        k=r['kind']
        if k in by_kind:
            if not r['key'] or r['key'] in by_kind[k]:raise ValueError('Missing or duplicate '+k+' key')
            by_kind[k][r['key']]=r
    profiles=by_kind['Profile']; headers=by_kind['Team']
    def team_for_profile(p):
        r=profiles.get(p)
        return r['scope'] if r and r['category']=='PROFILE' and (not r.get('team') or r['team']==r['scope']) else None
    def current_team(t):
        row=headers.get(t);entry=teams.get(t)
        return row and row['category']=='TEAM' and row['enabled']=='Y' and isinstance(entry,list)
    result=[]
    for r in rows:
        k,c,key,scope=r['kind'],r['category'],r['key'],r['scope'];t=None;grant=None;reason='review: unsupported or ambiguous mapping'
        p=r.get('profile','');explicit=r.get('team','');login=r.get('login','');submitter=r.get('submitter','')
        if not r['revision']:
            reason='review: native revision missing'
        elif k=='Team' and c=='TEAM':t=key
        elif k=='Profile' and c=='PROFILE':t=team_for_profile(key)
        elif k=='Team Member' and c=='NATIVE':
            # Current config only. Old roster revisions are audit data, not public history.
            parent=profiles.get(p) if p else headers.get(explicit)
            if parent and r['revision']==parent['revision'] and scope==parent['key']:
                t=team_for_profile(p) if p else explicit
        elif k in CONFIG_CHILDREN and c=='NATIVE':
            parent=profiles.get(p)
            if parent and scope==p and r['revision']==parent['revision']:t=team_for_profile(p)
        elif k in HISTORY_CHILDREN and c=='NATIVE' and p:
            parent_kind='Meeting' if k in {'Meeting Participant Result','Help'} else 'Event'
            parent=by_kind[parent_kind].get(scope)
            if parent and parent['scope']==p and parent['revision']==r['revision'] and parent['category']==('MEETING_RESULT' if parent_kind=='Meeting' else 'EVENT'):
                t=team_for_profile(p)
        elif k in {'Event','Meeting','Replay Checkpoint'} and c in {'EVENT','MEETING_RESULT','REPLAY_CHECKPOINT'}:
            if not p or p==scope:t=team_for_profile(scope)
        elif k in {'Membership Request','Event'} and c=='JOIN':
            # Only the actual submitter and members of the resolved team.
            t=team_for_profile(p) if p and scope=='JOIN-P-'+p else explicit if not p and scope=='JOIN-'+explicit else None
            if current_team(t) and (not explicit or explicit==t) and login and login==submitter:
                grant=sorted(set(teams[t])|{login});reason='team plus authenticated applicant'
            t=None
        elif k in {'Personal Selection','User Profile','Event'} and c in {'AVATAR','PREFERENCE'}:
            if login and login==submitter and c=='PREFERENCE':grant=[login];reason='personal selection owner'
            else:reason='review: profile/avatar visibility and owner mapping'
        elif k in {'Template','Template Question','Text','Text Value'}:
            reason='review: shared configuration requires separate policy'
        if t and current_team(t) and (not explicit or explicit==t):
            grant=sorted(set(teams[t]));reason='current team members (including historical meetings)'
        if grant is not None and (len(grant)>200 or len({x.casefold() for x in grant})!=len(grant)):
            grant=None;reason='review: label reader limit or ambiguous account names'
        result.append({'kind':k,'id':r['id'],'key':key,'scope':scope,'revision':r['revision'],'category':c,'modified':r['modified'],'proposedReaders':grant,'reason':reason})
    return result

def inventory(client,token):
    rows=[];seen=set()
    for kind in admin.KINDS:
        offset=0
        while True:
            obj=client.get(EP+'/policy-inventory/'+quote(kind,safe='')+'?offset='+str(offset),token)
            page=obj.get('rows')
            if not isinstance(page,list) or len(page)>100 or obj.get('nextOffset')!=offset+len(page) or obj.get('complete')!=(len(page)<100):raise RuntimeError('Invalid policy inventory page')
            for row in page:
                if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('id','key','scope','revision','category','modified','enabled','submitter')) or not row['id'] or (kind,row['id']) in seen:raise RuntimeError('Invalid or duplicate inventory row')
                seen.add((kind,row['id']));rows.append(dict(row,kind=kind))
            if obj['complete']:break
            offset=obj['nextOffset']
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default=os.getenv('HELIX_URL','http://ars.sandbox:8008'));p.add_argument('--admin',default=os.getenv('HELIX_USERNAME','dice'));p.add_argument('--output',type=Path,required=True);p.add_argument('--confirm-sandbox',action='store_true');a=p.parse_args()
    if not a.confirm_sandbox:p.error('--confirm-sandbox required')
    c=admin.Client(a.url)
    try:
        token=c.login(a.admin);context=c.get('/api/com.hlx.standup/server-access/context',token)
        if context.get('nativeAdmin') is not True or context.get('release')!='0.10.69':raise RuntimeError('Expected administrator on 0.10.69')
        rows=inventory(c,token);teams={}
        for r in rows:
            if r['kind']=='Team' and r['category']=='TEAM' and r['enabled']=='Y':
                if r['key'] in teams:raise RuntimeError('Duplicate enabled team')
                obj=c.get(EP+'/team-readers/'+quote(r['key'],safe=''),token);readers=obj.get('readers');profiles=obj.get('profiles')
                if obj.get('team')!=r['key'] or obj.get('previewOnly') is not True or not isinstance(readers,list) or any(not isinstance(x,str) or not x.strip() for x in readers) or len(set(readers))!=len(readers) or not isinstance(profiles,list):raise RuntimeError('Invalid team reader preview')
                expected={p['key'] for p in rows if p['kind']=='Profile' and p['scope']==r['key'] and p['enabled']=='Y'}
                if set(profiles)!=expected:raise RuntimeError('Team profile inventory changed; retry during maintenance')
                teams[r['key']]=readers
        plan=proposal(rows,teams)
        with os.fdopen(os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump({'schema':'team-policy-preview-1','url':c.base,'applyAllowed':False,'rows':plan},f,ensure_ascii=False,indent=2);f.write('\n')
        print('Read-only preview:',len(teams),'teams;',len(plan),'records;',sum(r['proposedReaders'] is not None for r in plan),'proposals;',sum(r['proposedReaders'] is None for r in plan),'require review. No records modified.')
        for (kind,review),n in sorted(Counter((r['kind'],r['proposedReaders'] is None) for r in plan).items()):print(kind,'review' if review else 'proposed',n)
        print('Output saved with owner-only permissions. Do not share the file publicly; it contains account names.')
    finally:c.close()
if __name__=='__main__':
    try:main()
    except (RuntimeError,ValueError,OSError) as exc:print('FAIL:',type(exc).__name__,str(exc) if isinstance(exc,RuntimeError) else 'Invalid data or file operation',file=sys.stderr);sys.exit(1)
