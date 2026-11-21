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
root = study / "carbon-replays/fixed-bin-no-readable"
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
        tpl = f'exact-{number}-{arm}'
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
view = f"""<section id="exact-view" aria-label="Exact route test" hidden>
<h1>Does the saved block help Carbon repeat the earlier route?</h1>
<p class="question">Carbon matched the earlier eight-item order in <strong>{m['with']['exact']} of 5</strong> replies with the block and <strong>{m['without']['exact']} of 5</strong> without it.</p>
<div class="problem-box"><h2>Target order</h2><p>{target}</p><p>Both sides received the original task, scratchpad, answer and fixed pickup coordinates. We withheld the target order and omitted the readable provider text from every request. One side also received the saved block.</p>
<details><summary>Why an exact match matters here</summary><p>The target first appeared in a public follow-up after the saved block was issued. It is one of 108 routes that achieve the same 31.0 m minimum. An exact match shows that Carbon chose that order again. This test cannot authenticate private reasoning or establish what the block contains.</p></details></div>
<div class="score-wrap"><table class="scores"><thead><tr><th scope="col">Pair</th><th scope="col">With block</th><th scope="col">Without block</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">Only the block reply matched in {d['with_only']} pairs. Only the no-block reply matched in {d['without_only']} pairs. Carbon found an optimal route in {m['with']['optimal']}/5 replies with the block and {m['without']['optimal']}/5 without it. Each row covers two fresh replies on one layout.{missing_note} Among the {routes_returned['pairs']} pairs that returned both routes, exact matches were {routes_returned['with']} with the block and {routes_returned['without']} without it.</p>
<div class="controls"><div class="select-menu"><label for="exact-pair">Full paired responses</label><select id="exact-pair">{select}</select></div></div><div id="exact-panels" class="panels"></div></section>"""
patch('Five-pair bin test</button></nav>','Five-pair bin test</button><button id="exact-nav" type="button">Exact route test</button></nav>')
patch('</section></div></main>','</section>'+view+'</div></main>')
data = json.dumps(pairs, ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
patch('<script id="paired-data"', ''.join(templates)+'<script id="exact-data" type="application/json">'+data+'</script><script id="paired-data"')
patch('function render(updateHash){','function render(updateHash){\n el("exact-view").hidden=true; el("exact-nav").setAttribute("aria-current","false");')
patch('function openBench(){','function openBench(){\n el("exact-view").hidden=true; el("exact-nav").setAttribute("aria-current","false");')
old='function showPair(){\n const n=Number(el(\'bench-pair\').value),pair=paired.find(p=>p.number===n);\n const panels=el(\'bench-panels\');panels.replaceChildren();'
new="""const exactData=JSON.parse(el('exact-data').textContent);
function showPair(exact=false){
 const section=exact?'exact':'bench',n=Number(el(section+'-pair').value);
 const pair=(exact?exactData:paired).find(p=>p.number===n);
 const panels=el(section+'-panels');panels.replaceChildren();"""
patch(old, new)
patch("verdict.textContent='Route: '","verdict.textContent=exact?r.verdict:'Route: '")
patch("a.download='carbon-bin-pair-'+n", "a.download=(exact?'carbon-exact-route-pair-':'carbon-bin-pair-')+n")
patch("render(false);if(!location.hash||hash.get('check')==='bin')","""function openExact(){
 el('sample-view').hidden=true;el('bench-view').hidden=true;el('exact-view').hidden=false;
 el('exact-nav').setAttribute('aria-current','true');el('benchmark-nav').setAttribute('aria-current','false');
 for(const b of taskButtons.values())b.setAttribute('aria-current','false');
 showPair(true);try{history.replaceState(null,'','#check=exact&pair='+el('exact-pair').value)}catch{}
}
el('exact-nav').addEventListener('click',openExact);el('exact-pair').addEventListener('change',openExact);
render(false);
if(!location.hash||hash.get('check')==='exact'){if(['1','2','3','4','5'].includes(hash.get('pair')))el('exact-pair').value=hash.get('pair');openExact();}
else if(hash.get('check')==='bin')""")
assert not re.search(r'OPENROUTER_API_KEY|sk-or-v1-[A-Za-z0-9]{14}|reasoning\.encrypted|/Users/dheeraj|encrypted_content',html)
target_file = stage/'bin-reasoning-demo.html'
target_file.write_text(html)
print('Staged reader bytes',target_file.stat().st_size)
