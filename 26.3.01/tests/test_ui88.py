#!/usr/bin/env python3
"""Chromium fixtures use production CSS and mirror current template; no Angular/Helix runtime."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re,shutil,sys
r=Path(__file__).resolve().parents[1]
rt=r/'app/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host(.hs-viewport-owned)','.fixture-host.hs-viewport-owned').replace(':host','.fixture-host')
source=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
assert 'role="tablist"' in source and source.count('role="tab"')==2
assert 'homeTab===\'own\'' in source and 'homeTab===\'catalog\'' in source
assert 'popup===\'personal\'' in source and 'popup===\'about\'' in source
assert '[attr.inert]="popup ?' in source and 'trapPopupFocus' in source
assert 'tab===\'personal\'' not in source and 'tab===\'about\'' not in source
assert "{{tr('Skapa team','Create team')}} <span class=\"hs-plus\"" in source
body=re.search(r'private fitViewport=\(\)=>\{(.*)\};',ts).group(1)
script='function(){'+body+'}'
nav='<div class="hs-page-nav"><span class="hs-brand">Helix Standup</span><span class="hs-nav-spacer"></span><button class="quiet hs-profile-button"><span class="avatar">DY</span><span>Min profil</span></button><button class="quiet">Om applikationen</button><button class="quiet hs-theme-button">☾</button></div>'
def card(name,own):
 return f'<article class="hs-panel hs-team-card"><div class="hs-team-card-head"><span class="context-icon">{name[:2]}</span><div class="hs-home-title"><strong>{name}</strong><small>5 medlemmar</small></div>'+('' if own else '<button>Ansök om medlemskap</button>')+'</div><div class="hs-team-card-profile"><span class="hs-home-title">Morgonstandup</span>'+('<button class="quiet hs-settings-button">⚙</button><button class="primary">Starta ›</button>' if own else '')+'</div></article>'
def home(catalog):
 return '<section class="hs-home"><div class="section-head"><div><h1>Standups</h1></div><button class="primary">Skapa team <span class="hs-plus">+</span></button></div><div class="hs-home-tabs" role="tablist"><button role="tab" aria-selected="'+str(not catalog).lower()+'">Mina standups</button><button role="tab" aria-selected="'+str(catalog).lower()+'">Hitta andra standups</button></div><div class="hs-home-tab-panel '+('hs-catalog' if catalog else '')+'" role="tabpanel"><input type="search" placeholder="Sök standup…"><div class="hs-home-list">'+''.join(card(n,not catalog) for n in (['Team Atlas','Team Nova','Team Orion'] if catalog else ['Utrustning &amp; Ärendesystem','Team Flux']))+'</div></div></section>'
profile='<section class="hs-modal hs-personal" role="dialog" tabindex="-1" aria-modal="true"><button class="quiet hs-popup-close">×</button><h1>Min profil</h1><p class="muted">Din profilbild används i alla dina standups.</p><div class="hs-personal-identity"><span class="avatar hs-personal-preview">DY</span><div><h2>Daniel Yrell</h2><small>dice</small></div></div><div class="hs-actions"><label class="hs-upload hs-personal-upload">Välj profilbild<input type="file"></label></div><p class="muted">JPEG, PNG, WebP · max 5 MB · 96 × 96 px</p><div class="hs-actions"><button class="primary" disabled>Spara profilbild</button><button>Stäng</button></div></section>'
about='<section class="hs-modal hs-about" role="dialog" tabindex="-1" aria-modal="true"><button class="quiet hs-popup-close">×</button><span class="hs-about-mark">HS</span><h1>Helix Standup</h1><p class="muted">Version 0.8.9</p><p>En egenutvecklad applikation i BMC Helix Innovation Studio för att effektivisera standupmöten.</p><p>Planera dagens deltagare, följ talarordningen och samla hjälpbehov på ett gemensamt ställe.</p><small>SDK 26.2.01 · 26.3.01</small></section>'
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(exist_ok=True,parents=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780),(320,580)]:
  for dark in [False,True]:
   for kind in ['mine','catalog','profile','about','visible-header']:
    modal=kind in ['profile','about'];header=kind=='visible-header';catalog=kind=='catalog'
    p=b.new_page(viewport={'width':w,'height':h});p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0}}.shell{{height:100vh;overflow-y:auto;overflow-x:hidden}}.outer{{padding:68px 14px 0;box-sizing:border-box}}.native-header{{height:64px;background:#d1d5db}}{css}</style><div class="shell">'+('<div class="native-header">Helix header</div>' if header else '')+f'<div class="outer" style="padding-top:{4 if header else 68}px"><div class="fixture-host"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content" {"inert" if modal else ""}>{nav}<div class="hs-page-body">{home(catalog)}<div style="height:620px"></div></div></div>'+('<div class="hs-modal-backdrop hs-popup-backdrop">'+(profile if kind=='profile' else about)+'</div>' if modal else '')+'</section></div></div></div></html>');
    p.evaluate('([code,dark])=>{const el=document.querySelector(".fixture-host");const f=eval("("+code+")");f.call({hsHostRef:{nativeElement:el},dead:false,themeColor:()=>null,cfg:{fullPage:"true"},dark});}',[script,dark]);
    rect=p.locator('.hs-page-nav').bounding_box();assert rect['y']<=10 if not header else rect['y']>=64,(kind,w,dark,rect)
    assert p.locator('.shell').evaluate('el=>el.scrollWidth <= el.clientWidth+1'),(kind,w,dark)
    assert p.locator('[role=tab][aria-selected=true]').count()==1
    assert p.locator('[role=tabpanel]').count()==1
    if not modal and not header:
     p.locator('.hs-page-body').evaluate('el=>el.scrollTop=300');p.wait_for_timeout(30);assert p.locator('.hs-page-nav').bounding_box()==rect
     p.evaluate('([code,dark])=>{const el=document.querySelector(".fixture-host");const f=eval("("+code+")");f.call({hsHostRef:{nativeElement:el},dead:false,themeColor:()=>null,cfg:{fullPage:"true"},dark});}',[script,dark]);assert p.locator('.hs-page-nav').bounding_box()==rect;assert p.locator('.fixture-host').evaluate('el=>el.style.getPropertyValue("--hs-bleed-top")')=='68px'
     p.locator('.hs-page-body').evaluate('el=>el.scrollTop=0')
    if modal:
     box=p.get_by_role('dialog').bounding_box();assert box['x']>=0 and box['x']+box['width']<=w+1 and box['y']>=0 and box['y']+box['height']<=h+1,(kind,w,dark,box)
     assert p.locator('.hs-page-content').evaluate('el=>el.inert')
    if out and w==1170 and not dark and kind!='visible-header':p.screenshot(path=str(out/f'{kind}-088.png'))
    print('PASS 0.8.8',kind,w,'dark' if dark else 'light');p.close()
 b.close()
