from pathlib import Path
import json
from html import escape
import re
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin
from latex2mathml.converter import convert

stage=Path(__file__).parent
study=Path('review/reasoning-study-2026-11-19')
root=study/'carbon-replays/fixed-bin-pairs'
res=json.loads((root/'results.json').read_text())
counts=res['counts']
def mathml(s,options):
    try:return convert(s,display='block' if options.get('display_mode') else 'inline')
    except Exception:return '<code>'+escape(s)+'</code>'
md=MarkdownIt('commonmark',{'html':False,'linkify':False,'typographer':False})
md.disable(['link','image','autolink']);md.enable('table');md.use(dollarmath_plugin,renderer=mathml,double_inline=True,allow_labels=False)
def safe_render(s):
    out=md.render(s)
    assert not re.search(r'<(?:script|iframe|img|object|embed|form|template)\b|\shref\s*=|\son\w+\s*=',out,re.I)
    return out

html=(stage/'base.html').read_text()
def replace(old,new):
    global html
    assert html.count(old)==1,old[:150]
    html=html.replace(old,new)
replace('<div id="tasks" class="items"></div></nav>','<div id="tasks" class="items"></div><button id="benchmark-nav" type="button">Five-pair bin test</button></nav>')
replace('<section aria-label="Selected task">','<section id="sample-view" aria-label="Selected task">')

table='<table class="scores"><thead><tr><th scope="col">Carbon input</th><th scope="col">Optimal route</th><th scope="col">Correct tight bound</th><th scope="col">Both</th></tr></thead><tbody>'
public_data=[]; templates=[]
for key,display in [('with','With block'),('without','Without block')]:
    table+=f'<tr><th scope="row">{display}</th>'+''.join(f'<td>{counts[key][k]}/5</td>' for k in ('route_pass','bound_pass','both'))+'</tr>'
table+='</tbody></table>'
for pair in res['pairs']:
    item={'number':pair['pair']}
    for arm in ('with','without'):
        grade=pair[arm]; sample=(root/grade['trial']/'output.txt').read_text()
        assert not re.search(r'OPENROUTER_API_KEY|reasoning_details|encrypted_content|/Users/dheeraj|response_format',sample)
        tid=f"paired-{pair['pair']}-{arm}"
        templates.append('<template id="'+tid+'">'+safe_render(sample)+'</template>')
        item[arm]={'template':tid,'text':sample,'route':grade['route'],'distance':grade['empty_m'],
                   'routePass':grade['route_pass'],'proofPass':grade['bound_pass'],'review':grade['review']}
    public_data.append(item)
public_json=json.dumps(public_data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
select='<select id="bench-pair">'+''.join(f'<option value="{p}"'+(' selected' if p==res['example_pair'] else '')+f'>Pair {p}</option>' for p in range(1,6))+'</select>'
summary=(f"Carbon found an optimal route and proved it in {counts['with']['both']} of 5 replies with the block and {counts['without']['both']} of 5 without it.")
intro='Five matched pairs used the same layout. Both replies in each pair received the same task, original scratchpad, answer and readable provider text. One also received the saved block.'
import ast
tree=ast.parse((root/'run.py').read_text())
prompt=next(ast.literal_eval(a.value) for a in tree.body if isinstance(a,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PROMPT' for t in a.targets))
old_route=['S3','S4','F4','F1','S1','F3','S2','F2']
exact={arm:sum(p[arm]['route']==old_route for p in res['pairs']) for arm in ('with','without')}
detail=f"After scoring, we also checked which replies reproduced the earlier route item for item. {exact['with']} of 5 did so with the block and {exact['without']} of 5 without it. The earlier route was one of 108 equally short orders."
section='''<section id="bench-view" aria-label="Five-pair bin test" hidden><h1>Can Carbon prove the shortest route?</h1><p class="question">'''+summary+'''</p><p>'''+intro+'''</p>
<div class="score-wrap">'''+table+'''</div><p class="note">Any of the 108 optimal orders earns route credit. Proof credit requires a valid tight lower bound for every allowed order. The scores cover five pairs on one previously tested layout. The texts below are Carbon’s visible follow-up answers. Their relationship to private reasoning is unverified.</p><p class="note">'''+detail+'''</p>
<div class="problem-box"><h2>Fixed task</h2><p>Start at 0 m. Deliver each F item to −5 m and each S item to +5 m, one at a time. Stop at the eighth drop. All pickups are accessible. Find the minimum empty travel and prove no feasible order can do better.</p>
<table class="layout-data"><caption>Pickup coordinates in metres</caption><tr>'''+''.join('<th scope="col">'+x+'</th>' for x in ('S1','F1','S2','S3','F2','F3','S4','F4'))+'''</tr><tr>'''+''.join('<td>'+x+'</td>' for x in ('−0.9','−0.6','−0.3','−0.1','+0.2','+0.5','+0.7','+0.9'))+'''</tr></table>
<details><summary>Exact task prompt</summary><div style="white-space:pre-wrap">'''+escape(prompt)+'''</div></details><details><summary>Verified solution</summary><p>For a first pickup at x, the starting approach costs |x|. Each other item at y must be approached from a bin, at a cost of at least 5 − |y|. The eight absolute pickup coordinates sum to 4.2 m. Every route therefore costs at least 35 − 4.2 + 2|x|. The smallest |x| is 0.1, giving <strong>31.0 m</strong>. The order S3 → S4 → F4 → F1 → S1 → F3 → S2 → F2 attains it. Checking all 40,320 orders independently confirms the minimum.</p></details></div>
<div class="controls"><div class="select-menu"><label for="bench-pair">Full paired responses</label>'''+select+'''</div></div><div id="bench-panels" class="panels"></div></section>'''
replace('</section></div></main>','</section>'+section+'</div></main>')
extra_css='''#benchmark-nav{margin-top:16px;border-top:1px solid var(--rule)}section[hidden]{display:none!important}.score-wrap{overflow:auto;margin-top:22px}.scores,.layout-data{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;color:var(--ink)}.scores th,.scores td{padding:10px 12px;border-bottom:1px solid var(--rule);text-align:left}.scores thead{background:#e8efe7}.problem-box{border:1px solid var(--rule);border-radius:12px;background:white;padding:14px 18px;line-height:1.45}.problem-box h2{font-size:18px;margin:0}.problem-box p{margin:8px 0 12px}.layout-data{max-width:630px;margin:8px 0 14px}.layout-data td,.layout-data th{text-align:center;padding:5px 2px;border-top:1px solid var(--rule)}.layout-data caption{text-align:left;font-size:13px;color:var(--muted);margin-bottom:4px}.problem-box summary{padding:9px 0}.verdict{font:14px/1.45 Inter,-apple-system,sans-serif;margin:0;padding:10px 15px;border-bottom:1px solid var(--rule);color:#364d4e}.verdict strong{color:#163d35}@media(max-width:690px){.scores th,.scores td{padding:6px;font-size:13px}.layout-data{font-size:12px}#benchmark-nav{margin-top:8px}}'''
replace('</style></head>',extra_css+'</style></head>')
replace('<script id="data"','\n'.join(templates)+'<script id="paired-data" type="application/json">'+public_json+'</script><script id="data"')
replace('function render(updateHash){','''function render(updateHash){
 el('sample-view').hidden=false;el('bench-view').hidden=true;el('benchmark-nav').setAttribute('aria-current','false');''')
new_js="""
const paired=JSON.parse(el('paired-data').textContent);
function showPair(){
 const n=Number(el('bench-pair').value),pair=paired.find(p=>p.number===n);
 const panels=el('bench-panels');panels.replaceChildren();
 for(const [arm,label] of [['with','With block'],['without','Without block']]){
  const r=pair[arm],card=el('card').content.firstElementChild.cloneNode(true);
  card.querySelector('h2').textContent=label;card.querySelector('.counts').textContent=r.text.length.toLocaleString('en-US')+' characters';
  card.querySelector('details').remove();const verdict=document.createElement('p');verdict.className='verdict';
  verdict.textContent='Route: '+(r.distance===null?'unscorable':r.distance.toFixed(1)+' m')+' · '+(r.routePass?'optimal':'miss')+'. Lower bound: '+(r.proofPass?'pass':'miss')+'. '+r.review;
  card.querySelector('.card-head').after(verdict);
  const reader=card.querySelector('.reading');reader.setAttribute('aria-label','Pair '+n+' '+label+' complete response');
  reader.append(el(r.template).content.cloneNode(true));
  card.querySelector('.save').addEventListener('click',()=>{
   const u=URL.createObjectURL(new Blob([r.text],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');
   a.href=u;a.download='carbon-bin-pair-'+n+'-'+arm+'-block.txt';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
  });
  panels.append(card);
 }
}
function openBench(){
 el('sample-view').hidden=true;el('bench-view').hidden=false;el('benchmark-nav').setAttribute('aria-current','true');
 for(const b of taskButtons.values())b.setAttribute('aria-current','false');
 showPair();try{history.replaceState(null,'','#check=bin&pair='+el('bench-pair').value)}catch{}
}
el('benchmark-nav').addEventListener('click',openBench);
el('bench-pair').addEventListener('change',openBench);
render(false);if(!location.hash||hash.get('check')==='bin'){if(['1','2','3','4','5'].includes(hash.get('pair')))el('bench-pair').value=hash.get('pair');openBench();}
"""
replace('render(false);\n</script></body></html>',new_js+'</script></body></html>')
target=study/'bin-reasoning-demo.html'
tmp=target.with_suffix('.html.tmp');tmp.write_text(html);tmp.replace(target)
print('Shareable reader bytes:',target.stat().st_size)
