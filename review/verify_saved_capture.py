"""Replay the saved positive control offline. Supply Qwen3-0.6B's tokenizer.json."""
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cot_harvest.collector import _Collector
from cot_harvest.public_fields import collect_public

MODELS = {"gemini": "google/gemini-3.8-flash", "argon": "google/gemini-4-argon", "astra": "openai/gpt-6-astra"}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def batch_replay(directory, donor, turns):
    summary = donor == "astra"
    mode = "summary" if summary else "reasoning_text"
    field = "output[].summary[].text" if summary else "reasoning_details[reasoning.text].text"
    path = directory / f"{donor}-{len(turns)}.raw.jsonl"
    client = Mock()
    with path.open("w", encoding="utf-8") as output:
        def record(event):
            output.write(json.dumps(event, ensure_ascii=False) + "\n")
            output.flush()

        collector = _Collector(field, record)
        for parts in turns:
            if summary:
                details = [{"type": "summary_text", "text": part} for part in parts]
                client.responses.create.return_value = {"output": [{"type": "reasoning", "summary": details}]}
            else:
                details = [{"type": "reasoning.text", "text": part} for part in parts]
                client.chat.completions.create.return_value = {"choices": [{"message": {"reasoning_details": details}}]}
            first = collect_public(client, MODELS[donor], "Saved control", mode)
            collector.add_parts(first["fields"][mode]["raw"]["parts"], " " if summary else "\n")
    result = {"raw_text_turns": collector.raw_text_turns, "summary_trace": collector.text}
    events = [json.loads(line) for line in path.read_text().splitlines()]
    assert [e["turn"] for e in events] == list(range(1, len(turns) + 1))
    assert [e["parts"] for e in events] == turns
    assert events == result["raw_text_turns"]
    for event in events:
        assert event["sha256_utf8"] == [digest(part) for part in event["parts"]]
    return result, events


def main():
    tokenizer_path = Path(sys.argv[1])
    if hashlib.sha256(tokenizer_path.read_bytes()).hexdigest() != "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4":
        raise ValueError("Tokenizer differs from the archived reference")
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
            verified[donor] = {"model_route": MODELS[donor],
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
