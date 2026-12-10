from pathlib import Path
from playwright.sync_api import sync_playwright
import re, shutil,sys
r=Path(__file__).resolve().parents[1];rt=r/'app/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host(.hs-viewport-owned)','.fixture-host.hs-viewport-owned').replace(':host','.fixture-host');source=(rt/'hlx-standup.component.html').read_text()
nav=source[source.index('<div class="hs-page-nav"'):source.index('<div class="hs-page-body">')];home=source[source.index('<section class="hs-home hs-panel"'):source.index('<section class="hs-start')]
assert nav.index('hs-more-button')<nav.index('hs-create-action');assert nav.index('hs-more-menu')<nav.index('hs-profile-button');assert "menuAction('personal')" in nav and "menuAction('about')" in nav and "menuAction('theme')" in nav
assert all(f'[style.--hs-custom-{k}]' in source for k in ('primary','primary-text','primary-hover','page','surface','text','muted','border','soft','focus'))
team=re.search(r'<span class="context-icon hs-team-symbol">(.*?)</span>',home).group(1);team=re.sub(r'<img[^>]*>','',team);team=team.replace(' *ngIf="!teamAvatar(p)"','');stat,gear=re.findall(r'<svg[^>]*class="hs-settings-icon"[^>]*>.*?</svg>',home)[:2];assert stat!=gear and '<circle' in gear
more='<span class="avatar hs-menu-avatar">DY</span><span class="hs-menu-caret" aria-hidden="true">▾</span>'
info=re.search(r'<button[^>]+class="quiet hs-info-button".*?(<svg.*?</svg>)<span>',nav).group(1)
moon=re.search(r'<svg \*ngIf="!dark".*?</svg>',nav).group(0).replace(' *ngIf="!dark"','')
menu=f'<div class="hs-more"><button class="quiet hs-more-button hs-more-avatar" aria-label="Fler alternativ" aria-expanded="false">{more}</button><div class="hs-more-menu" role="group" style="display:none"><button class="quiet hs-profile-button"><span class="avatar">DY</span><span>Min profil</span></button><button class="quiet hs-info-button">{info}<span>Om applikationen</span></button><button class="quiet hs-theme-button">{moon}<span>Mörkt läge</span></button></div></div>'
navhtml='<div class="hs-page-nav hs-home-nav"><div class="hs-brand-block"><span class="hs-brand">Helix Standup</span><small class="hs-brand-subtitle">Planera team, starta möten och följ upp standups.</small></div><span class="hs-nav-spacer"></span>'+menu+'<button class="primary hs-create-action">Skapa team <svg class="hs-plus" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></button></div>'
def card(name,desc,count,catalog,running=False):
 return f'<article class="hs-panel hs-standup-row"><span class="context-icon hs-team-symbol">{team}</span><div class="hs-home-title"><strong>{name}</strong><span class="hs-team-description">{desc}</span><span class="hs-team-count">{team} Teammedlemmar {count}</span></div><div class="hs-standup-actions"><button class="quiet hs-statistics-button" aria-label="Statistik">{stat}</button><button class="quiet hs-settings-button" aria-label="Inställningar">{gear}</button>'+('<button class="primary">Ansök om medlemskap</button>' if catalog else f'<button class="primary hs-start-action {"hs-running" if running else ""}">{"Pågående" if running else "Starta"} <svg aria-hidden="true" class="hs-chevron" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" viewBox="0 0 24 24"><path d="m9 18 6-6-6-6"></path></svg></button>')+'</div></article>'
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780),(320,580)]:
  for dark in [False,True]:
   p=b.new_page(viewport={'width':w,'height':h})
   for catalog in [False,True]:
    p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0;height:100%}} .fixture-host{{display:block;height:100%;background:{"#121212" if dark else "#f9f7f6"}}}{css}</style><div class="fixture-host hs-viewport-owned" style="--hs-viewport-height:{h}px"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content">{navhtml}<div class="hs-page-body"><section class="hs-home hs-panel"><div class="hs-overview-toolbar"><div class="hs-home-tabs"><button aria-selected="{str(not catalog).lower()}"><svg aria-hidden="true" class="hs-tab-icon" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" viewBox="0 0 24 24"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"></path></svg>Mina team</button><button aria-selected="{str(catalog).lower()}"><svg aria-hidden="true" class="hs-tab-icon" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path></svg>Sök team</button></div></div><div class="hs-home-tab-panel {"hs-catalog" if catalog else ""}">'+('<div class="hs-catalog-search">'+'<svg aria-hidden="true" class="hs-tab-icon" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path></svg>'+'<input type="search" placeholder="Sök"></div>' if catalog else '')+card('Utrustning &amp; Ärendesystem','Vi bygger interna stödsystem',14,catalog)+card('Helix','Utveckling och förvaltning',7,catalog,True)+'</div></section></div></div></section></div></html>')
    p.locator('.fixture-host').evaluate('el=>{const b=el.querySelector(".hs-page-body");el.style.setProperty("--hs-scroll-gutter",(b.getBoundingClientRect().width-b.clientWidth)+"px")}')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,dark,catalog)
    header=p.locator('.hs-page-nav');box=header.bounding_box();assert box['height']>= (118 if w>680 else 40),(w,dark,catalog,box)
    panel=p.locator('.hs-home');pb=panel.bounding_box();assert abs(pb['x']-box['x'])<=1 and abs(pb['width']-box['width'])<=1,(w,pb,box);assert pb['y']-box['y']-box['height']>=19;assert panel.evaluate('el=>getComputedStyle(el).borderTopWidth')=='1px';
    tabs=[x.bounding_box() for x in p.locator('.hs-home-tabs button').all()];assert all(abs(x['height']-48)<1 for x in tabs),tabs;assert abs(tabs[0]['width']-tabs[1]['width'])<1,tabs
    if w>680:
     assert abs(box['width']+float(p.locator('.fixture-host').evaluate('el=>el.style.getPropertyValue("--hs-scroll-gutter").replace("px","")'))-976)<1,box
     assert p.locator('.hs-standup-row').first.evaluate('el=>getComputedStyle(el).paddingTop')=='24px'
     assert p.locator('.hs-brand').evaluate('el=>getComputedStyle(el).fontSize')=='30px'
     assert p.locator('.hs-team-symbol').first.bounding_box()['width']==64
    create=p.locator('.hs-create-action');trigger=p.locator('.hs-more-button');a=create.bounding_box();t=trigger.bounding_box();assert abs(a['y']+a['height']/2-t['y']-t['height']/2)<1;assert a['x']>=t['x']+t['width'];assert a['x']+a['width']<=w
    for btn in p.locator('.hs-standup-actions button.quiet').all():
     assert btn.evaluate('el=>getComputedStyle(el).borderTopColor')=='rgba(0, 0, 0, 0)';assert btn.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgba(0, 0, 0, 0)';assert btn.bounding_box()['width']==40 and btn.bounding_box()['height']==40
     assert btn.locator('svg').bounding_box()['width']==16;btn.hover();assert btn.evaluate('el=>getComputedStyle(el).backgroundColor')!='rgba(0, 0, 0, 0)';assert btn.evaluate('el=>getComputedStyle(el).borderTopColor')=='rgba(0, 0, 0, 0)';p.mouse.move(0,0)
    assert not p.locator('.hs-more-menu').is_visible();p.locator('.hs-more-menu').evaluate('el=>el.style.removeProperty("display")');trigger.evaluate('el=>el.setAttribute("aria-expanded","true")');m=p.locator('.hs-more-menu').bounding_box();assert m['x']>=0 and m['x']+m['width']<=w+1 and m['y']>=t['y']+t['height']-1,(w,m,box)
    assert p.get_by_role('button',name='Min profil').is_visible();assert p.get_by_role('button',name='Om applikationen').is_visible();assert p.get_by_role('button',name='Mörkt läge').is_visible()
    if out and w==1170 and not dark and not catalog:p.screenshot(path=str(out/'menu.png'))
    p.locator('.hs-more-menu').evaluate('el=>el.style.display="none"');trigger.evaluate('el=>el.setAttribute("aria-expanded","false")')
    if out and w==1170:p.screenshot(path=str(out/('dark-search.png' if dark and catalog else 'dark.png' if dark else 'search.png' if catalog else 'home.png')))
    # Style only: prove custom tokens take effect in both modes and leave status colours semantic.
    p.locator('.hs').evaluate('el=>{for(const [k,v] of Object.entries({primary:"#245789","primary-text":"#ffffff","primary-hover":"#123456",page:"#eef3f8",surface:"#fafbfc",text:"#24364b",soft:"#dde7f1",focus:"#336699",border:"#aabbcc",muted:"#556677"}))el.style.setProperty("--hs-custom-"+k,v)}')
    assert create.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(36, 87, 137)';create.hover();assert create.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(18, 52, 86)';p.mouse.move(0,0)
    assert header.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(250, 251, 252)';assert p.locator('.hs').evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(238, 243, 248)';assert p.locator('.hs-standup-actions button.quiet').first.evaluate('el=>getComputedStyle(el).color')=='rgb(36, 54, 75)'
    if not catalog:assert p.locator('.hs-running').evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(23, 107, 77)'
    if catalog:
     field=p.get_by_role('searchbox');field.focus();assert field.evaluate('el=>getComputedStyle(el).outlineOffset')=='-2px';assert field.evaluate('el=>getComputedStyle(el).outlineColor')=='rgb(51, 102, 153)'
    print('PASS 0.10.7 header / icons / menu geometry / theme',w,dark,catalog)
   p.close()
 b.close()
