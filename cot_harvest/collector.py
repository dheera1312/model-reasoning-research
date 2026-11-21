"""Ordered provider-text journal and deduplicated reading copy, from the original collector."""
import hashlib
import re

_SENT = re.compile(r"(?<=[.!?])\s+|\n+")

def _key(s: str) -> str:
    return hashlib.sha1(" ".join(re.findall(r"[a-z0-9]+", s.lower()))
                        .encode()).hexdigest()

class _Collector:
    def __init__(self, field="text", raw_sink=None) -> None:
        self.field = field
        self.raw_sink = raw_sink
        self.raw_text_turns: list[dict] = []
        self.seen: set[str] = set()
        self.lines: list[str] = []

    def add(self, text: str) -> int:
        return self.add_parts([text], "")

    def add_parts(self, parts: list[str], separator: str) -> int:
        """Capture the ordered field values before constructing the reading copy."""
        turn = {"turn": len(self.raw_text_turns) + 1, "field": self.field,
                "parts": list(parts),
                "sha256_utf8": [hashlib.sha256(p.encode("utf-8")).hexdigest() for p in parts]}
        if self.raw_sink is not None:
            self.raw_sink(turn)
        self.raw_text_turns.append(turn)
        text = separator.join(p for p in parts if p)
        added = 0
        for raw in _SENT.split(text or ""):
            s = raw.strip()
            if len(s) < 3:
                continue
            k = _key(s)
            if k in self.seen:
                continue
            self.seen.add(k)
            self.lines.append(s)
            added += len(s) + 1
        return added

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

