"""Offline cross-check of one OpenRouter Chat Completions SSE response."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import openai
from openai._streaming import SSEDecoder
from openai.types.chat import ChatCompletionChunk, ChatCompletionMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cot_harvest.collector import _Collector
from cot_harvest.public_fields import collect_public, text_parts


def metrics(text):
    raw = text.encode("utf-8")
    return {
        "characters": len(text),
        "utf8_bytes": len(raw),
        "sha256_utf8": hashlib.sha256(raw).hexdigest(),
    }


def inspect(path):
    fragments = {"content": [], "reasoning": [], "reasoning_content": []}
    details = {}
    ids = set()
    finishes = []
    usage = {}
    done = False
    chunks = 0
    with path.open("rb") as stream:
        # Deliberately unrelated to the network read size and to UTF-8 boundaries.
        for event in SSEDecoder().iter_bytes(iter(lambda: stream.read(127), b"")):
            if not event.data:
                continue
            if event.data == "[DONE]":
                done = True
                continue
            if done:
                raise ValueError("Received data after the terminal event")
            raw_chunk = event.json()
            if raw_chunk.get("error"):
                raise ValueError("Provider returned an error event")
            chunk = ChatCompletionChunk.model_validate(raw_chunk)
            ids.add(chunk.id)
            chunks += 1
            if chunk.usage:
                usage = chunk.usage.model_dump(exclude_none=True)
            for choice in chunk.choices:
                if choice.index != 0:
                    raise ValueError("Expected one choice in the registered request")
                if choice.finish_reason:
                    finishes.append(choice.finish_reason)
                delta = choice.delta
                for name, parts in fragments.items():
                    part = getattr(delta, name, None)
                    if part is not None:
                        parts.append(part)
                for piece in getattr(delta, "reasoning_details", None) or []:
                    kind = piece["type"]
                    index = piece.get("index", 0)
                    detail = details.setdefault(
                        (index, kind), {"index": index, "type": kind}
                    )
                    for field in ("text", "data", "summary"):
                        if field in piece and isinstance(piece[field], str):
                            detail[field] = detail.get(field, "") + piece[field]
    if not done or len(ids) != 1 or not finishes:
        raise ValueError("Missing terminal event, generation ID, or finish reason")
    fields = {name: "".join(parts) for name, parts in fragments.items() if parts}
    message = ChatCompletionMessage.model_validate(
        {"role": "assistant", "reasoning_details": list(details.values()), **fields}
    )
    routed_details = message.reasoning_details or []
    summary_parts = [fields[k] for k in ("reasoning", "reasoning_content") if fields.get(k)]
    summary_parts.extend(detail["text"] for detail in routed_details if detail.get("text"))
    typed_parts = text_parts(routed_details, "reasoning.text")
    text_collector = _Collector("reasoning_details[reasoning.text].text")
    text_collector.add_parts(typed_parts, "\n")
    summary_collector = _Collector("thought_summaries[]")
    summary_collector.add_parts(summary_parts, " ")
    if text_collector.raw_text_turns[0]["parts"] != typed_parts:
        raise ValueError("Raw project journal changed the ordered exposed text")
    content = fields.get("content", "")
    try:
        structured = json.loads(content)
    except json.JSONDecodeError:
        structured = None
    pair = None
    if isinstance(structured, dict) and {"scratchpad", "answer"} <= structured.keys():
        fixture = Mock()
        fixture.chat.completions.create.return_value = {
            "choices": [{"message": message.model_dump(exclude_none=True)}]
        }
        exported = collect_public(fixture, "recorded", "Recorded bin task", "scratchpad")
        assert exported["fields"]["reasoning_text"]["raw"]["parts"] == typed_parts
        scratchpad, = exported["fields"]["scratchpad"]["raw"]["parts"]
        answer = exported["same_call_answer"]
        assert (scratchpad, answer) == (structured["scratchpad"], structured["answer"])
        pair = {"scratchpad": metrics(scratchpad), "answer": metrics(answer)}
    return {
        "sdk_version": openai.__version__,
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "decoded_chunks": chunks,
        "terminal_event": done,
        "finish_reasons": finishes,
        "usage": usage,
        "content": metrics(content),
        "reasoning_alias": metrics(fields.get("reasoning", "")),
        "typed_text": metrics("".join(typed_parts)),
        "typed_detail_kinds": [detail["type"] for detail in routed_details],
        "opaque_parts": [metrics(d["data"]) for d in routed_details if "data" in d],
        "raw_typed_parts": [metrics(s) for s in typed_parts],
        "adapter_summary_parts": [metrics(s) for s in summary_parts],
        "typed_reading_copy": metrics(text_collector.text),
        "summary_reading_copy": metrics(summary_collector.text),
        "structured_pair": pair,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sse", type=Path)
    print(json.dumps(inspect(parser.parse_args().sse), separators=(",", ":")))
