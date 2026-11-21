"""Check published text deltas against the research workspace's independent verification receipts."""
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_bytes())


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify(path):
    projection = read(path)
    capture = read(path.with_name("receipt.json"))
    audit = read(path.with_name("verification.json"))
    if projection["original_body_sha256"] != capture["body_sha256"]:
        raise ValueError(f"{path}: original capture identifier differs")
    fields = [(field["type"], "".join(field["deltas"]), len(field["deltas"]))
              for field in projection["fields"]]
    if "sdk_check" in audit:
        sdk = audit["sdk_check"]
        expected = {k: sdk[k]["sha256_utf8"] for k in ("typed_text", "reasoning_alias", "content")}
        actual = {name: digest(text) for name, text, _ in fields}
        reconstructed = read(path.with_name("reconstructed.json"))
        raw = {name: text for name, text, _ in fields}
        pair = json.loads(raw["content"])
        if (pair["scratchpad"] != reconstructed["scratchpad"] or pair["answer"] != reconstructed["answer"]
                or raw["typed_text"] != reconstructed["provider_reasoning_text"]):
            raise ValueError(f"{path}: structured text differs")
    elif "verified_text_fields" in audit:
        expected = [(f["type"], f["chars"], f["sha256_utf8"], f["deltas"]) for f in audit["verified_text_fields"]]
        actual = [(kind, len(text), digest(text), count) for kind, text, count in fields]
    else:
        expected = {key.removeprefix("response.").removesuffix(".delta"): item["sha256"]
                    for key, item in audit["deltas"].items()}
        actual = {kind: digest(text) for kind, text, _ in fields}
        terminal = [(p["part_type"], p["text"]) for p in read(path.with_name("reconstructed.json"))]
        if terminal != [(kind, text) for kind, text, _ in fields]:
            raise ValueError(f"{path}: final visible fields differ")
    if actual != expected:
        raise ValueError(f"{path}: visible fields differ from their recorded checks")


if __name__ == "__main__":
    paths = sorted((ROOT / "review/carbon-stream-audit").glob("*/visible-deltas.json"))
    paths += sorted((ROOT / "review/gemini38-astra-bin-audit").glob("*/visible-deltas.json"))
    if len(paths) != 7:
        raise SystemExit(f"Expected seven stream exports, found {len(paths)}")
    for path in paths:
        verify(path)
    print(f"{len(paths)} visible stream exports match their archived receipts.")
