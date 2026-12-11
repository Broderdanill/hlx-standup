#!/usr/bin/env python3
"""Computed CSS and contrast checks in Chromium; no Helix or Angular runtime."""
from pathlib import Path
import sys, shutil, re
from playwright.sync_api import sync_playwright
from test_layout import fixture

def rgb(s):
 v=[float(x) for x in re.findall(r'[\d.]+',s)[:3]]
 return [x*255 for x in v] if s.startswith('color(srgb ') else v
def lum(s):
 v=[x/255 for x in rgb(s)]
 return sum(a*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for a,x in zip([.2126,.7152,.0722],v))
def ratio(a,b):
 x,y=sorted([lum(a),lum(b)]);return (y+.05)/(x+.05)
def colors(loc,pseudo=None):
 return loc.evaluate('(e,p)=>{const s=getComputedStyle(e,p);let b=s.backgroundColor;for(let n=e;n && (b==="rgba(0, 0, 0, 0)"||b==="transparent");n=n.parentElement)b=getComputedStyle(n).backgroundColor;return [s.color,b]}',pseudo)
def check(loc,minimum=4.5,pseudo=None):
 c,b=colors(loc,pseudo);r=ratio(c,b);assert r>=minimum,(loc,c,b,r);return r
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,900),(390,780),(320,640)]:
  for dark in (False,True):
   p=browser.new_page(viewport={'width':w,'height':h});p.set_content(fixture(False,3,True));p.locator('.hs').evaluate('(e,d)=>e.classList.toggle("hs-dark",d)',dark)
   surface='rgb(31, 31, 31)' if dark else 'rgb(255, 255, 255)'
   for q in p.locator('.hs-questions .hs-prompt').all():
    assert colors(q)[1]==surface,colors(q);check(q)
   check(p.locator('.hs-person.active'));check(p.locator('.hs-person.active .avatar'));check(p.locator('.hs-help-input input'),4.5,'::placeholder');check(p.locator('.hs-save-help'));check(p.locator('.hs-speaking-label'))
   p.locator('.hs-save-help').evaluate('e=>e.disabled=true');assert colors(p.locator('.hs-save-help'))[1]==('rgb(65, 65, 71)' if dark else 'rgb(228, 230, 233)')
   if dark:check(p.locator('.hs-save-help'))
   p.locator('.hs-person.active').evaluate('e=>e.insertAdjacentHTML("beforeend",\'<button class="hs-row-icon hs-help-icon">!</button>\')');check(p.locator('.hs-person.active .hs-help-icon'))
   if dark:check(p.locator('.hs-row-state').first,3)
   p.locator('.hs-meeting-card').evaluate('e=>e.insertAdjacentHTML("beforeend",\'<p class="hs-help-status">Hjälptexten har ändrats.</p><p class="hs-error">Fel vid sparande.</p><button class="hs-danger">Ta bort team</button><div class="hs-standup-actions"><button class="quiet">⚙</button></div>\')')
   check(p.locator('.hs-help-status'));check(p.locator('.hs-error'));check(p.locator('.hs-danger'));p.locator('.hs-danger').hover();check(p.locator('.hs-danger'));p.locator('.hs-standup-actions button').hover();check(p.locator('.hs-standup-actions button'))
   if out and dark and w==1170:
    p.locator('.hs-meeting-card').evaluate('e=>{for(const n of e.querySelectorAll(":scope > .hs-help-status,:scope > .hs-error,:scope > .hs-danger,:scope > .hs-standup-actions"))n.remove()}');p.evaluate('scrollTo(0,0)');p.mouse.move(0,0);p.screenshot(path=str(out/'meeting-dark.png'),full_page=True)
   # Explicit custom palette: verify question surface and foreground follow the designer properties.
   p.locator('.hs').evaluate('e=>{e.style.setProperty("--hs-custom-surface","#172d3a");e.style.setProperty("--hs-custom-text","#e4f4ff");e.style.setProperty("--hs-custom-muted","#b2c5d3");e.style.setProperty("--hs-custom-soft","#253f4c")}')
   q=p.locator('.hs-questions .hs-prompt').first;assert colors(q)==['rgb(228, 244, 255)','rgb(23, 45, 58)'];check(q)
   p.set_content(fixture(True,3));p.locator('.hs').evaluate('(e,d)=>e.classList.toggle("hs-dark",d)',dark)
   check(p.locator('.hs-stat-row>span').first);check(p.locator('.hs-time-row>span').first);check(p.locator('.hs-shortest-person small'));check(p.locator('.hs-topic-empty p'));check(p.locator('#end'))
   p.close();print('PASS theme contrast / live / summary / hover / custom palette',w,dark)
 browser.close()
