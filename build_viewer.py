"""Interactive viewer across every channel for the same tasks."""
import html
import json
import re
from pathlib import Path

rows = [json.loads(l) for l in Path("corpus/SUMMARY_CORPUS.jsonl").read_text().splitlines()]
prompts = {}
for r in rows:
    prompts.setdefault(r["id"], r.get("prompt") or "")

def stat(t):
    n = max(1, len(t))
    return (len(t),
            1000 * len(re.findall(r"[->=@\[\]:]", t)) / n,
            1000 * len(re.findall(r"(?i)\b(wait|actually|okay|hmm|no,)\b", t)) / n,
            1000 * len(re.findall(r"\b(the|a|an)\b", t)) / n)

by = {}
for r in rows:
    by.setdefault(r["id"], []).append(r)

G = json.loads(Path("corpus/GRADES.json").read_text())
CH = sorted(G, key=lambda c: -G[c])

blocks = []
for tid in sorted(by, key=lambda x: int(x.split("-")[1])):
    cards = []
    for r in sorted(by[tid], key=lambda r: CH.index(r["channel"]) if r["channel"] in CH else 99):
        c, sym, hed, art = stat(r["summary_trace"])
        turns = r.get("per_turn_chars")
        depth = f" · {len(turns)} turns" if turns else ""
        cards.append(f"""<article class="card" data-ch="{r['channel']}" data-donor="{r['donor']}">
<header><b>{html.escape(r['donor'])}</b> · <span class=ch>{html.escape(r['channel'])}</span>
<span class=fid>{html.escape(r['fidelity'])}</span>
<span class=score>channel grade {G.get(r['channel'], 0):.1f}</span>
<span class=met>{c} ch{depth} · {sym:.0f} sym/k · {hed:.1f} hedge/k · {art:.0f} art/k</span>
<button class=cp>copy</button></header>
<pre>{html.escape(r['summary_trace'])}</pre></article>""")
    blocks.append(f"""<section class=task id="{tid}" data-task="{tid}">
<h2>{tid}</h2><p class=prompt>{html.escape(prompts.get(tid,''))}</p>
<div class=grid>{''.join(cards)}</div></section>""")

opts = "".join(f"<option value='{c}'>{c}</option>" for c in CH)
html_doc = f"""<!doctype html><meta charset=utf-8><title>trace viewer</title>
<style>
:root{{color-scheme:dark}}
body{{font:13px/1.55 ui-sans-serif,system-ui;margin:0;background:#0f1115;color:#d8dee9}}
.bar{{position:sticky;top:0;z-index:5;display:flex;gap:.6rem;flex-wrap:wrap;align-items:center;
padding:.7rem 1rem;background:#151922;border-bottom:1px solid #262c38}}
h2{{margin:1.6rem 0 .3rem;font-size:.95rem;color:#9aa4b2}}
.prompt{{margin:0 0 .8rem;color:#7d879a;font-style:italic;max-width:80ch}}
.task{{padding:0 1rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:.8rem;align-items:start}}
.card{{border:1px solid #262c38;border-radius:8px;background:#141821;overflow:hidden}}
.card header{{display:flex;gap:.5rem;flex-wrap:wrap;align-items:center;padding:.45rem .6rem;
border-bottom:1px solid #222834;font-size:11px;color:#8b94a5}}
.ch{{color:#8fd3ff;font-weight:600}} .met{{margin-left:auto;color:#6f7a8c}}
.fid{{color:#b7a1ff}} .score{{color:#7fd6a0}}
pre{{margin:0;padding:.7rem;max-height:26rem;overflow:auto;white-space:pre-wrap;word-break:break-word;font:11.5px/1.5 ui-monospace,monospace}}
.card[data-ch=neuralese]{{border-color:#2f6f4f}}
select,input,button{{background:#1b2130;color:#d8dee9;border:1px solid #2c3444;border-radius:6px;padding:.3rem .5rem;font:inherit}}
button{{cursor:pointer}}
.hide{{display:none!important}}
</style>
<div class=bar>
<label>channels <select id=fch multiple size=1></select></label>
<label>donor <select id=fdonor><option value=''>all</option></select></label>
<label><input id=q placeholder="filter text…"></label>
<span id=count></span>
</div>
{''.join(blocks)}
<script>
const fch=document.getElementById('fch'), fdonor=document.getElementById('fdonor'), q=document.getElementById('q');
for (const o of {json.dumps(CH)}) {{ const e=new Option(o,o,true,true); fch.add(e); }}
for (const d of [...new Set([...document.querySelectorAll('.card')].map(c=>c.dataset.donor))]) fdonor.add(new Option(d,d));
function apply(){{
  const ch=[...fch.selectedOptions].map(o=>o.value), d=fdonor.value, s=q.value.toLowerCase();
  let n=0;
  for (const t of document.querySelectorAll('.task')){{
    let shown=0;
    for (const c of t.querySelectorAll('.card')){{
      const ok=(!ch.length||ch.includes(c.dataset.ch))&&(!d||c.dataset.donor===d)
              &&(!s||c.textContent.toLowerCase().includes(s));
      c.classList.toggle('hide',!ok); if(ok)shown++;
    }}
    t.classList.toggle('hide',!shown); n+=shown;
  }}
  document.getElementById('count').textContent=n+' shown';
}}
fch.onchange=fdonor.onchange=q.oninput=apply; apply();
document.addEventListener('click',e=>{{ if(e.target.classList.contains('cp')){{
  navigator.clipboard.writeText(e.target.closest('.card').querySelector('pre').textContent);
  e.target.textContent='copied'; setTimeout(()=>e.target.textContent='copy',900);
}}}});
</script>"""
Path("review/viewer.html").write_text(html_doc)
print("wrote review/viewer.html", len(rows), "cards")
