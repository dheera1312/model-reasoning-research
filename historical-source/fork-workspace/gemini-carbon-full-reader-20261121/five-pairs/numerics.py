from pathlib import Path
from decimal import Decimal
import json,re
from collections import Counter
root=Path('review/reasoning-study-2026-11-19/carbon-replays/fixed-bin-pairs')
data=json.loads((root/'results.json').read_text())
coords=json.loads((root/'reference.json').read_text())['coords_tenths']
previous=['S3','S4','F4','F1','S1','F3','S2','F2']
for arm in ['with','without']:
 same=0;routes=[]
 for p in data['pairs']:
    g=p[arm];r=g['route'];raw=(root/g['trial']/'output.txt').read_text()
    starts=[0]+[-50 if i.startswith('F') else 50 for i in r[:-1]]
    legs=[abs(start-coords[item]) for start,item in zip(starts,r)]
    assert sum(legs)/10==g['empty_m']
    equations=re.findall(r'((?:(?:\d+\.\d+)\s*\+\s*){7}\d+\.\d+)\s*=\s*(\d+(?:\.\d+)?)',raw)
    matches=any([int(10*Decimal(v)) for v in re.findall(r'\d+\.\d+',lhs)]==legs and Decimal(rhs)*10==sum(legs) for lhs,rhs in equations)
    print(arm,p['pair'],g['trial'],r, 'written-leg-equation-verified',matches)
    routes.append(tuple(r));same+=int(r==previous)
 print(arm,'exact old order',same,'distinct',len(set(routes)))
