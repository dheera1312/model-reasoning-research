"""Exercise the public-field collector through its normal entry point, without a network client."""

import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cot_harvest.public_fields import SCRATCHPAD_INSTRUCTION, collect_public


def main():
    client = Mock()
    sink = []
    summary_parts = ["A repeated sentence. ", "A repeated sentence.\n", "Final observation."]
    obj = {"id": "summary-id", "model": "mock-model", "status": "completed", "output": [
        {"type": "reasoning", "summary": [{"type": "summary_text", "text": v} for v in summary_parts]},
        {"type": "message", "content": [{"type": "output_text", "text": "Answer A."}]},
    ], "usage": {"output_tokens_details": {"reasoning_tokens": 9}}}
    client.responses.create.return_value.model_dump.return_value = obj
    s = collect_public(client, "model-alias", "Original task", "summary", raw_sink=sink.append)
    assert s["response_id"] == "summary-id" and s["returned_model"] == "mock-model"
    assert s["turn"] == 1 and s["elapsed_s"] >= 0 and s["finished_at_utc"] >= s["started_at_utc"]
    assert s["same_call_answer"] == "Answer A." and s["reported_reasoning_tokens"] == 9
    assert sink == [s["fields"]["summary"]["raw"]]
    assert sink[0]["parts"] == summary_parts
    assert sink[0]["sha256_utf8"] == [hashlib.sha256(v.encode("utf-8")).hexdigest() for v in summary_parts]
    assert s["fields"]["summary"]["reading_copy"] == "A repeated sentence.\nFinal observation."
    assert client.responses.create.call_count == 1
    assert client.responses.create.call_args.kwargs["input"] == "Original task"

    parts = ["First part. ", "", "First part.\n", "Second part ✓."]
    details = [{"type": "reasoning.text", "text": p} for p in parts]
    details.insert(1, {"type": "reasoning.summary", "text": "Different field."})
    details.insert(2, {"type": "reasoning.encrypted", "data": "synthetic-ignored-value"})
    message = {"content": "Answer B.", "reasoning_details": details}
    chat = {"id": "chat-id", "model": "mock-model", "choices": [{"message": message, "finish_reason": "stop"}],
            "usage": {"cost": 0.001, "completion_tokens_details": {"reasoning_tokens": 7}}}
    client.chat.completions.create.return_value = chat
    r = collect_public(client, "model-alias", "Original task", "reasoning_text")
    assert r["same_call_answer"] == "Answer B." and r["fields"]["reasoning_text"]["raw"]["parts"] == parts
    assert r["fields"]["reasoning_text"]["reading_copy"] == "First part.\nSecond part ✓."
    assert r["cost_usd"] == 0.001 and "synthetic-ignored-value" not in json.dumps(r)
    assert client.chat.completions.create.call_count == 1

    message["content"] = '{"scratchpad":"  Derived result.\\n","answer":"42"}'
    p = collect_public(client, "model-alias", "Original task", "scratchpad", max_output_tokens=1000)
    assert p["fields"]["scratchpad"]["raw"]["parts"] == ["  Derived result.\n"]
    assert p["fields"]["reasoning_text"]["raw"]["parts"] == parts and p["same_call_answer"] == "42"
    assert p["message_content"] == message["content"]
    kwargs = client.chat.completions.create.call_args.kwargs
    assert kwargs["response_format"]["json_schema"]["strict"] and kwargs["max_tokens"] == 1000
    assert kwargs["messages"] == [{"role": "user", "content": SCRATCHPAD_INSTRUCTION + "Original task"}]
    assert client.chat.completions.create.call_count == 2
    message["content"] = '{"scratchpad":'
    chat["choices"][0]["finish_reason"] = "length"
    truncated = collect_public(client, "model-alias", "Original task", "scratchpad")
    assert truncated["structured_error"] and truncated["same_call_answer"] is None
    assert truncated["status"] == "length" and truncated["message_content"] == message["content"]
    assert client.chat.completions.create.call_count == 3
    print("Passed first-call summary, ordered reasoning.text, structured scratchpad and truncated-response checks.")


if __name__ == "__main__":
    main()
