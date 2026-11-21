"""Template-constrained reasoning traces (port of dottxt's copy-or-compute idea).

Hosted APIs give no logits, so we cannot mask to input pointers. Instead the
model must pick a skeleton from a closed set and fill that skeleton's typed
slots; slots are then validated, and shortfalls repaired. Traces come out
dense and structural, with every step referencing task-specific material.
"""

from __future__ import annotations

import json
import re
import time

from .codex import _quality
from .providers import OpenRouterProvider

# skeleton -> slots that must be non-empty
SKELETONS = {
    "check {condition} at {location} to establish {state}":
        ["condition", "location", "state"],
    "constraint {constraint} implies {consequence}": ["constraint", "consequence"],
    "option {option} fails because {reason}": ["option", "reason"],
    "option {option} works because {reason}": ["option", "reason"],
    "compute {quantity} from {operands} = {result}":
        ["quantity", "operands", "result"],
    "if {condition} then {branch}": ["condition", "branch"],
    "next action {action} requires {precondition}": ["action", "precondition"],
    "unresolved: {unknown}": ["unknown"],
}
SLOT_NAMES = sorted({s for v in SKELETONS.values() for s in v})

SCHEMA = {
    "type": "json_schema", "json_schema": {
        "name": "trace", "strict": True,
        "schema": {
            "type": "object",
            "properties": {"steps": {"type": "array", "minItems": 8, "items": {
                "type": "object",
                "properties": dict(
                    [("skeleton", {"type": "string",
                                   "enum": list(SKELETONS)})] +
                    [(n, {"type": "string", "minLength": 18}) for n in SLOT_NAMES]),
                "required": ["skeleton"] + SLOT_NAMES,
                "additionalProperties": False}}},
            "required": ["steps"],
            "additionalProperties": False,
        },
    },
}

PROMPT = ("Reason about this using ONLY the skeletons. Each step: choose one skeleton "
          "verbatim and fill that skeleton's slots with material from the task; leave the "
          "other slots as empty strings. Copy task specifics rather than inventing; put "
          "arithmetic in compute steps. Emit exactly 16 steps.\n\nSkeletons:\n"
          + "\n".join(f"- {k}  [slots: {', '.join(v)}]" for k, v in SKELETONS.items())
          + "\n\nTASK:\n")


def render(step: dict) -> str:
    t = step["skeleton"]
    for name in SKELETONS.get(t, []):
        t = t.replace("{" + name + "}", str(step.get(name, "")).strip())
    return t


def gaps(steps: list[dict]) -> list[int]:
    return [i for i, s in enumerate(steps)
            if any(not str(s.get(n, "")).strip()
                   for n in SKELETONS.get(s.get("skeleton", ""), []))]


def harvest_skeleton(provider: OpenRouterProvider, task: str, log=print,
                     repair: int = 1) -> dict:
    t0 = time.time()
    resp = provider.donor_call(task + "\n")
    steps, cost = [], resp.cost or 0.0
    for attempt in range(repair + 1):
        ask = PROMPT + task if not steps else (
            "Re-emit ONLY these steps with every required slot filled: "
            + "; ".join(render(steps[i]) for i in gaps(steps)))
        conv = ([{"role": "user", "content": ask}] if not steps else
                [{"role": "user", "content": PROMPT + task},
                 {"role": "assistant", "content": json.dumps({"steps": steps},
                                                             ensure_ascii=False)},
                 {"role": "user", "content": ask}])
        o = provider.raw_chat(conv, max_tokens=4000, response_format=SCHEMA)
        cost += o.cost or 0.0
        try:
            got = json.loads(o.text or "{}").get("steps") or []
        except json.JSONDecodeError:
            log(f"  attempt {attempt + 1}: unparseable")
            continue
        if not steps:
            steps = got
        else:
            for i in gaps(steps)[:len(got)]:
                steps[i] = got[gaps(steps)[0]] if False else got[0]
            filled, j = {}, 0
            for i in gaps(steps):
                if j < len(got):
                    filled[i] = got[j]
                    j += 1
            for i, v in filled.items():
                steps[i] = v
        if not gaps(steps):
            if len(steps) >= 12 or attempt >= repair:
                break
            ext = ("Continue the trace from step %d. Emit 8 more steps, no repeats, "
                   "still only these skeletons.\n\nTASK:\n%s" % (len(steps) + 1, task))
            o2 = provider.raw_chat(
                [{"role": "user", "content": PROMPT + task},
                 {"role": "assistant", "content": "\n".join(
                     f"{i + 1}. {render(x)}" for i, x in enumerate(steps))},
                 {"role": "user", "content": ext}],
                max_tokens=4000, response_format=SCHEMA)
            cost += o2.cost or 0.0
            try:
                more = json.loads(o2.text or "{}").get("steps") or []
            except json.JSONDecodeError:
                more = []
            steps.extend(more)
            break
    trace = "\n".join(f"{i + 1}. {render(s)}" for i, s in enumerate(steps))
    g = gaps(steps)
    return {
        "mode": "skeleton",
        "donor": provider.model,
        "summary_trace": trace,
        "summary_chars": len(trace),
        "steps": len(steps),
        "slot_fill_rate": round(1 - len(g) / max(1, len(steps)), 3),
        "quality": _quality(trace, resp.text or ""),
        "final_answer": resp.text,
        "cost_usd": round(cost, 6),
        "elapsed_s": round(time.time() - t0, 1),
        "caveat": "template-constrained trace; skeleton-enforced, slots validated",
    }
