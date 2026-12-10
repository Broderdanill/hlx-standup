#!/usr/bin/env python3
"""Pin the SDK 26.2.01 Yarn workspace to the Node 20 compatible jest-dom."""
import json, sys, shutil, tempfile
from pathlib import Path
NAME='@testing-library/jest-dom'
VERSION='6.9.1'

def read(path):
    data=json.loads(path.read_text())
    if not isinstance(data,dict): raise ValueError(f'Expected JSON object: {path}')
    return data

def main():
    project=Path(sys.argv[1]).resolve()
    kind=sys.argv[2]
    web=project/'bundle/src/main/webapp'
    manifest=web/'package.json'
    if not manifest.is_file():
        if kind=='app':
            print('[HS] No application frontend manifest; no Jest pin required'); return
        raise ValueError(f'Expected SDK workspace manifest not found: {manifest}')
    root=read(manifest)
    workspaces=root.get('workspaces',[])
    if isinstance(workspaces,dict): workspaces=workspaces.get('packages',[])
    if not isinstance(workspaces,list) or not all(isinstance(x,str) for x in workspaces):
        raise ValueError('Unsupported Yarn workspace configuration')
    paths={manifest}
    for pattern in workspaces:
        if pattern.startswith('!'): continue
        if Path(pattern).is_absolute() or '..' in Path(pattern).parts: raise ValueError('Unexpected workspace path')
        for folder in web.glob(pattern):
            p=folder/'package.json'
            if p.is_file() and p.resolve().is_relative_to(web.resolve()) and not {'node_modules','.git','target','dist'}.intersection(p.relative_to(web).parts):
                paths.add(p)
    changes=[]
    for p in sorted(paths):
        data=root if p==manifest else read(p)
        before=json.dumps(data)
        for section in ('dependencies','devDependencies','optionalDependencies'):
            deps=data.get(section,{})
            if NAME in deps: deps[NAME]=VERSION
        if p==manifest:
            resolutions=data.setdefault('resolutions',{})
            if not isinstance(resolutions,dict): raise ValueError('Invalid Yarn resolutions')
            for key in list(resolutions):
                if key==NAME or key.endswith('/'+NAME): resolutions[key]=VERSION
            resolutions[NAME]=VERSION
        if json.dumps(data)!=before: changes.append((p,json.dumps(data,ensure_ascii=False,indent=2)+'\n'))
    for p,data in changes:
        backup=p.with_name(p.name+'.hs-before-jest-dom')
        if not backup.exists(): shutil.copy2(p,backup)
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
            tmp=Path(f.name); f.write(data.encode())
        try:
            tmp.chmod(p.stat().st_mode & 0o777); tmp.replace(p)
        finally: tmp.unlink(missing_ok=True)
    print(f'[HS] Yarn resolution pinned: {NAME}={VERSION} (SDK 26.2.01; {len(changes)} manifests updated)')
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,IndexError,TypeError) as exc: sys.exit(f'[HS ERROR] {exc}')
