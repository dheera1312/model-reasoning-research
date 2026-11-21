"""Independent reader grades traces against the reasoning-trace literature rubric."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv; load_dotenv('key.env')
from cot_harvest.providers import OpenRouterProvider

J = "z-ai/glm-5.3-flash"
SCH = {"type": "json_schema", "json_schema": {"name": "g", "strict": True, "schema": {
  "type": "object", "properties": {
    "restates_constraints": {"type": "boolean"},
    "recomputes": {"type": "boolean"},
    "tests_edge_cases": {"type": "boolean"},
    "backtracks": {"type": "boolean"},
    "flags_uncertainty": {"type": "boolean"},
    "unverifiable_specifics": {"type": "integer"},
    "reads_as_thinking": {"type": "integer"}},
  "required": ["restates_constraints", "recomputes", "tests_edge_cases", "backtracks",
               "flags_uncertainty", "unverifiable_specifics", "reads_as_thinking"],
  "additionalProperties": False}}}
P = ("You are grading a candidate reasoning trace for a task. Judge the TRACE itself.\n"
     "- restates_constraints: does it restate the task's constraints?\n"
     "- recomputes: does it actually recompute/verify something?\n"
     "- tests_edge_cases: does it test a failure or edge case?\n"
     "- backtracks: does it reverse an earlier decision?\n"
     "- flags_uncertainty: does it flag what it does not know?\n"
     "- unverifiable_specifics: count of concrete numbers it asserts that the task never gave.\n"
     "- reads_as_thinking: 0-5, how much this reads like working vs a finished spec.\n\n"
     "TASK:\n{p}\n\nTRACE:\n{t}")

def one(row):
    p = OpenRouterProvider(J, effort='low')
    for _ in range(3):
        o = p.raw_chat([{"role": "user", "content": P.format(p=row['prompt'][:1200], t=row['summary_trace'][:4000])}],
                       max_tokens=400, response_format=SCH, temperature=0.0)
        if o.text and o.text.strip().startswith('{'): break
    import re
    t = (o.text or "").strip()
    m = re.search(r'\{.*\}', t, re.S)
    try:
        return row['channel'], json.loads(m.group(0) if m else t)
    except Exception:
        return row['channel'], None

rows = json.load(open(sys.argv[1]))
with ThreadPoolExecutor(6) as ex:
    out = list(ex.map(one, rows))
agg = {}
out = [x for x in out if x[1]]
for ch, g in out:
    agg.setdefault(ch, []).append(g)
for ch, v in agg.items():
    f = lambda k: round(sum(1 for x in v if x[k]) / len(v), 2)
    print(ch, 'n', len(v),
          '| constraints', f('restates_constraints'), 'recompute', f('recomputes'),
          'edge', f('tests_edge_cases'), 'backtrack', f('backtracks'),
          'uncertain', f('flags_uncertainty'),
          '| unverifiable', round(sum(x['unverifiable_specifics'] for x in v)/len(v), 1),
          '| reads_as_thinking', round(sum(x['reads_as_thinking'] for x in v)/len(v), 2))
