"""Check that the raw journal and deduplicated reading copy match the saved Qwen control."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cot_harvest.collector import _Collector


def main():
    sample = ROOT / "review/positive_control_qwen3.json"
    record = json.loads(sample.read_bytes())
    verification = json.loads((ROOT / "review/raw_capture_verification.json").read_bytes())
    if hashlib.sha256(sample.read_bytes()).hexdigest() != verification["control_file_sha256"]:
        raise ValueError("Original Qwen control record changed")
    text = record["output_text"].partition("</think>")[0]
    collector = _Collector()
    collector.add(text)
    preserved = collector.raw_text_turns[0]
    if preserved["parts"] != [text] or preserved["sha256_utf8"] != [record["reference_sha256"]]:
        raise ValueError("Raw journal differs from the saved control")
    if collector.text != record["collector_text"]:
        raise ValueError("Reading copy differs from the saved control")
    print(f'{len(text.encode())} original bytes preserved; {len(collector.text.encode())} bytes in the reading copy.')


if __name__ == "__main__":
    main()
