"""Exercise the archived public methods locally with synthetic SDK fixtures and a saved bin task."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cot_harvest.batch import load_tasks, run_task, main as batch_main
from cot_harvest.metrics import _quality
from cot_harvest.methods import copy_visible_text
from cot_harvest.templates import SLOT_NAMES


def chat(content, parts=()):
    return {"choices": [{"finish_reason": "stop", "message": {
        "content": content, "reasoning_details": [
            *[{"type": "reasoning.text", "text": t} for t in parts],
            {"type": "reasoning.encrypted", "data": "ignored fixture"},
        ]}}], "usage": {"cost": 0.01}}


def summary(text, answer):
    return {"status": "completed", "output": [
        {"type": "reasoning", "summary": [{"type": "summary_text", "text": text}], "encrypted_content": "ignored fixture"},
        {"type": "message", "content": [{"type": "output_text", "text": answer}]}]}


def held_out_fields(client):
    for call in client.mock_calls:
        for path in ("ignored fixture", "previous_response_id", "reasoning_details", "encrypted_content"):
            assert path not in json.dumps(call.kwargs), path


def main():
    rows = [json.loads(l) for l in (ROOT / "logs/insolve-gemini-v1.jsonl").read_text().splitlines()]
    row = next(r for r in rows if r["task"]["id"] == "task-15")
    task, record = row["task"], row["result"]
    assert len(load_tasks(None)) == 6
    assert _quality(record["summary_trace"], record["final_answer"]) == record["quality"]
    client = Mock()
    create = client.chat.completions.create
    create.return_value = chat(json.dumps({"answer": record["final_answer"], "scratchpad": record["summary_trace"]}))
    saved = run_task(client, "fixture", task, "insolve")
    assert saved["same_call_answer"] == record["final_answer"]
    assert saved["fields"]["scratchpad"]["raw"]["parts"] == [record["summary_trace"]]

    for channel in ("reasoning_text", "summary"):
        c = Mock()
        responses = c.responses.create if channel == "summary" else c.chat.completions.create
        if channel == "summary":
            responses.side_effect = [summary("First part.", "A"), summary("First part. More work.", "B")]
        else:
            responses.side_effect = [chat("A", ["First part."]), chat("B", ["First part.", "More work."])]
        journal = []
        reviewed = run_task(c, "fixture", task, channel, turns=2, raw_sink=journal.append)
        assert [e["turn"] for e in journal] == [1, 2]
        assert reviewed["raw_text_turns"] == journal and reviewed["answers_by_turn"] == ["A", "B"]
        assert reviewed["reading_copy"] == "First part.\nMore work."
        assert reviewed["new_chars_per_turn"] == [12, 11]
        assert responses.call_count == 2
        history = responses.call_args.kwargs["input" if channel == "summary" else "messages"]
        assert history[:2] == [{"role": "user", "content": task["prompt"]}, {"role": "assistant", "content": "A"}]
        held_out_fields(c)

    c = Mock()
    raw_chat = chat("Answer", ["Exposed text."])
    message = raw_chat["choices"][0]["message"]
    message["reasoning"] = "Alias."
    message["reasoning_content"] = "Alias."
    message["reasoning_details"].append({"type":"reasoning.summary", "summary":"Summary."})
    c.chat.completions.create.return_value = raw_chat
    visible = run_task(c, "fixture", task, "chat_visible_fields")
    assert visible["raw_text_turns"][0]["parts"] == ["Alias.", "Alias.", "Exposed text.", "Summary."]
    assert visible["reading_copy"] == "Alias.\nExposed text.\nSummary."
    assert visible["part_paths_by_turn"][0][-1] == "message.reasoning_details[2].summary"
    assert "ignored fixture" not in json.dumps(visible)

    c = Mock()
    textparts = [SimpleNamespace(text="Public summary.", thought=True, thought_signature="ignored fixture"),
                 SimpleNamespace(text="Initial answer.", thought=False)]
    content = SimpleNamespace(parts=textparts)
    c.models.generate_content.return_value = SimpleNamespace(candidates=[SimpleNamespace(content=content, finish_reason="STOP")])
    native = run_task(c, "fixture", task, "native_summary", turns=2)
    assert len(native["raw_text_turns"]) == 2 and native["reading_copy"] == "Public summary."
    assert c.models.generate_content.call_args.kwargs["contents"][1] == {"role": "model", "parts": [{"text": "Initial answer."}]}
    held_out_fields(c)

    for mode,field in (("structured_scratchpad","scratchpad"),("structured_entries","scratchpad"),("neuralese","t")):
        c = Mock()
        c.chat.completions.create.side_effect = [chat("Original answer"), chat(json.dumps({field:"Check A."})),
                                                 chat(json.dumps({field:"Check B."}))]
        result = run_task(c, "fixture", task, mode, turns=2)
        assert result["initial_answer"] == "Original answer" and result["entries"] == ["Check A.", "Check B."]
        assert result["structured_trace"] == "Check A.\n\nCheck B."
        assert c.chat.completions.create.call_count == 3
        held_out_fields(c)

    c = Mock()
    step = {name: "" for name in SLOT_NAMES}
    step.update(skeleton="unresolved: {unknown}", unknown="Missing end location.")
    incorrect = dict(step, unknown="")
    c.chat.completions.create.side_effect = [chat("Answer"), chat(json.dumps({"steps": [incorrect] + [step]*7})),
                                             chat(json.dumps({"steps": [step]}))]
    sk = run_task(c, "fixture", task, "skeleton")
    assert sk["steps"] == [step]*8 and sk["structured_trace"].count("unresolved: Missing end location.") == 8

    c = Mock()
    score = {"restates_constraints": True, "recomputes": True, "tests_edge_cases": False, "backtracks": False,
             "flags_uncertainty": True, "unverifiable_specifics": 0, "reads_as_thinking": 2}
    c.chat.completions.create.return_value = chat(json.dumps(score))
    assert run_task(c, "fixture", {**task, "summary_trace":"Visible notes"}, "grade") == score
    c.chat.completions.create.side_effect = [chat('{"t":"abc"}'),chat('{"t":"de"}')]
    checked = copy_visible_text(c, "fixture", "abcde", chunk_chars=3)
    assert checked["segments"] == ["abc", "de"] and checked["exact_rejoin"] and checked["minimum_similarity"] == 1
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        tasks, out = p / "tasks.jsonl", p / "results.jsonl"
        tasks.write_text(json.dumps(task) + "\n", encoding="utf-8")
        c = Mock()
        c.responses.create.return_value = summary("Visible field.", "Answer.")
        args = ["batch", "--provider", "openai", "--model", "fixture", "--mode", "summary",
                "--tasks", str(tasks), "--out", str(out)]
        with patch.dict(sys.modules, {"openai": SimpleNamespace(OpenAI=lambda: c)}), patch.object(sys, "argv", args):
            batch_main()
        events = [json.loads(line) for line in out.read_text().splitlines()]
        assert [e["event"] for e in events] == ["field", "result"]
        assert events[0]["raw"] == events[1]["result"]["raw_text_turns"][0]
        assert all(e["id"] == task["id"] for e in events) and "ignored fixture" not in out.read_text()
    print("Passed public field history, cross-turn deduplication, native summaries, four structured methods, grading, copy fidelity and archived bin checks.")


if __name__ == "__main__":
    main()
