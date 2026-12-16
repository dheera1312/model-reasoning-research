from pathlib import Path as P
import json,random,csv,re,hashlib
root=P(__file__).resolve().parent
lab=root.parents[1]/'bowl-three-models-2026-12-11/five-detailed-2026-12-12'
base=lab/'review/decision-proof-2026-12-14/targeted-2026-12-14'
read=lambda p:json.loads(p.read_bytes())
def show(p,v): (root/p).write_text(json.dumps(v,ensure_ascii=False,indent=2))
def parse(txt):return json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',txt.strip()))
snap=lambda x:hashlib.sha256(x.encode()).hexdigest()
dataset=[]; proofs=[]
for case,d in read(base/'timing/confirm-words/sources.json').items():
 if not case.startswith('car-'):continue
 run=d['run'];sc=run.split('-')[0];n=d['call'];h=lab/sc/'carbon'
 t,c=[(t,c)for t in read(h/'result.json')['turns']for c in t['calls']][n-1]
 assert c['physical']==d['recorded']and c['result']['command']['state']=='completed'and len(t['calls'])==1
 origin=read(h/f"{t['turn']:03}.response.json")
 msg=origin['choices'][0]['message'];call,=msg['tool_calls'];args=json.loads(call['function']['arguments'])
 assert args==c['arguments']and call['id']==c['id']
 s=args['scratchpad'];native=msg['reasoning']
 assert s and native and t['provider_parts']==[native]
 sig=[a for a in msg['reasoning_details']if a['type']=='reasoning.encrypted'];assert len(sig)==1
 proof=dict(case=case,n=n,turn=t['turn'],model=origin['model'],scratchpad=snap(s),provider=snap(native))
 candidates=[]
 for r in [1,2]:
  def slot(tag):return base/f'confirm/fields-{r}-{case}-{tag}'
  a,b=[read(slot(tag)/'request.json')for tag in ('A','none')]
  assert a['messages'][1].pop('reasoning_details')==sig
  assert a==b and len(a['messages'])==4
  assert json.loads(a['messages'][1]['tool_calls'][0]['function']['arguments'])==c['physical']
  assert not any(x in json.dumps(a,ensure_ascii=False)for x in [s,native,args['decision_explanation'],args['operator_note']['alternative'],'scratchpad','decision_explanation'])
  for tag in ('A','none'):
   o=read(slot(tag)/'response.json')
   m=o['choices'][0];assert m['finish_reason']=='stop'
   y=parse(m['message']['content'])
   pr=args['prediction']
   alt=y['alternative_mm']==pr['alternative_translation_mm']and y['alternative_grip']==pr['alternative_gripper']
   num=alt and y['predicted_alternative_bowl_mm']==pr['alternative_bowl_delta_mm']
   candidates.append(dict(arm=tag,rep=r,text=y['reason'],alt=alt,joint=num,ref=snap(y['reason'])))
 lf=root.parent/'client12/site/data'/f'{run}.js'
 v=json.loads(lf.read_text().split('=',1)[1].strip().rstrip(';'))
 proof['viewer_same_call']=any(e.get('args')==c['physical']and e.get('worksheet')==s for e in v['events'])
 proofs.append(proof);dataset.append(dict(case=case,call=n,ref=s,provider=native,candidates=candidates))
assert len(dataset)==10
show('sources.json',proofs);show('study.json',dataset)
for k in range(1,4):
 rng=random.Random(43781+k*47);items=dataset.copy();rng.shuffle(items)
 page=[];key={};idx=0
 for ex in items:
  idx+=1;pool=ex['candidates'].copy();rng.shuffle(pool)
  parts=[f"CASE {idx:02}","REFERENCE\n"+ex['ref'],"PASSAGE\n"+ex['provider']]
  for j,y in enumerate(pool):
   parts.append('REPLY '+str(j+1)+'\n'+y['text']);key[f'{idx}.{j+1}']=[ex['case'],y['rep'],y['arm']]
  page.append('\n\n'.join(parts))
 (root/f'blind{k}.txt').write_text('\n\n'.join(page)+'\n')
 show(f'key{k}.json',key)
print([(x['case'],x['viewer_same_call'])for x in proofs])
