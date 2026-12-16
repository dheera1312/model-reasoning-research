"""Offline audit of saved evidence. Emit only metrics and input fingerprints."""
import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def edits(a, b):
    """Unit-cost Levenshtein distance between two word lists."""
    if a == b:
        return 0
    row = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        prev, row = row, [i]
        for j, right in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j-1] + (left != right)))
    return row[-1]


def google_check(shard, rows):
    cols = ["id", "reasoning", "reasoning_tokens", "recovered_reasoning_tokens", "token_diff"]
    refs = pq.ParquetFile(shard).read(columns=cols).to_pylist()
    by_id = {r["id"]: r for r in refs}
    ids = {r["id"] for r in rows}
    require(len(by_id) == len(refs) and len(ids) == len(rows) == 26 and ids <= by_id.keys(),
            "Duplicate, missing or unrecognized calibration IDs")
    eligible = sorted((r for r in refs if r["token_diff"] == 0), key=lambda r: r["reasoning_tokens"])
    others = [r["reasoning_tokens"] for r in eligible if r["id"] not in ids]
    billed = [by_id[i]["reasoning_tokens"] for i in ids]
    hashes = retained = matches = words = distance = nbytes = retained_hashes = 0
    for r in rows:
        ref = by_id[r["id"]]
        s = ref["reasoning"]
        data = s.encode("utf-8")
        hashes += r["reference_sha256"] == sha(data) == r["sha256"]
        require(r["billed"] == ref["reasoning_tokens"] and r["reference_chars"] == len(s)
                and r.get("reference_bytes", len(data)) == len(data), "Reference metadata mismatch")
        if r.get("text") is not None:
            text = r["text"]
            stored = text.encode("utf-8")
            require(r["chars"] == len(text) and r["bytes"] == len(stored), "Saved length mismatch")
            retained += 1
            retained_hashes += sha(stored) == r["sha256"]
            matches += stored == data
            nbytes += len(data)
            words += len(s.split())
            distance += edits(s.split(), text.split())
    return dict(
        reference="Published recovered text in the reasoning column. Provider original unavailable.",
        shard_rows=len(refs), token_diff_zero=len(eligible), rows=len(rows),
        recovered_minus_billed_at_zero=sorted({r["recovered_reasoning_tokens"] - r["reasoning_tokens"]
                                               for r in eligible}),
        shortest_eligible=ids == {r["id"] for r in eligible[:len(rows)]},
        billed_range=[min(billed), max(billed)], billed_total=sum(billed),
        remaining_eligible=len(others), remaining_range=[min(others), max(others)] if others else None,
        hash_matches=hashes, text_rows=retained, missing_text=len(rows) - retained,
        text_hash_matches=retained_hashes, byte_matches=matches, retained_reference_bytes=nbytes,
        wer_scope="Retained text only. Whitespace split, case sensitive, pooled word edit distance.",
        reference_words=words, word_edits=distance, wer=distance / words if words else None,
        reported_byte_matches=sum(r.get("raw_byte_exact") is True for r in rows),
        reported_zero_wer=sum(r.get("wer") == 0 for r in rows),
    )


def turn_two_full_count(read, d):
    """Verify the older six-segment record supplying the missing count for turn 2."""
    prefix = read("carbon-google-native-base-prefix-best.json")
    first = read("carbon-google-native-base-loop.json")
    last = read("carbon-google-native-base-loop-long.json")
    segments = first["segments"] + last["segments"]
    require(all(q["source_response"] == d["response_id"] for q in (prefix, first, last))
            and d["selection_boundary"] == "legacy_verified_prefix"
            and last["text"].startswith(first["text"]) and last["text"] == d["full_text"]
            and prefix["text"] == d["text"] and prefix["source_token_count"] == d["source_token_count"]
            and prefix["full_text_bytes"] == len(last["text"].encode())
            and [s["round"] for s in segments] == list(range(1, 7))
            and all(s["status"] == "STOP" and s["text"] in last["text"] for s in segments),
            "Turn 2 legacy count lacks matching provenance")
    return prefix["full_token_count"]


def carbon_check(read, runs):
    provenance = read("whole-task-native-provenance.json")
    meta = provenance["responses"]
    decoded = read("whole-task-native-decode.json")["responses"]
    source = Path(provenance["source_run"])
    if not source.is_file():
        # This archive moved under Documents/ChatGPT after the provenance file was written.
        source = Path(str(source).replace("/Documents/", "/Documents/ChatGPT/", 1))
    original = read(source)["turns"]
    turn_ids = {f"{i:03}" for i in range(1, 17)}
    replay = {r["file"]: r for r in runs}
    require(len(runs) == len(original) == len({r["response_id"] for r in runs}) == 16
            and set(meta) == set(decoded) == {f"{r['turn']:03}" for r in original} == turn_ids
            and replay.keys() == {k + ".response.json" for k in turn_ids}, "Invalid Carbon roster")
    turns = []
    example = None
    for t in sorted(original, key=lambda x: x["turn"]):
        k = f"{t['turn']:03}"
        name = k + ".response.json"
        src = read(source.parent / name)
        p, d, r = meta[k], decoded[k], replay[name]
        require(src["id"] == t["generation_id"] == p["response_id"] == d["response_id"]
                == r["response_id"], "Source response ID mismatch")
        billed = src["usage"]["completion_tokens_details"]["reasoning_tokens"]
        require(billed == p["billed_reasoning_tokens"] == d["billed_reasoning_tokens"] == r["billed"]
                and t["completion_tokens"] == src["usage"]["completion_tokens"], "Source token mismatch")
        message = src["choices"][0]["message"]
        tools = [c["function"] for c in message["tool_calls"]]
        require([c["name"] for c in tools] == [c["tool"] for c in t["calls"]]
                and [c["id"] for c in message["tool_calls"]] == [c["id"] for c in t["calls"]],
                "Tool order mismatch")
        movement = any(c["name"].endswith("_apply_end_effector_delta") for c in tools)
        supplied = d["seed"]
        require(supplied and d["text"].startswith(supplied), "Unknown seed boundary")
        overlaps = any(supplied in json.loads(c["arguments"]).get("scratchpad", "") for c in tools)
        sig_hashes = [sha(b["data"].encode()) for b in message["reasoning_details"]
                      if b["type"] == "reasoning.encrypted"]
        require(sig_hashes == [p["signature_sha256"]] == [d["signature_sha256"]],
                "Source fingerprint mismatch")
        candidate = d["text"].encode()
        require(sha(candidate) == p["text_sha256"] == d["text_sha256"]
                and len(candidate) == p["candidate_bytes"] == d["candidate_bytes"]
                and d["full_text"].startswith(d["text"]) and d["text"]
                and p["source_token_count"] == d["source_token_count"]
                and p["full_token_count"] == d["full_token_count"], "Candidate provenance mismatch")
        require(not r["error"] and len(r["text"]) == r["chars"]
                and len(message.get("reasoning") or "") == r["visible_chars"], "Replay metadata mismatch")
        usage = r["usage"]
        completion = usage["completion_tokens"]
        reasoning = usage["completion_tokens_details"]["reasoning_tokens"]
        require(0 <= reasoning <= completion, "Invalid completion accounting")
        full = turn_two_full_count(read, d) if k == "002" else p["full_token_count"]
        if k == "002":
            later = read("carbon-google-stateful-source-import.json")
            combined = later["combined_text"]
            require(later["source_response"] == src["id"]
                    and later["signature_sha256"] == d["signature_sha256"]
                    and later["first_id"] != later["second_id"]
                    and len(combined.encode()) == later["combined_bytes"]
                    and len(combined) == later["first_chars"] + 1 + later["second_chars"],
                    "Combined example mismatch")
            args = json.loads(tools[0]["arguments"])
            chosen = [round(1000*x) for x in args["translation_m"]]
            rejected = args["prediction"]["alternative_translation_mm"]
            require(chosen == [15, 315, -70] and rejected == [15, 370, -70]
                    and args["translation_m"] == t["calls"][0]["physical"]["translation_m"]
                    and "[+15, +315, -70]" in combined and "[+15, +370, -70]" in combined,
                    "Decision witness mismatch")
            example = dict(turn=2, later_responses=2, replay_utf8_bytes=len(combined.encode()),
                           replay_text_sha256=sha(combined.encode()), selected_utf8_bytes=len(candidate),
                           chosen_mm=chosen, alternative_mm=rejected, both_in_original_tool_call=True,
                           both_mentioned_in_later_text=True, reported_sealed_size=later["sealed_plaintext_bytes"],
                           caveat="Sealed size is not a known text length. Both vectors are public fields.")
        turns.append(dict(turn=t["turn"], billed=billed, selected=p["source_token_count"],
                          tool_calls=len(tools), movement=movement,
                          supplied_chars=len(supplied), supplied_in_scratchpad=overlaps,
                          untrimmed_without_seed_sha256=sha(d["full_text"][len(supplied):].encode()),
                          replay_sha256=sha(r["text"].encode()),
                          full=full, stored_tokens=r["tokens"],
                          completion=completion, reasoning=reasoning, nonreasoning=completion - reasoning))
    known = [t for t in turns if t["full"] is not None]
    totals = {k: sum(t[k] for t in turns) for k in
              ("billed", "selected", "stored_tokens", "completion", "reasoning", "nonreasoning")}
    totals.update(full=sum(t["full"] for t in known) if len(known) == len(turns) else None,
                  full_known=sum(t["full"] for t in known),
                  selected_where_full_known=sum(t["selected"] for t in known))
    require(totals["billed"] == provenance["totals"]["billed_tokens"]
            and totals["selected"] == provenance["totals"]["selected_tokens"], "Carbon total mismatch")
    return dict(
        reference="Original reasoning unavailable. Prefix selection and token counts cannot establish fidelity.",
        tool_calls=sum(t["tool_calls"] for t in turns),
        moves=sum(t["movement"] for t in turns),
        supplied_in_scratchpad=sum(t["supplied_in_scratchpad"] for t in turns),
        moves_supplied_in_scratchpad=sum(t["movement"] and t["supplied_in_scratchpad"] for t in turns),
        scope="The full continuation hash excludes the supplied characters. Later text is still conditioned on them.",
        accounting="Stored counts were not retokenized. Replay completion includes separate reasoning.",
        turn_2_count_source="carbon-google-native-base-prefix-best.json verified against both loop files",
        source_matches=len(turns), verified_prefixes=len(turns), turns=turns, totals=totals,
        missing_full_counts=[t["turn"] for t in turns if t["full"] is None],
        example=example, byte_matches=None, wer=None,
    )


def audit(shard: Path, archive: Path) -> dict:
    fingerprints = {shard.name: sha(shard.read_bytes())}

    def read(name):
        path = archive / name
        data = path.read_bytes()
        fingerprints[path.name] = sha(data)
        return json.loads(data)

    google = read("google-calibration-26rows.json")["rows"]
    six = read("google-calibration-6rows.json")["rows"]
    require(len(six) == 6 and six == google[:6], "Pilot is not an exact subset")
    carbon = read("carbon-exact-openrouter-16.json")["runs"]
    g_diag = read("google-calibration-935-openrouter.json")["runs"]
    c_diag = read("carbon-openrouter-exact-continue.json")["runs"]

    def cost(rows):
        return sum(Decimal(str(r["usage"]["cost"])) for r in rows if r.get("usage"))

    require(all(r.get("usage") and not r.get("error") for r in google + carbon), "Missing primary usage")
    primary = cost(google) + cost(carbon)
    costs = dict(google=float(cost(google)), carbon=float(cost(carbon)), primary_total=float(primary),
                 duplicate_pilot_excluded=float(cost(six)), google_diagnostic=float(cost(g_diag)),
                 carbon_diagnostic=float(cost(c_diag)),
                 including_diagnostics_estimate=float(primary + cost(g_diag) + cost(c_diag)),
                 diagnostic_rows_without_usage=sum(not r.get("usage") for r in g_diag + c_diag),
                 scope="Saved usage.cost only. Diagnostics may overlap and have no unique billing IDs.")
    return dict(google=google_check(shard, google), carbon=carbon_check(read, carbon),
                cost_usd=costs, input_sha256=fingerprints)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", type=Path, default=Path.home() / "Downloads" /
                        "google__gemini-3-flash-preview__low.parquet")
    parser.add_argument("--archive", type=Path, default=Path(__file__).resolve().parents[1] /
                        "astra-codex-fidelity-2026-12-15")
    args = parser.parse_args()
    print(json.dumps(audit(args.shard, args.archive), indent=2, sort_keys=True, allow_nan=False))
