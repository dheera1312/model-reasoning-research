"""Recover only recorded first-call text and answers from local batch logs."""

import hashlib
import json
from statistics import median
from collect import ROOT, save

PROJECT = ROOT.parents[1]
TASKS = (15, 4, 0, 8)
FILES = {
    "GLM · reasoning.text": "text-glm-v1",
    "Gemini 3.8 · reasoning.text": "txt3-gemini-v1",
    "Argon · reasoning.text": "txt-argon-v1",
    "Gemini 3.8 · first call": "corpus-v1-gemini",
    "Argon · first call": "corpus-v1-argon",
    "Astra · first call": "summary-astra-v3",
}
NOTES = {
    "GLM": [
        "Tests grouping against individual trips, then explicitly works out the endpoint correction. The distance argument is checkable. The text goes on to plan the presentation.",
        "Calculates the time window and discusses whether 40% charge suffices. Watch where the analysis shifts to drafting the answer and to assuming enough energy after charging.",
        "An ordered plan with a conditional re-grasp. It spends some of the retained first pass planning sections and word count.",
        "Considers how removing the accessible pallet changes the remaining load and where the forklift's own mass matters. The prompt gives no truck dimensions or load distribution.",
    ],
    "Gemini 3.8": [
        "The answer explicitly identifies the farthest occupied bin as the best final stop if the robot may finish there. Its advice about alternating bins depends on turning costs and pickup geometry.",
        "Recognizes the single aisle and the time buffer. Stated transit durations and guarantees about battery endurance require assumptions beyond the prompt.",
        "Recognizes that the gripper cannot hold the mug and pull the drawer at the same time. Whether a re-grasp is required depends on clearance and the initial grasp.",
        "Discusses access and load stability. The paired answer treats two-deep storage as necessarily double-stacked vertically. Depth alone does not entail height.",
    ],
    "Argon": [
        "Recognizes the forced returns. The answer chooses a last bin near an assumed dock. Its proposed alternating route depends on extra assumptions about how the robot turns.",
        "The answer covers the requested single aisle, then adds a seven-aisle scenario. Its mandatory-recharge claim in that scenario assumes an unprovided discharge rate.",
        "Examines when to open the drawer and how to preserve a placement-compatible grasp. The paired answer adds numeric clearances that the prompt never supplied.",
        "Reasons about occlusion, turning and balance. The paired answer fixes a two-wide, two-high, two-deep layout although only the depth is specified.",
    ],
    "Astra": [
        "Counts seven return legs and considers the last destination. The same-call answer gives the farthest-bin rule and identifies the missing geometry. The summary briefly confuses items and bins.",
        "The summary briefly confuses the eight-minute duration with an item count. The answer recovers the single aisle, 90-minute window, 28-minute charge-and-scan total, and unknown energy consumption.",
        "Recognizes that handling the drawer requires a free gripper. The answer explicitly adds closing the drawer as its interpretation of the goal and states geometric preconditions.",
        "Separates blocking in depth from conditional stacking in height. The answer leaves the order conditional on access, stability and actual clearance. This is a hypothetical plan.",
    ],
}
FIELD_NOTES = {
    "Gemini 3.8": [
        "Identifies the missing final return and the fixed seven return trips. It later discusses fragile-item handling speeds without timings or a vehicle model.",
        "Correctly focuses on aisle 7. The projected completion time assumes travel and energy conditions that the prompt leaves open.",
        "Works out why opening before grasping avoids a gripper conflict and considers when closing the drawer is required.",
        "Distinguishes access in depth from lateral balance and discusses constrained turning. Trailer width remains an assumption.",
    ],
    "Argon": [
        "Identifies the last destination as the exception to fixed round-trip distance. The proposed alternating route depends on turning costs and pickup alignment.",
        "Treats aisle 7 as the target and weighs charging. Its projected finish time incorporates estimated travel that the prompt did not specify.",
        "Considers pre-opening the drawer, counter staging and a re-grasp. Much of this long first pass describes how to organize the eventual plan.",
        "Discusses access by depth and alternation for stability. It adds vertical pallets and load-distribution assumptions the prompt did not establish.",
    ],
}


def turns(result):
    source = result["summary_trace"]
    amounts = result["new_chars_per_turn"]
    offset = 0
    parts = []
    for n in amounts:
        if not isinstance(n, int) or n < 0:
            raise ValueError("Invalid turn length")
        parts.append(source[offset : offset + n - 1] if n else "")
        offset += n
    if (
        sum(amounts) != len(source) + bool(source)
        or "\n".join(x for x in parts if x) != source
    ):
        raise ValueError("Turn boundary does not rejoin")
    return parts


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    archive, audit = [], {}
    for label, base in FILES.items():
        name = "logs/" + base + ".jsonl"
        lines = (PROJECT / name).read_text().splitlines()
        keyed, first_lengths, shares, duplicate_parts = {}, [], [], 0
        for number, line in enumerate(lines, 1):
            row = json.loads(line)
            r = row["result"]
            if r.get("error"):
                continue
            task = row["task"]
            if "new_chars_per_turn" in r:
                pieces = turns(r)
                text = pieces[0]
                first_lengths.append(len(text))
                if r["summary_trace"]:
                    shares.append(len(text) / len(r["summary_trace"]))
                parts = [text]
                source = (
                    "output[].summary[].text • first turn after historical sentence deduplication"
                    if base.startswith("summary-")
                    else "reasoning_details[type=reasoning.text].text • first turn after historical sentence deduplication"
                )
                answer = r.get("final_answer") if base.startswith("summary-") else None
                route = (
                    "The historical text collector kept the last nonempty answer across turns. This record has no separately identified first answer."
                    if answer is None
                    else "Both fields originate in the initial response. Only the retained summary passed through sentence deduplication."
                )
            else:
                parts = r["thought_summaries"]
                assert parts and all(isinstance(t, str) for t in parts)
                text = parts[0]
                first_lengths.append(len(text))
                duplicate_parts += len(parts) - len(set(parts))
                source = "thought_summaries[] • ordered plaintext field values from the initial donor response"
                answer = r["final_answer"]
                route = "The adapter can collect the same text from multiple fields. Each stored part is available in order. The answer is from that same initial call. No later reconstructed text is included."
            ix = int(task["id"].removeprefix("task-"))
            if ix not in TASKS:
                continue
            key = label.split(" · ")[0]
            keyed[ix] = dict(
                model=r["donor"],
                label=label,
                task_id=task["id"],
                question=task["prompt"],
                file=name,
                line=number,
                source=source,
                provenance=route,
                parts=parts,
                hashes=[digest(t) for t in parts],
                answer=answer,
                note=(
                    FIELD_NOTES
                    if label.endswith("reasoning.text") and key in FIELD_NOTES
                    else NOTES
                )[key][TASKS.index(ix)],
                stamp=row.get("ts"),
            )
        assert set(keyed) == set(TASKS)
        archive.extend(keyed[ix] for ix in TASKS)
        audit[label] = dict(
            log=name,
            rows=len(lines),
            first_nonempty=sum(bool(n) for n in first_lengths),
            median_first_chars=median(first_lengths),
            repeated_array_parts=duplicate_parts,
        )
        if shares:
            audit[label].update(
                median_first_fraction=median(shares),
                first_below_five_percent=sum(s < 0.05 for s in shares),
            )
    save(
        ROOT / "hosted.json",
        json.dumps(
            {"records": archive, "audit": audit}, ensure_ascii=False, indent=1
        ).encode(),
    )


if __name__ == "__main__":
    main()
