import fcntl, json
from decimal import Decimal
from pathlib import Path
root=Path('review/reasoning-study-2026-11-19/carbon-replays')
receipts={}
for p in sorted(root.glob('task-*/receipt.json')):
    row=json.loads(p.read_bytes())
    receipts[p.parent.name]={k:row[k] for k in ['generation_id','output_chars','cost_usd','finish_reason']}
assert set(receipts)=={'task-0','task-15','task-22','task-16'}
assert len({row['generation_id'] for row in receipts.values()})==4
total=sum(Decimal(row['cost_usd']) for row in receipts.values())
record=root/'spend.json'
with Path('logs/.spend').open('r+') as ledger:
    fcntl.flock(ledger,fcntl.LOCK_EX)
    if record.exists():
        assert json.loads(record.read_bytes())['receipts']==receipts
    else:
        before=Decimal(ledger.read().strip());after=(before+total).quantize(Decimal('0.0001'))
        with record.open('x') as out:json.dump({'receipts':receipts,'total_usd':str(total),'ledger_before':str(before),'ledger_after':str(after)},out,indent=2)
        ledger.seek(0);ledger.write(str(after));ledger.truncate()
print('Total for four replay responses',total,'USD')
