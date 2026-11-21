"""Find a byte- and count-preserving token substitution in a recorded local span."""

import hashlib
import json
import sys
from pathlib import Path
from tokenizers import Tokenizer
from collect import ROOT, save
from verify import TOKENIZER_SHA


def main():
    path = Path(sys.argv[1])
    if hashlib.sha256(path.read_bytes()).hexdigest() != TOKENIZER_SHA:
        raise ValueError("Wrong tokenizer")
    tk = Tokenizer.from_file(str(path))
    verified = json.loads((ROOT / "verification.json").read_bytes())
    r = next(
        r
        for r in verified["runs"]
        if r["file"] == "penalty/019-aisles-0.json" and r["natural_complete"]
    )
    ids = json.loads((ROOT / r["file"]).read_bytes())["tokens"][1 : r["closed_index"]]

    def decode(seq):
        return tk.decode(seq, skip_special_tokens=False)

    spellings = {}
    for i in range(tk.get_vocab_size()):
        piece = decode([i])
        if piece.isascii() and piece and all(c.isalpha() or c == " " for c in piece):
            spellings.setdefault(piece, i)
    for i in range(len(ids) - 1):
        left, right = map(lambda x: decode([x]), ids[i : i + 2])
        phrase = left + right
        if not phrase.strip().isalpha() or len(phrase.strip()) < 5:
            continue
        for split in range(1, len(phrase)):
            if split == len(left):
                continue
            alternate = [spellings.get(phrase[:split]), spellings.get(phrase[split:])]
            if None in alternate:
                continue
            changed = ids[:i] + alternate + ids[i + 2 :]
            if changed == ids or decode(changed) != decode(ids):
                continue
            result = {
                "reference": r["file"],
                "thinking_tokens": len(ids),
                "span_index_zero_based": i,
                "sampled_ids": ids[i : i + 2],
                "sampled_pieces": [left, right],
                "alternative_ids": alternate,
                "alternative_pieces": [phrase[:split], phrase[split:]],
                "same_utf8_bytes": decode(changed).encode() == decode(ids).encode(),
                "same_token_count": len(changed) == len(ids),
                "ids_identical": ids == changed,
                "sha256_text": r["trace_sha256"],
            }
            save(ROOT / "token-identity.json", json.dumps(result, indent=2).encode())
            print(json.dumps(result))
            return
    raise ValueError("No matching alternative segmentation")


if __name__ == "__main__":
    main()
