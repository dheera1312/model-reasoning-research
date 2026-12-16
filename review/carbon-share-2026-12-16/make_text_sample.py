#!/usr/bin/env python3
"""Export the deployed public sample and its same-call scratchpad comparison."""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEPLOY = HERE / "deploy/www/t/hr8mAx5CqNS1vbqefTjZk3xZjd0i/index.html"
SOURCE = Path(
    "/Users/dheeraj/Documents/ChatGPT/bowl-three-models-2026-12-11/"
    "five-detailed-2026-12-12/ramekin/carbon"
)
SEEDS = json.loads(
    Path(
        "/Users/dheeraj/Documents/ChatGPT/model-reasoning-research/review/"
        "astra-codex-fidelity-2026-12-15/whole-task-native-decode.json"
    ).read_text()
)["responses"]


def words(text: str) -> list[str]:
    return re.findall(r"\w+(?:['’]\w+)?", text.lower())


def ngrams(text: str, n: int) -> set[str]:
    tokens = words(text)
    return {" ".join(tokens[i:i+n]) for i in range(len(tokens)-n+1)}


def longest(a: str, b: str) -> tuple[int, str]:
    left, right = words(a), words(b)
    match = SequenceMatcher(None, left, right, autojunk=False).find_longest_match(
        0, len(left), 0, len(right)
    )
    return match.size, " ".join(left[match.a:match.a+match.size])


def source_fields(turn: int) -> tuple[str, str]:
    response = json.loads((SOURCE / f"{turn:03}.response.json").read_text())
    message = response["choices"][0]["message"]
    scratchpads, decisions, notes = [], [], []
    for call in message.get("tool_calls") or []:
        try:
            args = json.loads(call.get("function", {}).get("arguments") or "{}")
        except json.JSONDecodeError:
            continue
        if isinstance(args.get("scratchpad"), str):
            scratchpads.append(args["scratchpad"])
        if isinstance(args.get("decision_explanation"), str):
            decisions.append(args["decision_explanation"])
        note = args.get("operator_note")
        if isinstance(note, dict):
            notes.extend(str(v) for v in note.values() if isinstance(v, str))
    return "\n\n".join(scratchpads), "\n\n".join(decisions + notes)


def main() -> None:
    html = DEPLOY.read_text()
    start = html.index("window.RUNS=") + len("window.RUNS=")
    run = json.JSONDecoder().raw_decode(html[start:])[0]["bowl-carbon"]
    rows = []
    for turn in run["turns"]:
        n = turn["n"]
        viewer = turn.get("replay") or ""
        seed = SEEDS[f"{n:03}"]["seed"]
        scratchpad, other = source_fields(n)
        rest = viewer[len(seed):].lstrip(" .") if viewer.startswith(seed) else viewer
        ref_rest = (scratchpad + "\n" + other).replace(seed, "", 1)
        hits = len(ngrams(rest, 10) & ngrams(ref_rest, 10))
        lcs_len, lcs_phrase = longest(rest, ref_rest)
        rows.append(
            dict(
                turn=n,
                viewer=viewer,
                seed=seed,
                scratchpad=scratchpad,
                decision_and_note=other,
                postseed_10gram_hits=hits,
                postseed_lcs_words=lcs_len,
                postseed_lcs_phrase=lcs_phrase,
            )
        )

    lines = [
        "BESIDE THE RAMEKIN — PUBLIC SAMPLE TEXT",
        "Current deployed playback text; generated after the run from saved Carbon state.",
        "Each turn retains its recorded opening seed. The text below is the exact viewer text.",
        "",
    ]
    for row in rows:
        lines.extend([f"TURN {row['turn']}", row["viewer"], ""])
    (HERE / "PUBLIC-SAMPLE-TEXT.txt").write_text("\n".join(lines))

    lines = [
        "# Public sample vs Carbon scratchpad",
        "",
        "The deployed viewer text is compared with Carbon's recorded same-call",
        "`scratchpad` and `decision_explanation`/`operator_note`. The opening is",
        "declared separately because it is a seed copied from the recorded state.",
        "",
        "| Turn | Viewer chars | Scratchpad chars | Post-seed 10-word hits | Longest post-seed exact sequence |",
        "|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['turn']} | {len(row['viewer'])} | {len(row['scratchpad'])} | "
            f"{row['postseed_10gram_hits']} | {row['postseed_lcs_words']} words |"
        )
    lines.append("")
    for row in rows:
        lines.extend(
            [
                f"## Turn {row['turn']}",
                "",
                "**Seed (copied from recorded state)**",
                "",
                row["seed"],
                "",
                "**Viewer text**",
                "",
                row["viewer"],
                "",
                "**Recorded scratchpad**",
                "",
                row["scratchpad"],
                "",
                "**Recorded decision explanation / operator note**",
                "",
                row["decision_and_note"],
                "",
                f"**Post-seed check:** {row['postseed_10gram_hits']} exact 10-word matches; "
                f"longest exact sequence {row['postseed_lcs_words']} words.",
                "",
            ]
        )
    (HERE / "PUBLIC-SAMPLE-VS-SCRATCHPAD.md").write_text("\n".join(lines))
    (HERE / "PUBLIC-SAMPLE-VS-SCRATCHPAD.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False) + "\n"
    )
    print("wrote PUBLIC-SAMPLE-TEXT.txt, PUBLIC-SAMPLE-VS-SCRATCHPAD.md and .json")


if __name__ == "__main__":
    main()
