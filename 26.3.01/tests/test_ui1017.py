"""0.10.17 template structure and Chromium geometry (not Angular/Helix)."""
from pathlib import Path
from html.parser import HTMLParser
from playwright.sync_api import sync_playwright
import shutil
R=Path(__file__).resolve().parents[1];rt=R/'app/src/view-components/hlx-standup/runtime'
source=(rt/'hlx-standup.component.html').read_text();css=(rt/'hlx-standup.component.scss').read_text().replace(':host(.hs-viewport-owned)','.fixture-host.hs-viewport-owned').replace(':host','.fixture-host')
class Tree(HTMLParser):
 def __init__(self):super().__init__();self.stack=[];self.nodes=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs);classes=set((attrs.get('class') or '').split());self.nodes.append((classes,[x[1] for x in self.stack],attrs))
  if tag not in ('input','img','br','hr','meta','link','area','base','col','embed','param','source','track','wbr'):self.stack.append((tag,classes))
 def handle_endtag(self,tag):
  assert self.stack and self.stack[-1][0]==tag,(tag,self.stack[-5:]);self.stack.pop()
t=Tree();t.feed(source);assert not t.stack
for child,parent in [('hs-join-settings','hs-member-section'),('hs-question-head','hs-question-section'),('hs-question-admin','hs-question-section')]:
 n=[x for x in t.nodes if child in x[0]];assert len(n)==1;assert any(parent in c for c in n[0][1]),(child,parent)
assert len([x for x in t.nodes if 'hs-stats-page' in x[0]])==2
assert 'backFromPage()' in source and 'Tillbaka till inställningar' in source
assert "(click)=\"savePersonalAvatar()\">{{tr('Spara','Save')}}" in source
assert "(click)=\"closePopup()\" [disabled]=\"personalAvatarBusy\">{{tr('Avbryt','Cancel')}}" in source
print('PASS template structure, labels, nesting and balanced tags')
settings='''<div class="hs-settings"><div class="section-head"><h1>Inställningar</h1><button>Skapa möte +</button></div><div class="settings-grid hs-settings-grid"><section class="hs-panel hs-member-section"><h3>Medlemmar</h3><div class="hs-linked-member"><span>Daniel</span></div><small>Medlemslistan gäller endast det valda mötet.</small><section class="hs-join-settings"><h4>Medlemsansökningar <span class="count">1</span></h4><div class="hs-home-row"><div class="hs-home-title"><strong>En ny teammedlem</strong><small>test</small></div><button>Neka</button><button class="primary">Godkänn</button></div></section></section><section class="hs-panel hs-question-section"><div class="section-head hs-question-head"><h3>Frågor</h3><button>Administrera frågor</button></div><div class="hs-question-admin"><h4>Skapa frågemall</h4><label>Namn<input></label><label>Mallfrågor<textarea rows="3"></textarea></label><button>+ Frågemall</button></div></section><section class="hs-panel hs-option-section"><h3>Mötesalternativ</h3></section></div></div>'''
stats='''<section class="hs-admin hs-team-statistics hs-stats-page"><div class="section-head"><h1>Statistik &amp; Analys</h1></div><div class="hs-kpis"><div class="hs-panel"><h3>Totalt antal standups</h3><h2>22</h2></div></div></section>'''
nav='<div class="hs-page-nav"><button class="quiet">Tillbaka till inställningar</button></div>'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1170,900),(390,780),(320,580)]:
  for dark in (False,True):
   p=b.new_page(viewport={'width':w,'height':h});p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0;height:100%}}.fixture-host{{display:block;height:100%}}{css}</style><div class="fixture-host hs-viewport-owned" style="--hs-viewport-height:{h}px"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content">{nav}<div class="hs-page-body">{settings}{stats}</div></div></section></div>')
   a=p.locator('.hs-settings');z=p.locator('.hs-stats-page');props=['borderTopWidth','borderTopStyle','borderTopColor','borderRadius','paddingTop','backgroundColor','boxShadow']
   get=lambda loc:loc.evaluate('(el,keys)=>Object.fromEntries(keys.map(k=>[k,getComputedStyle(el)[k]]))',props)
   assert get(a)==get(z),(w,dark,get(a),get(z));assert get(z)['borderTopWidth']=='1px';assert p.locator('.hs-page-body').evaluate('el=>el.scrollWidth<=el.clientWidth+1');assert p.locator('.hs-join-settings').evaluate('el=>el.scrollWidth<=el.clientWidth+1');assert p.locator('.hs-question-section').evaluate('el=>el.scrollWidth<=el.clientWidth+1');p.close();print('PASS matching statistics surface, questions and member layout',w,'dark' if dark else 'light')
 b.close()
