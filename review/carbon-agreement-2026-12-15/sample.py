from pathlib import Path as P
import csv,json,random,hashlib,difflib
H=P(__file__).resolve().parent
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def is_subsequence(a,b):
 it=iter(b)
 return all(ch in it for ch in a)
records=[]
for q in csv.DictReader(open(H.parent/'astra-five-private/quality/sources.csv')):
 if not q['run'].endswith('carbon'):continue
 p=P(q['path'])
 assert hashlib.sha256((p/'result.json').read_bytes()).hexdigest()==q['sha256']
 d=json.load(open(p/'result.json'))
 v=json.loads((H.parent/'client12/site/data'/(q['run']+'.js')).read_text().split('=',1)[1].strip().rstrip(';'))
 for n,(t,c)in enumerate([(t,c)for t in d['turns']for c in t['calls']]):
  if not c['arguments'].get('prediction'):continue
  e=v['events'][n];a=t['provider_parts'];b=v['turns'][e['turn']-1]['parts']
  assert len(t['calls'])==1 and e['turn']==t['turn'] and e['args']==c['physical'] and c['result']['command']['state']=='completed'
  s=e['worksheet'];assert c['arguments']['scratchpad']==s
  m=json.load(open(p/('%03d.response.json'%t['turn'])))['choices'][0]['message']
  call,=m['tool_calls'];assert call['id']==c['id']and json.loads(call['function']['arguments'])['scratchpad']==s
  assert a==[m['reasoning']]and len(b)==1 and is_subsequence(b[0].replace('[…]',''),m['reasoning']) 
  records.append(dict(run=q['run'],n=n+1,turn=t['turn'],ref=s,pub=b[0],digest=sha(m['reasoning']),trim=len(m['reasoning'])-len(b[0])))
assert len(records)==43
random.Random(11723).shuffle(records)
for i,r in enumerate(records,1):r['id']=i
(H/'current.json').write_text(json.dumps(records,indent=2,ensure_ascii=False))
def makefile(name,seq):
 (H/name).write_text('\n\n'.join('CASE '+str(r['id'])+'\nWORKSHEET\n'+r['ref']+'\n\nPASSAGE\n'+r['pub'] for r in seq)+'\n')
for i in range(1,4):
 group=records[:];random.Random(85815+i).shuffle(group)
 for j in range(0,len(group),6):makefile(f'current{i}-{j//6}.txt',group[j:j+6])
print(len(records),sum(x['trim']>0 for x in records))
