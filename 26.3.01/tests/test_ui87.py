#!/usr/bin/env python3
"""Static Chromium fixtures for 0.8.7. Angular and SDK not executed."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil,sys
r=Path(__file__).resolve().parents[1]
rt=r/'library/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host','.fixture-host')
source=(rt/'hlx-standup.component.html').read_text()
assert 'homeGroups;trackBy:trackGroup' in source and 'catalogGroups;trackBy:trackGroup' in source
assert 'statsTeams' in source and 'statsPeople' not in source
assert 'Dagens frågor' not in source and 'Standup-tiden är stoppad' not in source
assert 'role="alertdialog"' in source and 'globalThis.confirm' not in (rt/'hlx-standup.component.ts').read_text()
assert '(click)="takeOver()"' in source and 'meeting.leader}}' not in source
nav='<div class="hs-page-nav"><span class="hs-brand">Helix Standup</span><span class="hs-nav-spacer"></span><button class="quiet hs-profile-button"><span class="avatar">DY</span><span>Min profil</span></button><button class="quiet">Om applikationen</button><button class="quiet hs-theme-button">☾</button></div>'
def card(team,profiles,own=True,pending=False):
 return '<article class="hs-panel hs-team-card"><div class="hs-team-card-head"><span class="context-icon">'+team[:2].upper()+'</span><div class="hs-home-title"><strong>'+team+'</strong><small>'+('5 medlemmar' if own else f'{len(profiles)} standup')+'</small>'+('<span class="hs-request-count">1 väntande ansökningar</span>' if pending else '')+'</div>'+('' if own else '<button>Ansök om medlemskap</button>')+'</div>'+''.join('<div class="hs-team-card-profile"><span class="hs-home-title">'+n+'</span>'+('<button class="quiet hs-settings-button">⚙</button><button class="primary">Starta <span class="hs-chevron">›</span></button>' if own else '')+'</div>' for n in profiles)+'</article>'
home='<section class="hs-home"><div class="section-head"><div><h1>Mina standups</h1><p class="muted">Välj en standup för att starta eller hantera möten.</p></div><button class="primary">+ Skapa team</button></div><input type="search" placeholder="Sök standup…"><div class="hs-home-list">'+card('Team Atlas',['Morgonstandup','Sprintstandup'],pending=True)+card('Utrustning &amp; Ärendesystem',['Morgonstandup'])+'</div><div class="hs-catalog"><h2>Hitta andra standups</h2><input placeholder="Sök team eller standup…">'+card('Team Orion',['Daglig standup'],False)+card('Team Nova',['Morgonstandup'],False)+'</div></section>'
admin='<section class="hs-admin"><div class="section-head"><h1>Statistik &amp; Analys</h1><button>Redigera texter</button></div><p class="muted">Helix Standup</p><div class="hs-actions"><button>7 dagar</button><button class="primary">30 dagar</button><button>90 dagar</button><button>Totalt</button></div><div class="hs-kpis">'+''.join(f'<div class="hs-panel"><small>{n}</small><h2>{v}</h2></div>' for n,v in [('Totalt antal standups','48'),('Genomsnittlig mötestid','11m 34s'),('Genomsnittliga deltagare','6,4'),('Hjälpbehov','14')])+'</div><div class="hs-stat-grid hs-admin-graphs">'+''.join('<div class="hs-panel"><h3>'+title+'</h3>'+''.join(f'<div class="hs-bar-row"><span>{team}<strong>{value}</strong></span><div class="hs-bar {kind}"><i style="width:{100*value/max(values)}%"></i></div></div>' for team,value in zip(['Team Atlas','Team Orion','Team Nova','Utrustning &amp; Ärendesystem'],values))+'</div>' for title,kind,values in [('Antal standups per team','',[18,14,9,7]),('Hjälpbehov per team','hs-help-bar',[6,3,4,1])])+'</div><div class="hs-panel hs-admin-table"><h3>Teamöversikt</h3><table><thead><tr><th>Team</th><th>Möten</th><th>Genomsnittlig mötestid</th><th>Genomsnittliga deltagare</th></tr></thead><tbody>'+''.join(f'<tr><td>{team}</td><td>{v}</td><td>{10+i}m 15s</td><td>{6+i}.0</td></tr>' for i,(team,v) in enumerate(zip(['Team Atlas','Team Orion','Team Nova','Utrustning &amp; Ärendesystem'],[18,14,9,7])))+'</tbody></table></div></section>'
modal='<div class="hs-modal-backdrop"><section class="hs-modal" role="alertdialog" aria-modal="true"><h2>Ta bort team</h2><p>Team Atlas · Teamet och dess standups försvinner ur appen. Historiken behålls i databasen.</p><div class="hs-actions"><button>Avbryt</button><button class="primary">Bekräfta</button></div></section></div>'
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(exist_ok=True,parents=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w in [1170,390,320]:
  for dark in [False,True]:
   for name,body in [('home',home),('admin',admin),('modal',home+modal)]:
    p=b.new_page(viewport={'width':w,'height':800});p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0}}.scroll-shell{{height:100vh;overflow-y:auto;overflow-x:hidden}}{css}</style><div class="scroll-shell"><div class="fixture-host"><section class="hs {"hs-dark" if dark else ""}">{nav}{body}<div style="height:420px"></div></section></div></div></html>');
    assert p.locator('.hs').evaluate('el=>getComputedStyle(el).fontFamily').startswith('"Open Sans"'),name
    assert p.locator('.hs').evaluate('el=>getComputedStyle(el).fontSize')=='15px'
    assert p.locator('.hs-page-nav').evaluate('el=>getComputedStyle(el).position')=='sticky'
    assert p.locator('.scroll-shell').evaluate('el=>el.scrollWidth <= el.clientWidth+1'),(name,dark,w)
    if name!='modal':
     assert p.locator('h1').is_visible()
     p.locator('.scroll-shell').evaluate('el=>el.scrollTop=260');p.wait_for_timeout(50)
     assert abs(p.locator('.hs-page-nav').bounding_box()['y'])<=1,(name,w,dark,p.locator('.hs-page-nav').bounding_box())
     p.locator('.scroll-shell').evaluate('el=>el.scrollTop=0')
    if name=='home':
     assert p.locator('.hs-home-list .hs-team-card').count()==2
     assert p.locator('.hs-home-list .hs-team-card').first.locator('.hs-team-card-profile').count()==2
     assert p.locator('.hs-catalog .hs-team-card button.primary').count()==0
     assert p.locator('.hs-home-list .primary').first.bounding_box()['height']>=42
    if name=='admin':assert p.locator('.hs-admin-graphs .hs-bar').count()==8
    if name=='modal':assert p.get_by_role('alertdialog').is_visible()
    if out and w==1170 and not dark and name in ('home','admin'):p.screenshot(path=str(out/f'{name}-087.png'))
    print('PASS 0.8.7',name,w,'dark' if dark else 'light');p.close()
 b.close()
