"""Run once with Qwen3-0.6B Q8_0 on a local llama-server (--special, port 18647).

Usage: python review/positive_control.py PATH_TO_NEW_RECEIPT.json
"""
import hashlib
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cot_harvest.collector import _Collector

URL = "http://127.0.0.1:18647"
SHA = "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"


def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(URL + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=240) as response:
        return json.load(response)


def encode(text, special=False):
    return request("/tokenize", {"content": text, "parse_special": special,
                                 "add_special": False})["tokens"]


def main():
    receipt = Path(sys.argv[1])
    if receipt.exists():
        raise FileExistsError(receipt)
    props = request("/props")
    with open(props["model_path"], "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError("Wrong control weights")
    question = "A meeting lasts 45 minutes and starts at 09:35. What time does it end?"
    prompt = f"<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n<think>"
    payload = {"prompt": encode(prompt, special=True), "temperature": 0, "seed": 11,
               "n_predict": 3500, "return_tokens": True, "cache_prompt": False}
    out = request("/completion", payload)
    # Preserve both the original text and the sampler IDs before scoring.
    run = {"model": "Qwen/Qwen3-0.6B-GGUF", "weights_sha256": SHA,
           "runtime_build": props["build_info"], "prompt": prompt,
           "request": payload, "generation_calls": 1, "output_text": out["content"],
           "generated_ids": out["tokens"], "stop_type": out.get("stop_type")}
    with receipt.open("x") as f:
        json.dump(run, f, indent=2)
    score_saved_run(receipt)


def score_saved_run(receipt):
    run = json.loads(receipt.read_text())
    close_id, = encode("</think>", special=True)
    ids = run["generated_ids"]
    text, sep, answer = run["output_text"].partition("</think>")
    if ids.count(close_id) == 1 and sep:
        ref = ids[:ids.index(close_id)]
        span = "closed reasoning span"
    elif close_id not in ids and not sep and run["stop_type"] == "limit":
        ref = ids
        span = "observed prefix at token limit"
    else:
        raise ValueError("Ambiguous reasoning boundary")
    if not ref:
        raise ValueError("Empty reference")
    ref_text = request("/detokenize", {"tokens": ref})["content"]
    collector = _Collector()
    collector.add(text)

    def score(candidate):
        tokens = encode(candidate)
        return {"bytes": len(candidate.encode()), "retokenized_count": len(tokens),
                "bytes_exact": candidate.encode() == ref_text.encode(),
                "token_ids_exact": tokens == ref,
                "sha256": hashlib.sha256(candidate.encode()).hexdigest()}

    changed = list(ref)
    i = next(i for i, v in enumerate(ref) if v != ref[0])
    changed[i] = ref[0]
    run.update({"scored_span": span, "reference_token_count": len(ref), "reference_bytes": len(ref_text.encode()),
                "reference_sha256": hashlib.sha256(ref_text.encode()).hexdigest(),
                "closing_marker_id": close_id, "collector_text": collector.text,
                "verbatim_capture": score(text), "collector_capture": score(collector.text),
                "one_id_substitution": {"index": i, "same_length": len(changed) == len(ref),
                                        "token_ids_exact": changed == ref},
                "answer": answer.strip()})
    receipt.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: run[k] for k in ("reference_token_count", "reference_bytes", "answer",
                     "verbatim_capture", "collector_capture", "one_id_substitution", "stop_type")}))


if __name__ == "__main__":
    main()
