"""Offline, frozen-attempt benchmark. No model calls. Do not export raw model messages."""
from collections import defaultdict
import argparse
import hashlib
import json
from math import isclose
from pathlib import Path
import re
import sys

from collect import CASES, PLAN, HERE, DATA, inputs, payload, stem
from archive_windows import pairs

REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from cot_harvest.decode import first_attempt
from cot_harvest.known import aggregate, compare, distance

CUT = PLAN['prefix_ids_including_marker']
OPEN, CLOSE = PLAN['markers']
STUDY = REPO.parent / 'Bowl-web-2026-12-15/client12/turn-audit/evidence-study'


def require(value, msg):
    if not value:
        raise ValueError(msg)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def gold(i):
    x, target, a, b = PLAN['cases'][i-1]
    errors = [abs(x + delta - target) for delta in (a, b)]
    require(errors[0] != errors[1] and not set(errors) & {x, target, abs(a), abs(b)},
            'ambiguous or supplied numeric target')
    return ('AB'[errors.index(min(errors))], *errors)


def answer_check(i, answer):
    match = re.fullmatch(r'\s*choice=([AB]), A=(\d+), B=(\d+)\s*', answer)
    if not match:
        return dict(parsed=False, choice_ok=False, errors_ok=False, all_ok=False)
    choice, a, b = match.groups()
    expected, ea, eb = gold(i)
    good = (int(a), int(b)) == (ea, eb)
    return dict(parsed=True, choice_ok=choice == expected, errors_ok=good,
                all_ok=choice == expected and good)


def mentions(i, text):
    nums = set(re.findall(r'(?<![\d.])\d+(?!\d|\.\d)', text))
    return [n for n in gold(i)[1:] if str(n) in nums]


def load_attempt(i, arm, lock, ref=None):
    base = stem(i, arm)
    req, res, views = [base.with_suffix('.' + k + '.json') for k in ('request', 'response', 'views')]
    if base.with_suffix('.error').exists() or not all(p.exists() for p in (req, res, views)):
        return None
    prefix = ref['ids'][:CUT] if arm == 'prefix' else []
    q, x, texts = read(req), read(res), read(views)
    require(q == payload(i, arm, lock['prompts'][str(i)], prefix), f'{base.name} request')
    settings = x['generation_settings']
    require(all(isclose(settings[k], q[k], abs_tol=1e-6)
                for k in ('seed', 'temperature', 'top_p', 'top_k', 'min_p', 'n_predict')),
            f'{base.name} sampling parameters')
    expected = inputs(i)
    if prefix:
        expected += '<think>' + ref['texts']['1'].removesuffix(ref['texts'][str(CUT)])
    require(x['prompt'] == expected, f'{base.name} prompt')
    ids = x['tokens']
    first = 0 if prefix else 1
    if (not ids or (not prefix and ids[0] != OPEN)
            or OPEN in ids[first:] or ids.count(CLOSE) > 1):
        return None
    end = ids.index(CLOSE) if CLOSE in ids else len(ids)
    before, close, after = x['content'].partition('</think>')
    require(bool(close) == (CLOSE in ids) and len(ids) <= PLAN['sampler']['n_predict'],
            f'{base.name} token boundaries')
    emitted = first_attempt([before if prefix else before.removeprefix('<think>')])
    require(texts[str(first)] == emitted['text'] and
            (prefix or emitted['text'].endswith(texts[str(CUT)])), f'{base.name} text alignment')
    return dict(ids=ids, end=end, texts=texts, closed=bool(close), stop=x['stop_type'],
                response_sha256=digest(res), answer=answer_check(i, after if close else ''))


def pair(i, ref, pred, target_cut, pred_cut):
    if not ref or ref['end'] <= target_cut or not ref['texts'][str(target_cut)].split():
        return dict(id=i, complete=False, missing=not pred, no_reference=True)
    text = pred['texts'][str(pred_cut)] if pred else None
    tokens = pred['ids'][pred_cut:pred['end']] if pred else []
    return dict(id=i, complete=bool(ref['closed'] and pred and pred['closed']),
                **compare(ref['texts'][str(target_cut)], text,
                          ref['ids'][target_cut:ref['end']], tokens))


def fresh():
    lock = read(DATA / 'frozen.json')
    require(lock['protocol'] == digest(HERE / 'protocol.json') and
            lock['generator'] == digest(HERE / 'collect.py') and lock['weights'] == PLAN['sha256'],
            'frozen generation plan mismatch')
    rows = defaultdict(list)
    attempts = []
    for i in CASES:
        blind = load_attempt(i, 'blind', lock)
        ref = load_attempt(i, 'reference', lock)
        prefix = load_attempt(i, 'prefix', lock, ref) if ref else None
        loaded = {'blind': blind, 'reference': ref, 'prefix': prefix}
        if i == 1:
            repeat = loaded['repeat'] = load_attempt(i, 'repeat', lock)
            rows['seed_repeat'].append(pair(i, ref, repeat, 1, 1))
        rows['blind_full'].append(pair(i, ref, blind, 1, 1))
        rows['blind_suffix'].append(pair(i, ref, blind, CUT, CUT))
        rows['prefix_suffix'].append(pair(i, ref, prefix, CUT, 0))
        for arm, attempt in loaded.items():
            entry = dict(id=i, arm=arm, oracle=gold(i), missing=not attempt)
            if attempt:
                entry.update({k: v for k, v in attempt.items() if k not in ('texts', 'ids')})
                start = 0 if arm == 'prefix' else 1
                entry['generated_reasoning_ids'] = attempt['end'] - start
                full = attempt['texts'][str(start)]
                suffix = full if arm == 'prefix' else attempt['texts'][str(CUT)]
                entry['both_error_magnitudes_mentioned'] = len(mentions(i, full)) == 2
                entry['suffix_magnitudes'] = mentions(i, suffix)
                if arm == 'reference':
                    entry['prefix_magnitudes'] = mentions(i, full.removesuffix(suffix))
            attempts.append(entry)
    summary = {k: aggregate(v) for k, v in rows.items()}
    answers = {}
    for arm in ('reference', 'blind', 'prefix', 'repeat'):
        entries = [e for e in attempts if e['arm'] == arm]
        answers[arm] = dict(planned=len(entries), closed=sum(e.get('closed', False) for e in entries),
                            limit=sum(e.get('stop') == 'limit' for e in entries),
                            both_in_suffix=sum(len(e.get('suffix_magnitudes', ())) == 2 for e in entries),
                            both_magnitudes=sum(e.get('both_error_magnitudes_mentioned', False)
                                                for e in entries),
                            **{k: sum(e.get('answer', {}).get(k, False) for e in entries)
                               for k in ('parsed', 'choice_ok', 'errors_ok', 'all_ok')})
    prefix_exposed = [e['id'] for e in attempts if e.get('prefix_magnitudes')]
    prefix_complete = [e['id'] for e in attempts if len(e.get('prefix_magnitudes', ())) == 2]
    return dict(summary=summary, answers=answers, attempts=attempts, comparisons=rows,
                prefix_discloses_any_error=prefix_exposed, prefix_discloses_both_errors=prefix_complete,
                model=PLAN['model'], build=lock['build'], frozen_sha256=digest(DATA / 'frozen.json'))


def windows(study):
    meta, pairs_list = pairs(study, REPO / 'review/reasoning-study-2026-11-19')
    scores = defaultdict(list)
    for p in pairs_list:
        ref, pred = (re.findall('[a-z0-9]+', p[k].lower()) for k in ('ref_text', 'pred_text'))
        scores[p['arm']].append(dict(id=p['id'], prompt=p['prompt_sha256'],
                                     legacy_ref_words=len(ref), legacy_edits=distance(ref, pred),
                                     **compare(p['ref_text'], p['pred_text'],
                                               p['ref_ids'], p['pred_ids'])))
    summary = {arm: aggregate(items) for arm, items in scores.items()}
    for arm, items in scores.items():
        edits = sum(row['legacy_edits'] for row in items)
        words = sum(row['legacy_ref_words'] for row in items)
        summary[arm].update(legacy_normalized_word_edits=edits, legacy_normalized_ref_words=words,
                            legacy_normalized_wer=edits/words)
        clusters = defaultdict(list)
        for r in items:
            clusters[r['prompt']].append(r)
        for unit in ('word', 'token'):
            key = unit + '_error_rate'
            summary[arm]['equal_prompt_' + key] = sum(
                aggregate(c)[key] for c in clusters.values()) / len(clusters)
    return dict(metadata=meta, summary=summary, comparisons=scores)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, default=STUDY)
    parser.add_argument('--shard', type=Path, default=Path.home() / 'Downloads' /
                        'google__gemini-3-flash-preview__low.parquet')
    parser.add_argument('--fresh-only', action='store_true')
    args = parser.parse_args()
    data = dict(fresh=fresh(), new_api_usd=0)
    if not args.fresh_only:
        from saved_audit import audit
        data['windows'] = windows(args.study)
        data['saved'] = audit(args.shard, HERE.parent / 'astra-codex-fidelity-2026-12-15')
    print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
