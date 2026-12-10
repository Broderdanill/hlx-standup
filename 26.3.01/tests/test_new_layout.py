from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil,sys
r=Path(__file__).resolve().parents[1];out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(exist_ok=True,parents=True)
css=(r/'library/src/view-components/hlx-standup/runtime/hlx-standup.component.scss').read_text().replace(':host','.fixture-host')
nav='<div class="hs-page-nav"><span class="hs-nav-spacer"></span><button class="quiet hs-theme-button">☾</button></div>'
people=['Anna Svensson','Erik Johansson','Lisa Karlsson','Johan Nilsson','Sofia Lindgren']
home='<section class="hs-home"><div class="section-head"><div><h1>Mina standups</h1><p class="muted">Välj en standup för att starta eller hantera möten.</p></div><button class="primary">+ Skapa team</button></div><input type="search" placeholder="Sök standup…"><div class="hs-panel hs-home-list">'+''.join(f'<div class="hs-home-row"><span class="context-icon">{n[:2].upper()}</span><div class="hs-home-title"><strong>{n}</strong><small>Morgonstandup · 5 medlemmar</small></div><button class="quiet">⚙</button><button class="primary">Starta →</button></div>' for n in ['Team Atlas','Team Orion','Utrustning &amp; Ärendesystem'])+'</div></section>'
attendance='<section class="hs-start hs-attendance"><div class="hs-start-head"><div><h1>Starta ny standup</h1><p class="muted">Team Atlas · Morgonstandup · 4 deltagare</p></div><button class="primary">Starta standup (4) →</button></div><div class="hs-attendance-tools"><input type="search" placeholder="Sök medlem…"><button>Välj alla aktiva</button><button>Rensa</button></div><div class="hs-roster">'+''.join(f'<label class="hs-attendance-row {"hs-inactive" if i==4 else ""}"><input type="checkbox" {"checked" if i<4 else ""}><span class="avatar">{n[0]}</span><span class="hs-home-title"><strong>{n}</strong><small>{"Inaktiv" if i==4 else "Användare"}</small></span></label>' for i,n in enumerate(people))+'</div><div class="hs-panel"><h3>Dagens frågor</h3><div class="hs-prompt">Vad händer idag?</div></div></section>'
admin='<section class="hs-admin"><div class="section-head"><h1>Statistik &amp; Analys</h1><button>Redigera texter</button></div><div class="hs-kpis">'+''.join(f'<div class="hs-panel"><small>{n}</small><h2>{v}</h2></div>' for n,v in [('Totalt antal standups','22'),('Genomsnittlig mötestid','13m 9s'),('Genomsnittliga deltagare','5'),('Hjälpbehov','11')])+'</div><div class="hs-stat-grid"><div class="hs-panel"><h3>Deltagande per medlem</h3>'+''.join(f'<div class="hs-bar-row"><span>{n}<strong>{22-i}</strong></span><div class="hs-bar"><i style="width:{100-i*15}%"></i></div></div>' for i,n in enumerate(people))+'</div><div class="hs-panel"><h3>Hjälpbehov per medlem</h3>'+''.join(f'<div class="hs-stat-row"><span>{n}</span><strong>{i}</strong></div>' for i,n in enumerate(people))+'</div></div></section>'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for name,body in [('home',home),('attendance',attendance),('admin',admin)]:
  for dark in [False,True]:
   for width in [1170,390]:
    p=b.new_page(viewport={'width':width,'height':800});p.set_content(f'<html><meta charset="utf-8"><style>body{{margin:14px;background:white}}{css}</style><div class="fixture-host" style="--hs-viewport-offset:14px"><section class="hs {"hs-dark" if dark else ""}">{nav}{body}</section></div></html>');assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(name,dark,width);assert p.locator('h1').is_visible();assert p.locator('.hs').evaluate("el=>getComputedStyle(el,'::before').backgroundColor")==('rgb(24, 24, 27)' if dark else 'rgb(247, 246, 247)');
    if out and width==1170:p.screenshot(path=str(out/f'{name}-{"dark" if dark else "light"}.png'),full_page=True)
    print('PASS',name,'dark' if dark else 'light',width);p.close()
 b.close()
