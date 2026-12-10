#!/usr/bin/env python3
import sys, re, pathlib, xml.etree.ElementTree as ET
p=pathlib.Path(sys.argv[1]); kind=sys.argv[2]; version=sys.argv[3]
def propfile(path):
 r=ET.parse(path).getroot(); return {e.tag.split('}')[-1]:(e.text or '').strip() for sec in r if sec.tag.split('}')[-1]=='properties' for e in sec}
expected='com.hlx.standup'
props=propfile(p/'pom.xml')
assert props.get('rx-sdk.bundleId')==expected, ('Wrong SDK bundle',props.get('rx-sdk.bundleId'))
assert props.get('rx-sdk.version')==sys.argv[4], 'Wrong SDK'
assert props.get('rx-sdk.bundleIsApplication')==str(kind=='app').lower(), 'Wrong bundle type'
if kind!='app': raise SystemExit('Only the smart application is supported')
# Fresh SDK application project: preserve SDK default dependencies, reject legacy library dependency.
for f in [p/'pom.xml',p/'bundle/pom.xml',p/'package/pom.xml']:
 s=f.read_text()
 if 'com.hlx.standup.lib' in s: raise SystemExit('Legacy library dependency in '+str(f))
print('[HS] SDK smart application identity OK:',expected)
