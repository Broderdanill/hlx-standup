#!/usr/bin/env python3
"""Chromium fixtures mirroring new home and team-statistics markup with production CSS (not Angular render)."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil,sys,re
r=Path(__file__).resolve().parents[1];rt=r/'app/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host','.fixture-host');source=(rt/'hlx-standup.component.html').read_text()
home=source[source.index('<section class="hs-home hs-panel"'):source.index('<section class="hs-start')]
assert 'homeProfiles;trackBy:trackKey' in home and 'otherProfiles;trackBy:trackKey' in home and home.count('type="search"')==1
assert "tr('Mina team','My teams')" in home and "tr('Sök','Search')" in home and 'hs-overview-toolbar' in home
assert 'moveStep(m.id' not in source and 'hs-team-statistics' in source
assert 'overviewRunning(p)' in home and 'openTeamStatistics(p)' in home
nav='<div class="hs-page-nav"><span class="hs-brand">Helix Standup</span><span class="hs-nav-spacer"></span><button class="quiet">Min profil</button><button class="quiet">Om applikationen</button><button class="quiet">☾</button></div>'
stat='<svg class="hs-settings-icon" viewBox="0 0 24 24"><path d="M4 3v17h17M8 16v-5m5 5V7m5 9V4"/></svg>'
gear=re.findall(r'<svg class="hs-settings-icon".*?</svg>',home)[1]
def row(name,catalog=False,active=False):
 return '<article class="hs-panel hs-standup-row"><span class="context-icon">TA</span><div class="hs-home-title"><strong>'+name+'</strong></div><div class="hs-standup-actions"><button class="quiet hs-statistics-button">'+stat+'</button><button class="quiet hs-settings-button">'+gear+'</button>'+('<button class="primary">Ansök om medlemskap</button>' if catalog else '<button class="primary hs-start-action'+(' hs-running' if active else '')+'">'+('Pågående' if active else 'Starta')+' ›</button>')+'</div></article>'
def overview(catalog=False):
 return nav+'<section class="hs-home"><div class="hs-overview-toolbar"><div class="hs-home-tabs" role="tablist"><button aria-selected="'+str(not catalog).lower()+'">Mina</button><button aria-selected="'+str(catalog).lower()+'">Sök</button></div><button class="primary hs-create-action">Skapa team <span class="hs-plus">+</span></button></div><div class="hs-home-tab-panel '+('hs-catalog' if catalog else '')+'">'+('<input type="search" placeholder="Sök">' if catalog else '')+row('Utrustning & Ärendesystem',catalog,True)+row('Team Atlas · Morgonstandup',catalog)+row('Team Atlas · Sprintavstämning',catalog)+'</div></section>'
def stats():
 kpis=''.join('<div class="hs-panel"><small>'+label+'</small><h2>'+val+'</h2><small>Per standup</small></div>' for label,val in [('Totalt antal standups','22'),('Genomsnittlig mötestid','13m 9s'),('Genomsnittliga deltagare','11'),('Hjälpbehov i snitt','0.4')]);bars=''.join('<div class="hs-bar-row"><span>'+name+'<strong>'+str(n)+' av 22 ('+str(round(n/22*100))+'%)</strong></span><div class="hs-bar"><i style="width:'+str(n/22*100)+'%"></i></div></div>' for name,n in [('Anders',22),('Erik',20),('Daniel',16),('Annette',12)]);help=''.join('<div class="hs-team-help-row"><span class="hs-stat-rank">'+str(i+1)+'</span><span>'+name+'</span><strong>'+str(n)+' gånger</strong></div>' for i,(name,n) in enumerate([('Anders',3),('Daniel',2),('Annette',2)]));return '<div class="hs-page-nav"><button class="quiet">‹ Tillbaka till översikt</button><span class="hs-nav-spacer"></span><button class="quiet">☾</button></div><section class="hs-admin hs-team-statistics"><div class="section-head"><div><h1>Statistik & Analys</h1><p class="muted">Team Atlas</p></div></div><div class="hs-actions"><button class="primary">Alltid</button><button>Senaste 12 månaderna</button><button>Senaste 3 månaderna</button><button>Senaste månaden</button><button class="quiet">Hämta statistik</button></div><div class="hs-kpis">'+kpis+'</div><div class="hs-stat-grid hs-admin-graphs"><div class="hs-panel"><h3>Deltagande per medlem</h3><p class="muted">Hur ofta varje medlem deltar i standups</p>'+bars+'</div><div class="hs-panel"><h3>Hjälpbehov per medlem</h3><p class="muted">Topp 5 medlemmar som behöver mest hjälp</p>'+help+'</div></div></section>'
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780),(320,580)]:
  for dark in [False,True]:
   p=b.new_page(viewport={'width':w,'height':h})
   for name,markup in [('mine',overview()),('catalog',overview(True)),('stats',stats())]:
    p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0}}{css}</style><div class="fixture-host"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content">{markup}</div></section></div></html>')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,dark,name)
    if name!='stats':
     assert p.locator('.hs-standup-row').count()==3
     assert p.locator('input[type=search]').count()==(1 if name=='catalog' else 0)
     for a in p.locator('.hs-standup-actions').all():
      box=a.bounding_box();assert box['x']>=0 and box['x']+box['width']<=w+1,(w,dark,name,box)
     if w==1170:
      for row_ in p.locator('.hs-standup-row').all():
       boxes=[row_.locator(k).bounding_box() for k in ['.context-icon','.hs-home-title','.hs-standup-actions']];centers=[x['y']+x['height']/2 for x in boxes];assert max(centers)-min(centers)<2,(name,centers)
    else:assert p.locator('.hs-kpis .hs-panel').count()==4
    if out and w==1170 and not dark:p.screenshot(path=str(out/(name+'.png')),full_page=True)
    print('PASS 0.9.0',name,w,dark)
   p.close()
 b.close()
