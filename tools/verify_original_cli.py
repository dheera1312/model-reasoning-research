"""Offline dispatch checks for the original CLI paths, including raw journaling and resume."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Namespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import batch
import run
from cot_harvest.providers import OpenRouterProvider, ProviderResponse
from cot_harvest.templates import SLOT_NAMES
from smoke_test import FakeProvider
from verify_legacy_collectors import chat, summary


def responses_stream(text):
    item = Namespace(type="message", role="assistant", content=[Namespace(type="output_text", text=text)])
    event = Namespace(type="response.completed", response=Namespace(output=[item]))
    return nullcontext([event])


def main():
    with TemporaryDirectory() as directory:
        temp = Path(directory)
        row = {"id": "control", "prompt": "Compute two plus two."}
        task_file = temp / "tasks.jsonl"
        task_file.write_text(json.dumps(row) + "\n")
        client = Mock()

        def initialize(provider, model, effort="low"):
            provider.model, provider.effort, provider.client, provider.history = model, effort, client, []

        def raw_chat(_provider, messages, **options):
            assert all(set(m) == {"role", "content"} for m in messages)
            schema = options["response_format"]["json_schema"]["schema"]
            field, = schema["properties"]
            content = json.dumps({field: "Check: two plus two equals four. " * 8})
            return ProviderResponse(content, [])

        step = {name: "" for name in SLOT_NAMES}
        step.update(skeleton="unresolved: {unknown}", unknown="Needs measurement.")
        answer = "4"
        raw_part = "\tCompute twice.\n"
        typed = chat(answer, [raw_part, raw_part])
        native_parts = [Namespace(text=raw_part, thought=True), Namespace(text=answer, thought=False)]
        native_response = Namespace(candidates=[Namespace(content=Namespace(parts=native_parts))])
        sdk = Mock()
        sdk.Client.return_value.chats.create.return_value.send_message.return_value = native_response
        sdk.types = Namespace(ThinkingConfig=Namespace, GenerateContentConfig=Namespace)
        modules = {"google": Namespace(genai=sdk), "google.genai": sdk}

        with patch.object(OpenRouterProvider, "__init__", initialize), \
             patch.object(OpenRouterProvider, "donor_call", return_value=ProviderResponse(answer, [])), \
             patch.object(OpenRouterProvider, "raw_chat", raw_chat), \
             patch.dict(sys.modules, modules), patch.dict(os.environ, {"GOOGLE_API_KEY": "fixture"}):
            for mode in batch.MODES:
                client.reset_mock()
                client.chat.completions.create.side_effect = None
                client.responses.create.side_effect = None
                client.chat.completions.create.return_value = typed
                if mode == "summary":
                    client.responses.create.return_value = summary(raw_part, answer)
                elif mode == "insolve":
                    client.chat.completions.create.return_value = chat(json.dumps({"scratchpad": "2+2", "answer": answer}))
                elif mode == "structured":
                    client.responses.create.side_effect = [
                        responses_stream(answer), responses_stream('{"scratchpad":"2+2"}')]
                elif mode == "skeleton":
                    client.chat.completions.create.side_effect = [chat(answer), chat(json.dumps({"steps": [step]*8}))]
                out = temp / (mode + ".jsonl")
                donor = "gemini" if mode == "native" else "astra"
                args = [str(task_file), "--out", str(out), "--donor", donor, "--mode", mode,
                        "--turns", "1", "--workers", "1"]
                assert batch.main(args) == 0, mode
                record = json.loads(out.read_text())
                result = record["result"]
                assert record["task"] == row and result["final_answer"] == answer, mode
                assert result.get("summary_trace") or result.get("structured_trace"), mode
                if mode == "text":
                    raw = json.loads(out.with_name(out.name + ".raw.jsonl").read_text())
                    assert raw["parts"] == [raw_part, raw_part] and raw["turn"] == 1
                previous = out.read_bytes()
                prior_calls = list(client.mock_calls)
                assert batch.main(args) == 0 and out.read_bytes() == previous
                assert client.mock_calls == prior_calls, mode

            for name, content, finish in [
                ("malformed", '{"scratchpad":2}', "stop"),
                ("truncated", '{"scratchpad":"unfinished', "length"),
                ("limited", '{"scratchpad":"2+2","answer":"4"}', "length"),
            ]:
                out = temp / (name + ".jsonl")
                args = [str(task_file), "--out", str(out), "--donor", "astra",
                        "--mode", "insolve", "--turns", "1", "--workers", "1"]
                failed = chat(content, [raw_part])
                failed["choices"][0]["finish_reason"] = finish
                client.chat.completions.create.side_effect = None
                client.chat.completions.create.return_value = failed
                assert batch.main(args) == 1 and batch.main(args) == 1
                result = json.loads(out.read_text())["result"]
                assert result["message_content"] == content and result["status"] == finish and result["error"]
                assert result["fields"]["reasoning_text"]["raw"]["parts"] == [raw_part]
                journal = out.with_name(out.name + ".raw.jsonl")
                assert json.loads(journal.read_text().splitlines()[0])["parts"] == [raw_part]
                client.chat.completions.create.return_value = chat('{"scratchpad":"2+2","answer":"4"}')
                assert batch.main([*args, "--retry-errors"]) == 0 and batch.main(args) == 0
                retry = json.loads(out.read_text().splitlines()[1])
                assert retry["attempt"] == 2 and retry["result"]["same_call_answer"] == "4"

            for field_mode in ("text", "summary"):
                out = temp / ("absent-" + field_mode + ".jsonl")
                args = [str(task_file), "--out", str(out), "--donor", "astra",
                        "--mode", field_mode, "--turns", "1", "--workers", "1"]
                client.chat.completions.create.return_value = chat(answer, [])
                ordinary = summary("unused", answer)
                ordinary["output"][0]["summary"] = []
                client.responses.create.return_value = ordinary
                assert batch.main(args) == 0
                res = json.loads(out.read_text())["result"]
                assert res["summary_trace"] == "" and res["final_answer"] == answer
                assert res["raw_text_turns"][0]["parts"] == [] and "error" not in res
            unfinished = summary(raw_part, answer)
            unfinished["status"] = "incomplete"
            client.responses.create.return_value = unfinished
            incomplete_path = temp / "incomplete-summary.jsonl"
            assert batch.main([str(task_file), "--out", str(incomplete_path), "--donor", "astra",
                               "--mode", "summary", "--turns", "1", "--workers", "1"]) == 1
            res = json.loads(incomplete_path.read_text())["result"]
            assert res["statuses"] == ["incomplete"] and res["raw_text_turns"][0]["parts"] == [raw_part]

            failure_out = temp / "failure.jsonl"
            args = [str(task_file), "--out", str(failure_out), "--donor", "astra",
                    "--mode", "text", "--turns", "1", "--workers", "1"]
            client.chat.completions.create.side_effect = RuntimeError("fixture failure")
            assert batch.main(args) == 1
            count = client.chat.completions.create.call_count
            assert batch.main(args) == 1 and client.chat.completions.create.call_count == count
            client.chat.completions.create.side_effect = None
            client.chat.completions.create.return_value = typed
            assert batch.main([*args, "--retry-errors"]) == 0
            outcomes = [json.loads(line) for line in failure_out.read_text().splitlines()]
            assert [r["attempt"] for r in outcomes] == [1, 2]
            assert outcomes[0]["result"]["error"] == "RuntimeError" and outcomes[1]["result"]["final_answer"] == answer
            assert json.loads((temp / "failure.jsonl.raw.jsonl").read_text())["attempt"] == 2
            assert batch.main(args) == 0
            task_file.write_text(json.dumps({**row, "prompt": "A different task."}) + "\n")
            count = client.chat.completions.create.call_count
            with patch.object(sys, "stderr", Mock()):
                try:
                    batch.main(args)
                except SystemExit as error:
                    assert error.code == 2
                else:
                    raise AssertionError("Changed input reused an existing ID")
            assert client.chat.completions.create.call_count == count

        with patch.object(run, "make_provider", side_effect=[FakeProvider(), Namespace(
                client=client, model="fixture", effort="xhigh")]):
            client.responses.create.side_effect = None
            client.responses.create.return_value = summary("Plan matches the task.", "Done.")
            out = temp / "probe.jsonl"
            assert run.main(["--probe", run.PROBES[0]["id"], "--provider", "astra",
                             "--mode", "all", "--out", str(out)]) == 0
            result = json.loads(out.read_text())["result"]
            assert result["forced"]["final_answer"] == "FINAL_ANSWER: 42"
            assert result["summary"]["final_answer"] == "Done."
            assert len(result["summary"]["raw_text_turns"]) == 3

        text_only = Mock()
        text_only.start.return_value = ProviderResponse("A usable answer with no planner step.", [])
        endless = FakeProvider()
        endless.tool_result = lambda *a, **kw: endless.start("another step", {"name": "record_plan_step"})
        for mode, provider, name in [("forced", text_only, "text-only"), ("all", text_only, "all-text-only"),
                                      ("forced", endless, "tool-limit")]:
            out = temp / (name + ".jsonl")
            providers = [provider, Namespace(client=client, model="fixture", effort="xhigh")]
            with patch.object(run, "make_provider", side_effect=providers):
                assert run.main(["--probe", run.PROBES[0]["id"], "--provider", "astra",
                                 "--mode", mode, "--out", str(out)]) == 1
            result = json.loads(out.read_text())["result"]
            if mode == "all":
                assert "error" in result and result["summary"]["final_answer"] == "Done."
                result = result["forced"]
            assert result["error"]
            if provider is text_only:
                assert result["final_answer"] == text_only.start.return_value.text and result["tool_calls"] == 0
            else:
                assert result["final_answer"] is None and len(result["calls"]) == 12

    print("Verified eight batch modes, duplicate-preserving journaling, resume, error retries, input collisions, malformed/truncated responses, absent fields, both probe modes, and incomplete tool plans using local fixtures.")


if __name__ == "__main__":
    main()
