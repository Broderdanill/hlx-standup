#!/usr/bin/env python3
"""Configure the build-only AspectJ compiler for Java 17; preserve SDK weaving and runtime dependencies."""
import os, re, sys, tempfile
from pathlib import Path
from xml.dom import minidom, Node

PLUGIN='org.codehaus.mojo'
ARTIFACT='aspectj-maven-plugin'

def children(node, name):
    return [x for x in node.childNodes if x.nodeType==Node.ELEMENT_NODE and x.localName==name]
def one(node, name, create=False):
    matches=children(node,name)
    if len(matches)>1: raise ValueError(f'Duplicate {name}')
    if matches: return matches[0]
    if not create: return None
    qname=(node.prefix+':' if node.prefix else '')+name
    el=node.ownerDocument.createElementNS(node.namespaceURI,qname)
    node.appendChild(el)
    return el
def val(node,name):
    el=one(node,name)
    return ''.join(x.data for x in el.childNodes if x.nodeType in (Node.TEXT_NODE,Node.CDATA_SECTION_NODE)).strip() if el else ''
def setval(node,name,value):
    el=one(node,name,True)
    if val(node,name)==value: return
    for child in list(el.childNodes): el.removeChild(child)
    el.appendChild(node.ownerDocument.createTextNode(value))
def pin(container,version,compiler,add=False):
    plugins=one(container,'plugins',add)
    if plugins is None: return
    matches=[p for p in children(plugins,'plugin') if val(p,'artifactId')==ARTIFACT and val(p,'groupId')==PLUGIN]
    if len(matches)>1: raise ValueError('Duplicate AspectJ plugin')
    if not matches and not add: return
    if matches: p=matches[0]
    else:
        p=plugins.ownerDocument.createElementNS(plugins.namespaceURI,(plugins.prefix+':' if plugins.prefix else '')+'plugin')
        plugins.appendChild(p)
        setval(p,'groupId',PLUGIN); setval(p,'artifactId',ARTIFACT)
    setval(p,'version',version)
    # The SDK may inherit Java 10 compliance and aspectjtools 1.9.1.
    # Set explicit Java 17 at plugin and existing execution level; keep
    # aspectLibraries, phases, goals and all other weaving configuration.
    def java17(owner):
        config=one(owner,'configuration',True)
        for name in ('source','target','complianceLevel'):
            setval(config,name,'17')
    java17(p)
    executions=one(p,'executions')
    if executions:
        for execution in children(executions,'execution'):
            java17(execution)
    if compiler:
        deps=one(p,'dependencies',True)
        matches=[d for d in children(deps,'dependency') if val(d,'groupId')=='org.aspectj' and val(d,'artifactId')=='aspectjtools']
        if len(matches)>1: raise ValueError('Duplicate aspectjtools dependency')
        if matches: dep=matches[0]
        else:
            dep=deps.ownerDocument.createElementNS(deps.namespaceURI,(deps.prefix+':' if deps.prefix else '')+'dependency'); deps.appendChild(dep)
            setval(dep,'groupId','org.aspectj');setval(dep,'artifactId','aspectjtools')
        setval(dep,'version',compiler)

def main():
    path=Path(sys.argv[1])/'bundle'/'pom.xml'
    version=os.getenv('HS_ASPECTJ_PLUGIN_VERSION') or '1.16.1'
    compiler=os.getenv('HS_ASPECTJ_TOOLS_VERSION') or '1.9.22.1'
    if tuple(map(int,compiler.split('.'))) < (1,9,8): raise ValueError('aspectjtools must support Java 17 (>= 1.9.8)')
    for v in [version,compiler]:
        if not re.fullmatch(r'\d+\.\d+\.\d+(?:\.\d+)?',v): raise ValueError('Invalid AspectJ version')
    doc=minidom.parse(str(path)); original=doc.toxml(); root=doc.documentElement
    if root.localName!='project' or val(root,'packaging') not in ('','bundle'): raise ValueError('Expected generated bundle POM')
    build=one(root,'build',True)
    pin(build,version,compiler,True)
    management=one(build,'pluginManagement')
    if management: pin(management,version,compiler)
    profiles=one(root,'profiles')
    if profiles:
        for profile in children(profiles,'profile'):
            pb=one(profile,'build')
            if pb:
                pin(pb,version,compiler)
                pm=one(pb,'pluginManagement')
                if pm: pin(pm,version,compiler)
    updated=doc.toxml()
    if updated!=original:
        backup=path.with_name('pom.xml.hs-before-aspectj')
        if not backup.exists():
            with backup.open('xb') as f: f.write(path.read_bytes())
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            tmp=Path(f.name); f.write(doc.toxml(encoding='UTF-8'))
        try:
            minidom.parse(str(tmp)); tmp.chmod(path.stat().st_mode & 0o777); tmp.replace(path)
        finally: tmp.unlink(missing_ok=True)
    print(f'[HS] AspectJ plugin={version}; aspectjtools={compiler}; source/target/compliance=17; SDK weaving preserved: {path}')
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,IndexError) as e: sys.exit('[HS ERROR] '+str(e))
