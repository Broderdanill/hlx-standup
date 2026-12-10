#!/usr/bin/env python3
"""Chromium fixtures exercise the production geometry function and styles; no Helix runtime."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re,shutil
r=Path(__file__).resolve().parents[1];rt=r/'library/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host(.hs-viewport-owned)','.fixture-host.hs-viewport-owned').replace(':host','.fixture-host');source=(rt/'hlx-standup.component.html').read_text();ts=(rt/'hlx-standup.component.ts').read_text()
assert 'class="hs-page-body"' in source and 'class="quiet hs-info-button"' in source and '(click)="openAbout()" [attr.aria-label]' in source
fit='function(){'+re.search(r'private fitViewport=\(\)=>\{(.*)\};',ts).group(1)+'}'
reset=re.search(r'private resetPageScroll\(\)\{(.*)\}\n',ts).group(1).replace('querySelector<HTMLElement>','querySelector')
# Actual template structure: nav sibling of body, popup sibling of page-content.
nav='<div class="hs-page-nav"><span class="hs-brand">Helix Standup</span><span class="hs-nav-spacer"></span><button class="quiet hs-profile-button"><span class="avatar">DY</span><span>Min profil</span></button><button class="quiet hs-info-button" title="Om applikationen" aria-label="Om applikationen"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg></button><button class="quiet hs-theme-button">☾</button></div>'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780),(320,580)]:
  for dark in [False,True]:
   for header in [False,True]:
    p=b.new_page(viewport={'width':w,'height':h});p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0}}.shell{{height:100vh;overflow-y:auto;overflow-x:hidden}}.outer{{padding:{4 if header else 68}px 14px 14px;box-sizing:border-box}}.native-header{{height:64px;background:#d1d5db}}{css}</style><div class="shell">'+('<div class="native-header">Helix header</div>' if header else '')+f'<div class="outer"><div class="fixture-host"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content">{nav}<div class="hs-page-body"><section class="hs-settings"><h1>Inställningar</h1><div style="height:1200px"></div></section></div></div></section></div></div></div></html>')
    def run(full=True):
     p.evaluate('([code,dark,full])=>{const el=document.querySelector(".fixture-host");const f=eval("("+code+")");f.call({hsHostRef:{nativeElement:el},dead:false,cfg:{fullPage:String(full)},dark});}',[fit,dark,full]);p.wait_for_timeout(20)
    run();host=p.locator('.fixture-host');assert host.evaluate('el=>el.classList.contains("hs-viewport-owned")');navbox=p.locator('.hs-page-nav').bounding_box();body=p.locator('.hs-page-body');assert navbox['y']<=10 if not header else navbox['y']>=64,(w,dark,header,navbox)
    assert p.locator('.shell').evaluate('el=>el.scrollHeight<=el.clientHeight+1'),(w,dark,header,p.locator('.shell').evaluate('el=>[el.scrollHeight,el.clientHeight]'))
    assert body.evaluate('el=>el.scrollHeight>el.clientHeight');assert body.bounding_box()['y']>=navbox['y']+navbox['height']
    body.evaluate('el=>el.scrollTop=500');assert body.evaluate('el=>el.scrollTop')>0;assert p.locator('.hs-page-nav').bounding_box()==navbox
    run();assert p.locator('.hs-page-nav').bounding_box()==navbox;assert body.evaluate('el=>el.scrollTop')>0
    # Navigate from long settings to shorter statistics; call production reset routine.
    body.evaluate('(el,markup)=>el.innerHTML=markup','<section class="hs-admin hs-team-statistics"><h1>Statistik &amp; Analys</h1><div style="height:1000px"></div></section>')
    p.evaluate('code=>{const f=eval("(function(){"+code+"})");f.call({hsHostRef:{nativeElement:document.querySelector(".fixture-host")},dead:false,pageScrollFrame:0});}',reset);p.wait_for_timeout(40)
    assert body.evaluate('el=>el.scrollTop')==0;title=p.get_by_role('heading',name='Statistik & Analys').bounding_box();assert title['y']>=navbox['y']+navbox['height']
    assert p.locator('.shell').evaluate('el=>el.scrollTop')==0
    assert p.locator('.shell').evaluate('el=>el.scrollWidth<=el.clientWidth+1');assert p.get_by_role('button',name='Om applikationen').bounding_box()['width']>=40
    run(False);assert not host.evaluate('el=>el.classList.contains("hs-viewport-owned")');assert host.bounding_box()['x']>=14
    print('PASS 0.10.1 scroll isolation, nav visibility, route reset, resize and embedded opt-out',w,dark,header);p.close()
 b.close()
