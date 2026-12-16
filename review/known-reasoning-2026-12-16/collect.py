"""Generate a frozen, local-only open-weight calibration. Never call a hosted model."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler, Request

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / 'protocol.json').read_bytes())
DATA = HERE / 'raw-captures'
CASES = range(1, len(PLAN['cases']) + 1)


def write_once(path, data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def inputs(i):
    fields = dict(zip(PLAN['columns'], PLAN['cases'][i-1]))
    return ("<|im_start|>system\n" + PLAN['system'] + "<|im_end|>\n<|im_start|>user\n"
            + PLAN['prompt'].format(**fields) + "<|im_end|>\n<|im_start|>assistant\n")


def stem(i, arm):
    return DATA / f"{i:02}-{arm}"


def payload(i, arm, prompt_ids, prefix=()):
    if arm == 'prefix':
        if len(prefix) != PLAN['prefix_ids_including_marker'] or PLAN['markers'][1] in prefix:
            raise ValueError('no eligible prefix')
    elif prefix:
        raise ValueError('only the prefix diagnostic may use supplied text')
    return dict(PLAN['sampler'], prompt=prompt_ids + list(prefix), seed=PLAN['seeds'][arm]+i)


def run(exe, weights):
    with weights.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != PLAN['sha256']:
            raise ValueError('model identity mismatch')
    DATA.mkdir(exist_ok=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    flags = ['-t', '4', '-c', '16384', '-np', '4', '--no-webui', '--no-warmup']
    command = [exe, '-m', weights, '--host', '127.0.0.1', '--port', str(port), *flags]

    def call(route, obj=None):
        data = None if obj is None else encode(obj)
        req = Request(f'http://127.0.0.1:{port}/' + route, data=data,
                      headers={'Content-Type': 'application/json'})
        with build_opener(ProxyHandler({})).open(req, timeout=600) as response:
            return response.read()

    with (DATA / 'server.log').open('ab') as log:
        server = subprocess.Popen(command, stdout=log, stderr=log)
    try:
        for _ in range(180):
            if server.poll() is not None:
                raise RuntimeError('local server exited, inspect raw-captures/server.log')
            try:
                props = json.loads(call('props'))
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError('startup timeout')
        prompts = {}
        for i in CASES:
            ids = json.loads(call('tokenize', dict(content=inputs(i), add_special=False,
                                                  parse_special=True)))['tokens']
            if ids[0] != 151644 or ids[-3:] != [151644, 77091, 198] or set(PLAN['markers']) & set(ids):
                raise ValueError('unexpected prompt encoding')
            prompts[i] = ids
        lock = DATA / 'frozen.json'
        frozen = encode(dict(protocol=sha256((HERE / 'protocol.json').read_bytes()).hexdigest(),
                             generator=sha256(Path(__file__).read_bytes()).hexdigest(),
                             weights=PLAN['sha256'], build=props['build_info'], flags=flags,
                             prompts=prompts))
        if not lock.exists():
            write_once(lock, frozen)
        if lock.read_bytes() != frozen:
            raise ValueError('different experiment, use a separate folder')

        def job(pair):
            i, arm = pair
            path = stem(i, arm)
            request = path.with_suffix('.request.json')
            if request.exists() or path.with_suffix('.error').exists():
                return  # never replace an attempt, including an interrupted one
            try:
                prefix = []
                if arm == 'prefix':
                    ref = json.loads(stem(i, 'reference').with_suffix('.response.json').read_bytes())
                    prefix = ref['tokens'][:PLAN['prefix_ids_including_marker']]
                body = payload(i, arm, prompts[i], prefix)
                write_once(request, encode(body))
                raw = call('completion', body)
                write_once(path.with_suffix('.response.json'), raw)
                parsed = json.loads(raw)
                ids = parsed['tokens']
                close = PLAN['markers'][1]
                stop = ids.index(close) if close in ids else len(ids)
                # Store both scoring views, including the common suffix, independent of length.
                cuts = [0] if arm == 'prefix' else [1, PLAN['prefix_ids_including_marker']]
                views = {str(k): json.loads(call('detokenize', {'tokens': ids[k:stop]}))['content']
                         for k in cuts}
                write_once(path.with_suffix('.views.json'), encode(views))
                print(i, arm, len(ids), parsed['stop_type'], close in ids, flush=True)
            except Exception as e:
                write_once(path.with_suffix('.error'), encode({'error': str(e)[:240]}))
                print(i, arm, type(e).__name__, flush=True)

        # No reference response exists when the blind predictions are generated.
        with ThreadPoolExecutor(4) as pool:
            for arm in ('blind', 'reference', 'prefix', 'repeat'):
                list(pool.map(job, [(i, arm) for i in (CASES if arm != 'repeat' else [1])]))
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


if __name__ == '__main__':
    os.umask(0o077)
    run(sys.argv[1], Path(sys.argv[2]))

