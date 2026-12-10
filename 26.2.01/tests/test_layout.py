#!/usr/bin/env python3
"""Static Chromium CSS smoke tests; these do not execute Angular or Helix."""
from pathlib import Path
import sys, shutil
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
CSS=(ROOT/'library/src/view-components/hlx-standup/runtime/hlx-standup.component.scss').read_text()
NAMES=['Erik','Björn','Jan-Erik','Michael','Patric','Ida','Dick','Fernando','Annette','Daniel','Erman','Anders']
def fixture(summary=False,n=12,focus=True):
 names=(NAMES+['Deltagare '+str(i) for i in range(13,n+1)])[:n]
 rows=''.join(f'<div class="hs-person {"spoken finished" if i==0 else "active" if i==1 else ""}" draggable="{"true" if i>1 else "false"}">{"<span class=handle>⠿</span>" if i>1 else ""}<span class="avatar">{name[0]}</span><div class="hs-person-name"><strong>{name}</strong></div>{"<span class=hs-row-state>✓</span>" if i==0 else ""}</div>' for i,name in enumerate(names))
 title='Sammanfattning' if summary else 'Standup'
 header=f'<div class="hs-meeting-head"><div class="hs-heading"><h1>{title}</h1><p class="hs-subtitle">Utrustning &amp; Ärendesystem · Daglig standup · 2026-12-09</p></div>{"" if summary else "<div class=hs-heading-actions><div class=hs-header-clock>◷ <strong>0:45</strong></div></div>"}</div>'
 progress='<div class="hs-progress-label"><span>Framsteg</span><span>1 av 12 pers</span></div><div class="hs-progress"><div style="width:8.33%"></div></div>'
 prompts=''.join(f'<div class="hs-prompt {"prompt-selected" if i==0 and focus else ""}">{q}</div>' for i,q in enumerate(['Vad gjorde du igår?','Vad arbetar du med idag?','Behöver du hjälp med något?']))
 queue=f'<aside class="hs-panel hs-queue"><div class="section-head"><h3>Teammedlemmar</h3><button class="quiet">Ändra</button></div><div class="hs-queue-list">{rows}</div></aside>'
 main=f'<main class="hs-panel hs-focus"><div class="hs-current-head"><h3>Nuvarande talare</h3><span class="hs-speaking-label">Talar</span></div><div class="hs-speaker-card"><div class="hs-speaker"><div class="hs-speaker-person"><span class="avatar large">B</span><div><h2>Björn</h2><small class="next">Nästa: Jan-Erik</small></div></div></div><div class="hs-questions"><h3>Standup-frågor:</h3>{prompts}</div></div><div class="hs-help-entry"><label>Hjälp:<div class="hs-help-input"><input placeholder="Något du behöver hjälp med?"><button class="primary hs-save-help">Spara</button></div></label></div></main>'
 footer='<div class="hs-control-bar hs-meeting-footer"><div class="hs-actions"><button class="hs-icon-action">?</button><button class="primary" id="next">Nästa talare →</button><button class="hs-icon-action">Ⅱ</button><button class="hs-icon-action">⚑</button></div></div>'
 stat=''.join(f'<div class="hs-stat-row"><span>{k}:</span><strong>{v}</strong></div>' for k,v in [('Total tid','13m 9s'),('Teammedlemmar',str(n)),('Genomsnittlig taltid','1m 6s'),('Hjälp/Diskussion','0')])
 times=''.join(f'<div class="hs-stat-row hs-time-row"><span><span class="hs-time-initial">{name[0]}</span>{name}</span><strong>{(24+i*11)//60}m {(24+i*11)%60}s</strong></div>' for i,name in enumerate(names))
 if summary:
  main=f'<main class="hs-panel hs-focus"><div class="hs-summary-content"><div class="hs-statistics"><h3>Statistik</h3>{stat}</div><div class="hs-speaking-times"><h3>Taltid</h3><div class="hs-shortest"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><div><small>Minst taltid</small><div class="hs-shortest-person"><span class="avatar">I</span><div>Ida<small>0m 24s</small></div></div></div></div>{times}</div></div></main>'
  topics='<aside class="hs-panel hs-topics"><div class="section-head"><h3>Hjälp/Diskussion</h3></div><div class="hs-topic-empty"><p>Ingen hjälp/diskussion rapporterad idag!</p></div></aside>'
  body=header+f'<div class="hs-columns summary-mode">{main}{topics}</div><div class="hs-summary-footer"><button class="primary" id="end">Avsluta standup</button></div>'
 else: body=header+progress+f'<div class="hs-columns {"focus-mode" if focus else ""}">{queue}{main}</div>'+footer
 toolbar='<header class="hs-header"><div class="context-toolbar"><button class="hs-context-button"><span class="context-icon">U</span><span class="context-name"><strong>Utrustning &amp; Ärendesystem</strong><small>Daglig standup</small></span></button></div><nav><button class="selected">▷</button><button>⚙</button></nav><div class="hs-header-right"><button class="quiet">Presentera</button></div></header>'
 return f'<!doctype html><html lang="sv"><meta charset="utf-8"><style>body{{margin:0;background:#f7f6f7}}{CSS}</style><section class="hs {"summary-workspace" if summary else "focus-workspace"}">{toolbar}<section class="hs-meeting-card {"is-summary" if summary else ""}">{body}</section></section></html>'
if __name__=='__main__':
 out=Path(sys.argv[1]) if len(sys.argv)>1 else None
 if out:out.mkdir(parents=True,exist_ok=True)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox'])
  for summary,n,w,h,focus in [(False,12,1170,900,True),(True,12,1170,900,False),(False,30,1366,650,False),(False,12,390,780,True),(True,12,390,780,False),(False,12,320,640,False),(True,12,320,640,False)]:
   page=browser.new_page(viewport={'width':w,'height':h});page.set_content(fixture(summary,n,focus));assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(summary,w,'horizontal overflow')
   target=page.locator('#end' if summary else '#next');assert target.is_visible();target.scroll_into_view_if_needed();assert target.bounding_box()['height']>=30
   if not summary:
    assert page.locator('.hs-save-help').evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(24, 24, 27)';page.locator('.hs-save-help').evaluate('el=>el.disabled=true');assert page.locator('.hs-save-help').evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(228, 230, 233)';q=page.locator('.hs-queue').bounding_box();m=page.locator('.hs-focus').bounding_box();assert q['x']<m['x'] if w>680 else m['y']<q['y'];assert page.locator('.hs-person.active').evaluate("el=>getComputedStyle(el).backgroundColor")=='rgb(24, 24, 27)';assert page.locator('.hs-queue-list').evaluate('el=>el.scrollHeight<=el.clientHeight+1')
   else:
    a=page.locator('.hs-statistics').bounding_box();b=page.locator('.hs-speaking-times').bounding_box();assert a['x']<b['x'] if w>680 else a['y']<b['y']
   if out:page.screenshot(path=str(out/f'{"summary" if summary else "live"}-{w}-{n}.png'),full_page=True)
   print('PASS', 'summary' if summary else 'live',w,n);page.close()
  browser.close()
