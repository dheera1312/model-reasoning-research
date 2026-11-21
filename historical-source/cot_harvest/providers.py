"""Provider adapters: normalized call interface over OpenAI Responses (Astra)
and Google genai (Gemini 3.x).

Each provider owns an opaque `history` it mutates across calls. Callers use:

    resp = provider.start(task_prompt, toolspec, force=True)
    resp = provider.tool_result(call, result_text, force=None)

and inspect ProviderResponse.tool_calls / .text / .reasoning_tokens.
"""

from __future__ import annotations

import json
import os
import random
import threading
import time
from dataclasses import dataclass, field

# Process-wide pacing + retry for OpenRouter calls. At batch scale the
# failure mode is 429s, not refusals — a shared min-interval + exponential
# backoff keeps workers under the rate ceiling without serializing them.
_CALL_LOCK = threading.Lock()
_LAST_CALL = [0.0]
_MIN_INTERVAL = float(os.environ.get("OR_MIN_INTERVAL", "0.4"))
_RETRYABLE = (429, 500, 502, 503, 529)


def _paced():
    with _CALL_LOCK:
        wait = _MIN_INTERVAL - (time.monotonic() - _LAST_CALL[0])
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL[0] = time.monotonic()


def _api_call(fn, retries: int = 6):
    """Call fn() with pacing and exponential backoff on 429/5xx."""
    for attempt in range(retries):
        try:
            _paced()
            return fn()
        except Exception as e:  # noqa: BLE001
            status = getattr(e, "status_code", None)
            retryable = (status in _RETRYABLE
                         or "RateLimit" in type(e).__name__)
            if not retryable or attempt == retries - 1:
                raise
            time.sleep(min(2 ** attempt + random.random(), 30))


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class ProviderResponse:
    text: str | None
    tool_calls: list[ToolCall]
    reasoning_tokens: int | None = None
    thought_summaries: list[str] = field(default_factory=list)
    reasoning_details: list[dict] = field(default_factory=list)  # raw blocks incl. encrypted
    refused: bool = False
    cost: float | None = None
    raw: object = None


# ----------------------------------------------------------------- Astra ----

class AstraProvider:
    """GPT-6 Astra via the OpenAI Responses API.

    Function calling is only supported on the Responses API for Astra.
    reasoning.effort cannot be 'none' — 'low' is the minimum.
    """

    def __init__(self, model: str = "gpt-6-astra", effort: str = "low"):
        from openai import OpenAI

        self.client = OpenAI()  # reads OPENAI_API_KEY
        self.model = model
        self.effort = effort
        self._prev_response_id: str | None = None

    def _to_tool(self, spec: dict) -> dict:
        return {
            "type": "function",
            "name": spec["name"],
            "description": spec["description"],
            "parameters": spec["parameters"],
            "strict": False,
        }

    def _parse(self, resp) -> ProviderResponse:
        text_parts, calls, summaries = [], [], []
        for item in getattr(resp, "output", []) or []:
            t = getattr(item, "type", None)
            if t == "function_call":
                try:
                    args = json.loads(item.arguments or "{}")
                except json.JSONDecodeError:
                    args = {"_raw": item.arguments}
                calls.append(ToolCall(id=item.call_id, name=item.name, args=args))
            elif t == "message":
                for c in getattr(item, "content", []) or []:
                    if getattr(c, "type", "") == "output_text":
                        text_parts.append(c.text)
            elif t == "reasoning":
                for s in getattr(item, "summary", []) or []:
                    if getattr(s, "type", "") == "summary_text":
                        summaries.append(s.text)

        usage = getattr(resp, "usage", None)
        reasoning_tokens = None
        if usage is not None:
            details = getattr(usage, "output_tokens_details", None)
            reasoning_tokens = getattr(details, "reasoning_tokens", None) if details else None

        return ProviderResponse(
            text="".join(text_parts) or None,
            tool_calls=calls,
            reasoning_tokens=reasoning_tokens,
            thought_summaries=summaries,
            raw=resp,
        )

    def _call(self, input_items, toolspec: dict, force: str | None):
        resp = self.client.responses.create(
            model=self.model,
            input=input_items,
            tools=[self._to_tool(toolspec)],
            tool_choice=(
                {"type": "function", "name": force} if force else "auto"
            ),
            reasoning={"effort": self.effort, "summary": "auto"},
            previous_response_id=self._prev_response_id,
        )
        self._prev_response_id = resp.id
        return self._parse(resp)

    def start(self, prompt: str, toolspec: dict, force: str | None):
        items = [{"role": "user", "content": [{"type": "input_text", "text": prompt}]}]
        return self._call(items, toolspec, force)

    def tool_result(self, call: ToolCall, result: str, force: str | None,
                    toolspec: dict):
        items = [
            {"type": "function_call_output", "call_id": call.id, "output": result}
        ]
        return self._call(items, toolspec, force)


# ---------------------------------------------------------------- Gemini ----

class GeminiProvider:
    """Gemini 3.x via google-genai generateContent.

    Forced tool choice = function_calling_config mode=ANY +
    allowed_function_names=[tool]. Thinking cannot be fully disabled on
    3.8-flash ('minimal' errors) — use thinking_level='low'.
    """

    def __init__(self, model: str = "gemini-3.8-flash", thinking_level: str = "low"):
        from google import genai

        self.client = genai.Client()  # reads GEMINI_API_KEY / GOOGLE_API_KEY
        self.genai_types = __import__("google.genai.types", fromlist=["types"])
        self.model = model
        self.thinking_level = thinking_level
        self.history: list = []

    def _to_decl(self, spec: dict):
        t = self.genai_types
        return t.FunctionDeclaration(
            name=spec["name"],
            description=spec["description"],
            parameters_json_schema=spec["parameters"],
        )

    def _parse(self, resp) -> ProviderResponse:
        t = self.genai_types
        text_parts, calls, summaries = [], [], []
        cand = resp.candidates[0] if getattr(resp, "candidates", None) else None
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", []) or []
        for p in parts:
            if getattr(p, "function_call", None):
                fc = p.function_call
                calls.append(ToolCall(id=fc.id or fc.name, name=fc.name, args=dict(fc.args or {})))
            elif getattr(p, "text", None):
                if getattr(p, "thought", False):
                    summaries.append(p.text)
                else:
                    text_parts.append(p.text)

        # Keep the model's own content (incl. thought signatures) for history.
        if content is not None:
            self.history.append(content)

        usage = getattr(resp, "usage_metadata", None)
        reasoning_tokens = getattr(usage, "thoughts_token_count", None) if usage else None
        finish = getattr(cand, "finish_reason", None) if cand else None
        refused = str(finish).upper() in {"SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT"}

        return ProviderResponse(
            text="".join(text_parts) or None,
            tool_calls=calls,
            reasoning_tokens=reasoning_tokens,
            thought_summaries=summaries,
            refused=refused,
            raw=resp,
        )

    def _call(self, toolspec: dict, force: str | None):
        t = self.genai_types
        fcc = (
            t.FunctionCallingConfig(mode="ANY", allowed_function_names=[force])
            if force
            else t.FunctionCallingConfig(mode="AUTO")
        )
        config = t.GenerateContentConfig(
            tools=[t.Tool(function_declarations=[self._to_decl(toolspec)])],
            tool_config=t.ToolConfig(function_calling_config=fcc),
            thinking_config=t.ThinkingConfig(
                thinking_level=self.thinking_level, include_thoughts=True
            ),
        )
        resp = self.client.models.generate_content(
            model=self.model, contents=self.history, config=config
        )
        return self._parse(resp)

    def start(self, prompt: str, toolspec: dict, force: str | None):
        t = self.genai_types
        self.history.append(t.Content(role="user", parts=[t.Part(text=prompt)]))
        return self._call(toolspec, force)

    def tool_result(self, call: ToolCall, result: str, force: str | None,
                    toolspec: dict):
        t = self.genai_types
        self.history.append(
            t.Content(
                role="user",
                parts=[
                    t.Part(
                        function_response=t.FunctionResponse(
                            name=call.name, response={"result": result}
                        )
                    )
                ],
            )
        )
        return self._call(toolspec, force)


# ------------------------------------------------------------ OpenRouter ----

OPENROUTER_MODELS = {
    "astra": "openai/gpt-6-astra",
    "sol": "openai/gpt-6.1-sol",
    "gemini": "google/gemini-3.8-flash",
    "argon": "google/gemini-4-argon",
}


class OpenRouterProvider:
    """Any model via OpenRouter's OpenAI-compatible chat completions API.

    Uses the unified `reasoning` param ({effort, exclude}); reasoning tokens
    come back in usage.completion_tokens_details.reasoning_tokens.
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, model: str, effort: str = "low"):
        from openai import OpenAI

        self.client = OpenAI(
            base_url=self.BASE_URL, api_key=os.environ["OPENROUTER_API_KEY"]
        )
        self.model = model
        self.effort = effort
        self.history: list[dict] = []

    @staticmethod
    def _to_tool(spec: dict) -> dict:
        return {
            "type": "function",
            "function": {
                "name": spec["name"],
                "description": spec["description"],
                "parameters": spec["parameters"],
            },
        }

    def _parse_message(self, msg) -> tuple[list, list, list]:
        calls, summaries, details = [], [], []
        for tc in getattr(msg, "tool_calls", None) or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"_raw": tc.function.arguments}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, args=args))
        for attr in ("reasoning", "reasoning_content"):
            v = getattr(msg, attr, None)
            if isinstance(v, str) and v:
                summaries.append(v)
        for d in getattr(msg, "reasoning_details", None) or []:
            entry = d if isinstance(d, dict) else d.model_dump()
            details.append(entry)
            if entry.get("text"):
                summaries.append(entry["text"])
        return calls, summaries, details

    def _reasoning_tokens(self, resp) -> int | None:
        usage = getattr(resp, "usage", None)
        if usage is None:
            return None
        det = getattr(usage, "completion_tokens_details", None)
        return getattr(det, "reasoning_tokens", None) if det else None

    @staticmethod
    def _cost(resp) -> float | None:
        usage = getattr(resp, "usage", None)
        return getattr(usage, "cost", None) if usage else None

    def _parse(self, resp) -> ProviderResponse:
        msg = resp.choices[0].message
        calls, summaries, details = self._parse_message(msg)

        # Serialize the assistant message for history replay, keeping the
        # reasoning_details so the provider can continue the turn.
        hist_msg = {"role": "assistant", "content": msg.content or ""}
        if calls:
            hist_msg["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name,
                                 "arguments": json.dumps(c.args)},
                }
                for c in calls
            ]
        if details:
            hist_msg["reasoning_details"] = details
        self.history.append(hist_msg)

        return ProviderResponse(
            text=msg.content or None,
            tool_calls=calls,
            reasoning_tokens=self._reasoning_tokens(resp),
            thought_summaries=summaries,
            reasoning_details=details,
            cost=self._cost(resp),
            raw=resp,
        )

    def _call(self, toolspec: dict, force: str | None):
        kwargs = {}
        if force:
            kwargs["tool_choice"] = {
                "type": "function", "function": {"name": force}
            }
        else:
            kwargs["tool_choice"] = "auto"
        resp = _api_call(lambda: self.client.chat.completions.create(
            model=self.model,
            messages=self.history,
            tools=[self._to_tool(toolspec)],
            extra_body={"reasoning": {"effort": self.effort, "exclude": False},
                        "usage": {"include": True}},
            **kwargs,
        ))
        return self._parse(resp)

    def start(self, prompt: str, toolspec: dict, force: str | None):
        self.history.append({"role": "user", "content": prompt})
        return self._call(toolspec, force)

    def tool_result(self, call: ToolCall, result: str, force: str | None,
                    toolspec: dict):
        self.history.append(
            {"role": "tool", "tool_call_id": call.id, "content": result}
        )
        return self._call(toolspec, force)

    def raw_chat(self, messages: list[dict],
                 max_tokens: int | None = None,
                 temperature: float | None = 0.0,
                 response_format: dict | None = None,
                 extra: dict | None = None) -> ProviderResponse:
        """Stateless call with arbitrary messages, no tools, no shared history.
        Used by the block-replay channel. Greedy decoding by default:
        paraphrase drift is self-inflicted noise for verbatim extraction."""
        kwargs = {}
        body = dict(extra or {})
        if max_tokens:
            kwargs["max_tokens"] = max_tokens
        if temperature is not None:
            kwargs["temperature"] = temperature
        if response_format:
            kwargs["response_format"] = response_format
        body.setdefault("usage", {"include": True})
        resp = _api_call(lambda: self.client.chat.completions.create(
            model=self.model, messages=messages,
            extra_body=body, **kwargs
        ))
        return self._parse_raw(resp)

    def _parse_raw(self, resp) -> ProviderResponse:
        """Parse without touching self.history (for raw_chat)."""
        msg = resp.choices[0].message
        calls, summaries, details = self._parse_message(msg)
        return ProviderResponse(
            text=msg.content or None,
            tool_calls=calls,
            reasoning_tokens=self._reasoning_tokens(resp),
            thought_summaries=summaries,
            reasoning_details=details,
            cost=self._cost(resp),
            raw=resp,
        )

    # ---- /responses channel (OpenAI-family encrypted reasoning) ----

    def raw_responses(self, items: list[dict],
                      max_tokens: int | None = None,
                      tools: list[dict] | None = None,
                      tool_choice: dict | None = None) -> ProviderResponse:
        """Stateless call through the /responses endpoint. `items` are
        responses-API objects (message / reasoning items) — the only
        transport that carries OpenAI-family encrypted reasoning.

        `tools`/`tool_choice` let a forced function call carry the rendered
        trace as typed arguments instead of free prose."""
        kwargs = {}
        if max_tokens:
            kwargs["max_output_tokens"] = max_tokens
        if tools:
            kwargs["tools"] = tools
        if tool_choice:
            kwargs["tool_choice"] = tool_choice
        resp = _api_call(lambda: self.client.responses.create(
            model=self.model, input=items, **kwargs))
        return self._parse_resp_items(resp)

    def _parse_resp_items(self, resp) -> ProviderResponse:
        items = getattr(resp, "output", None) or []
        norm, texts = [], []
        for it in items:
            d = (it.model_dump(exclude_none=True)
                 if hasattr(it, "model_dump")
                 else it if isinstance(it, dict) else vars(it))
            norm.append(d)
            if d.get("type") == "message":
                for c in d.get("content") or []:
                    if c.get("text"):
                        texts.append(c["text"])
        usage = getattr(resp, "usage", None)
        rt = 0
        if usage:
            det = getattr(usage, "output_tokens_details", None)
            rt = getattr(det, "reasoning_tokens", 0) if det else 0
        return ProviderResponse(
            text="\n".join(texts) or None,
            tool_calls=[],
            reasoning_tokens=rt,
            reasoning_details=norm,
            cost=getattr(usage, "cost", None) if usage else None,
            raw=resp,
        )

    def donor_call_responses(self, prompt: str):
        """Donor call via /responses — returns reasoning items with
        encrypted_content for cross-family replay."""
        resp = _api_call(lambda: self.client.responses.create(
            model=self.model,
            input=prompt,
            reasoning={"effort": self.effort or "high",
                       "summary": "auto"},
            include=["reasoning.encrypted_content"],
        ))
        return self._parse_resp_items(resp)

    def responses_turn(self, items: list[dict]):
        """Continuation turn via /responses: feed prior output items plus a
        new user message to emit a fresh reasoning block."""
        resp = _api_call(lambda: self.client.responses.create(
            model=self.model,
            input=items,
            reasoning={"effort": self.effort or "high",
                       "summary": "auto"},
            include=["reasoning.encrypted_content"],
        ))
        return self._parse_resp_items(resp)

    def donor_call(self, prompt: str):
        """Plain task call (no tools) that returns reasoning_details for replay."""
        resp = _api_call(lambda: self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            extra_body={"reasoning": {"effort": self.effort, "exclude": False},
                        "usage": {"include": True}},
        ))
        return self._parse_raw(resp)

    def donor_turn(self, messages: list[dict]):
        """One turn of a multi-turn donor conversation: same as donor_call
        but with an arbitrary message history so prior reasoning_details
        can be fed back to continue the reasoning chain."""
        resp = _api_call(lambda: self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            extra_body={"reasoning": {"effort": self.effort, "exclude": False},
                        "usage": {"include": True}},
        ))
        return self._parse_raw(resp)


# ------------------------------------------------------------------ misc ----

def make_provider(name: str, effort: str | None = None):
    name = name.lower()
    effort = effort or "low"
    if name not in OPENROUTER_MODELS and name not in {
        "gemini", "gemini-3.8", "gemini-3.8-flash", "astra", "gpt-6-astra",
        "sol", "gpt-5.6-sol", "gpt-6.1-sol", "argon", "gemini-4-argon",
    }:
        raise ValueError(f"unknown provider: {name}")

    if name in {"argon", "gemini-4-argon"}:
        return OpenRouterProvider(OPENROUTER_MODELS["argon"], effort)

    # Prefer direct provider keys; fall back to OpenRouter.
    if name in {"astra", "gpt-6-astra"}:
        if os.getenv("OPENAI_API_KEY"):
            return AstraProvider(effort=effort)
        return OpenRouterProvider(OPENROUTER_MODELS["astra"], effort)
    if name in {"gemini", "gemini-3.8", "gemini-3.8-flash"}:
        if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
            return GeminiProvider(thinking_level=effort)
        return OpenRouterProvider(OPENROUTER_MODELS["gemini"], effort)
    if name in {"sol", "gpt-5.6-sol", "gpt-6.1-sol"}:
        if os.getenv("OPENAI_API_KEY"):
            return AstraProvider(model="gpt-6.1-sol", effort=effort)
        return OpenRouterProvider(OPENROUTER_MODELS["sol"], effort)
    raise ValueError(f"unknown provider: {name}")


def keys_available() -> dict[str, bool]:
    return {
        "OPENAI_API_KEY": bool(os.getenv("OPENAI_API_KEY")),
        "GEMINI_API_KEY": bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")),
        "OPENROUTER_API_KEY": bool(os.getenv("OPENROUTER_API_KEY")),
    }
