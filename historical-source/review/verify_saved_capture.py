"""Replay the saved positive control offline. Supply Qwen3-0.6B's tokenizer.json."""
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import batch
from cot_harvest.providers import OpenRouterProvider


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def replay_provider(donor, turns):
    # Use the real response adapters. Replace only their network calls.
    provider = object.__new__(OpenRouterProvider)
    provider.model = batch.OPENROUTER_MODELS[donor]
    responses = iter(turns)

    def respond(*args):
        parts = next(responses)
        if donor == "astra":
            items = [{"type": "reasoning", "summary": [{"type": "summary_text", "text": s}]}
                     for s in parts]
            return provider._parse_resp_items(SimpleNamespace(output=items))
        details = [{"type": "reasoning.text", "text": s} for s in parts]
        msg = SimpleNamespace(content="fixture answer", reasoning_details=details)
        return provider._parse_raw(SimpleNamespace(choices=[SimpleNamespace(message=msg)]))

    provider.donor_call_responses = provider.responses_turn = respond
    provider.donor_call = provider.donor_turn = respond
    return provider


def batch_replay(directory, donor, turns):
    mode = "summary" if donor == "astra" else "text"
    out = directory / f"{donor}-{len(turns)}.jsonl"
    tasks = directory / "tasks.txt"
    tasks.write_text("Saved local control\n")
    argv = ["batch.py", str(tasks), "--donor", donor, "--mode", mode,
            "--turns", str(len(turns)), "--workers", "1", "--out", str(out)]
    with patch.object(batch, "OpenRouterProvider", return_value=replay_provider(donor, turns)), \
         patch.object(batch, "LOG_DIR", directory), patch.object(sys, "argv", argv):
        batch.main()
    result = json.loads(out.read_text())["result"]
    events = list(map(json.loads, Path(str(out) + ".raw.jsonl").read_text().splitlines()))
    assert [e["turn"] for e in events] == list(range(1, len(turns) + 1))
    assert [e["parts"] for e in events] == turns
    for event, raw in zip(events, result["raw_text_turns"], strict=True):
        assert raw == {k: event[k] for k in raw}
        assert raw["sha256_utf8"] == [digest(part) for part in event["parts"]]
    return result, events


def main():
    tokenizer_path = Path(sys.argv[1])
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    control_path = ROOT / "review/positive_control_qwen3.json"
    control = json.loads(control_path.read_text())
    text, ref = control["output_text"], control["generated_ids"]
    assert control["scored_span"] == "observed prefix at token limit"
    assert digest(text) == control["reference_sha256"]
    verified = {}
    with TemporaryDirectory() as tmp:
        for donor in ("gemini", "argon", "astra"):
            result, events = batch_replay(Path(tmp), donor, [[text]])
            candidate, = events[0]["parts"]
            raw_ids = tokenizer.encode(candidate, add_special_tokens=False).ids
            dedup = result["summary_trace"]
            compact_ids = tokenizer.encode(dedup, add_special_tokens=False).ids
            assert candidate.encode() == text.encode() and raw_ids == ref
            assert dedup == control["collector_text"] and compact_ids != ref
            # Distinguish missing parts, empty strings, repeats and later responses.
            parts = ["", "\tCafé\r\n", "e\u0301 \n", "\tCafé\r\n", " "]
            batch_replay(Path(tmp), donor, [[text], parts, [], [""]])
            verified[donor] = {"model_route": batch.OPENROUTER_MODELS[donor],
                               "field": events[0]["field"], "raw_bytes": len(candidate.encode()),
                               "raw_token_ids": len(raw_ids), "exact_token_sequence": raw_ids == ref,
                               "raw_sha256": digest(candidate), "deduplicated_bytes": len(dedup.encode()),
                               "deduplicated_tokens": len(compact_ids),
                               "multipart_and_turn_boundaries_preserved": True}

    report = {"test": "Offline replay of one recorded Qwen prefix in three provider response formats",
              "control_file_sha256": hashlib.sha256(control_path.read_bytes()).hexdigest(),
              "tokenizer_file_sha256": hashlib.sha256(tokenizer_path.read_bytes()).hexdigest(),
              "provider_calls": 0, "generations": 0, "verified": verified}
    output = ROOT / "review/raw_capture_verification.json"
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(output)


if __name__ == "__main__":
    main()
