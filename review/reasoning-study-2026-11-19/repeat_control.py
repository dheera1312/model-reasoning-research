"""Repeat one previously completed local run with the exact saved request."""

import hashlib
import json
from datetime import datetime, timezone
from collect import ROOT, api, decoded, check_weights, save


def main():
    check_weights(decoded("props"))
    name = "concise/019-gripper-0.json"
    path = ROOT / name
    meta = json.loads(path.with_suffix(".request.json").read_bytes())
    first = json.loads(path.read_bytes())
    assert first["stop_type"] == "eos"
    directory = ROOT / "repeat"
    directory.mkdir(exist_ok=True)
    out = directory / path.name
    if out.exists():
        raise FileExistsError(out)
    start = datetime.now(timezone.utc).isoformat()
    raw = api("completion", meta["request"])
    save(out, raw)
    now = json.loads(raw)
    meta.update(
        started_utc=start,
        ended_utc=datetime.now(timezone.utc).isoformat(),
        reference=name,
        response_sha256=hashlib.sha256(raw).hexdigest(),
    )
    save(
        out.with_suffix(".request.json"), json.dumps(meta, ensure_ascii=False).encode()
    )
    overlap = next(
        (i for i, (a, b) in enumerate(zip(first["tokens"], now["tokens"])) if a != b),
        min(len(first["tokens"]), len(now["tokens"])),
    )
    result = {
        "reference": name,
        "repeat": str(out.relative_to(ROOT)),
        "request_identical": True,
        "original_ids": len(first["tokens"]),
        "repeat_ids": len(now["tokens"]),
        "shared_prefix_ids": overlap,
        "all_ids_identical": first["tokens"] == now["tokens"],
        "content_identical": first["content"] == now["content"],
        "original_stop": first["stop_type"],
        "repeat_stop": now["stop_type"],
    }
    save(ROOT / "replication.json", json.dumps(result, indent=2).encode())
    print(json.dumps(result))


if __name__ == "__main__":
    main()
