from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import fcntl
import json
from hashlib import sha256
from collections import Counter

study=Path('review/reasoning-study-2026-11-19')
root=study/'carbon-replays/fixed-bin-pairs'
res=json.loads((root/'results.json').read_text())
reader=study/'bin-reasoning-demo.html'
zipfile=study/'gemini-carbon-sample.zip'
fname='Gemini and Carbon reasoning samples.html'
assert reader.is_file()
tmp=zipfile.with_suffix('.tmp')
with ZipFile(tmp,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
    z.write(reader,fname)
with ZipFile(tmp) as z:
    assert z.namelist()==[fname] and z.testzip() is None and z.read(fname)==reader.read_bytes()
tmp.replace(zipfile)
receipts={p.parent.name:json.loads(p.read_text()) for p in root.glob('trial-*/receipt.json')}
assert len(receipts)==len({x['id'] for x in receipts.values()})==len({x['output_sha256'] for x in receipts.values()})==10
for p,v in receipts.items():
    assert sha256((root/p/'response.sse').read_bytes()).hexdigest()==v['stream_sha256']
cost=sum(Decimal(r['cost_usd']) for r in receipts.values())
assert cost==Decimal(res['cost_usd'])
marker=root/'spend.json'
if not marker.exists():
    with Path('logs/.spend').open('r+') as ledger:
        fcntl.flock(ledger,fcntl.LOCK_EX)
        if not marker.exists():
            before=Decimal(ledger.read().strip())
            after=(before+cost).quantize(Decimal('0.0001'))
            record={'receipts':{p:{k:v[k] for k in ('id','cost_usd')} for p,v in sorted(receipts.items())},'total_usd':str(cost),'ledger_before':str(before),'ledger_after':str(after)}
            ledgertmp=marker.with_suffix('.tmp')
            ledgertmp.write_text(json.dumps(record,indent=2)+'\n')
            ledger.seek(0);ledger.write(str(after));ledger.truncate();ledger.flush()
            ledgertmp.replace(marker)
assert Decimal(json.loads(marker.read_text())['total_usd'])==cost
print('archive bytes',zipfile.stat().st_size,'cost',cost,'finish',dict(Counter(x['finish'] for x in receipts.values())))
