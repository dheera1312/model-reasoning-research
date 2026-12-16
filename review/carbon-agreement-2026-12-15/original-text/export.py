import json,csv,hashlib,collections,os
from pathlib import Path as P
os.umask(0o077)
wd=P(__file__).resolve().parent
os.chdir(wd)
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(p.read_bytes())
records=[]; index=[]
for x in csv.DictReader(open('../../astra-five-private/quality/sources.csv')):
 slug,model=x['run'].split('-')
 if model not in ('carbon','astra'):continue
 folder=P(x['path']);file=folder/'result.json'
 assert sha(file.read_bytes())==x['sha256']
 ts=load(file)['turns']
 v=json.loads(P('../../client12/site/data/'+x['run']+'.js').read_text().split('=',1)[1].strip().rstrip(';')) if model=='carbon' else None
 ordinal=0
 for t in ts:
  n=t['turn'];src=folder/('%03d.response.json'%n);d=load(src)
  if model=='carbon':
   msg=d['choices'][0]['message'];parts=[msg['reasoning']] if msg.get('reasoning') else []
   field='choices[0].message.reasoning'; calls=[(k['id'],k['function']['name'],k['function']['arguments'])for k in msg.get('tool_calls')or []]
   viewer='exact'if v['turns'][n-1]['parts']==parts else 'different'
  else:
   parts=[e['text']for out in d['output']if out.get('type')=='reasoning'for e in out.get('summary',[])if e.get('text','').strip()]
   field='output[type=reasoning].summary[].text';calls=[(k['call_id'],k['name'],k['arguments'])for k in d['output'] if k.get('type')=='function_call'];viewer='not in shared viewer'
  assert parts==t['provider_parts']
  assert d['id']==t['generation_id'] and len(calls)==len(t['calls'])
  cc=[]
  for (i,name,a),c in zip(calls,t['calls']):
   ordinal+=1
   assert i==c['id']and name==c['tool']
   is_move=name.endswith('apply_end_effector_delta')
   if is_move:
    assert c['result']['command']['state']=='completed'
    assert all(json.loads(a)[k]==val for k,val in c['physical'].items())
   cc.append(dict(call=ordinal,tool=name,movement=is_move,arguments=c.get('physical',{})))
  txt=[dict(text=s,sha256_utf8=sha(s.encode('utf8')))for s in parts]
  records.append(dict(layout=slug,model=d['model'],turn=n,source_response_sha256=sha(src.read_bytes()),calls=cc,visible_field=field,original_segments=txt))
  index.append(dict(layout=slug,model=model,turn=n,call_numbers=' '.join(str(c['call'])for c in cc),movements=sum(c['movement'] for c in cc),segments=len(parts),chars=sum(map(len,parts)),matches_shared_viewer=viewer))
assert len(set((r['layout'],r['model'],r['turn'])for r in records))==len(records)
outfile=P('provider-text.json')
outfile.write_text(json.dumps(records,indent=2,ensure_ascii=False)+'\n')
assert load(outfile)==records
for r in load(outfile):
 for seg in r['original_segments']:assert sha(seg['text'].encode())==seg['sha256_utf8']
with open('index.csv','w')as f:
 w=csv.DictWriter(f,fieldnames=index[0].keys());w.writeheader();w.writerows(index)
for mod in ('carbon','astra'):
 allm=[r for r in index if r['model']==mod];mv=[r for r in allm if r['movements']];print(mod,'turns',len(allm),'with text',sum(bool(r['chars'])for r in allm),'calls',sum(len(r['call_numbers'].split())for r in allm),'mv',len(mv),sum(bool(r['chars'])for r in mv),sum(r['matches_shared_viewer']=='exact'for r in mv),'chars',sum(r['chars'] for r in mv))
q=next(r for r in records if r['layout']=='ramekin'and 'carbon' in r['model']and r['turn']==2)
assert not q['calls'] and len(q['original_segments'][0]['text'])==20654
assert all(word not in outfile.read_text()for word in ('encrypted_content','reasoning.encrypted','"scratchpad":','"operator_note":'))
