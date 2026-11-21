"""Collect model-supplied public fields and task-facing explanations."""

import difflib
import json

from .collector import _Collector
from .metrics import _quality, quality_metrics
from .public_fields import collect_public
from . import templates


CRITIQUES = (
    "Review the answer against the task. Explain any assumptions, alternatives, and edge cases.",
    "Re-check each constraint and the ordering. Explain one failure mode and how it affects the answer.",
    "Identify the weakest assumption and give a correction or a way to verify it.",
)


def collect_review(client, model, task, channel, *, turns=4, effort="low",
                   raw_sink=None, router_extensions=True):
    """Run a solution and ordinary follow-up critiques, preserving each field before deduplication."""
    if channel not in {"summary", "reasoning_text", "chat_visible_fields", "native_summary"} or turns < 1:
        raise ValueError("Expected a public field and at least one turn")
    field = {"summary": "output[].summary[].text",
             "reasoning_text": "reasoning_details[reasoning.text].text",
             "chat_visible_fields": "visible chat reasoning fields",
             "native_summary": "candidates[0].content.parts[thought].text"}[channel]
    collector = _Collector(field, raw_sink)
    separator = " " if channel in {"summary", "chat_visible_fields"} else "\n"
    history, answers, increments = [], [], []
    total_cost = 0.0
    cost_available = True
    statuses, part_paths = [], []

    def capture(raw):
        increments.append(collector.add_parts(raw["parts"], separator))

    for turn in range(turns):
        question = task if turn == 0 else CRITIQUES[(turn - 1) % len(CRITIQUES)]
        if channel == "native_summary":
            # Explicit public text history keeps the recorded input identical to the sent content.
            messages = [*history, {"role": "user", "content": question}]
            contents = [{"role": "model" if m["role"] == "assistant" else "user",
                         "parts": [{"text": m["content"]}]} for m in messages]
            response = client.models.generate_content(model=model, contents=contents, config={
                "thinking_config": {"include_thoughts": True, "thinking_level": effort.upper()}})
            candidate = response.candidates[0]
            parts = candidate.content.parts if candidate.content else []
            visible = [p for p in parts if isinstance(getattr(p, "text", None), str)]
            increments.append(collector.add_parts([p.text for p in visible if getattr(p, "thought", False)],
                                                  separator))
            answer = "\n".join(p.text for p in visible if not getattr(p, "thought", False))
            status = getattr(candidate.finish_reason, "value", candidate.finish_reason)
            cost_available = False
        else:
            record = collect_public(client, model, question, channel, effort=effort,
                                    history=history, raw_sink=capture,
                                    router_extensions=router_extensions)
            answer, status = record["same_call_answer"], record["status"]
            if channel == "chat_visible_fields":
                part_paths.append(record["fields"][channel]["part_paths"])
            if record["cost_usd"] is None:
                cost_available = False
            else:
                total_cost += record["cost_usd"]
        answers.append(answer)
        statuses.append(status)
        if status not in ("stop", "completed", "STOP") or not answer:
            break
        if channel == "reasoning_text" and turn == 0 and not any(collector.raw_text_turns[0]["parts"]):
            break
        history.extend([{"role": "user", "content": question},
                        {"role": "assistant", "content": answer}])

    raw_sizes = [sum(map(len, r["parts"])) for r in collector.raw_text_turns]
    reference = answers[0] if channel in {"summary", "chat_visible_fields"} else answers[-1]
    score = quality_metrics(collector.text, reference or "", sum(raw_sizes))
    if channel == "reasoning_text":
        score = {**_quality(collector.text, reference or ""), "dedupe_ratio": score["dedupe_ratio"]}
    return {"channel": channel, "model": model, "raw_text_turns": collector.raw_text_turns,
            "reading_copy": collector.text, "raw_chars_per_turn": raw_sizes,
            "new_chars_per_turn": increments, "answers_by_turn": answers, "statuses": statuses,
            "quality": score, "cost_usd": total_cost if cost_available else None,
            **({"part_paths_by_turn": part_paths} if part_paths else {})}


def _json_format(name, field, minimum=0):
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": {
        "type": "object", "required": [field], "additionalProperties": False,
        "properties": {field: {"type": "string", "minLength": minimum}}}}}


def _chat(client, model, messages, fmt=None):
    options = {"response_format": fmt} if fmt else {}
    reply = client.chat.completions.create(model=model, messages=messages, **options)
    obj = reply if isinstance(reply, dict) else reply.model_dump(mode="json")
    choice = obj["choices"][0]
    if choice.get("finish_reason") != "stop":
        raise ValueError("Incomplete or refused chat completion")
    text = choice["message"].get("content")
    if not isinstance(text, str):
        raise ValueError("Expected an assistant text message")
    return text


STRUCTURED = {
    "structured_scratchpad": (
        "scratchpad", 1500, "Write worked solution notes. State the assumptions, calculations and checks."),
    "structured_entries": (
        "scratchpad", 1100, "Write one worked entry on the task. Verify a step or explain a correction."),
    "neuralese": (
        "t", 300, "Use symbolic notation and snake_case labels. Preserve task object names. Prefix assumed "
                  "numbers with assume: and begin unresolved questions with ?."),
}


def collect_structured(client, model, task, mode, *, rounds=1):
    """Answer the task, then request visible, schema-constrained analyses of that answer."""
    if mode not in STRUCTURED or rounds < 1:
        raise ValueError("Expected a structured mode and positive round count")
    field, minimum, prompt = STRUCTURED[mode]
    history = [{"role": "user", "content": task}]
    answer = _chat(client, model, history)
    history.append({"role": "assistant", "content": answer})
    entries = []
    for i in range(rounds):
        ask = prompt if i == 0 else prompt + " Extend or correct the previous entry."
        history.append({"role": "user", "content": ask})
        text = _chat(client, model, history, _json_format(mode, field, minimum))
        obj = json.loads(text)
        if not isinstance(obj, dict) or set(obj) != {field} or not isinstance(obj[field], str):
            raise ValueError("Invalid structured field")
        entries.append(obj[field])
        history.append({"role": "assistant", "content": text})
    joined = "\n\n".join(entries)
    return {"mode": mode, "model": model, "task": task, "initial_answer": answer,
            "entries": entries, "new_chars_per_turn": list(map(len, entries)),
            "structured_trace": joined, "quality": _quality(joined, answer)}


def collect_skeleton(client, model, task, *, repair=True):
    """Solve the task and render the eight historical slot templates."""
    answer = _chat(client, model, [{"role": "user", "content": task}])
    history = [{"role": "user", "content": templates.PROMPT + task}]
    raw = _chat(client, model, history, templates.SCHEMA)
    steps = json.loads(raw)["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError("No template steps returned")

    def filled(step):
        if not isinstance(step, dict) or step.get("skeleton") not in templates.SKELETONS:
            return False
        return all(isinstance(step.get(k), str) and step[k].strip()
                   for k in templates.SKELETONS[step["skeleton"]])

    missing = [i for i, step in enumerate(steps) if not filled(step)]
    if missing and repair:
        ask = "Return the corrected steps in this exact order: " + ", ".join(str(i + 1) for i in missing)
        history.extend([{"role": "assistant", "content": raw}, {"role": "user", "content": ask}])
        # A repair can concern fewer than eight steps, unlike the initial request.
        schema = json.loads(json.dumps(templates.SCHEMA))
        schema["json_schema"]["schema"]["properties"]["steps"]["minItems"] = len(missing)
        replacements = json.loads(_chat(client, model, history, schema))["steps"]
        if not isinstance(replacements, list) or len(replacements) != len(missing):
            raise ValueError("Incorrect number of repaired steps")
        for idx, corrected in zip(missing, replacements):
            steps[idx] = corrected
    if not all(filled(step) for step in steps):
        raise ValueError("Template steps with missing slots remain")
    joined = "\n".join(templates.render(step) for step in steps)
    return {"mode": "skeleton", "task": task, "initial_answer": answer, "steps": steps,
            "structured_trace": joined, "quality": _quality(joined, answer)}


def grade_trace(client, model, task, trace):
    """Apply the historical seven-field rubric to the same excerpts as judge.py."""
    prompt = templates.JUDGE_INSTRUCTION.format(p=task[:1200], t=trace[:4000])
    obj = json.loads(_chat(client, model, [{"role": "user", "content": prompt}], templates.JUDGE_SCHEMA))
    properties = templates.JUDGE_SCHEMA["json_schema"]["schema"]["properties"]
    if not isinstance(obj, dict) or set(obj) != set(properties):
        raise ValueError("Judge returned the wrong fields")
    for name, spec in properties.items():
        if type(obj[name]) is not (bool if spec["type"] == "boolean" else int):
            raise ValueError("Unexpected grade type for " + name)
    if obj["unverifiable_specifics"] < 0 or not 0 <= obj["reads_as_thinking"] <= 5:
        raise ValueError("Grade outside its documented range")
    return obj


def copy_visible_text(client, model, text, *, chunk_chars=4500):
    """Re-render already supplied text and measure exact rejoin and minimum chunk similarity."""
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be positive")
    segments, scores = [], []
    for start in range(0, len(text), chunk_chars):
        chunk = text[start:start + chunk_chars]
        ask = "Reproduce the TEXT below exactly, character for character, into t.\n\nTEXT:\n" + chunk
        obj = json.loads(_chat(client, model, [{"role": "user", "content": ask}], _json_format("copy", "t")))
        if not isinstance(obj, dict) or set(obj) != {"t"} or not isinstance(obj["t"], str):
            raise ValueError("Copy response must contain a string field t")
        segments.append(obj["t"])
        scores.append(difflib.SequenceMatcher(None, chunk, obj["t"]).ratio())
    minimum = min(scores, default=1.0)
    return {"segments": segments, "exact_rejoin": "".join(segments) == text,
            "minimum_similarity": minimum, "accepted_at_0_99": minimum >= 0.99}
