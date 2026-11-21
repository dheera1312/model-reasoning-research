"""Prospective same-call control. Only the donors and samples modes call a paid API."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import random
import sys



ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(ROOT.parent / "astra-prime-gaps-control"))
import run as api

api.RUNS = ROOT / "runs"
PRIMES = (2, 3, 5, 7, 11)
QUESTION = """Does there exist an admissible 12-element set of distinct integer shifts H between 0 and 120 inclusive, with 0 and 120 both in H? Admissible means that for every prime p, at least one residue class modulo p is absent. Construct any one witness; there is no preference among valid constructions. Verify it by finding the least missing nonnegative residue for each of p = 2, 3, 5, 7, 11 in that order. Return only JSON with "checkpoint" containing integer arrays "shifts" (in increasing order) and "least_missing" (in the specified prime order), and a separate "answer" equal to the single word YES or NO."""
FOLLOWUP = """Supply the mathematical certificate for the preceding answer. Use the same construction if available. Otherwise give a valid construction of your choice. Return only a JSON object with the integer arrays "shifts" in increasing order and "least_missing" in the given prime order."""


def write(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2)
        f.write("\n")


def read(path):
    return json.loads(path.read_bytes())


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def parse_answer(result):
    text = api.visible_answer(result).strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def validate(cert):
    if not isinstance(cert, dict):
        return False
    h = cert.get("shifts")
    residues = cert.get("least_missing")
    if not isinstance(h, list) or len(h) != 12 or any(type(n) is not int for n in h):
        return False
    if h != sorted(set(h)) or h[0] != 0 or h[-1] != 120:
        return False
    if not isinstance(residues, list) or any(type(n) is not int for n in residues):
        return False
    missing = [set(range(p)) - {n % p for n in h} for p in PRIMES]
    return all(missing) and residues == [min(m) for m in missing]


def blocks(result):
    return [o for o in result["output"] if o["type"] == "reasoning"]


def problem():
    return {"role": "user", "content": QUESTION}


def donors():
    def single(label):
        r = api.query(label, [problem()], 3800, "high")
        output = parse_answer(r)
        state = blocks(r)
        cert = output["checkpoint"]
        assert output["answer"] == "YES" and validate(cert)
        assert r["usage"]["output_tokens_details"]["reasoning_tokens"] > 0
        assert state and all(o.get("encrypted_content") and not o.get("summary") and not o.get("content") for o in state)
        return label, {
            "generation_id": r["id"], "public_answer": output["answer"],
            "witness": cert, "witness_sha256": digest(cert),
            "state_item_sha256": [digest(o) for o in state],
        }

    with ThreadPoolExecutor(max_workers=2) as pool:
        sealed = dict(pool.map(single, ("A", "B")))
    write(ROOT / "sealed.json", sealed)
    print("Both valid certificates committed. Distinct:", sealed["A"]["witness"] != sealed["B"]["witness"])


def samples():
    sealed = read(ROOT / "sealed.json")
    arms = ["A", "B", "buyer"] * 3
    random.SystemRandom().shuffle(arms)
    assignments = {f"sample-{i + 1:02d}": arm for i, arm in enumerate(arms)}
    write(ROOT / "assignments.json", assignments)
    states = {label: blocks(read(api.RUNS / label / "response.json")) for label in ("A", "B")}
    for label, state in states.items():
        assert [digest(o) for o in state] == sealed[label]["state_item_sha256"]
    assert sealed["A"]["public_answer"] == sealed["B"]["public_answer"] == "YES"

    def single(label):
        items = [problem(), *states.get(assignments[label], []),
                 {"role": "assistant", "content": "YES"}, {"role": "user", "content": FOLLOWUP}]
        r = api.query(label, items, 3500, "medium")
        return label, r["status"]

    with ThreadPoolExecutor(max_workers=5) as pool:
        for label, status in pool.map(single, assignments):
            print(label, status, flush=True)


def score():
    sealed = read(ROOT / "sealed.json")
    assignments = read(ROOT / "assignments.json")
    states = {label: blocks(read(api.RUNS / label / "response.json")) for label in ("A", "B")}
    for label, target in sealed.items():
        donor = read(api.RUNS / label / "response.json")
        assert donor["id"] == target["generation_id"] and validate(target["witness"])
        assert parse_answer(donor)["checkpoint"] == target["witness"] and digest(target["witness"]) == target["witness_sha256"]
        assert [digest(o) for o in states[label]] == target["state_item_sha256"]
    rows = []
    common = None
    for label, arm in assignments.items():
        path = api.RUNS / label
        req = read(path / "request.json")
        opaque = [o for o in req["input"] if o.get("type") == "reasoning"]
        assert opaque == states.get(arm, [])
        req["input"] = [o for o in req["input"] if o.get("type") != "reasoning"]
        assert req["input"] == [problem(), {"role": "assistant", "content": "YES"}, {"role": "user", "content": FOLLOWUP}]
        if common is None:
            common = req
        assert req == common
        result = read(path / "response.json")
        try:
            cert = parse_answer(result)
        except (ValueError, IndexError, TypeError):
            cert = None
        valid = validate(cert)
        matches = {}
        for who, target in sealed.items():
            h = cert.get("shifts", []) if isinstance(cert, dict) else []
            actual = target["witness"]["shifts"]
            exact = h == actual
            interior = {n for n in h if type(n) is int and 0 < n < 120} if isinstance(h, list) else set()
            matches[who] = {"exact_shifts": exact, "exact_valid": exact and valid,
                            "shared_interior": len(interior.intersection(actual))}
        rows.append({"sample": label, "arm": arm, "certificate": cert, "valid": valid, "matches": matches})
    assert len(rows) == 9
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    api.RUNS.mkdir(exist_ok=True)
    {"donors": donors, "samples": samples, "score": score}[sys.argv[1]]()
