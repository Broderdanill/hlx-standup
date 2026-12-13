from pathlib import Path
from playwright.sync_api import sync_playwright
import re, shutil,sys
r=Path(__file__).resolve().parents[1];rt=r/'app/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host','.fixture-host');source=(rt/'hlx-standup.component.html').read_text();home=source[source.index('<section class="hs-home hs-panel"'):source.index('<section class="hs-start')];nav=source[source.index('<div class="hs-page-nav">'):source.index('<div class="hs-page-body">')]
assert nav.index('hs-theme-button')<nav.index('hs-create-action');assert 'hs-create-action' not in home;assert 'Mina team' in home and 'Sök team' in home;assert 'catalogGroups;trackBy:trackGroup' in home and 'catalogMember(choice)' in home;assert 'teamDescription(' not in home[home.index('<div class="hs-catalog hs-home-tab-panel"'):] and 'teamMemberCount(' not in home[home.index('<div class="hs-catalog hs-home-tab-panel"'):]
team=re.search(r'<span class="context-icon hs-team-symbol">(.*?)</span>',home).group(1);stat,gear=re.findall(r'<svg class="hs-settings-icon".*?</svg>',home)[:2]
navhtml='<div class="hs-page-nav"><span class="hs-brand">Helix Standup</span><span class="hs-nav-spacer"></span><button class="quiet hs-profile-button"><span class="avatar">DY</span><span>Min profil</span></button><button class="quiet hs-info-button">ⓘ</button><button class="quiet hs-theme-button">☾</button><button class="primary hs-create-action">Skapa team <span class="hs-plus">+</span></button></div>'
def card(name,desc,count,catalog):
 return f'<article class="hs-panel hs-standup-row"><span class="context-icon hs-team-symbol">{team}</span><div class="hs-home-title"><strong>{name}</strong><span class="hs-team-description">{desc}</span><span class="hs-team-count">{team} Teammedlemmar {count}</span></div><div class="hs-standup-actions"><button class="quiet hs-statistics-button" aria-label="Statistik">{stat}</button><button class="quiet hs-settings-button" aria-label="Inställningar">{gear}</button>'+('<button class="primary">Ansök om medlemskap</button>' if catalog else '<button class="primary hs-start-action">Starta <span class="hs-chevron">›</span></button>')+'</div></article>'
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780),(320,580)]:
  for dark in [False,True]:
   p=b.new_page(viewport={'width':w,'height':h})
   for catalog in [False,True]:
    p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0;height:100%}} .fixture-host{{display:block;height:100%;background:#f7f6f7}}{css}</style><div class="fixture-host hs-viewport-owned" style="--hs-viewport-height:{h}px"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content">{navhtml}<div class="hs-page-body"><section class="hs-home"><div class="hs-overview-toolbar"><div class="hs-home-tabs"><button aria-selected="{str(not catalog).lower()}">Mina team</button><button aria-selected="{str(catalog).lower()}">Sök team</button></div></div><div class="hs-home-tab-panel {"hs-catalog" if catalog else ""}">'+('<input type="search" placeholder="Sök">' if catalog else '')+card('Utrustning &amp; Ärendesystem','Vi bygger interna stödsystem',14,catalog)+card('Helix','Utveckling och förvaltning',7,catalog)+'</div></section></div></div></section></div></html>')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,dark,catalog)
    for loc in p.locator('.hs-standup-actions').all():
     assert loc.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
     box=loc.bounding_box();assert box['x']>=0 and box['x']+box['width']<=w+1,(w,dark,catalog,box)
    if w==1170:
     for row in p.locator('.hs-standup-row').all():
      boxes=[row.locator(k).bounding_box() for k in ['.context-icon','.hs-home-title','.hs-standup-actions']];centers=[x['y']+x['height']/2 for x in boxes];assert max(centers)-min(centers)<2,(w,centers)
    if catalog:
     field=p.get_by_role('searchbox');field.focus();assert field.evaluate('el=>getComputedStyle(el).outlineOffset')=='-2px';assert field.evaluate('el=>getComputedStyle(el).outlineStyle')=='solid';field.blur()
    gearbtn=p.get_by_role('button',name='Inställningar').first;gearbtn.hover();assert gearbtn.evaluate('el=>getComputedStyle(el).boxShadow')=='none';assert gearbtn.evaluate('el=>getComputedStyle(el).backgroundImage')=='none';p.mouse.move(0,0)
    if out and w==1170 and not dark:p.screenshot(path=str(out/('search.png' if catalog else 'home.png')))
    print('PASS 0.10.2 cards, toolbar, hover, focus and responsiveness',w,dark,catalog)
   p.close()
 b.close()
