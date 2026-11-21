"""Exercise the historical structured collector interfaces without network access."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
from contextlib import nullcontext

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cot_harvest import codex, neuralese, pad
from cot_harvest.providers import OpenRouterProvider


def chat_reply(text, finish="stop", refusal=None):
    message = SimpleNamespace(content=text, tool_calls=[], refusal=refusal,
                              reasoning_details=[{"type": "reasoning.encrypted", "data": "sentinel"}])
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish)],
                           usage=SimpleNamespace(cost=0.01))


def public_provider(replies):
    # Use the original adapter and real field parsers. Replace its network client.
    provider = object.__new__(OpenRouterProvider)
    provider.model, provider.effort = "fixture", "low"
    provider.client = Mock()
    provider.client.chat.completions.create.side_effect = replies
    return provider


def terminal_event(text):
    part = SimpleNamespace(type="output_text", text=text)
    answer = SimpleNamespace(type="message", role="assistant", content=[part])
    hidden = SimpleNamespace(type="reasoning", encrypted_content="sentinel")
    return SimpleNamespace(type="response.completed", response=SimpleNamespace(output=[hidden, answer]))


def public_stream(replies):
    client = Mock()
    client.responses.create.side_effect = [nullcontext(iter(events)) for events in replies]
    return client


def test_chat(collect, field, valid, answer, task, rounds=2):
    raw = json.dumps({field: valid})
    provider = public_provider([chat_reply(answer), *[chat_reply(raw) for _ in range(rounds)]])
    result = collect(provider, task, rounds=rounds, log=lambda *args: None)
    assert "error" not in result and result["final_answer"] == answer
    assert result["new_chars_per_turn"] == [len(valid)] * rounds
    assert result["schema_matched_per_turn"] == [True] * rounds
    assert result["cost_usd"] == round((1 + rounds) * 0.01, 6)
    calls = provider.client.chat.completions.create.call_args_list
    assert len(calls) == 1 + rounds
    for i, call in enumerate(calls):
        messages = call.kwargs["messages"]
        assert len(messages) == 1 + 2*i
        assert messages[0] == {"role": "user", "content": task}
        if i:
            assert messages[1] == {"role": "assistant", "content": answer}
        if i == 2:
            assert messages[3] == {"role": "assistant", "content": raw}
        assert all(set(m) == {"role", "content"} for m in messages)
        assert "sentinel" not in json.dumps(call.kwargs)
    return result


def main():
    rows = [json.loads(line) for line in (ROOT / "logs/insolve-gemini-v1.jsonl").read_text().splitlines()]
    row = next(r for r in rows if r["task"]["id"] == "task-15")
    task, answer = row["task"]["prompt"], row["result"]["final_answer"]
    valid = "Use the task's definition of a return trip to check the final leg. " * 26
    symbols = ("returns = n_items − 1; bin → base; check(farthest_bin)\n" * 9).strip()
    with patch("cot_harvest.providers._paced"):
        assert test_chat(pad.harvest_pad, "scratchpad", valid, answer, task)["structured_trace"] == valid + "\n\n" + valid
        assert test_chat(neuralese.harvest_neuralese, "t", symbols, answer, task)["structured_trace"] == symbols + "\n" + symbols

        short = public_provider([chat_reply(answer), chat_reply('{"t":"short"}'), chat_reply(json.dumps({"t": symbols}))])
        retried = neuralese.harvest_neuralese(short, task, rounds=1, log=lambda *args: None)
        assert retried["schema_matched_per_turn"] == [True] and retried["cost_usd"] == 0.03
        broken = public_provider([chat_reply(answer), chat_reply('{"scratchpad":', finish="length")])
        partial = pad.harvest_pad(broken, task, rounds=2, log=lambda *args: None)
        assert "error" in partial and partial["new_chars_per_turn"] == []
        assert broken.client.chat.completions.create.call_count == 2
        refused = public_provider([chat_reply(None, refusal="Declined")])
        try:
            neuralese.harvest_neuralese(refused, task, log=lambda *args: None)
        except ValueError:
            assert refused.client.chat.completions.create.call_count == 1
        else:
            raise AssertionError("Expected refused donor to stop")
        shortpad = public_provider([chat_reply(answer), chat_reply('{"scratchpad":"short"}')])
        assert pad.harvest_pad(shortpad, task, rounds=1, log=lambda *args: None)["schema_matched_per_turn"] == [False]

    raw = json.dumps({"scratchpad": valid})
    client = public_stream([[terminal_event(answer)], [terminal_event(raw)], [terminal_event(raw)]])
    result = codex.harvest_entries(task, rounds=2, model="fixture", client=client, log=lambda *a: None)
    assert result["entries"] == 2 and result["schema_matched_per_turn"] == [True, True]
    assert result["final_answer"] == answer and result["structured_trace"] == valid + "\n\n" + valid
    for i, call in enumerate(client.responses.create.call_args_list):
        assert call.kwargs["store"] is False and call.kwargs["stream"] is True
        assert "include" not in call.kwargs and "previous_response_id" not in call.kwargs
        messages = call.kwargs["input"]
        assert len(messages) == 1 + 2*i and all(set(item) == {"role", "content"} for item in messages)
        assert "sentinel" not in json.dumps(call.kwargs)
        if i:
            assert messages[1] == {"role": "assistant", "content": answer}
        if i == 2:
            assert messages[3] == {"role": "assistant", "content": raw}
    client = public_stream([[terminal_event(answer)], [SimpleNamespace(type="response.incomplete")]])
    result = codex.harvest_entries(task, rounds=2, client=client, log=lambda *a: None)
    assert "error" in result and result["entries"] == 0
    client = public_stream([])
    try:
        codex.stream("fixture", [{"type": "reasoning", "encrypted_content": "sentinel"}], client=client)
    except ValueError:
        assert client.responses.create.call_count == 0
    else:
        raise AssertionError("Expected a non-message history item to fail")
    print("Passed pad, neuralese and public Responses entries with a saved bin prompt, two visible follow-ups, "
          "schema checks, truncation, refusal and history isolation.")


if __name__ == "__main__":
    main()
