from html import escape
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin
from latex2mathml.converter import convert

stage = Path(__file__).parent
study = Path("review/reasoning-study-2026-11-19")
root = study / "carbon-replays/fixed-bin-own-block"
results = json.loads((root / "results.json").read_text())
html = (stage / "base.html").read_text()

def patch(old, new):
    global html
    assert html.count(old) == 1, old[:100]
    html = html.replace(old,new)

def mathml(expr, options):
    try:
        return convert(expr,display="block" if options.get("display_mode") else "inline")
    except Exception:
        return "<code>"+escape(expr)+"</code>"

md = MarkdownIt("commonmark", {"html":False,"linkify":False,"typographer":False})
md.disable(["link","image","autolink"]); md.enable("table")
md.use(dollarmath_plugin,renderer=mathml,double_inline=True,allow_labels=False)
pairs = []
templates = []
lines = []
for pair in results['pairs']:
    number = pair['pair']
    public = {'number':number}
    cells = []
    for arm in ('with','without'):
        r = pair[arm]
        raw = (root / f'pair-{number:02}' / arm / 'output.txt').read_text()
        render = md.render(raw) if raw else '<p>This call reached the token limit before returning a visible answer.</p>' 
        assert not re.search(r'<(?:script|iframe|img|object|embed|form|template)\b|\shref\s*=|\son\w+\s*=',render,re.I)
        tpl = f'own-{number}-{arm}'
        templates.append(f'<template id="{tpl}">{render}</template>')
        label = 'Exact match' if r['exact'] else 'Different order' if r['route'] else 'No final order'
        cells.append(f'<td>{label}</td>')
        route = ' → '.join(r['route'])
        public[arm] = {'text':raw, 'template':tpl, 'verdict': (f'{label}. {route}.' if route else 'No final order. The call reached the token limit.' if r['finish']=='length' else 'No final order.') + (f" Empty travel {r['empty_m']:.1f} m." if r['empty_m'] is not None else '')}
    pairs.append(public)
    lines.append(f'<tr><th scope="row">{number}</th>'+''.join(cells)+'</tr>')
m = results['counts']
target = ' → '.join(results['target'])
d = results['paired_exact']
rows = ''.join(lines)
default_pair = next((p['pair'] for p in results['pairs'] if all(p[a]['route'] for a in ('with','without')) and p['with']['exact'] != p['without']['exact']),1)
select = ''.join('<option value="'+str(p)+'"'+(' selected' if p==default_pair else '')+'>Pair '+str(p)+'</option>' for p in range(1,6))
routes_returned = results['both_returned_route']
missing = [(r['pair'],a) for r in results['pairs'] for a in ('with','without') if r[a]['chars']==0 and r[a]['finish']=='length']
missing_note = ''.join(f" Pair {i} reached the token limit {'with' if a=='with' else 'without'} the block before emitting an answer." for i,a in missing)
view = f"""<section id="own-view" aria-label="Route-producing call’s block" hidden>
<h1>Does Carbon repeat the route with the block from the same call?</h1>
<p class="question">Carbon matched the earlier eight-item order in <strong>{m['with']['exact']} of 5</strong> replies with that call’s own block and <strong>{m['without']['exact']} of 5</strong> without it.</p>
<div class="problem-box"><h2>Target order</h2><p>{target}</p><p>The 16,059-character Carbon reply named this route and returned its own opaque block. Both sides received the earlier task, scratchpad, answer and follow-up, followed by the same placeholder for the withheld reply and the same fixed bin layout. Both omitted all readable provider text. One side received the block returned by the route-producing call.</p>
<details><summary>Why an exact match matters here</summary><p>This test uses the block issued with the target route. The earlier test used the block from the preceding scratchpad call. The target is one of 108 orders that achieve the same 31.0 m minimum. An exact match shows that Carbon chose that order again. This test cannot authenticate private reasoning or establish what the block contains.</p></details></div>
<div class="score-wrap"><table class="scores"><thead><tr><th scope="col">Pair</th><th scope="col">With block</th><th scope="col">Without block</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">Only the block reply matched in {d['with_only']} pairs. Only the no-block reply matched in {d['without_only']} pairs. Carbon found an optimal route in {m['with']['optimal']}/5 replies with that call’s own block and {m['without']['optimal']}/5 without it. Each row covers two fresh replies on one layout.{missing_note} Among the {routes_returned['pairs']} pairs that returned both routes, exact matches were {routes_returned['with']} with the block and {routes_returned['without']} without it.</p>
<div class="controls"><div class="select-menu"><label for="own-pair">Full paired responses</label><select id="own-pair">{select}</select></div></div><div id="own-panels" class="panels"></div></section>"""
patch('Exact route test</button></nav>','Earlier block</button><button id="own-nav" type="button">Route-producing block</button></nav>')
patch('</section></div></main>','</section>'+view+'</div></main>')
data = json.dumps(pairs,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
patch('<script id="paired-data"', ''.join(templates)+'<script id="own-data" type="application/json">'+data+'</script><script id="paired-data"')
for declaration in ('function render(updateHash){','function openBench(){','function openExact(){'):
    patch(declaration, declaration+"\n el('own-view').hidden=true;el('own-nav').setAttribute('aria-current','false');")
patch("function showPair(exact=false){","const ownData=JSON.parse(el('own-data').textContent);\nfunction showPair(exact=false){")
patch("const section=exact?'exact':'bench'","const section=exact==='own'?'own':exact?'exact':'bench'")
patch("const pair=(exact?exactData:paired)","const pair=(exact==='own'?ownData:exact?exactData:paired)")
patch("a.download=(exact?'carbon-exact-route-pair-':","a.download=(exact==='own'?'carbon-own-block-pair-':exact?'carbon-exact-route-pair-':")
patch("render(false);\nif(!location.hash||hash.get('check')==='exact')","""function openOwn(){
 for(const id of ['sample-view','bench-view','exact-view'])el(id).hidden=true;
 for(const id of ['benchmark-nav','exact-nav'])el(id).setAttribute('aria-current','false');
 for(const b of taskButtons.values())b.setAttribute('aria-current','false');
 el('own-view').hidden=false;el('own-nav').setAttribute('aria-current','true');showPair('own');
 try{history.replaceState(null,'','#check=own&pair='+el('own-pair').value)}catch{}
}
el('own-nav').addEventListener('click',openOwn);el('own-pair').addEventListener('change',openOwn);
render(false);
if(!location.hash||hash.get('check')==='own'){if(['1','2','3','4','5'].includes(hash.get('pair')))el('own-pair').value=hash.get('pair');openOwn();}
else if(hash.get('check')==='exact')""")
assert not re.search(r'OPENROUTER_API_KEY|sk-or-v1-[A-Za-z0-9]{14}|reasoning\.encrypted|/Users/dheeraj|encrypted_content',html)
(stage/'bin-reasoning-demo.html').write_text(html)
print('Staged reader bytes',len(html.encode()))
