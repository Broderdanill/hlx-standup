#!/usr/bin/env python3
"""BMC Helix SDK: bind parent Maven POM connection properties

Idempotently replace BMC archetype defaults with Maven environment references.
Never store user credentials or the server address in the generated POM.

Usage:
  python3 library/tools/ensure-sdk-helix-auth.py /path/to/.sdk-project/lib/pom.xml
  python3 library/tools/ensure-sdk-helix-auth.py --check /path/to/.sdk-project/lib/pom.xml
"""
import argparse
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

BINDINGS = {
    'developerUserName': '${env.HELIX_USERNAME}',
    'developerPassword': '${env.HELIX_PASSWORD}',
    'webUrl': '${env.HELIX_URL}',
}

class PomError(Exception):
    pass


def properties_from_xml(xml_text):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise PomError('Malformed Maven POM: '+str(exc)) from exc
    def local(e): return e.tag.split('}')[-1]
    if local(root) != 'project':
        raise PomError('Expected Maven <project> root')
    sections = [el for el in list(root) if local(el) == 'properties']
    if len(sections) != 1:
        raise PomError('Expected exactly one top-level <properties> section')
    values = {}
    for el in list(sections[0]):
        key = local(el)
        if key in values:
            raise PomError('Duplicate Maven property: '+key)
        values[key] = (el.text or '').strip()
    return values


def update(content):
    existing = properties_from_xml(content)  # fail before doing edits
    if all(existing.get(key) == expected for key, expected in BINDINGS.items()):
        return content  # already correct, even if Maven profiles have their own <properties>
    # BMC parent POMs have a plain (non-namespaced) <properties> element.
    # Preserve indentation/comments and avoid rewriting unrelated Maven XML.
    sections = list(re.finditer(r'<properties\s*>(?P<body>.*?)</properties\s*>', content, re.S))
    if not sections:
        raise PomError('Cannot locate literal <properties> block without rewriting the POM')
    candidates = []
    for match in sections:
        before, after = content[:match.start()], content[match.end():]
        body = match.group('body')
        for key, target in BINDINGS.items():
            matches = list(re.finditer(rf'<{key}\s*>.*?</{key}\s*>', body, re.S))
            if len(matches) > 1:
                raise PomError('Duplicate BMC property in text: '+key)
            if matches:
                body = re.sub(rf'<{key}\s*>.*?</{key}\s*>',
                              f'<{key}>{target}</{key}>', body, count=1, flags=re.S)
            else:
                # This is only a reference, never a real credential.
                body += f'\n    <{key}>{target}</{key}>'
        trial = before + match.group(0)[:match.group(0).find('>')+1] + body + '</properties>' + after
        try:
            vals = properties_from_xml(trial)
        except PomError:
            continue
        if all(vals.get(k) == v for k,v in BINDINGS.items()):
            candidates.append(trial)
    if len(candidates) != 1:
        raise PomError('Unable to uniquely update top-level Maven properties; refusing to write')
    return candidates[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify only; do not alter POM')
    parser.add_argument('pom', type=pathlib.Path)
    args = parser.parse_args()
    if not args.pom.is_file():
        raise PomError('Maven parent POM missing: '+str(args.pom))
    original = args.pom.read_text(encoding='utf-8')
    vals = properties_from_xml(original)
    if args.check:
        bad = [k for k,expected in BINDINGS.items() if vals.get(k) != expected]
        if bad:
            raise PomError('Maven auth bindings incorrect: '+', '.join(bad) + '. Run without --check to apply the Hotfix4 mapping.')
        print('[HS] Maven POM auth mapping verified: developerUserName=env.HELIX_USERNAME, developerPassword=env.HELIX_PASSWORD, webUrl=env.HELIX_URL')
        return
    updated = update(original)
    # Atomic write: do not leave a truncated POM on failure.
    if updated != original:
        new_path = args.pom.with_name(args.pom.name+'.yk-auth-tmp')
        try:
            new_path.write_text(updated, encoding='utf-8')
            new_path.chmod(args.pom.stat().st_mode)
            new_path.replace(args.pom)
        finally:
            new_path.unlink(missing_ok=True)
        print('[HS] Maven POM auth properties updated to environment-variable references (no credentials stored).')
    else:
        print('[HS] Maven POM auth properties already correct.')
    verify = properties_from_xml(args.pom.read_text(encoding='utf-8'))
    if any(verify.get(k) != v for k,v in BINDINGS.items()):
        raise PomError('Verification failed after Maven POM update')

if __name__ == '__main__':
    try:
        main()
    except (PomError, OSError, UnicodeError) as exc:
        print('[ERROR] '+str(exc), file=sys.stderr)
        sys.exit(1)
