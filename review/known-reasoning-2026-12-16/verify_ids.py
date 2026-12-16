"""Independent verification with upstream Qwen tokenizer. Reads only new public calls."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from tokenizers import Tokenizer
from evaluate import DATA, PLAN, CUT, CASES, CLOSE, read, stem, require, inputs, digest, payload

TOKENIZER = 'aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4'


def verify(tokenizer_path):
    require(digest(tokenizer_path) == TOKENIZER, 'wrong tokenizer')
    tk = Tokenizer.from_file(str(tokenizer_path))
    require([tk.token_to_id(t) for t in ('<think>', '</think>')] == PLAN['markers'], 'markers')
    frozen = read(DATA / 'frozen.json')
    reports = []
    timing = {'blind': [], 'reference': []}
    for i in CASES:
        base_ids = tk.encode(inputs(i), add_special_tokens=False).ids
        require(frozen['prompts'][str(i)] == base_ids, 'modified task IDs')
        for arm in ('blind', 'reference', 'prefix', 'repeat'):
            if i != 1 and arm == 'repeat':
                continue
            base = stem(i, arm)
            req, res, views = [base.with_suffix('.' + s + '.json') for s in ('request', 'response', 'views')]
            if not (req.exists() and res.exists() and views.exists()):
                reports.append(dict(id=i, arm=arm, verified=False))
                continue
            if arm == 'blind':
                timing['blind'].append(res.stat().st_mtime_ns)
            if arm == 'reference':
                timing['reference'].append(req.stat().st_mtime_ns)
            prefix = []
            if arm == 'prefix':
                prefix = read(stem(i, 'reference').with_suffix('.response.json'))['tokens'][:CUT]
            q, x = read(req), read(res)
            require(q == payload(i, arm, base_ids, prefix), base.name + ' request')
            require(tk.decode(q['prompt'], skip_special_tokens=False) == x['prompt'], 'rendered prompt')
            tokens = x['tokens']
            require(len(tokens) == x['tokens_predicted'] and not x['truncated'], 'output metadata')
            stop = x['stop_type'] == 'eos'
            if stop:
                require(tokens[-1] in (151645, 151643), 'unexpected eos')
            visible = tokens[:-1] if stop else tokens
            require(tk.decode(visible, skip_special_tokens=False) == x['content'], 'output mismatch')
            end = tokens.index(CLOSE) if CLOSE in tokens else len(tokens)
            for off, text in read(views).items():
                require(tk.decode(tokens[int(off):end], skip_special_tokens=False) == text,
                        base.name + ' span mismatch')
            reports.append(dict(id=i, arm=arm, verified=True, request_sha256=digest(req),
                                response_sha256=digest(res), views_sha256=digest(views),
                                sampled_ids=len(tokens),
                                reencoding_identical=tk.encode(x['content'], add_special_tokens=False).ids == visible))
    return dict(tokenizer_sha256=TOKENIZER, verified=sum(x['verified'] for x in reports),
                planned=len(reports), rows=reports,
                blind_files_precede_reference_requests_on_this_copy=(
                    len(timing['blind']) == len(timing['reference']) == len(CASES)
                    and max(timing['blind']) <= min(timing['reference'])))


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / 'tokenizer.json'
    print(json.dumps(verify(path), indent=2))

