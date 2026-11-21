"""Feed closed local thinking spans through the three existing collector routes offline."""

import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from tokenizers import Tokenizer
from collect import ROOT, save

sys.path.insert(0, str(ROOT.parent))
from verify_saved_capture import batch_replay
from verify import TOKENIZER_SHA


def main():
    tokenizer = Path(sys.argv[1])
    assert hashlib.sha256(tokenizer.read_bytes()).hexdigest() == TOKENIZER_SHA
    tk = Tokenizer.from_file(str(tokenizer))
    runs = json.loads((ROOT / "verification.json").read_bytes())["runs"]
    # First complete run for each condition, including incorrect answers, irrespective of length.
    selected = {}
    for r in sorted(runs, key=lambda r: r["seed"]):
        if r["natural_complete"]:
            selected.setdefault((r["group"], r["case"]), r)
    results = []
    for r in selected.values():
        obj = json.loads((ROOT / r["file"]).read_bytes())
        span = obj["tokens"][1 : r["closed_index"]]
        field = tk.decode(span, skip_special_tokens=False)
        for model in ["gemini", "argon", "astra"]:
            with (
                tempfile.TemporaryDirectory() as temp,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result, events = batch_replay(Path(temp), model, [[field]])
            (received,) = events[0]["parts"]
            exact_text = received.encode() == field.encode()
            exact_ids = tk.encode(received, add_special_tokens=False).ids == span
            assert (
                exact_text
                and hashlib.sha256(received.encode()).hexdigest() == r["trace_sha256"]
            )
            results.append(
                {
                    "reference": r["file"],
                    "simulated_route": model,
                    "field": events[0]["field"],
                    "raw_bytes": len(received.encode()),
                    "original_ids": len(span),
                    "raw_text_exact": exact_text,
                    "retokenized_raw_ids_exact": exact_ids,
                    "reading_copy_bytes": len(result["summary_trace"].encode()),
                    "reading_copy_ids": len(
                        tk.encode(result["summary_trace"], add_special_tokens=False).ids
                    ),
                    "reading_copy_exact": result["summary_trace"] == field,
                }
            )
    save(
        ROOT / "collector-check.json",
        json.dumps({"hosted_calls": 0, "tested": results}, indent=1).encode(),
    )
    print(len(results), "offline route checks")


if __name__ == "__main__":
    main()
