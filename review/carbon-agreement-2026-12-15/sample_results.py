from pathlib import Path
from itertools import combinations
import json,csv
samples=json.load(open('current.json'))
scores={}
for k in range(1,4):
 f=Path(f'direct{k}.csv')
 if not f.exists():continue
 rows=list(csv.DictReader(f.open()))
 assert all(None not in e and int(e['tradeoff'])<=int(e['shared']) and e['shared']in ('1','0')and e['tradeoff']in('1','0')for e in rows)
 assert len(rows)==43 and set(int(t['id'])for t in rows)==set(range(1,44))
 scores[k]={int(t['id']):t for t in rows}
 print(k,len(rows),sum(int(t['shared'])for t in rows),sum(int(t['tradeoff'])for t in rows))
if len(scores)<3:raise SystemExit('Still awaiting a rater')
out=[]
for r in samples:
 ix=r['id']
 z={q:r[q]for q in ['id','run','n','turn','trim']}
 for a in ('shared','tradeoff'):
  vals=''.join(scores[k][ix][a]for k in scores)
  z[a+'_votes']=vals;z[a]=int(vals.count('1')>=2)
 for k in scores:z[f'v{k}']=scores[k][ix]['evidence']
 out.append(z)
with open('current-grades.csv','w')as f:
 w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(sorted(out,key=lambda o:(o['run'],o['n'])))
for group in sorted(set(t['run']for t in out))+['all','untrimmed']:
 rr=[t for t in out if group in ('all',t['run']) or (group=='untrimmed' and t['trim']==0)]
 print(group,len(rr), *[(sum(x[a] for x in rr),sum(x[a+'_votes']=='111'for x in rr),sum(x[a+'_votes']in ('000','111')for x in rr))for a in ('shared','tradeoff')])
