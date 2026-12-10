#!/usr/bin/env python3
"""Chromium fixtures mirror current markup with production CSS; not an Angular render."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil,sys
r=Path(__file__).resolve().parents[1]
rt=r/'library/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host','.fixture-host')
source=(rt/'hlx-standup.component.html').read_text()
assert 'popup===\'create-team\'' in source and '(ngSubmit)="submitCreateTeam()"' in source
assert 'go(\'new-team\')' not in source and '[attr.inert]="popup ?' in source
assert 'class="hs-member-name"' in source and 'hs-member-remove' in source
assert '*ngIf="isAdministrator"' in source and 'class="quiet hs-settings-button"' in source
row='<div class="hs-linked-member"><div class="hs-member-controls"><span class="avatar">DY</span><label class="check hs-member-active"><input type="checkbox" checked aria-label="Aktiv Daniel"><span>Aktiv</span></label></div><span class="hs-member-name"><input value="Daniel Yrell"><small>dice</small></span><button class="quiet hs-member-remove">×</button></div>'
guest='<div class="hs-linked-member"><div class="hs-member-controls"><span class="avatar">GL</span><label class="check hs-member-active"><input type="checkbox" checked><span>Aktiv</span></label></div><span>Guest Longname</span></div>'
settings='<div class="hs-settings"><h1>Inställningar</h1><div class="settings-grid"><section class="hs-panel"><h3>Team och deltagare</h3><label>Standupnamn<input value="Daglig standup"></label><div class="hs-linked-members">'+row+row+'</div>'+guest+'</section><section class="hs-panel"><h3>Frågor</h3><label>Frågemall<select><option>Standard</option></select></label></section><section class="hs-panel"><h3>Mötesupplevelse</h3></section></div></div>'
home='<div class="hs-home"><h1>Standups</h1><button class="primary">Skapa team +</button><div class="hs-home-tabs"><button aria-selected="true">Mina standups</button><button>Hitta andra standups</button></div><article class="hs-team-card"><div class="hs-team-card-head"><span class="context-icon">TA</span><strong>Team Atlas</strong></div></article></div>'
modal='<section class="hs-modal hs-create-team-modal" role="dialog" tabindex="-1"><button class="quiet hs-popup-close">×</button><h1>Skapa team</h1><form><label>Teamnamn<input name="teamName" value="Team Atlas"></label><p class="hs-error">Ange ett unikt teamnamn (max 150 tecken).</p><div class="hs-actions"><button type="button">Avbryt</button><button class="primary" type="submit">Skapa team <span class="hs-plus">+</span></button></div></form></section>'
out=Path(sys.argv[1]) if len(sys.argv)>1 else None
if out:out.mkdir(exist_ok=True,parents=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780),(320,580)]:
  for dark in [False,True]:
   p=b.new_page(viewport={'width':w,'height':h})
   def load(markup):p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0}}{css}</style><div class="fixture-host"><section class="hs {"hs-dark" if dark else ""}">{markup}</section></div></html>')
   load(settings)
   for item in p.locator('.hs-linked-member').all()[:2]:
    boxes=[item.locator(sel).bounding_box() for sel in ['.avatar','input[type=checkbox]','.hs-member-name input','.hs-member-remove']]
    centers=[v['y']+v['height']/2 for v in boxes]
    assert max(centers)-min(centers)<=1.5,(w,dark,centers)
    assert boxes[2]['width']>=65,(w,dark,boxes)
    assert all(v['x']>=0 and v['x']+v['width']<=w+1 for v in boxes),(w,dark,boxes)
   assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(w,dark)
   if out and w==1170 and not dark:p.screenshot(path=str(out/'members.png'))
   print('PASS 0.8.9 member alignment',w,dark)
   load('<div class="hs-page-content" inert>'+home+'</div><div class="hs-modal-backdrop hs-popup-backdrop">'+modal+'</div>')
   box=p.get_by_role('dialog').bounding_box();assert box['x']>=0 and box['x']+box['width']<=w+1 and box['y']>=0 and box['y']+box['height']<=h+1,(w,dark,box)
   assert p.locator('.hs-page-content').evaluate('el=>el.inert')
   if out and w==1170 and not dark:p.screenshot(path=str(out/'create.png'))
   print('PASS 0.8.9 create modal',w,dark);p.close()
 b.close()
