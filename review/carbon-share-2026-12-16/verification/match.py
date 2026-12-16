from pathlib import Path
import json,os,math,csv,sys,hashlib,itertools,re
from collections import Counter
here=Path(__file__).resolve().parent
job=Path(os.environ['job'])
release=Path(os.environ['release'])
raw=Path(os.environ['source_dir'])
old=Path(os.environ['old'])
aud=Path(os.environ['aud'])
sha=lambda t:hashlib.sha256(t.encode() if isinstance(t,str) else t).hexdigest()
load=lambda p:json.loads(Path(p).read_bytes())
site=next((job/'deploy').rglob('index.html'))
run=json.loads(re.search(rb'window\.RUNS=(.*?);\n',site.read_bytes())[1])['bowl-carbon']
rows=list(csv.DictReader((release/'turn-checks.csv').open()))
arch=load(old/'whole-task-native-decode.json')['responses']
assert load(here.parent/'files.json')['index.html']==sha(site.read_bytes())
moves=[t['n'] for t in run['turns'] if run['events'][t['events'][0]]['name']=='apply_end_effector_delta']
assert len(moves)==9
provider={};replays={};refs={};supplied={};hashes={}
for t in run['turns']:
 n=t['n']; f=raw/f'{n:03d}.response.json'
 assert sha(f.read_bytes())==rows[n-1]['response_sha256']
 d=load(f); assert d['id']==arch[f'{n:03d}']['response_id']
 m=d['choices'][0]['message']
 original=m.get('reasoning') or ''
 assert original=='\n\n'.join(x['text'] for x in m.get('reasoning_details',[]) if x['type']=='reasoning.text')
 txt=t['replay'];prefix=arch[f'{n:03d}']['seed']
 assert txt.startswith(prefix) and len(prefix)>0
 supplied[n]=len(prefix)
 replays[n]=txt[len(prefix):]
 hashes[n]=sha(txt)
 if original:provider[n]=original
 if n in moves:
  cmd=json.loads(m['tool_calls'][0]['function']['arguments'])
  e=run['events'][t['events'][0]]
  assert all(cmd[k]==v for k,v in e['args'].items())
  refs[n]=dict(xyz=[round(v*1000) for v in cmd['translation_m']],grip=cmd['gripper'],seconds=cmd['duration_s'],alt=cmd['prediction']['alternative_translation_mm'],ag=cmd['prediction']['alternative_gripper'])
def counts(text):
 return Counter(re.findall('[a-z]{3,}',text.lower()))
def test(ids,perm=True):
 N=len(ids); df=Counter(k for i in ids for k in counts(provider[i]))
 idf={k:1+math.log((N+1)/(v+1)) for k,v in df.items()}
 def vec(s):
  a={k:(1+math.log(v))*idf[k] for k,v in counts(s).items() if k in df}
  norm=math.sqrt(math.fsum(v*v for v in a.values()))
  return {k:x/norm for k,x in a.items()} if norm>0 else {}
 P=[vec(provider[n]) for n in ids]
 X=[vec(replays[n]) for n in ids]
 matrix=[[math.fsum(v*y.get(k,0) for k,v in x.items()) for y in P] for x in X]
 guesses=[ids[r.index(max(r))] if max(r)>0 and r.count(max(r))==1 else 0 for r in matrix]
 hits=sum(a==b for a,b in zip(ids,guesses))
 obj=dict(ids=ids,cosine=matrix,picks=guesses,correct=hits)
 if perm:
  hist=Counter(sum(a==b for a,b in zip(assignment,guesses)) for assignment in itertools.permutations(ids))
  assert sum(hist.values())==math.factorial(N)
  obj.update(distribution=[hist[j] for j in range(N+1)],permutations=sum(hist.values()),atLeast=sum(v for j,v in hist.items() if j>=hits))
 return obj
if __name__=='__main__':
 o={k:test(ids,k!='all') for k,ids in [('moves',moves),('all',list(provider)),('without2',[x for x in moves if x!=2])]}
 for k,v in o.items():print(k,{a:b for a,b in v.items() if a!='cosine'})
 (here/'pairings.json').write_text(json.dumps(o,indent=2))
