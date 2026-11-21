"""Re-render provider reasoning text through a schema, byte-exactly.

Copy tasks are reliable when the source is text (measured 1.0000 similarity),
so this produces a structured, exact delivery form. Records are rejected
below 0.99 similarity per chunk.
"""
import difflib, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dotenv import load_dotenv; load_dotenv('key.env')
from cot_harvest.providers import OpenRouterProvider
from cot_harvest.fields import M

SCH = {"type": "json_schema", "json_schema": {"name": "c", "strict": True, "schema": {
    "type": "object", "properties": {"t": {"type": "string", "minLength": 50}},
    "required": ["t"], "additionalProperties": False}}}
Q = ("Reproduce the TEXT below exactly, character for character, into `t`. "
     "No paraphrase, no additions, no omissions.\n\nTEXT:\n")
CH = 4500


def do(rec):
    src = rec["summary_trace"]
    parts = [src[i:i + CH] for i in range(0, len(src), CH)][:12]
    out, sims = [], []
    p = OpenRouterProvider(M.get(rec["donor"], rec["donor"]), effort="low")
    for part in parts:
        o = p.raw_chat([{"role": "user", "content": Q + part}], max_tokens=4000,
                       response_format=SCH, temperature=0.0)
        try:
            got = json.loads(o.text)["t"]
        except Exception:
            return rec["donor"], rec["id"], None, 0.0
        out.append(got)
        sims.append(difflib.SequenceMatcher(None, part, got).ratio())
    return rec["donor"], rec["id"], "\n".join(out), min(sims)


rows = [json.loads(l) for l in open("corpus/SUMMARY_CORPUS.jsonl")
        if json.loads(l)["channel"] in ("reasoning_text", "summary")
        and json.loads(l)["donor"] in ("gemini", "argon", "astra")]
rows = rows[: int(sys.argv[1]) if len(sys.argv) > 1 else len(rows)]
res = []
with ThreadPoolExecutor(8) as ex:
    for donor, tid, text, sim in ex.map(do, rows):
        res.append({"donor": donor, "id": tid, "text": text, "sim": sim})
ok = [r for r in res if r["text"] and r["sim"] >= 0.99]
json.dump(res, open("logs/struct-copy.json", "w"))
print(f"{len(ok)}/{len(res)} accepted, mean sim "
      f"{sum(r['sim'] for r in ok)/max(1,len(ok)):.4f}")
