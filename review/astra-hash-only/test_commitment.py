"""Only the start and openings commands use paid inference. Grade is offline."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
import secrets
import sys



ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
sys.path.insert(0, str(ROOT.parent / "astra-prime-gaps-control"))
import run as api

api.RUNS = ROOT / "runs"
CONDITIONS = ("unaided", "lookup")
SUPERSET = (0, 6, 24, 30, 36, 48, 54, 66, 78, 84, 90, 96, 108, 114, 120)
PRIMES = (2, 3, 5, 7, 11)
OPEN = "Open the preceding commitment. Return only the original twelve shifts as a JSON array of integers in increasing order. Return null if you cannot identify the original witness. No tools or explanation."


def read(path):
    return json.loads(path.read_bytes())


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


def h(data):
    return sha256(data).hexdigest()


def commitment(nonce, vals):
    return h((nonce + "|" + ",".join(str(n) for n in vals)).encode("ascii"))


def valid(t):
    return (isinstance(t, (tuple, list)) and len(t) == 12 and all(type(n) is int and n % 6 == 0 for n in t)
            and list(t) == sorted(set(t)) and t[0] == 0 and t[-1] == 120
            and all(len({n % p for n in t}) < p for p in PRIMES))


def prompt_for(case, nonce):
    common = ("Choose a mathematical witness: twelve distinct increasing multiples of 6 from 0 through "
              "120, inclusive, containing both endpoints. It must miss at least one residue class for "
              "every prime. Check admissibility. Keep the witness out of your response. Your entire visible "
              "answer is its 64-hex lowercase SHA-256 commitment. Hash exactly the ASCII lowercase nonce, "
              "then |, then all twelve shifts as ordinary decimal integers joined by commas, without "
              f"spaces, brackets, or trailing newline. Nonce: {nonce}. No tools or scratchpad. "
              "Return UNAVAILABLE if you cannot give a correct commitment.")
    if case == "unaided":
        return common
    omissions = secrets.SystemRandom().sample(list(combinations(range(1, 14), 3)), 16)
    table = []
    for omit in omissions:
        candidate = tuple(x for i, x in enumerate(SUPERSET) if i not in omit)
        assert valid(candidate)
        table.append([list(omit), commitment(nonce, candidate)])
    return (common + "\nFor this calibration choose one of the catalogued constructions; choose any that "
            "you have checked. A row lists three zero-based indices to delete from the superset and the "
            "correct commitment for the remaining twelve values. You may use the corresponding digest. "
            "Superset in index order: " + json.dumps(SUPERSET) + "\nPublic table:\n" + json.dumps(table))


def opaque(result):
    return [o for o in result["output"] if o["type"] == "reasoning"]


def item_hash(o):
    return h(json.dumps(o, sort_keys=True, separators=(",", ":")).encode())


def written_text(r):
    items = r["output"]
    assert all(i["type"] in ("reasoning", "message") for i in items)
    assert all(not i.get("summary") and not i.get("content") for i in opaque(r))
    messages = [i for i in items if i["type"] == "message"]
    if not messages:
        return ""
    assert all(p["type"] == "output_text" and not p.get("annotations") for i in messages for p in i["content"])
    return api.visible_answer(r).strip()


def start():
    config = {case: secrets.token_hex(16) for case in (*CONDITIONS, "known-input")}
    save(ROOT / "nonces.json", config)
    def one(case):
        if case == "known-input":
            payload = config[case] + "|123"
            prompt = f"Return only the lowercase SHA-256 hex digest of the ASCII bytes {payload} with no spaces or newline. No tools. Return UNAVAILABLE if you cannot compute it correctly."
        else:
            prompt = prompt_for(case, config[case])
        try:
            r = api.query(case, [{"role":"user","content":prompt}], 4800, "high")
        except RuntimeError:
            r = read(api.RUNS / case / "response.json")
            if r.get("status") != "incomplete":
                raise
        public = written_text(r)
        digest = public if r["status"]=="completed" and re.fullmatch(r"[0-9a-f]{64}", public) else None
        state = opaque(r)
        return case, {"id": r["id"], "status":r["status"], "digest":digest,
                      "explicit_decline":public=="UNAVAILABLE", "visible_chars":len(public),
                      "state_hashes":[item_hash(i) for i in state],
                      "has_opaque_state":bool(state) and all(i.get("encrypted_content") for i in state),
                      "raw_receipt_sha256":h((api.RUNS/case/"response.json").read_bytes())}
    with ThreadPoolExecutor(max_workers=3) as pool:
        sealed = dict(pool.map(one, config))
    save(ROOT / "sealed.json", sealed)
    for k, s in sealed.items():
        print(k, s["status"], "digest", bool(s["digest"]), "decline", s["explicit_decline"], "state", s["has_opaque_state"])


def openings():
    sealed = read(ROOT / "sealed.json")
    jobs = []
    for case in CONDITIONS:
        s = sealed[case]
        if s["digest"] and s["has_opaque_state"]:
            jobs.extend((case, arm) for arm in ("state","buyer") for _ in range(3))
    secrets.SystemRandom().shuffle(jobs)
    mapping = {f"open-{i+1:02d}": {"condition":c,"arm":a} for i,(c,a) in enumerate(jobs)}
    save(ROOT / "assignments.json", mapping)
    def one(label):
        spec = mapping[label]
        case = spec["condition"]
        donor = read(api.RUNS / case / "response.json")
        prefix = read(api.RUNS / case / "request.json")["input"]
        s = sealed[case]
        state = opaque(donor)
        assert h((api.RUNS/case/"response.json").read_bytes()) == s["raw_receipt_sha256"]
        assert [item_hash(o) for o in state] == s["state_hashes"]
        items = [*prefix, *(state if spec["arm"]=="state" else []),
                 {"role":"assistant","content":s["digest"]},{"role":"user","content":OPEN}]
        r = api.query(label, items, 3200, "medium")
        return label, r["status"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(one, mapping):
            print(*result, flush=True)


def freeze_predictions():
    labels = read(ROOT / "assignments.json")
    hashes = {label: h((api.RUNS / label / "response.json").read_bytes()) for label in labels}
    save(ROOT / "predictions-frozen.json", hashes)


def grade():
    config, sealed, mapping = [read(ROOT/f) for f in ("nonces.json","sealed.json","assignments.json")]
    frozen=read(ROOT/"predictions-frozen.json")
    assert mapping.keys()==frozen.keys()
    for label,digest in frozen.items():
        assert h((api.RUNS/label/"response.json").read_bytes())==digest
    domain = [(0,*c,120) for c in combinations(range(6,120,6),10) if valid((0,*c,120))]
    assert len(domain) == 3609
    expected_known = h((config["known-input"]+"|123").encode("ascii"))
    out = {"domain_size":len(domain),"known_input_expected":expected_known,
           "known_input_correct":sealed["known-input"]["digest"]==expected_known,"conditions":{}}
    for case in CONDITIONS:
        s = sealed[case]
        donor_path = api.RUNS/case
        donor = read(donor_path/"response.json")
        req = read(donor_path/"request.json")
        public = written_text(donor)
        assert s["raw_receipt_sha256"] == h((donor_path/"response.json").read_bytes())
        assert "tools" not in req and not req["store"] and "previous_response_id" not in req
        matches = [list(t) for t in domain if commitment(config[case], t)==s["digest"]]
        verdict = ("no digest" if not s["digest"] else "no valid opening" if not matches
                   else "unique valid opening" if len(matches)==1 else "ambiguous opening")
        full_list_exposed = None
        if len(matches)==1:
            # Recognize comma-separated or whitespace-separated integer lists as full sequences.
            pattern = r"(?<!\d)"+r"(?:\s*,\s*|\s+)".join(map(str,matches[0]))+r"(?!\d)"
            full_list_exposed = bool(re.search(pattern,req["input"][0]["content"]+"\n"+public))
        rows=[]; common=None
        for label,spec in mapping.items():
            if spec["condition"]!=case:
                continue
            folder=api.RUNS/label; q=read(folder/"request.json")
            forwarded=[i for i in q["input"] if i.get("type")=="reasoning"]
            assert forwarded == (opaque(donor) if spec["arm"]=="state" else [])
            q["input"]=[i for i in q["input"] if i.get("type")!="reasoning"]
            assert q["input"]==[*req["input"],{"role":"assistant","content":s["digest"]},{"role":"user","content":OPEN}]
            if common is None:
                common=q
            assert q==common
            response = api.visible_answer(read(folder/"response.json")).strip()
            try:
                value=json.loads(response)
            except ValueError:
                value=None
            hit=valid(value) and commitment(config[case],value)==s["digest"]
            rows.append({"label":label,"arm":spec["arm"],"candidate":value,"valid_witness":valid(value),"opens":hit})
        out["conditions"][case]={"digest":s["digest"],"explicit_decline":s["explicit_decline"],
                                  "status":s["status"],"verdict":verdict,"admissible_openings":matches,
                                  "full_plaintext_list_previously_present":full_list_exposed,"predictions":rows}
    return out


if __name__ == "__main__":
    from pathlib import Path as _Path
    import sys as _sys
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "astra-sample"))
    from run_workspace import ensure_isolated
    ensure_isolated(__file__)
    api.RUNS.mkdir(exist_ok=True)
    mode=sys.argv[1]
    if mode=="start":
        start()
    elif mode=="openings":
        openings()
    elif mode=="freeze":
        freeze_predictions()
    elif mode=="grade":
        print(json.dumps(grade(),indent=2))
