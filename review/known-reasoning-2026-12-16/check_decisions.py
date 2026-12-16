"""Blind review of generated public explanations. Store evidence offsets, never quote in results."""
from pathlib import Path
import argparse
import json
import hashlib
import re
from evaluate import CASES, CUT, DATA, HERE, load_attempt, read, gold, require


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def packets():
    lock = read(DATA / 'frozen.json')
    items, lookup = {}, {}
    for i in CASES:
        ref = load_attempt(i, 'reference', lock)
        for arm in ('reference', 'blind', 'prefix'):
            result = ref if arm == 'reference' else load_attempt(i, arm, lock, ref)
            require(result is not None, 'Only run panel after all calls are accounted for')
            text = result['texts']['0' if arm == 'prefix' else '1']
            key = digest(text)[:12]
            require(key not in lookup, 'Non-unique masked ID')
            sentences = [(m.start(), m.end()) for m in re.finditer(
                r'\S.*?(?:[.!?](?=\s|$)|(?=\n|$))', text)]
            items[key] = dict(oracle=gold(i), units=[text[l:r] for l, r in sentences])
            lookup[key] = (i, arm, text, sentences)
    return items, lookup


def resolve(lookup, scores):
    require(set(scores) == set(lookup), 'Incomplete mask')
    rows = []
    for key, (i, arm, text, units) in lookup.items():
        votes = scores[key]
        require(len(votes) == 2, 'Two independent grades required')
        evidence = []
        for span in votes:
            if span is None:
                evidence.append(None)
                continue
            a, b = span
            require(0 <= a <= b < len(units), 'Invalid evidence location')
            left, right = units[a][0], units[b][1]
            evidence.append(dict(start=left, stop=right, sha256=digest(text[left:right])))
        rows.append(dict(id=i, arm=arm, text_sha256=digest(text), evidence=evidence,
                         explicit=all(evidence), agreed=bool(votes[0]) == bool(votes[1])))
    matched = {}
    for arm in ('reference', 'blind', 'prefix'):
        matched[arm] = {r['id'] for r in rows if r['arm'] == arm and r['explicit']}
    return dict(rule='Explicit, correctly directed comparison of the two errors. Both reviewers required.',
                reference=len(matched['reference']), agreement=sum(r['agreed'] for r in rows),
                graded=len(rows), blind_matched=len(matched['blind'] & matched['reference']),
                prefix_generated_matched=len(matched['prefix'] & matched['reference']), rows=rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--prepare', action='store_true')
    args = p.parse_args()
    items, lookup = packets()
    if args.prepare:
        with (DATA / 'masked.json').open('x') as f:
            json.dump(items, f, ensure_ascii=False, sort_keys=True)
    else:
        print(json.dumps(resolve(lookup, read(HERE/'grades.json')), indent=2))

