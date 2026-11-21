"""Write the current audit findings from verified receipts."""

import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from statistics import median
from collect import ROOT, save


def read(name):
    return json.loads((ROOT / name).read_bytes())


def method_table():
    corpus = (ROOT.parents[1] / "corpus/SUMMARY_CORPUS.jsonl").read_bytes()
    groups = defaultdict(list)
    for line in corpus.splitlines():
        if line.strip():
            row = json.loads(line)
            groups[row["channel"]].append(row)
    descriptions = {
        "insolve": "Scratchpad requested alongside the answer in the solving call",
        "structured_scratchpad": "A later call fills a requested scratchpad schema",
        "summary": "Provider summary text accumulated and deduplicated across turns",
        "reasoning_text": "Provider reasoning field accumulated and deduplicated across turns",
        "composite": "A provider summary joined to a separate generation",
        "second_pass": "Another generation on the same task",
        "neuralese": "A prompt explicitly requests symbolic shorthand",
        "structured_entries": "A schema requests typed entries in chunks",
        "skeleton": "A generated account fills the slots of a supplied template",
        "native": "Gemini provider text assembled with sentence deduplication",
    }
    lines = [
        "### How the historical methods compare",
        "",
        "The table counts curated records. Character counts cover the whole stored text, which for several methods includes follow-up turns. The dollar column sums positive amounts recorded in the corpus. Missing amounts and zeros may reflect bookkeeping. These sums cannot establish total spend or hours worked. Composite records reuse outputs from other channels.",
        "",
        "| Saved channel | How the text was produced | Records | Median stored characters | Rows with positive cost | Recorded positive USD |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for channel, rows in sorted(
        groups.items(), key=lambda item: (-len(item[1]), item[0])
    ):
        costs = [
            r["cost_usd"]
            for r in rows
            if isinstance(r.get("cost_usd"), (int, float)) and r["cost_usd"] > 0
        ]
        chars = median(r["chars"] for r in rows)
        amount = f"${sum(costs):,.2f}" if costs else "—"
        lines.append(
            f"| `{channel}` | {descriptions[channel]} | {len(rows)} | {chars:,.1f} | {len(costs)} | {amount} |"
        )
    lines.extend(
        [
            "",
            f"Source: `corpus/SUMMARY_CORPUS.jsonl`, SHA-256 `{hashlib.sha256(corpus).hexdigest()}`.",
            "",
        ]
    )
    return lines


def main():
    v = read("verification.json")
    rows = v["runs"]
    html = (ROOT / "index.html").read_text()
    data = json.loads(
        re.search(
            r'<script id="data" type="application/json">(.*?)</script>', html, re.S
        ).group(1)
    )
    bin_quotes = [
        (
            "Qwen · selected examples",
            "answer",
            "same-call answer",
            "prioritizing items that are likely to go to the same bin to minimize back-and-forth trips.",
        ),
        (
            "GLM · reasoning.text",
            "parts",
            "first retained reasoning text",
            "So total = 2ΣD_i - D_8.",
        ),
        (
            "Gemini 3.8 · first call",
            "answer",
            "same-call answer",
            "This eliminates the longest empty return trip.",
        ),
        (
            "Argon · first call",
            "answer",
            "same-call answer",
            "goes directly to its charging dock next to the bin.",
        ),
        (
            "Astra · first call",
            "parts",
            "first-call summary",
            "save the farther bin for last while sorting the other seven in any order.",
        ),
    ]
    excerpts = []
    for label, field, field_label, quote in bin_quotes:
        row = next(
            r
            for r in data["records"]
            if r["label"] == label and r["task_id"] == "task-15"
        )
        text = row["parts"][0] if field == "parts" else row[field]
        assert quote in text
        excerpts.append(f"| {label.split(' · ')[0]} | {field_label} | “{quote}” |")
    now = datetime.now(timezone.utc)
    started = datetime.fromisoformat("2026-11-19T01:53:21+00:00")
    seconds = max(0, int((now - started).total_seconds()))
    lines = [
        "# What we can show",
        "",
        "Open `index.html` for the full prompts, generated thinking spans, answers and sampled token IDs. The reader also contains four original hosted tasks with provenance for each displayed field. For structured data, use `four-samples.jsonl` for the local token records and `astra-first-turns.jsonl` for the four hosted summary–answer pairs.",
        "",
        f"Study began at {started:%H:%M:%S} UTC on 19 November 2026. This edition was checked at {now:%H:%M:%S} UTC, {seconds // 3600} h {(seconds % 3600) // 60} min after the start. New hosted inference calls and billed API spend were both zero.",
        "",
        "## The four examples",
        "",
        "Qwen3-1.7B Q8_0 emitted both thinking delimiters and each answer in one completion. The prompt template contained neither delimiter. An independent tokenizer reproduced the entire response from the saved sampler IDs, including its final end-of-turn token.",
        "",
        "| Task | Thinking tokens | What to check |",
        "|---|---:|---|",
    ]
    for r in [r for r in data["records"] if r["label"] == "Qwen · selected examples"]:
        lines.append(
            f"| {data['names'][r['task_id']]} | {r['count']:,} | {r['note']} |"
        )
    lines += [
        "",
        "For numerical tasks the reader selects the earliest completed response with a correct bare or terminal boxed integer, preferring the base condition. Original tasks fill any remaining places in the four-example view. The original bin-sort example gives priority to the higher-cap repeat with a checked 6,000-token prefix. Other original samples use the first completed seed. The full run inventory includes incomplete generations and incorrect answers.",
        "",
        "## Completion and correctness",
        "",
        "| Condition | Saved responses | Thinking span closed | Response complete | Correct bare integer | Correct bare or terminal boxed integer |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    display = {
        "captures": "Baseline, 3,500-token cap",
        "penalty": "Presence penalty 1.5, 7,200-token cap",
        "concise": "Brief system instruction, 3,500-token cap",
        "originals": "Unmodified original prompts, 6,000-token cap",
    }
    for group, name in display.items():
        a = [r for r in rows if r["group"] == group]
        strict = (
            str(sum(r.get("correct", False) for r in a))
            if group != "originals"
            else "n/a"
        )
        semantic = (
            str(sum(r.get("conclusion_correct", False) for r in a))
            if group != "originals"
            else "n/a"
        )
        lines.append(
            f"| {name} | {len(a)} | {sum(r['has_closing_marker'] for r in a)} | {sum(r['natural_complete'] for r in a)} | {strict} | {semantic} |"
        )
    total_complete = sum(r["natural_complete"] for r in rows)
    total_tokens = sum(r["emitted_ids"] for r in rows)
    lines += [
        "",
        f"Including budget repeats and full-request replications, {len(rows)} saved generation responses contained {total_tokens:,} sampled IDs. {total_complete} runs closed their thinking span, generated an answer and reached an end-of-turn token. Forced-choice readouts are counted separately.",
        "",
        "The registered primary numerical score requires an integer alone. The secondary score accepts an explicit terminal boxed integer after an explanation. It was added after seeing the first such output. A token-limit stop never qualifies as a complete sample. The presence-penalty arm also changes the output budget, so its results cannot isolate the effect of that penalty. The study is time-limited. Counts describe saved responses. Power-related timeouts and the runtime restart are documented separately in `interruptions.jsonl`.",
        "",
        "The four deterministic checks enumerate bin routes, count feasible whole scans, schedule charging waves and search the legal gripper states. The two conditions give 65 and 72 metres, 8 and 10 scans, 36 and 60 minutes, and 4 and 1 gripper actions.",
        "",
        "## What the hosted archive establishes",
        "",
        "| Model label in the log | Best existing evidence | Finding on the original tasks |",
        "|---|---|---|",
        "| GLM-5.3-Flash | First retained reasoning.text turn, bin sort, 30,270 characters | It questions grouping, corrects a counting error and derives twice the sum of trip distances minus the distance to the last bin. It then checks the sign. The first answer was not independently preserved. |",
        "| Gemini 3.8 Flash | Initial adapter field values and the answer from that same call | It explicitly chooses the farther bin for the final trip if it may stop there. Its alternating-order advice adds a turning-cost assumption. |",
        "| Argon | Initial adapter field values and the answer from that same call | It notices the final-trip exception, then introduces a charging dock. On aisle 7 it considers the correct single aisle and an unnecessary seven-aisle scenario with an assumed energy budget. |",
        "| Astra | First retained provider summary and the first-call answer | It states the endpoint conditions on sorting, keeps the energy decision conditional in the aisle task, and distinguishes storage depth from height. Its summary briefly confuses an eight-minute duration with an item count. |",
        "",
        "For a hosted four-task walkthrough, use Astra for grounded answers paired with exposed summaries. For one long hosted account of revising a mathematical argument, use the GLM bin example. These are judgments about the inspected examples. Each log supplies a model route label. None of the hosted artifacts supplies an independent private-token reference.",
        "",
        "### Five outputs on the same eight-item problem",
        "",
        "Every item starts on the table and the gripper takes one at a time. Under the per-trip distance model, if the robot can stop at the final bin, every earlier delivery requires a return to the table. Saving the farther bin for last eliminates the longest return. If the robot must finish at the table, every delivery has a return and the order is immaterial. Grouping by bin can change turns or stability costs if a task specifies those extra costs.",
        "",
        "| Model | Field quoted | Exact excerpt |",
        "|---|---|---|",
        *excerpts,
        "",
        "### The other three matched hosted prompts",
        "",
        "| Original task | Gemini 3.8 Flash | Argon | Astra |",
        "|---|---|---|---|",
        "| Inventory aisle 7 before 18:00 | Reads aisle 7 as one aisle. Some travel times and battery guarantees rely on assumptions. | Covers one aisle, then calculates an additional seven-aisle scenario using an assumed discharge rate. | The summary briefly mistakes eight minutes for a count. The answer uses the correct 90-minute window and leaves energy consumption conditional. |",
        "| Put a mug in a drawer | Identifies the one-gripper conflict and conditions the re-grasp on clearance. | Addresses the grasp and drawer order, then supplies numerical clearances absent from the question. | Identifies the free-gripper constraint and states its assumption that the drawer should end closed. |",
        "| Retrieve pallets stored two deep | Discusses stability, then assumes vertical stacking. | Fixes a two-wide, two-high, two-deep layout when only depth is specified. | Distinguishes depth from height and conditions retrieval on what physically blocks access. |",
        "",
        "The reader contains the full first-call text and answer behind each assessment. These four hand-checked prompts support selecting a demonstration. Broader model rankings would require a representative evaluation.",
        "",
        "The archive contains 25 original Gemini and 25 original Argon calls in the two matched files. Every one stores two byte-identical strings in its thought-summary array. The reader preserves both entries. In the Astra 25-task summary run, 22 first turns retained nonempty text. All four displayed Astra summaries have same-call answers. The GLM first-turn median is 880 retained characters and the median share is 1.93% of each stored trace. Twenty of the 25 GLM first passes account for less than 5% of their record. The collector updates its answer on continuations, so pairing its first turn with the logged final answer would join different stages of the conversation.",
        "",
        "A structural scan examined 1,944 JSON values across 145 historical files, including the curated corpus. It examined stored keys rather than words inside generated text. See `hosted-token-inventory.json` for scope and file counts. The saved rows have no sampled-ID arrays or logprobs fields identified by this scan. Existing increment metadata exactly rejoins all 312 tested historical log rows with those fields across the four model labels. These include repeated experiments. Those boundaries recover the historical reading copy after sentence deduplication. The old GLM quality field hard-coded a deduplication ratio of 1.0.",
        "",
        "## Collection effort and fidelity",
        "",
        "Replay has the largest documented experimental footprint, spanning 59 log files and 385 saved observations. The archive has no human-hour ledger or complete per-method billing data. Task-swapping controls showed that a fluent output could track the visible task. The more informative experiment recorded one generation at its source and checked exact IDs and bytes. For a task-grounded explanation on the hosted models, the same-call scratchpad-and-answer approach produced both fields in 93 of 100 records. A follow-up structured scratchpad changes the collection point. Symbolic notation was explicitly requested. In the Gemini bin-sort example it is just three periods. The corresponding Argon notation record has 7,563 characters. The curated Astra set has 39 summaries, 25 same-call scratchpads, 25 structured scratchpads, 25 structured-entry records and 25 each of the second-pass and composite records. Its reasoning_text and neuralese counts are both zero. The reader includes these methods on the identical task.",
        "",
        "On the local scan example the sampled pieces for “ Scans” have IDs 2463 and 596. An alternative pair, 31108 and 82, gives identical UTF-8 bytes and the identical full count of 4,642 thinking tokens. This directly demonstrates the ambiguity in reconstructing IDs from a stored string and a count. The sampler receipt resolves that ambiguity for the local model. See `token-identity.json`.",
        "",
    ]
    lines.extend(method_table())
    extension_info = []
    for path in sorted((ROOT / "extended").glob("*.request.json")):
        m = json.loads(path.read_bytes())
        before = read(m["reference"])["tokens"]
        current = read("extended/" + path.name.replace(".request.json", ".json"))
        common = next(
            (i for i, (a, b) in enumerate(zip(before, current["tokens"])) if a != b),
            min(len(before), len(current["tokens"])),
        )
        assert common == m["shared_prefix_length"]
        extension_info.append(
            f"| {m['reference']} | {len(before):,} | {common:,} | {current['stop_type']} |"
        )
    if extension_info:
        lines += [
            "## Increasing the output cap",
            "",
            "Each comparison repeats a truncated prompt as one fresh generation. The only requested change is the 8,000-token cap. The table directly compares the overlapping sampler ID arrays.",
            "",
            "| Earlier capture | Earlier IDs | Consecutive matching IDs from the start | New stop |",
            "|---|---:|---:|---|",
            *extension_info,
            "",
        ]
    if (ROOT / "replication.json").exists():
        rep = read("replication.json")
        lines += [
            f"A full repeat of the saved gripper request matched the first {rep['shared_prefix_ids']:,} sampled IDs out of {rep['original_ids']:,} in the original response. Original stop: {rep['original_stop']}. Repeat stop: {rep['repeat_stop']}. The repeat response contained {rep['repeat_ids']:,} IDs. See `replication.json`.",
            "",
        ]
    if (ROOT / "collector-check.json").exists():
        checks = read("collector-check.json")["tested"]
        lines += [
            f"The local fixtures passed through the project's real capture paths for Gemini, Argon and Astra. {sum(c['raw_text_exact'] for c in checks)} of {len(checks)} simulated route checks preserved the original field bytes. The deduplicated reading copy changed in {sum(not c['reading_copy_exact'] for c in checks)}. Re-encoding the untouched field recovered the sampled IDs in {sum(c['retokenized_raw_ids_exact'] for c in checks)} checks using the known Qwen tokenizer. This comparison was possible because the sampler receipts survived independently. The two valid encodings of “ Scans” above show why a hosted text field and a token count alone cannot perform the same check.",
            "",
        ]
    if (ROOT / "span-test.json").exists():
        trials = read("span-test.json")
        by_target = {}
        for t in trials:
            by_target.setdefault(t["target"], {})[t["group"]] = t
        pairs = [p for p in by_target.values() if {"own", "swapped"} <= set(p)]
        own_matches = sum(p["own"]["target_correct"] for p in pairs)
        changed = sum(p["own"]["number"] != p["swapped"]["number"] for p in pairs)
        follows = sum(
            p["own"]["target_correct"] and p["swapped"]["matches_donor"] for p in pairs
        )
        lines += [
            "## Controlled answer readout",
            "",
            f"In {len(pairs)} paired comparisons the target prompt stayed fixed. The model received either its own emitted thinking span or the span for the opposite task condition, then chose between the two known integer answers under the same grammar. The own-span readout reproduced the original integer in {own_matches} of {len(pairs)} comparisons. Switching spans changed the readout in {changed}. In {follows}, the own-span result matched the target and the swapped-span result matched the donor. The original spans can explicitly state their answer. This measures sensitivity to an edited context under a restricted readout. It cannot establish which sentence caused the original unrestricted answer.",
            "",
        ]
        lines += [
            "| Target capture | Original integer | Own span | Opposite span | Empty span | Opposite integer alone |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for name, cases in sorted(by_target.items()):
            results = [
                str(cases[k]["number"]) if k in cases else "—"
                for k in ("own", "swapped", "empty", "opposite-number-only")
            ]
            expects = next(iter(cases.values()))["target_expected"]
            lines.append(
                "| " + name + " | " + str(expects) + " | " + " | ".join(results) + " |"
            )
        lines.append("")
        controls = [p for p in pairs if {"empty", "opposite-number-only"} <= set(p)]
        if controls:
            ncopy = sum(p["opposite-number-only"]["matches_donor"] for p in controls)
            nbase = sum(p["empty"]["target_correct"] for p in controls)
            lines += [
                f"Two additional controls completed on {len(controls)} targets. With an empty thinking span the readout matched the target on {nbase}. With the opposite integer stated in a synthetic one-sentence span the readout followed that integer on {ncopy}. Both synthetic controls are labeled separately from model-generated spans.",
                "",
            ]
    if (ROOT / "free-readout.json").exists():
        rows_free = read("free-readout.json")
        targets = {}
        for trial in rows_free:
            targets.setdefault(trial["target"], {})[trial["kind"]] = trial

        def free_value(a):
            return a["terminal_integer"] if a and a["stop"] == "eos" else None

        completed = [
            p
            for p in targets.values()
            if free_value(p.get("own")) is not None
            and free_value(p.get("swapped")) is not None
        ]
        own_ok = sum(
            free_value(p["own"]) == p["own"]["target_expected"] for p in completed
        )
        flips = sum(
            free_value(p["own"]) == p["own"]["target_expected"]
            and free_value(p["swapped"]) == p["swapped"]["donor_expected"]
            for p in completed
        )
        lines += [
            "## Unrestricted answer continuations",
            "",
            "The two-integer constraint failed its own-span check on some targets. In an exploratory follow-up, the same four prompts received their own or opposite thinking span with no grammar or added answer cue. Both conditions used one identical new seed and an allowance of 1,100 answer tokens. Each answer had to reach EOS and give a bare or terminal boxed integer to score.",
            "",
            f"Of {len(completed)} pairs with scoreable answers on both sides, {own_ok} reproduced the target using its own span. In {flips} pairs the own span reproduced the target and changing to the opposite span produced the donor’s integer. These interventions change the text in the model’s context and can also change the number explicitly stated there.",
            "",
            "| Target capture | Original integer | Own span | Opposite span | Empty span | Opposite integer alone |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for name, cases in sorted(targets.items()):
            expected = next(iter(cases.values()))["target_expected"]
            vals = [
                free_value(cases.get(k))
                for k in ("own", "swapped", "empty", "opposite-number-only")
            ]
            lines.append(
                "| "
                + name
                + " | "
                + str(expected)
                + " | "
                + " | ".join("unscored" if v is None else str(v) for v in vals)
                + " |"
            )
        lines.append("")
        short = [p for p in targets.values() if "opposite-number-only" in p]
        if short:
            scored = [
                p for p in short if free_value(p["opposite-number-only"]) is not None
            ]
            matches = sum(
                free_value(p["opposite-number-only"])
                == p["opposite-number-only"]["donor_expected"]
                for p in scored
            )
            empty = [
                p for p in targets.values() if free_value(p.get("empty")) is not None
            ]
            empty_ok = sum(
                free_value(p["empty"]) == p["empty"]["target_expected"] for p in empty
            )
            lines += [
                f"After observing the full-span swaps, we repeated the unrestricted readout with two synthetic controls. An empty span yielded the target number on {empty_ok} of {len(empty)} scoreable responses. A single sentence stating the opposite number yielded that number on {matches} of {len(scored)} scoreable responses ({len(short)} such requests finished). These comparisons apply to the two task families, the selected seed and the edited local context.",
                "",
            ]
            for kind, label, key in [
                ("empty", "empty span", "target_expected"),
                ("opposite-number-only", "opposite number alone", "donor_expected"),
            ]:
                extra = []
                for cases in targets.values():
                    trial = cases.get(kind)
                    if (
                        not trial
                        or trial["stop"] != "eos"
                        or free_value(trial) is not None
                    ):
                        continue
                    answer = (
                        read(trial["file"])["content"]
                        .removesuffix("<|im_end|>")
                        .strip()
                    )
                    bold = re.search(r"\*\*([+-]?\d+)\*\*\Z", answer)
                    if bold:
                        extra.append(
                            f"{trial['target']} ended in **{bold[1]}** (comparison value {trial[key]})"
                        )
                if extra:
                    lines += [
                        f"Format check for the {label}. "
                        + ". ".join(extra)
                        + ". The table retains the original scoring rule.",
                        "",
                    ]
    lines += [
        "## Verification and sources",
        "",
        "The shareable ZIP includes the standalone reader, the complete requests and original sampler responses for its local examples, their checksums and a verifier. The larger local experiment directory retains every saved response. Extract `verify_bundle.py` and run it against the ZIP. Supply the pinned tokenizer to also verify independent decoding. The sampled IDs come from the runtime response, ahead of grading or deduplication.",
        "",
        "The model card specifies native thinking mode and the sampling settings. Google documents a summary interface and separately reports underlying thought-token usage. The linked Vertex article demonstrates probability scores for chosen output tokens and alternatives using Gemini 2.5 Flash. It supplies no reference sequence for the three target models. [Qwen model card](https://huggingface.co/Qwen/Qwen3-1.7B) · [Pinned weights](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/tree/90862c4b9d2787eaed51d12237eafdfe7c5f6077) · [Pinned tokenizer](https://huggingface.co/Qwen/Qwen3-1.7B/resolve/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e/tokenizer.json) · [Gemini thinking documentation](https://aistudio.google.com/docs/thinking#summaries) · [Vertex logprobs article](https://developers.googleblog.com/unlock-gemini-reasoning-with-logprobs-on-vertex-ai/)",
        "",
    ]
    save(ROOT / "findings.md", "\n".join(lines).encode())


if __name__ == "__main__":
    main()
