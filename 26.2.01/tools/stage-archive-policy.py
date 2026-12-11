#!/usr/bin/env python3
"""Generate review-only archive policy definitions; never contact or change a server.

The descriptor shape comes from RecordDefinitionArchiveDescriptor and
RecordDefinitionAssociationsToFollow in BMC SDK 26.1.01. Actual import and
archive behavior must be verified with the target SDK and server.
"""
import argparse
import json
import re
from pathlib import Path

NS = 'com.hlx.standup:'
NAMES = ['Helix Standup Meeting', 'Helix Standup Meeting Participant Result', 'Helix Standup Help']
RELATIONS = [NS+'Helix Standup Meeting to Current Participant Results', NS+'Helix Standup Meeting to Current Help']

def read_definition(path):
    return json.loads('\n'.join(re.findall(r'^   definition     : (.*)$', path.read_text(), re.M)))

def stage(db, out, days=365):
    if not 1 <= days <= 36500:
        raise ValueError('Retention must be 1–36500 days')
    if out.exists():
        raise ValueError('Use a new output directory; no overwrites allowed')
    if db.resolve() in out.resolve().parents or out.resolve() == db.resolve():
        raise ValueError('Archive candidates must be outside deployable definition tree')
    for rel in RELATIONS:
        d = read_definition(db/'association'/(rel[len(NS):]+'.def'))
        if d['name'] != rel or not d['isEnabled'] or d['shouldCascadeDelete'] or d['enforceReferentialIntegrity'] or d['nodeAKeys'] != [536871000] or d['nodeBKeys'] != [536871000] or d['nodeAId'] != NS+NAMES[0]:
            raise ValueError('Unexpected association '+rel)
    results = []
    for i, name in enumerate(NAMES):
        p = db/'record'/(name+'.def')
        d = read_definition(p)
        fields = {f['name']:f['id'] for f in d['fieldDefinitions']}
        if d['name'] != NS+name or d.get('archiveDescriptor'):
            raise ValueError('Unexpected or already configured archive definition: '+name)
        age = fields['End Time'] if i == 0 else 3
        # All policies are deliberately disabled. No candidate can cause an archive run.
        # Child policies must never be independently scheduled; follow only the parent.
        d['archiveDescriptor'] = {
            'isEnabled':False, 'archiveType':'COPY_TO_ARCHIVE_AND_DELETE_FROM_SOURCE',
            'archiveRecordDefinitionName':NS+name+'_Archive',
            'description':'Helix Standup completed reporting only; validate in target Studio before activation',
            'ageQualifierFieldId':age, 'ageQualifierInDays':days,
            'includeAttachments':False, 'appearInArchivePolicy':i==0,
            'archiveDataCriteria': ('\'536871044\' = "Ended" AND \'536870915\' = "MEETING_RESULT" AND \'536870919\' = "Y" AND \'536871047\' > 0' if i==0 else None)
        }
        d['associationsToFollowForArchive']={'selectionType':'SPECIFIC_ONLY','specificAssociationNames':RELATIONS if i==0 else []}
        # Preserve wrapper, identity, all fields, permissions and indexes exactly.
        raw=p.read_text(); body='\n'.join('   definition     : '+line for line in json.dumps(d,ensure_ascii=False,indent=2).splitlines())
        raw=re.sub(r'^   definition     : .*?(?=^end\s*$)',lambda _:body+'\n',raw,count=1,flags=re.M|re.S)
        results.append((p.name,raw))
    out.mkdir(parents=True)
    for name,raw in results: (out/name).write_text(raw)
    (out/'README.txt').write_text('REVIEW ONLY. All policies disabled. No Event or configuration records are archived. Do not copy into app/definitions until target SDK import, archive record creation, child-only behavior, RLS, reconciliation and recovery have been tested. Configure and enable through Innovation Studio after approval. Archive names are proposals; use actual generated names in View Designer.\n')
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--days',type=int,default=365)
    p.add_argument('--definitions',type=Path,default=Path(__file__).resolve().parents[1]/'app/definitions/db')
    a=p.parse_args()
    try: print('Disabled review candidates:', stage(a.definitions,a.output,a.days))
    except (ValueError,KeyError,OSError) as exc: p.error(str(exc))
