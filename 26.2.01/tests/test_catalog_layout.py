"""Original dashboard regression: source parity with 0.10.31, then real catalog CSS geometry in Chromium (not Angular)."""
from pathlib import Path
import hashlib,re,copy,shutil
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[1];rt=R/'app/src/view-components/hlx-standup/runtime'
source=(rt/'hlx-standup.component.html').read_text();css=(rt/'hlx-standup.component.scss').read_text()
assert hashlib.sha256(source[:source.index('<div class="hs-catalog hs-home-tab-panel"')].encode()).hexdigest()=="c933b86d525ebcc73f54e91a98c83d0e31f12c13d571144eb9d2f63cbddbdecc", 'Header and Mina team must remain identical to 0.10.31'
assert hashlib.sha256(css.encode()).hexdigest()=="604a53bc5a815bcefd10d2155caba1487380bd58e6b756dd7b85773fb1eec987", 'Original CSS must remain unchanged'
parsed=BeautifulSoup(source,'html.parser');catalog=parsed.select_one('#hs-panel-catalog')
assert catalog.select_one('.hs-catalog-search > svg') and catalog.select_one('.hs-catalog-search > input')
assert not catalog.select('.hs-catalog-toolbar,.hs-catalog-inbox,.hs-catalog-team,.hs-catalog-meeting,.hs-catalog-refresh')
assert catalog.select_one('article.hs-standup-row .hs-team-symbol') and catalog.select_one('.hs-choice-row')
assert catalog.select_one('button.hs-settings-button').get('(click)')=='openCatalogSettings(p)'
assert catalog.select_one('button.hs-statistics-button') and parsed.select_one('.hs-join-settings button.primary').get('(click)')=='decideJoin(request,true)'
assert not catalog.select_one('[\(click\)="decideJoin(item.request,true,item.profile)"]')
css=css.replace(':host(.hs-viewport-owned)','.fixture-host.hs-viewport-owned').replace(':host','.fixture-host')
def clean(node,values={}):
 n=copy.deepcopy(node)
 for tag in [n,*n.find_all(True)]:
  for a in list(tag.attrs):
   if a.startswith(('[','*','(','#')):del tag.attrs[a]
 text=str(n).replace('viewbox=','viewBox=')
 for k,v in values.items():text=text.replace('{{'+k+'}}',str(v))
 text=re.sub(r"{{tr\('([^']*)','[^']*'\)}}",r'\1',text)
 assert '{{' not in text,text
 return text
search=clean(catalog.select_one('.hs-catalog-search'))
tabs=copy.deepcopy(parsed.select_one('.hs-overview-toolbar'))
for i,t in enumerate(tabs.select('button')):t['aria-selected']=str(i==1).lower()
bar=clean(tabs)
nav='<div class="hs-page-nav hs-home-nav"><div class="hs-brand-block"><span class="hs-brand">Helix Standup</span><small class="hs-brand-subtitle">Planera team, starta möten och följ upp standups.</small></div><span class="hs-nav-spacer"></span><button class="quiet hs-more-button">D</button><button class="primary hs-create-action">Skapa team +</button></div>'
def card(admin,member=False):
 n=copy.deepcopy(catalog.select_one('article.hs-standup-row'));n.img.decompose()
 title=n.select_one('.hs-home-title');title.select_one('strong').string='Team Atlas' if admin or member else 'Team Flux'
 desc=title.select('.hs-team-description');desc[0].string='Morgonstandup · Sprintavstämning';desc[1].decompose()
 if admin or member:
  count=title.select_one('.hs-team-count');count.append(' 5');count_text=str(count);count.clear();count.string='Teammedlemmar 5'
 else:title.select_one('.hs-team-count').decompose()
 if admin:title.select_one('.hs-request-count').string='1 väntande ansökningar'
 else:title.select_one('.hs-request-count').decompose()
 containers=n.select('.hs-standup-actions')
 if admin:containers[1].decompose()
 else:
  containers[0].parent.decompose()
  if member:containers[1].button.decompose()
  else:containers[1].span.decompose();containers[1].button.string='Ansök om medlemskap'
 return clean(n)
def choice():
 n=copy.deepcopy(catalog.select_one('.hs-meeting-choice')); row=n.select_one('.hs-choice-row');row.strong.string='Morgonstandup';row.span.decompose();row.button.string='Ansök om medlemskap';return clean(n)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox'])
 for w,h in [(1649,900),(1170,800),(680,700),(390,780),(320,580)]:
  for dark in (False,True):
   for admin in (False,True):
    p=b.new_page(viewport={'width':w,'height':h});content=search+card(admin)+('' if admin else choice()+card(False,True))
    p.set_content(f'<html><meta charset="utf-8"><style>html,body{{margin:0;height:100%;font-family:Arial,sans-serif}}.fixture-host{{display:block;height:100%}}{css}</style><div class="fixture-host hs-viewport-owned" style="--hs-viewport-height:{h}px"><section class="hs {"hs-dark" if dark else ""}"><div class="hs-page-content">{nav}<div class="hs-page-body"><section class="hs-home hs-panel">{bar}<div class="hs-catalog hs-home-tab-panel">{content}</div></section></div></div></section></div></html>')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    assert p.locator('.hs-page-body').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
    field=p.locator('.hs-catalog-search input').bounding_box();icon=p.locator('.hs-catalog-search svg').bounding_box();assert abs(field['y']+field['height']/2-icon['y']-icon['height']/2)<2
    for el in p.locator('.hs-standup-actions,.hs-choice-row').all():assert el.evaluate('el=>el.scrollWidth<=el.clientWidth+1'),(w,dark,admin,el.inner_text())
    if admin:assert p.locator('.hs-settings-button').bounding_box()['width']==40 and p.get_by_role('button',name='Ansök om medlemskap').count()==0
    else:assert p.get_by_role('button',name='Ansök om medlemskap').count()==2
    p.close();print('PASS original catalog layout',w,dark,admin)
 b.close()
