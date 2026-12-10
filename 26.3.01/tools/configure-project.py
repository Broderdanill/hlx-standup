#!/usr/bin/env python3
import sys, re, pathlib, xml.etree.ElementTree as ET
p=pathlib.Path(sys.argv[1]); kind=sys.argv[2]; version=sys.argv[3]
def propfile(path):
 r=ET.parse(path).getroot(); return {e.tag.split('}')[-1]:(e.text or '').strip() for sec in r if sec.tag.split('}')[-1]=='properties' for e in sec}
expected='com.hlx.standup.lib' if kind=='library' else 'com.hlx.standup'
props=propfile(p/'pom.xml')
assert props.get('rx-sdk.bundleId')==expected, ('Wrong SDK bundle',props.get('rx-sdk.bundleId'))
assert props.get('rx-sdk.version')==sys.argv[4], 'Wrong SDK'
assert props.get('rx-sdk.bundleIsApplication')==str(kind=='app').lower(), 'Wrong bundle type'
if kind=='app':
 f=p/'bundle/pom.xml'; s=f.read_text(); dep='com.hlx.standup.lib;'+version
 matches=list(re.finditer(r'<rx-sdk.bundleDependencies\s*>(.*?)</rx-sdk.bundleDependencies\s*>',s,re.S))
 if len(matches)==1:
  m=matches[0]; vals=[v.strip() for v in m.group(1).split(',') if v.strip() and not v.strip().startswith('com.hlx.standup.lib;')]; vals.append(dep); s=s[:m.start(1)]+','.join(vals)+s[m.end(1):]
 elif len(matches)==0:
  # BMC default properties may reside in the parent; preserve that default.
  vals=props.get('rx-sdk.bundleDependencies','standardlib;${rx-sdk.version}'); vals=','.join([v for v in vals.split(',') if v and not v.startswith('com.hlx.standup.lib;')]+[dep])
  if len(re.findall(r'<properties\s*>',s))==1:s=s.replace('<properties>','<properties>\n    <rx-sdk.bundleDependencies>'+vals+'</rx-sdk.bundleDependencies>',1)
  elif not re.search(r'<properties\s*>',s):s=s.replace('</project>','  <properties><rx-sdk.bundleDependencies>'+vals+'</rx-sdk.bundleDependencies></properties>\n</project>')
  else:raise SystemExit('Ambiguous app POM properties')
 else:raise SystemExit('Ambiguous dependency properties')
 ET.fromstring(s); f.write_text(s)
 assert dep in propfile(f)['rx-sdk.bundleDependencies']
print('[HS] SDK POM identity OK:',expected)
