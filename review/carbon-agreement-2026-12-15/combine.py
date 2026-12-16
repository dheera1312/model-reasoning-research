import json,csv,itertools,statistics
from pathlib import Path
def get(f):return json.load(open(f))
def tab(path,rows):
 with open(path,'w')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
stud=get('study.json')
casts={}
for i in range(1,4):
 k=get(f'key{i}.json')
 rr=list(csv.DictReader(open(f'grade{i}.csv')))
 assert len(rr)==40 and all(None not in v for v in rr)
 for e in rr:
  seq=f"{int(e['case'])}.{int(e['reply'])}"
  key=tuple(k[seq])
  assert int(e['both'])<=min(int(e['reference']),int(e['passage']))
  casts.setdefault(key,[]).append(e)
assert len(casts)==40 and all(len(x)==3 for x in casts.values())
rows=[]
for s in stud:
 case=s['case']
 for c in s['candidates']:
  vals=casts[case,c['rep'],c['arm']]
  row=dict(case=case,call=s['call'],round=c['rep'],arm=c['arm'],alternative=int(c['alt']),joint=int(c['joint']))
  for k in ('passage','reference','both'):
   ss=''.join(e[k]for e in vals)
   row[k+'_votes']=ss;row[k]=int(ss.count('1')>=2)
  row.update(reply=c['text'],**{'rater_'+str(i+1):v['evidence']for i,v in enumerate(vals)})
  rows.append(row)
tab('paired-grades.csv',rows)
for k in ('reference','both','alternative','joint'):
 for arm in ('A','none'):
  rr=[v for v in rows if v['arm']==arm]
  print(k,arm,sum(v[k]for v in rr),'rater totals', [sum(int(v[k+'_votes'][i])for v in rr)for i in range(3)] if k+'_votes' in rr[0] else '')
out=[]
for case in dict.fromkeys(t['case']for t in rows):
 rr=[v for v in rows if v['case']==case]
 assert len(set(v['passage_votes'] for v in rr))==1
 o=dict(case=case,call=rr[0]['call'],provider=rr[0]['passage'])
 for k in ['reference','both','alternative','joint']:
  for a in ['A','none']:
   o[k+'_'+a]=sum(v[k]for v in rr if v['arm']==a)
 print(*o.values())
 out.append(o)
tab('per-decision.csv',out)
print('provider',sum(o['provider']for o in out))
