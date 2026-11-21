"""Exercise the restored scoring entry points on shipped data and a public HTTP fixture."""
import contextlib
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "review/gemini-bin-replay-control"


def output(*args):
    return subprocess.check_output([sys.executable, "-B", *args], cwd=ROOT, text=True)


def verify_scores():
    result = json.loads(output("az_astra.py"))
    assert result["target_chars"] == 312 and result["candidate_lengths"] == [852, 3517]
    assert result["selected"]["len"] == len(result["selected"]["trace"]) == 852
    assert result["selected"]["copy"] == 0.0
    records = json.loads((ROOT / "review/astra-sample/sample-records.json").read_bytes())["records"]
    reference, = (r for r in records if r["key"] == "bins-api")
    assert result["selected"]["summary"] == reference["provider_summary"]

    result = json.loads(output("-m", "cot_harvest.decode"))
    assert result["sample_chars"] == [27063, 1256, 872] and result["target_chars"] == 1256
    assert len(result["reconciled_text"]) == 1226
    result = json.loads(output("-m", "cot_harvest.replay"))
    assert result["samples"] == 3 and result["votes_by_segment"] == {"1": 390, "2": 7, "3": 7}
    assert result["agreed_fraction"] == 14 / 404
    assert 0 < result["order_fidelity"] < 0.01

    report = output("review/gemini-bin-replay-control/run.py")
    assert "14 Gemini reader outputs" in report and "nine historical overlap scores" in report
    print("Ran all four scoring paths on saved public outputs.")


def verify_public_control():
    reference = json.loads((CONTROL / "reference-public.json").read_bytes())
    design = json.loads((CONTROL / "design.json").read_bytes())
    spec = importlib.util.spec_from_file_location("bin_control_runner", CONTROL / "run.py")
    runner = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [str(CONTROL), *sys.path]):
        spec.loader.exec_module(runner)

    answer = "Seven returns.\nPreserve this trailing space. "
    fake_response = {"id": "fixture", "model": design["reader"], "provider": "fixture",
                     "choices": [{"finish_reason": "stop", "message": {
                         "content": answer, "unrelated_extension": "unexported-fixture-field"}}],
                     "usage": {"cost": 0.0}}
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "new-control"
        response = io.BytesIO(json.dumps(fake_response).encode())
        with patch.object(sys, "argv", ["run.py", "--collect-public", str(dest)]), \
             patch.dict(os.environ, {"OPENROUTER_API_KEY": "fixture"}), \
             patch.object(runner, "urlopen", return_value=response) as send, \
             contextlib.redirect_stdout(io.StringIO()):
            runner.main()
            request, = send.call_args.args
            assert send.call_count == 1 and request.full_url == "https://openrouter.ai/api/v1/chat/completions"
            sent = json.loads(request.data)
            assert sent["messages"] == [
                {"role": "user", "content": reference["task"]},
                {"role": "assistant", "content": reference["final_answer"]},
                {"role": "user", "content": design["solution_prompt"]},
            ]
            assert sent == json.loads((dest / "request.json").read_bytes())
            assert sorted(p.name for p in dest.iterdir()) == ["output.txt", "receipt.json", "request.json"]
            assert (dest / "output.txt").read_bytes() == answer.encode()
            receipt = json.loads((dest / "receipt.json").read_bytes())
            assert receipt["output_sha256"] == sha256(answer.encode()).hexdigest()
            assert receipt["input_sha256"] == sha256(request.data).hexdigest()
            assert "unexported-fixture-field" not in json.dumps(receipt)
            try:
                runner.main()
            except FileExistsError:
                pass
            else:
                raise AssertionError("Existing destination accepted a second call")
            assert send.call_count == 1
    print("Verified the optional public baseline through its CLI using a simulated HTTP response.")


if __name__ == "__main__":
    verify_scores()
    verify_public_control()
