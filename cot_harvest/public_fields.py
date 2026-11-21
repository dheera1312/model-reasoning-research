"""First-call capture of ordinary, visible fields from an OpenAI-compatible client."""

from datetime import datetime, timezone
import json
from time import monotonic

from .collector import _Collector


SCRATCHPAD_INSTRUCTION = (
    "Solve this. Think inside `scratchpad` as working memory — uncertainties, "
    "options weighed, numbers and units, what would change your mind; not a "
    "report. Then write the COMPLETE deliverable in `answer`, as full as you "
    "would normally answer.\n\n"
)

SCRATCHPAD_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "solve",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"scratchpad": {"type": "string"}, "answer": {"type": "string"}},
            "required": ["scratchpad", "answer"],
            "additionalProperties": False,
        },
    },
}


def text_parts(parts, kind):
    return [
        part["text"]
        for part in parts or []
        if isinstance(part, dict) and part.get("type") == kind and isinstance(part.get("text"), str)
    ]


def journal(field, parts, separator, sink):
    collector = _Collector(field, sink)
    collector.add_parts(parts, separator)
    return {"raw": collector.raw_text_turns[0], "reading_copy": collector.text}


def collect_public(client, model, task, mode, *, effort="low", max_output_tokens=None,
                   raw_sink=None, history=(), router_extensions=True):
    """Capture one submitted task and the visible outputs produced by that call.

    Pass an initialized client. Modes include Responses summaries, typed chat text,
    visible chat reasoning fields, and same-call structured scratchpads.
    An optional raw_sink receives each ordered field before sentence-level deduplication.
    """
    if mode not in {"summary", "reasoning_text", "chat_visible_fields", "scratchpad"}:
        raise ValueError("Unknown public field mode")
    if max_output_tokens is not None and max_output_tokens < 1:
        raise ValueError("max_output_tokens must be positive")
    if any(not isinstance(m, dict) or set(m) != {"role", "content"}
           or m["role"] not in {"user", "assistant"} or not isinstance(m["content"], str)
           for m in history):
        raise ValueError("History must consist of user or assistant text messages")
    submitted = SCRATCHPAD_INSTRUCTION + task if mode == "scratchpad" else task
    messages = [*history, {"role": "user", "content": submitted}]
    started_at = datetime.now(timezone.utc).isoformat()
    started = monotonic()
    if mode == "summary":
        endpoint = "responses"
        options = {"max_output_tokens": max_output_tokens} if max_output_tokens is not None else {}
        response = client.responses.create(
            model=model, input=messages if history else submitted, store=False,
            reasoning={"effort": effort, "summary": "detailed"}, **options,
        )
    else:
        endpoint = "chat.completions"
        options = {"max_tokens": max_output_tokens} if max_output_tokens is not None else {}
        if mode == "scratchpad":
            options["response_format"] = SCRATCHPAD_FORMAT
        if router_extensions:
            options["extra_body"] = {"reasoning": {"effort": effort, "exclude": False}, "usage": {"include": True}}
        response = client.chat.completions.create(
            model=model, messages=messages, **options,
        )
    elapsed = monotonic() - started
    finished_at = datetime.now(timezone.utc).isoformat()
    data = response if isinstance(response, dict) else response.model_dump(mode="json")
    fields = {}
    usage = data.get("usage") or {}
    record = {
        "mode": mode, "turn": 1, "endpoint": endpoint, "task": task, "submitted_prompt": submitted,
        "requested_model": model, "returned_model": data.get("model"), "response_id": data.get("id"),
        "started_at_utc": started_at, "finished_at_utc": finished_at, "elapsed_s": elapsed,
        "cost_usd": usage.get("cost"), "fields": fields,
    }
    if mode == "summary":
        items = data.get("output") or []
        summaries = [
            text for item in items if item.get("type") == "reasoning"
            for text in text_parts(item.get("summary"), "summary_text")
        ]
        answers = [
            text for item in items if item.get("type") == "message"
            for text in text_parts(item.get("content"), "output_text")
        ]
        fields["summary"] = journal("output[].summary[].text", summaries, " ", raw_sink)
        record.update(status=data.get("status"), answer_parts=answers, same_call_answer="\n".join(answers))
        detail = usage.get("output_tokens_details") or {}
    else:
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("The completion contains no choices")
        choice = choices[0]
        message = choice["message"]
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            raise ValueError("Expected text message content")
        if mode == "chat_visible_fields":
            parts, paths = [], []
            for key in ("reasoning", "reasoning_content"):
                if isinstance(message.get(key), str) and message[key]:
                    paths.append("message." + key)
                    parts.append(message[key])
            for i, part in enumerate(message.get("reasoning_details") or []):
                if not isinstance(part, dict) or part.get("type") not in {"reasoning.text", "reasoning.summary"}:
                    continue
                key = "summary" if part["type"] == "reasoning.summary" and isinstance(part.get("summary"), str) else "text"
                if isinstance(part.get(key), str):
                    paths.append(f"message.reasoning_details[{i}].{key}")
                    parts.append(part[key])
            fields[mode] = journal("visible chat reasoning fields", parts, " ", raw_sink)
            fields[mode]["part_paths"] = paths
        else:
            fields["reasoning_text"] = journal(
                "reasoning_details[reasoning.text].text",
                text_parts(message.get("reasoning_details"), "reasoning.text"), "\n", raw_sink,
            )
        record.update(status=choice.get("finish_reason"), message_content=content, same_call_answer=content)
        if mode == "scratchpad":
            record["same_call_answer"] = None
            try:
                parsed = json.loads(content or "")
            except json.JSONDecodeError:
                parsed = None
            valid = (isinstance(parsed, dict) and set(parsed) == {"scratchpad", "answer"}
                     and all(isinstance(parsed[k], str) for k in ("scratchpad", "answer")))
            if valid:
                fields["scratchpad"] = journal("message.content JSON scratchpad", [parsed["scratchpad"]], "", raw_sink)
                record["same_call_answer"] = parsed["answer"]
            else:
                record["structured_error"] = "Expected JSON with scratchpad and answer string fields"
        detail = usage.get("completion_tokens_details") or {}
    record["reported_reasoning_tokens"] = detail.get("reasoning_tokens")
    return record
