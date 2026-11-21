import fcntl,json
from decimal import Decimal
from pathlib import Path
pkg=Path('review/reasoning-study-2026-11-19/carbon-task-responses')
receipts={}
for f in sorted(pkg.glob('*/verification.json')):
    r=json.loads(f.read_bytes(),parse_float=Decimal)
    receipts[f.parent.name]={'generation_id':r['generation_id'],'status':r['status'],'cost_usd':str(r['cost_usd'])}
assert len(receipts)==len({v['generation_id'] for v in receipts.values()})==5
total=sum(Decimal(r['cost_usd']) for r in receipts.values())
out=pkg/'spend.json'
with Path('logs/.spend').open('r+') as ledger:
    fcntl.flock(ledger,fcntl.LOCK_EX)
    if not out.exists():
        before=Decimal(ledger.read().strip());after=(before+total).quantize(Decimal('0.0001'))
        with out.open('x') as f:json.dump({'receipts':receipts,'total_usd':str(total),'ledger_before':str(before),'ledger_after':str(after)},f,indent=2)
        ledger.seek(0);ledger.write(str(after));ledger.truncate()
    else:assert json.loads(out.read_bytes())['receipts']==receipts
print('New paid calls',len(receipts),'total USD',total)
