from pathlib import Path
import re, shutil
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
rt=root/'app/src/view-components/hlx-standup/runtime'
css=(rt/'hlx-standup.component.scss').read_text().replace(':host(.hs-viewport-owned)','.fixture-host.hs-viewport-owned').replace(':host','.fixture-host')
source=(rt/'hlx-standup.component.ts').read_text()
body=re.search(r'private fitViewport=\(\)=>\{(.*)\};',source).group(1)
script='function(){'+body+'}'
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,800),(390,780)]:
  for dark in [False,True]:
   p=browser.new_page(viewport={'width':w,'height':h})
   p.set_content(f'<html><style>html,body{{margin:0;background:white}}.outer{{padding:14px;box-sizing:border-box}}.inner{{padding:4px;box-sizing:border-box}}{css}</style><div class="outer"><div class="inner"><div class="fixture-host"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content"><div class="hs-page-nav"><span class="hs-nav-spacer"></span><button>Min profil</button></div><div class="hs-page-body"><h1>Mina standups</h1><p>Helix Standup</p></div></div></section></div></div></div></html>')
   def run(full=True):
    p.evaluate('([code,dark,full])=>{const el=document.querySelector(".fixture-host");const f=eval("("+code+")");f.call({hsHostRef:{nativeElement:el},dead:false,themeColor:()=>null,cfg:{fullPage:String(full)},dark});}',[script,dark,full])
   run();rect=p.locator('.fixture-host').bounding_box();run();assert rect==p.locator('.fixture-host').bounding_box(),('drift',w,dark)
   assert abs(rect['x'])<=1 and abs(rect['y'])<=1 and abs(rect['width']-w)<=1,(rect,w,dark)
   assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
   assert p.locator('.hs-page-nav').bounding_box()['y']<=17
   im=Image.open(BytesIO(p.screenshot())).convert('RGB');color=(18,18,18) if dark else (249,247,246)
   for xy in [(0,0),(w-1,0),(0,h-1),(w-1,h-1)]:assert im.getpixel(xy)==color,(xy,im.getpixel(xy),color)
   run(False);assert p.locator('.fixture-host').bounding_box()['x']>=14
   print('PASS viewport bleed, no drift, no horizontal overflow, compact top and opt-out',w,'dark' if dark else 'light');p.close()
 browser.close()
