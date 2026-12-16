"""No inference. Join archived test receipts to the published episode. Only derived statistics in output."""
from match import *
import statistics, random, string
study=aud/'evidence-study'
sys.path.insert(0,str(study))
from analysis import Tri,crop,words,records,models
os.chdir(here)
def csvrows(p):return list(csv.DictReader(p.open()))
for d in [study,aud/'public-review-16']:
 for l in (d/'SHA256SUMS').read_text().splitlines():
  h,f=l.split(None,1)
  if f in {'assessment.csv','receipts.csv','channel.csv','suffix-comparisons.csv','results.json'}:assert sha((d/f).read_bytes())==h
tr=[Tri([crop(r[k])for r in records]) for k in ('direct','answer')]
weights=[dict(t=dict(z.tri),b=dict(z.bi)) for z in tr]
def fit(s,k):
 a=crop(s,k)
 if a is None:return None
 q=[z.bits(a) for z in tr]
 return [round(z,10) for z in q]
def score(s):return s[1]-s[0]
cases=csvrows(aud/'public-review-16'/'assessment.csv')
rc=csvrows(aud/'public-review-16'/'receipts.csv')
assert len(rc)==96
a=[x for x in rc if x['arm']=='blank']
assert len(a)==48 and all(x['blank']=='True' for x in a)
def trial(n):
 aa=sorted([x for x in cases if int(x['turn'])==n and x['arm']=='public'],key=lambda x:int(x['trial']))
 assert len(aa)==3
 ret=[]
 for x in aa:
  b=next(r for r in rc if int(r['turn'])==n and r['trial']==x['trial'] and r['arm']=='state')
  props=[x[i]=='True' for i in ['chosen_xyz','grip','duration','alternative_xyz','alternative_grip']]
  assert all(props[:3])==(x['timed']=='True') and all(props)==(x['strict']=='True')
  ret.append(3 if all(props) else 2 if all(props[:3]) else 0 if b['blank']=='True' else 1)
 return ret
# Manual evidence locations within the public replay strings. No nonpublic passages emitted.
notes={
 2:('The approach specifies the open grip and timing. Several distances appear before the 370 mm option is rejected.',[(11669,11801),(33992,34216)]),
 4:('The 1.2 s alignment holds the grip. The steeper alternative would lower the hand by 188 mm.',[(2869,3656),(5857,6009)]),
 6:('The contrast is between holding and closing during the same descent. The earlier approach is described inaccurately.',[(2508,3004)]),
 7:('The gripper closes in place. The passage omits the command duration and considers a different lift.',[(624,966),(967,1666)]),
 9:('The 140 mm lift and timing match. The diagonal alternative lacks its full vector and grip.',[(2631,2849)]),
 10:('The transfer, hold and duration match. The alternative only specifies the change along one axis.',[(3837,4012),(4920,4988)]),
 12:('The text keeps the fingers closed. This is consistent with holding, but it does not distinguish hold from a new close command.',[(5882,6637)]),
 13:('The text explicitly opens the gripper over half a second with no translation. It does not give the recorded alternative.',[(1007,1076)]),
 14:('The text treats withdrawal as complete. The recorded call still has to lift the hand by 120 mm.',[])
}
review=load(Path(os.environ['pairdir'])/'movement-audit.json')
assert review['grades']['private_preview']==[8,7,3]
rr=[]
for t in run['turns']:
 n=t['n'];text=t['replay'];p=provider.get(n,'')
 tests={k:[fit(p,k),fit(text,k),fit(replays[n],k)] for k in [32,48,64,96,128]}
 r=dict(n=n,name=t['title'],at=t['decision'],words=[len(words(p)),len(words(text))],style=tests,digest=sha(text),reference=sha(p) if p else None)
 if n in moves:
  z=next(a for a in review['records'] if a['turn']==n)
  assert z['command']==run['events'][t['events'][0]]['args']
  assert z['rejected_mm']==refs[n]['alt'] and z['rejected_grip']==refs[n]['ag']
  r.update(refs[n],idx=t['events'][0],judged=z['scores']['private_preview'],note=notes[n][0],bounds=notes[n][1],trials=trial(n))
 rr.append(r)
m=[r for r in rr if 'idx'in r]
assert sum(z>=2 for r in m for z in r['trials'])==23 and sum(z==3 for r in m for z in r['trials'])==17
assert sum(z==0 for r in m for z in r['trials'])==3
ac=csvrows(study/'channel.csv')
sc=csvrows(study/'suffix-comparisons.csv')
paired=[x for x in sc if x['arm']=='continuation']
assert len(ac)==len(paired)==25
bench=[]
for a,b,rrr in zip(ac,paired,records):
 assert int(a['id'])==int(b['id'])==rrr['id']
 z=models[rrr['topic']]
 assert abs(z(crop(rrr['direct']))-float(a['direct_score']))<1e-10 and abs(z(crop(rrr['answer']))-float(a['answer_score']))<1e-10
 ref=load(study/'open'/('%02d-continuation.json'%rrr['id']))
 assert ref['source_token_ids']==rrr['ids'][160:352] and len(ref['token_ids'])==192
 assert ref['token_ids']!=ref['source_token_ids'] and b['same_tokens']=='False'
 assert abs(z(crop(ref['source']))-float(b['ref_style']))<1e-10 and abs(z(crop(ref['text']))-float(b['sample_style']))<1e-10
 bench.append(dict(id=int(a['id']),group=a['topic'],working=float(a['direct_score']),answer=float(a['answer_score']),known=float(b['ref_style']),continuation=float(b['sample_style']),exact=False))
def auc(x,y):
 return sum((a[x]>b[y])+.5*(a[x]==b[y]) for a in bench for b in bench)/(len(bench)**2)
assert auc('working','answer')==.9888 and auc('known','continuation')==.4848
pairings=load('pairings.json')
for k,v in pairings.items():
 assert test(v['ids'],k!='all')==v
for k in [32,48,64,96,128]:
 active=[r['style'][k] for r in rr if all(r['style'][k][:2])]
 print(k,len(active),sum(score(b)>score(a) for a,b,c in active),sum(score(b)>0 for a,b,c in active))
meta=dict(base=(job/'address.txt').read_text().strip(),site=sha(site.read_bytes()),stamp='16 Dec 2026',turns=rr,pairs=pairings,bench=bench,weights=weights)
Path('summary.json').write_text(json.dumps(meta,separators=(',',':'),ensure_ascii=False))
print('Metrics checked',len(rr),[r['trials'] for r in m],len(Path('summary.json').read_bytes()))
