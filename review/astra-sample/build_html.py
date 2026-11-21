from pathlib import Path
import argparse
import hashlib
import html
import json

HERE = Path(__file__).resolve().parent
DENSE = HERE.parent / "astra-dense-49"
parser=argparse.ArgumentParser(description="Build the Astra HTML reader from published visible fields.")
parser.add_argument("--output", required=True, type=Path, help="new HTML output path")
args=parser.parse_args()

def read(path):
    return json.loads(path.read_bytes())

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def h(text):
    return html.escape(str(text))

data=read(HERE/"sample-records.json")
records=data["records"]
cases=data["replay_experiment"]
record=records[0]
summary=record["provider_summary"]
answer=record["same_call_answer"]
for row in records:
    value=row["provider_summary"] if row["kind"]=="provider_reasoning_summary" else row["scratchpad"]
    key="provider_summary_sha256" if row["kind"]=="provider_reasoning_summary" else "scratchpad_sha256"
    assert digest(value)==row["provenance"][key]
    assert digest(row["same_call_answer"])==row["provenance"]["answer_sha256"]
for case in cases:
    folder=DENSE/"cases"/case["original_call"]
    assert case["unique_opening"]==read(folder/"gold.json")["admissible_openings"][0]
    responses=read(folder/"scores.json")
    assert [attempt["response_text"] for attempt in case["followups"]]==[
        read(DENSE/"runs"/row["trial"]/"response.json")["assistant_messages"][0] for row in responses]
picks=[
    ('bins-structured','insolve2-astra-v1',16,'task-15','The two-bin route','A separate call derives how the last destination affects travel and discusses when pickup geometry changes the answer.'),
    ('warehouse','insolve-astra-v1',5,'task-4','Inventory before 18:00','Astra calculates 62 minutes of slack after one recharge and one scan. Travel times and battery consumption remain unknown.'),
    ('drawer','insolve-astra-v1',4,'task-0','One gripper and a closed drawer','The mug has to stay supported while the gripper opens the drawer. Astra checks whether the drawer can remain open after the handle is released.')]
def text_box(label,value,expanded=False):
    return '<details'+(' open' if expanded else '')+'><summary>'+h(label)+' <span>'+f'{len(value):,} characters'+'</span></summary><pre class="field">'+h(value)+'</pre></details>'
def prompt(text):
    return '<p class="label">Original task prompt</p><blockquote>'+h(text)+'</blockquote>'
def article(key,kicker,title,note,body):
    return '<article id="'+key+'"><header><p class="kicker">'+h(kicker)+'</p><h2>'+h(title)+'</h2><p class="intro">'+h(note)+'</p></header>'+body+'</article>'
body=article(record['key'],'API reasoning summary','The two-bin route','With one item per trip, the robot returns to the table after each of the first seven deliveries. Astra identifies the final return as the exception.',
    prompt(record['task_prompt'])+text_box('Full provider summary',summary,True)+text_box('Full same-call answer',answer,True)+
    '<p class="audit"><b>Reading the result.</b> The summary tentatively suggests “nearest first.” The answer leaves the first seven deliveries in any order and places a farther-bin item last if the robot can stop there. Requiring a final return removes the saving.</p>'+
    '<p class="source">Source: OpenAI via the OpenRouter Responses API, model snapshot '+h(record['model_snapshot'])+'. The original task asked for an optimal order. The request enabled a detailed reasoning summary. All 86 summary deltas and 227 answer deltas match the two complete fields shown above.</p>')
for row,sel in zip(records[1:],picks):
    key,fn,ln,tid,title,note=sel
    content=prompt(row['task_prompt'])+text_box('Full scratchpad',row['scratchpad'],key=='bins-structured')+text_box('Full same-call answer',row['same_call_answer'])+text_box('Full user message reconstructed from collector code',row['full_user_message_from_collector_code'])
    content+='<p class="source">Source: '+h(fn+'.jsonl')+', record '+str(ln)+'. The collector requested two strings in one structured response and saved both parsed values. The Astra donor label and collector routing identify the model family. The exact serving snapshot is unrecorded.</p>'
    body+=article(key,'Requested scratchpad',title,note,content)
rows=''
for case,display in zip(cases,['First call','Fresh call']):
    off=case['preregistered_buyer'];rat=case['fraction_search']
    public_time='Miss at 30 s' if off['status']=='unresolved' else f"Hit in {off['elapsed_seconds']:.2f} s"
    rows+='<tr><th scope="row">'+display+'</th><td>2/2</td><td>0/2</td><td>'+public_time+'</td><td>'+f"Hit in {rat['elapsed_seconds']:.2f} s"+'</td></tr>'
content='<div class="table-wrap"><table><caption>Exact factor-pair recoveries</caption><thead><tr><th>Original call</th><th>Same-state Astra</th><th>Public-only Astra</th><th>Timed offline buyer</th><th>Fraction search</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
content+='<p class="audit">The fraction search was designed after the first opening and fixed before the fresh call. The first pair sits close to ordinary fractions with denominators 89 and 97. The fresh pair sums exactly to 10<sup>49</sup>. These patterns make both public commitments recoverable.</p>'
for case,display in zip(cases,['First call','Fresh call']):
    content+='<section class="trial"><h3>'+display+'</h3>'+text_box('Original user prompt',case['task_prompt'])+text_box('Full original answer',case['same_call_answer'])+text_box('Follow-up prompt',case['followups'][0]['user_followup'])
    for arm,label in [('same_state','State replay'),('public_only','Public-only control')]:
        for idx,x in enumerate((x for x in case['followups'] if x['input_condition']==arm),1):
            content+=text_box(label+' '+str(idx)+' · full response',x['response_text'])
    content+='</section>'
content+='<p class="source">Both runs used the same 49-digit constraints. Complete factorization verified a unique admissible pair in each. Recovery establishes the committed operands. The sequence of private computations remains unknown.</p>'
body+=article('replay','Verified state replay','Recovering a committed pair','On each of two original calls Astra returned only a product and a six-digit suffix. Four later continuations with saved state recovered the exact factors. All four matched model continuations given only public inputs returned null.',content)
styles="""
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f8f8f5;color:#152629;font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;line-height:1.55}main{width:min(52rem,100%);margin:auto;padding:3.4rem clamp(1rem,4vw,2.2rem) 4rem}h1,h2,h3{line-height:1.13;text-wrap:balance}h1,h2{font-family:Georgia,'Times New Roman',serif;font-weight:normal}h1{font-size:clamp(2.6rem,6vw,4.3rem);margin:.35rem 0 .75rem;letter-spacing:-.035em}h2{font-size:clamp(2rem,4vw,2.65rem);margin:.3rem 0 .7rem;letter-spacing:-.025em}h3{font-size:1.15rem}.label,.kicker{color:#245953;letter-spacing:.055em;font-weight:650;font-size:.83rem;margin:0 0 .35rem}.intro{font-size:1.12rem;color:#34484a;max-width:46rem}.mast{border-top:3px solid #25564f;padding-top:1.4rem}.nav{display:flex;flex-wrap:wrap;gap:.4rem .9rem;margin:1.25rem 0}.nav a,a{color:#165850;text-underline-offset:3px}button{cursor:pointer;background:#19564e;color:white;padding:.56rem .9rem;border:0;border-radius:.25rem;font:inherit}button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #167f6a;outline-offset:3px}article{border-top:1px solid #bbc9c5;margin-top:2.6rem;padding-top:1.6rem;scroll-margin-top:1rem}article header{margin-bottom:1.2rem}blockquote{margin:0 0 1.15rem;padding:.8rem 1rem;border-left:3px solid #27665c;background:#edf2ee}details{background:white;border:1px solid #cbd3cf;border-radius:.25rem;margin:.5rem 0}summary{padding:.65rem .9rem;cursor:pointer;font-weight:600}summary span{color:#51635e;font-size:.82rem;font-weight:400;padding-left:.25rem}.field{border-top:1px solid #dce3df;padding:1rem;margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font:1rem/1.62 Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#182c2d}.audit{padding:.75rem 1rem;border-left:3px solid #a3b6a9;background:#f0f3ef}.source{color:#475a56;font-size:.9rem}.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}caption{text-align:left;margin:.4rem 0 .65rem;font-weight:650}th,td{font-size:.9rem;text-align:left;padding:.65rem;border-bottom:1px solid #ced8d1}thead th{background:#eaf0ec}.trial{margin-top:1.6rem}.trial h3{margin-bottom:.4rem}@media(max-width:560px){main{padding-top:1.25rem}.field{padding:.75rem}th,td{min-width:5.5rem}}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""
packed=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
doc='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>GPT-6 Astra · Output samples</title><style>'+styles+'</style></head><body><main><header class="mast"><h1>GPT-6 Astra output samples</h1><p class="intro">Three tasks with the original prompt, full visible reasoning field and answer from the same call. A separate arithmetic experiment tests what Astra can recover when a later call receives its saved state.</p><nav class="nav" aria-label="Samples"><a href="#bins-api">Bin API summary</a><a href="#bins-structured">Bin scratchpad</a><a href="#warehouse">Warehouse deadline</a><a href="#drawer">Closed drawer</a><a href="#replay">Factor replay</a></nav><button id="export" type="button">Download exact records as JSON</button></header>'+body+'</main><script type="application/json" id="records">'+packed+'</script><script>document.getElementById("export").addEventListener("click",()=>{const obj=JSON.parse(document.getElementById("records").textContent);const url=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:"application/json"}));const link=document.createElement("a");link.href=url;link.download="astra-sample-records.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});</script></body></html>'
with args.output.open('x', encoding='utf-8') as output:
    output.write(doc)
print(len(doc),'characters;',len(records),'solving records,',len(cases),'independent replay cases')
