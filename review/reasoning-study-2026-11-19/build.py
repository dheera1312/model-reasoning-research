"""Build a portable HTML reader with the full selected records embedded."""

import json
from collect import ROOT, save

NAMES = {
    "bins": "Eight items and two bins",
    "aisles": "Inventory before the deadline",
    "chargers": "Five robots at the chargers",
    "gripper": "One gripper and a drawer",
    "task-15": "Eight items and two bins",
    "task-4": "Inventory before the deadline",
    "task-0": "One gripper and a drawer",
    "task-8": "Pallets two deep",
}
CHECKS = {
    "bins": "The eight round trips would cost 72 m. Finishing at the 7 m bin saves one 7 m return, for 65 m. Requiring a return restores the total to 72 m.",
    "aisles": "After charging and travel the robot has 64 minutes for scans. Eight fit exactly. Without charging it has 84 minutes, which fits ten complete scans.",
    "chargers": "Two stations start two robots every 12 minutes. The fifth finishes at minute 36. A single station serves all five in 60 minutes.",
    "gripper": "Starting with the drawer closed requires staging the mug, opening the drawer, picking the mug back up and placing it inside. An open drawer permits immediate placement.",
}


def local_row(row, question, label, case, description):
    source = json.loads((ROOT / row["file"]).read_bytes())
    text, closing, answer = source["content"].partition("</think>")
    assert closing and text.startswith("<think>") and row["natural_complete"]
    if row.get("sampled_eos_id") is not None:
        if answer.endswith("<|im_end|>"):
            answer = answer.removesuffix("<|im_end|>")
        elif answer.endswith("<|endoftext|>"):
            answer = answer.removesuffix("<|endoftext|>")
    return dict(
        label=label,
        task_id=case,
        model="Qwen3-1.7B Q8_0",
        question=question,
        parts=[text.removeprefix("<think>")],
        answer=answer,
        file=row["file"],
        line=None,
        source="Local sampler • unmodified completion response",
        provenance=f"Seed {row['seed']}. Both markers were sampled. The independent tokenizer decodes every returned ID to the recorded text. The array below includes the boundary markers, the answer and any returned end-of-turn token.",
        note=description,
        ids=source["tokens"],
        count=row["trace_tokens"],
        hashes=[row["trace_sha256"]],
    )


def main():
    hosted = json.loads((ROOT / "hosted.json").read_bytes())
    manifest = json.loads((ROOT / "protocol.json").read_bytes())
    verified = json.loads((ROOT / "verification.json").read_bytes())
    original_prompts = {r["task_id"]: r["question"] for r in hosted["records"]}
    registered = {
        r["family"]: r["prompt"] for r in manifest["cases"] if r["variant"] == 0
    }
    runs = verified["runs"]
    replicas = [r for r in runs if r["group"] == "captures"]
    originals = [r for r in runs if r["group"] == "originals"]
    local = []
    for case in ("bins", "aisles", "chargers", "gripper"):
        ok = [r for r in replicas if r["case"] == case + "-0" and r["correct"]]
        if ok:
            r = min(ok, key=lambda v: manifest["seeds"].index(v["seed"]))
            local.append(
                local_row(
                    r, registered[case], "Qwen · checkable tasks", case, CHECKS[case]
                )
            )
    for case in ("bins", "aisles", "chargers", "gripper"):
        ok = [
            r
            for r in runs
            if r["group"] == "penalty" and r["case"] == case + "-0" and r["correct"]
        ]
        if ok:
            r = min(ok, key=lambda v: manifest["seeds"].index(v["seed"]))
            record = local_row(
                r, registered[case], "Qwen · repetition setting", case, CHECKS[case]
            )
            record["provenance"] += (
                " Supplemental arm with presence penalty 1.5 and up to 7,200 generated tokens. Both settings changed together."
            )
            local.append(record)
    concise = [r for r in runs if r["group"] == "concise"]
    for case in ("bins", "aisles", "chargers", "gripper"):
        ok = [
            r
            for r in concise
            if r["case"] == case + "-0" and r.get("conclusion_correct")
        ]
        if ok:
            r = min(ok, key=lambda v: manifest["seeds"].index(v["seed"]))
            note = CHECKS[case] + (
                " The final answer follows the requested format."
                if r["correct"]
                else " The final number is boxed after explanatory text."
            )
            record = local_row(
                r, registered[case], "Qwen · brief instruction", case, note
            )
            record["provenance"] += (
                " Additional system instruction: Use a short calculation or short action sequence. Once you have checked it, give the requested final answer."
            )
            local.append(record)
    for case in ("bins", "aisles", "chargers", "gripper"):
        ok = [
            r
            for r in runs
            if r["group"] in {"captures", "penalty"}
            and r["case"] == case + "-0"
            and r.get("conclusion_correct")
            and not r["correct"]
        ]
        if ok:
            r = min(ok, key=lambda v: (manifest["seeds"].index(v["seed"]), v["group"]))
            record = local_row(
                r,
                registered[case],
                "Qwen · boxed conclusions",
                case,
                CHECKS[case]
                + " The final number is correct. The response includes an explanation despite the request for just an integer.",
            )
            record["provenance"] += (
                " This secondary reading accepts an explicit terminal boxed integer and keeps it separate from strict passes. Sampler arm: "
                + r["group"]
                + "."
            )
            local.append(record)
    original_reviews = json.loads((ROOT / "original-reviews.json").read_bytes())
    for case, question in original_prompts.items():
        ok = [r for r in originals if r["case"] == case and r["natural_complete"]]
        if ok:
            r = min(ok, key=lambda v: manifest["seeds"].index(v["seed"]))
            local.append(
                local_row(
                    r,
                    question,
                    "Qwen · original prompts",
                    case,
                    original_reviews.get(
                        r["file"],
                        "First completed local sample in seed order for this exact archived prompt. Completion records the presence of both the thinking span and the answer.",
                    ),
                )
            )
    hosted_rank = [
        "GLM · reasoning.text",
        "Astra · first call",
        "Gemini 3.8 · first call",
        "Argon · first call",
        "Gemini 3.8 · reasoning.text",
        "Argon · reasoning.text",
    ]
    all_questions = {
        c["family"] + "-" + str(c["variant"]): c["prompt"] for c in manifest["cases"]
    }
    examples = []
    for case in ("bins", "aisles", "gripper", "chargers"):
        ok = [
            r
            for r in runs
            if r["group"] != "repeat"
            and r.get("conclusion_correct")
            and r["case"].rsplit("-", 1)[0] == case
        ]
        if not ok:
            continue

        def sample_order(r):
            started = json.loads(
                (ROOT / r["file"]).with_suffix(".request.json").read_bytes()
            )["started_utc"]
            return (int(r["case"].rsplit("-", 1)[1]), started)

        trial = min(ok, key=sample_order)
        alternate_checks = {
            "chargers": "This version has one working station. Five consecutive 12-minute charges take 60 minutes. The two-station version finishes in 36.",
            "aisles": "With no charging stop, 84 minutes remain after travel. Ten whole scans fit and four minutes are left over.",
            "bins": "A required return to the table costs two traversals for every item. The total is 72 metres and every ordering ties.",
            "gripper": "The drawer starts open and the robot already holds the mug. One placement action reaches the goal.",
        }
        note = alternate_checks[case] if trial["case"].endswith("-1") else CHECKS[case]
        sample = local_row(
            trial,
            all_questions[trial["case"]],
            "Qwen · selected examples",
            case,
            note,
        )
        if not trial["correct"]:
            sample["note"] += (
                " The final answer adds explanation or boxing to the requested integer."
            )
        settings = {
            "captures": "Baseline sampling at a 3,500-token cap.",
            "penalty": "Supplemental presence penalty of 1.5 and a 7,200-token cap.",
            "extended": "Fresh run of a truncated control with the output cap raised to 8,000 tokens.",
            "concise": "Supplemental 3,500-token run with a system instruction to use a short calculation or action sequence and give the answer after checking it.",
        }
        sample["provenance"] += " " + settings[trial["group"]]
        examples.append(sample)
    for r in [x for x in runs if x["group"] == "extended" and x["natural_complete"]]:
        case = r["case"].rsplit("-", 1)[0]
        if r["case"] in original_prompts:
            item = local_row(
                r,
                original_prompts[r["case"]],
                "Qwen · higher budget",
                r["case"],
                original_reviews.get(
                    r["file"],
                    "Repeated the original prompt with an 8,000-token output cap.",
                ),
            )
        elif r.get("conclusion_correct"):
            item = local_row(
                r, all_questions[r["case"]], "Qwen · higher budget", case, CHECKS[case]
            )
        else:
            continue
        item["provenance"] += (
            " Fresh repeat of a truncated control with only the output cap changed."
        )
        local.append(item)
    for family, case in (
        ("bins", "task-15"),
        ("aisles", "task-4"),
        ("gripper", "task-0"),
    ):
        if len(examples) == 4:
            break
        if any(r["task_id"] == family for r in examples):
            continue
        linked = next(
            (
                r
                for r in local
                if r["label"] in {"Qwen · original prompts", "Qwen · higher budget"}
                and r["task_id"] == case
            ),
            None,
        )
        if family == "bins":
            linked = next(
                (r for r in local if r["file"] == "extended/019-task-15.json"), linked
            )
        if linked:
            examples.append(dict(linked, label="Qwen · selected examples"))
    for case in ("task-8", "task-4", "task-0", "task-15"):
        if len(examples) == 4:
            break
        if any(r["task_id"] == case for r in examples):
            continue
        original = next(
            (
                r
                for r in local
                if r["label"] == "Qwen · original prompts" and r["task_id"] == case
            ),
            None,
        )
        if original:
            examples.append(dict(original, label="Qwen · selected examples"))
    records = (
        examples
        + local
        + [r for label in hosted_rank for r in hosted["records"] if r["label"] == label]
    )
    counts = {
        k: sum(bool(v.get(k)) for v in replicas)
        for k in ["correct", "natural_complete"]
    }
    counts.update(
        trials=len(replicas),
        original_closed=sum(v["natural_complete"] for v in originals),
        original_total=len(originals),
    )
    supp = [v for v in runs if v["group"] == "penalty"]
    counts.update(
        supp_total=len(supp),
        supp_closed=sum(v["natural_complete"] for v in supp),
        supp_correct=sum(v["correct"] for v in supp),
    )
    notes = {
        "insolve": "The prompt required a visible scratchpad and answer in one solving response. The two fields can be checked against each other. The collection flag alone does not establish causal reliance.",
        "structured_scratchpad": "A follow-up asked the model to write a structured scratchpad after an initial solution. Its revisions can be evidence of work on the later request.",
        "structured_entries": "Follow-up rounds requested explicit decisions and alternatives. Part of the structure is supplied by that request.",
        "neuralese": "A follow-up explicitly requested compact symbolic notation. These strings are text produced in that style. The Gemini bin-sort record consists of three periods.",
    }
    appendix = []
    import hashlib

    corpus = ROOT.parents[1] / "corpus" / "SUMMARY_CORPUS.jsonl"
    for line in corpus.read_text().splitlines():
        item = json.loads(line)
        if (
            item["id"] != "task-15"
            or item["channel"] not in notes
            or item["donor"] not in {"astra", "gemini", "argon"}
        ):
            continue
        assert (
            hashlib.sha256(item["summary_trace"].encode()).hexdigest() == item["sha256"]
        )
        appendix.append(
            dict(
                label=item["donor"] + " · " + item["channel"],
                method=item["channel"],
                text=item["summary_trace"],
                source=item["source_log"],
                answer=item["final_answer"] if item["channel"] == "insolve" else None,
                note=notes[item["channel"]],
                sha256=item["sha256"],
            )
        )
    counts.update(
        brief_n=len(concise),
        brief_ok=sum(r.get("conclusion_correct", False) for r in concise),
    )
    counts["semantic_total"] = sum(
        v.get("conclusion_correct", False) for v in replicas + supp
    )
    readouts = {}
    checks = ROOT / "span-test.json"
    if checks.exists():
        for result in json.loads(checks.read_bytes()):
            target = result["target"]
            case = readouts.setdefault(target, {"expected": result["target_expected"]})
            case[result["group"]] = result["number"]
    free_reads = {}
    free_file = ROOT / "free-readout.json"
    if free_file.exists():
        for result in json.loads(free_file.read_bytes()):
            case = free_reads.setdefault(
                result["target"], {"expected": result["target_expected"]}
            )
            case[result["kind"]] = (
                result["terminal_integer"] if result["stop"] == "eos" else None
            )
    data = json.dumps(
        {
            "freeReads": free_reads,
            "readouts": readouts,
            "methods": appendix,
            "names": NAMES,
            "records": records,
            "counts": counts,
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    template = (ROOT / "reader.html.template").read_text()
    save(ROOT / "index.html", template.replace("/*RECORDS*/", data).encode())


if __name__ == "__main__":
    main()
