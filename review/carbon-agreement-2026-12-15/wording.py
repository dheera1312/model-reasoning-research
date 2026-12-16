"""Offline descriptive string check on already public, withheld text. No network."""
from pathlib import Path
import re,json,csv,collections
T=Path("/Users/dheeraj/Documents/ChatGPT/Bowl-web-2026-12-15/../bowl-three-models-2026-12-11/five-detailed-2026-12-12/review/decision-proof-2026-12-14/targeted-2026-12-14")
L=T.parents[2]
def load(p):return json.loads(Path(p).read_text())
def words(s):return re.findall(r"[a-z]+(?:'[a-z]+)?|[0-9]+(?:\.[0-9]+)?",s.lower())
def longest(x,y,visible):
 w=words(x);b=' '+' '.join(words(y))+' '
 for n in range(len(w),0,-1):
  for i in range(len(w)-n+1):
   z=' '+' '.join(w[i:i+n])+' '
   if z in b and z not in visible:return n,z.strip()
 return 0,''
rows=[]
for study in load('study.json'):
 case=study['case'];sc=case.split('-')[1]
 t,c=[(t,c)for t in load(L/sc/'carbon/result.json')['turns']for c in t['calls']][study['call']-1]
 a=c['arguments'];assert a['scratchpad']==study['ref'] and study['provider']==t['provider_parts'][0]
 fields={'provider':study['provider'],'worksheet':a['scratchpad'],'explanation':a['decision_explanation'],'alternative_note':a['operator_note']['alternative']}
 for r in study['candidates']:
  q=load(T/'confirm'/f"fields-{r['rep']}-{case}-none/request.json")
  v=' '+' '.join(words(json.dumps(q,ensure_ascii=False)))+' '
  for name,orig in fields.items():
   n,s=longest(r['text'],orig,v)
   rows.append(dict(case=case,repeat=r['rep'],arm=r['arm'],field=name,max_tokens=n,sequence=s,full_original_in_reply=orig in r['text']))
assert len(rows)==160
with open('wording.csv','w')as f:
 w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
for name in fields:
 for arm in ('A','none'):
  rr=[r for r in rows if r['arm']==arm and r['field']==name]
  top=max(rr,key=lambda r:r['max_tokens'])
  print(name,arm,top['case'],top['max_tokens'],top['sequence'],sum(r['full_original_in_reply']for r in rr))
q=load(T/'confirm/quote-scores.json')
print(collections.Counter((x['actor'],x['arm'],x['valid'],x['unavailable'],x['exact'])for x in q))
