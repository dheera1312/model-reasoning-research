"""Repeat three truncated controls, changing only their cap in a fresh single call."""

import hashlib
import json
from datetime import datetime, timezone
from collect import ROOT, api, decoded, check_weights, save


def main():
    check_weights(decoded("props"))
    group = ROOT / "extended"
    group.mkdir(exist_ok=True)
    references = [
        "originals/019-task-15.json",
        "captures/019-bins-0.json",
        "captures/019-chargers-0.json",
    ]
    save(
        ROOT / "extended-protocol.json",
        json.dumps(
            {
                "references": references,
                "new_cap": 8000,
                "comparison": "Fresh call with exactly the stored prompt IDs, seed and sampler settings. Check the overlapping token prefix separately.",
            },
            indent=2,
        ).encode(),
    )
    for ref in references:
        path = ROOT / ref
        out = group / path.name
        if out.exists():
            continue
        old = json.loads(path.read_bytes())
        assert old["stop_type"] == "limit"
        meta = json.loads(path.with_suffix(".request.json").read_bytes())
        req = dict(meta["request"], n_predict=8000)
        assert len(req["prompt"]) + 8000 <= 8192
        start = datetime.now(timezone.utc).isoformat()
        raw = api("completion", req)
        save(out, raw)
        new = json.loads(raw)
        n = next(
            (i for i, (a, b) in enumerate(zip(old["tokens"], new["tokens"])) if a != b),
            min(len(old["tokens"]), len(new["tokens"])),
        )
        meta.update(
            request=req,
            reference=ref,
            shared_prefix_length=n,
            reference_length=len(old["tokens"]),
            started_utc=start,
            ended_utc=datetime.now(timezone.utc).isoformat(),
            response_sha256=hashlib.sha256(raw).hexdigest(),
        )
        save(
            out.with_suffix(".request.json"),
            json.dumps(meta, ensure_ascii=False).encode(),
        )
        print(
            ref, n, len(old["tokens"]), new["stop_type"], len(new["tokens"]), flush=True
        )


if __name__ == "__main__":
    main()
