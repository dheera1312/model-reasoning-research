"""Compare already separated, held-out public spans. No generation or length targeting."""
from collections import Counter
from hashlib import sha256
from itertools import takewhile


def distance(a, b):
    """Levenshtein distance via Myers' bit vectors with unit edit costs."""
    if len(a) > len(b):
        a, b = b, a
    if not a:
        return len(b)
    masks = {}
    for i, x in enumerate(a):
        masks[x] = masks.get(x, 0) | (1 << i)
    high = 1 << (len(a) - 1)
    bits = (1 << len(a)) - 1
    positive, negative, edits = bits, 0, len(a)
    for y in b:
        eq = masks.get(y, 0)
        vertical = eq | negative
        horizontal = (((eq & positive) + positive) ^ positive) | eq
        add = negative | ~(horizontal | positive)
        sub = positive & horizontal
        edits += int(bool(add & high)) - int(bool(sub & high))
        add = (add << 1) | 1
        sub <<= 1
        positive = (sub | ~(vertical | add)) & bits
        negative = add & vertical
    return edits


def _metrics(ref, pred, unit):
    edits = distance(ref, pred)
    return {f"ref_{unit}s": len(ref), f"pred_{unit}s": len(pred),
            f"{unit}_edits": edits, f"{unit}_error_rate": edits / len(ref),
            f"{unit}_exact": ref == pred,
            f"{unit}_common_start": sum(1 for _ in takewhile(lambda p: p[0] == p[1],
                                                             zip(ref, pred)))}


def compare(ref_text, pred_text, ref_ids=None, pred_ids=None):
    """Missing predictions count as deletions. IDs must use the same pinned tokenizer."""
    if not isinstance(ref_text, str) or not ref_text.split():
        raise ValueError("Need a nonempty reference")
    if pred_text is not None and not isinstance(pred_text, str):
        raise ValueError("Invalid candidate")
    if (ref_ids is None) != (pred_ids is None):
        raise ValueError("Supply both sampled sequences or neither")
    pred = '' if pred_text is None else pred_text
    a, b = ref_text.split(), pred.split()
    out = dict(missing=pred_text is None, byte_exact=ref_text.encode() == pred.encode(),
               ref_sha256=sha256(ref_text.encode()).hexdigest(),
               pred_sha256=sha256(pred.encode()).hexdigest() if pred_text is not None else None,
               word_f1=2 * sum((Counter(a) & Counter(b)).values()) / (len(a) + len(b)),
               **_metrics(a, b, 'word'))
    if ref_ids is not None:
        if (not ref_ids or any(type(s) is not list or any(type(x) is not int or x < 0 for x in s)
                               for s in (ref_ids, pred_ids)) or (pred_text is None and pred_ids)):
            raise ValueError('Invalid sampled IDs')
        out.update(_metrics(ref_ids, pred_ids, 'token'))
    return out


def aggregate(rows):
    """Micro error rates. Equality can only be credited for uncensored spans."""
    scored = [r for r in rows if 'byte_exact' in r]
    full = [r for r in scored if not r.get('missing') and r.get('complete', True)]
    result = dict(planned=len(rows), observed_spans=len(scored), complete=len(full),
                  missing=sum(bool(r.get('missing')) for r in rows),
                  byte_exact=sum(r['byte_exact'] for r in full))
    for unit in ('word', 'token'):
        items = [r for r in scored if unit + '_edits' in r]
        if items:
            n = sum(r['ref_' + unit + 's'] for r in items)
            edits = sum(r[unit + '_edits'] for r in items)
            result.update({unit + '_rows': len(items), 'ref_' + unit + 's': n,
                           'pred_' + unit + 's': sum(r['pred_' + unit + 's'] for r in items),
                           unit + '_edits': edits, unit + '_error_rate': edits / n,
                           unit + '_exact': sum(r.get(unit + '_exact', False) for r in full)})
    return result

