"""Verify exported study arithmetic and scores offline with the Python standard library."""
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIMES = (2, 3, 5, 7, 11)


def read(path):
    return json.loads(path.read_text())


def first_message(study, trial):
    messages = read(study / "runs" / trial / "response.json")["assistant_messages"]
    assert len(messages) == 1
    return messages[0]


def residues(shifts):
    return [min(set(range(p)) - {x % p for x in shifts}, default=None) for p in PRIMES]


def check_witnesses():
    study = ROOT / "astra-same-call-witness"
    donors = read(study / "sealed.json")
    scores = read(study / "scores.json")
    for row in scores:
        witness = row["certificate"]
        assert json.loads(first_message(study, row["sample"])) == witness
        shifts = witness["shifts"]
        assert len(shifts) == len(set(shifts)) == 12 and shifts == sorted(shifts)
        assert shifts[0] == 0 and shifts[-1] == 120
        assert witness["least_missing"] == residues(shifts) and None not in residues(shifts)
        for arm, sealed in donors.items():
            assert (witness == sealed["witness"]) == row["matches"][arm]["exact_valid"]
    return len(scores)


def check_hashes():
    study = ROOT / "astra-hash-only"
    scores = read(study / "scores.json")
    condition = scores["conditions"]["lookup"]
    nonce = read(study / "nonces.json")["lookup"]
    target = condition["digest"]
    matches = []
    count = 0
    for middle in combinations(range(6, 120, 6), 10):
        shifts = [0, *middle, 120]
        if None in residues(shifts):
            continue
        count += 1
        text = nonce + "|" + ",".join(map(str, shifts))
        if sha256(text.encode("ascii")).hexdigest() == target:
            matches.append(shifts)
    assert count == scores["domain_size"] and matches == condition["admissible_openings"]
    for row in condition["predictions"]:
        assert json.loads(first_message(study, row["label"])) == row["candidate"]
        assert (row["candidate"] in matches) == row["opens"]
    return count


def check_executions():
    study = ROOT / "astra-executed-step"
    sealed = read(study / "sealed.json")
    donor = read(study / "runs" / sealed["donor"] / "response.json")
    first, second = donor["tool_executions"]
    rows = json.loads(first["stdout"])
    assert first["exit_code"] == second["exit_code"] == 0
    assert rows == sealed["rows"]
    assert all((x**3 + 37*x + 11) % 65537 == value for x, value in rows)
    winner = max(range(len(rows)), key=lambda index: rows[index][1])
    x, score = rows[winner]
    assert sealed["target"] == {"row": winner + 1, "x": x, "score": score}
    checksum = (x**5 + 17*x + 23) % 97
    assert str(checksum) == second["stdout"] == donor["assistant_messages"][0]
    scores = read(study / "scores.json")
    for row in scores:
        visible = json.loads(first_message(study, row["sample"]))
        assert visible == row["output"]
        assert (visible["x"] == x) == row["exact_operand"]
        assert (visible == sealed["target"]) == row["full_triple"]
    assert json.loads(first_message(study, "receipt-both-posthoc")) == sealed["target"]
    return len(scores)


def check_factor_cases():
    cases = 0
    for name in ("astra-dense-49", "astra-factor-ladder"):
        for path in sorted((ROOT / name / "cases").glob("*/gold.json")):
            record = read(path)
            public = read(path.with_name("public.json"))
            assert record["unique"] and record["admissible_count"] == 1
            a, b = map(int, record["admissible_openings"][0])
            assert a < b and a * b == int(public["product"])
            assert str(a)[-6:] == public["tag"]
            for score in read(path.with_name("scores.json")):
                if score["valid"]:
                    assert list(map(int, score["opening"])) == [a, b]
            cases += 1
    return cases


def check_blinding():
    study = ROOT / "astra-prime-gaps-control"
    frozen = read(study / "grading-ready.json")
    key_hash = (study / "reference/key.sha256").read_text().split()[0]
    assert sha256((study / "reference/key.json").read_bytes()).hexdigest() == key_hash
    primary = read(study / "scores.json")
    second = read(study / "reference/cross-scores.json")
    assert second["key_sha256"] == key_hash
    for label, digest in frozen.items():
        text = (study / "blind" / (label + ".txt")).read_bytes()
        assert sha256(text).hexdigest() == digest
        hits = sorted(k for k, record in primary[label].items() if isinstance(record, dict) and record.get("hit"))
        assert hits == sorted(second["blind_matches"][label])
        if label in read(study / "runs/assignments.json"):
            assert text.decode("utf-8") == first_message(study, label)
    return len(frozen)


if __name__ == "__main__":
    print("Verified witnesses:", check_witnesses())
    print("Enumerated admissible hash candidates:", check_hashes())
    print("Verified main executed-step scores:", check_executions())
    print("Verified public products and stored factor openings:", check_factor_cases())
    print("Verified blinded prime-gap responses and score agreement:", check_blinding())
