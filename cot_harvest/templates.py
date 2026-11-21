"""Historical task-specific templates and evaluation rubric."""

SKELETONS = {
    "check {condition} at {location} to establish {state}":
        ["condition", "location", "state"],
    "constraint {constraint} implies {consequence}": ["constraint", "consequence"],
    "option {option} fails because {reason}": ["option", "reason"],
    "option {option} works because {reason}": ["option", "reason"],
    "compute {quantity} from {operands} = {result}":
        ["quantity", "operands", "result"],
    "if {condition} then {branch}": ["condition", "branch"],
    "next action {action} requires {precondition}": ["action", "precondition"],
    "unresolved: {unknown}": ["unknown"],
}


SLOT_NAMES = sorted({s for v in SKELETONS.values() for s in v})


SCHEMA = {
    "type": "json_schema", "json_schema": {
        "name": "trace", "strict": True,
        "schema": {
            "type": "object",
            "properties": {"steps": {"type": "array", "minItems": 8, "items": {
                "type": "object",
                "properties": dict(
                    [("skeleton", {"type": "string",
                                   "enum": list(SKELETONS)})] +
                    [(n, {"type": "string", "minLength": 0}) for n in SLOT_NAMES]),
                "required": ["skeleton"] + SLOT_NAMES,
                "additionalProperties": False}}},
            "required": ["steps"],
            "additionalProperties": False,
        },
    },
}


PROMPT = ("Reason about this using ONLY the skeletons. Each step: choose one skeleton "
          "verbatim and fill that skeleton's slots with material from the task; leave the "
          "other slots as empty strings. Copy task specifics rather than inventing; put "
          "arithmetic in compute steps. Emit exactly 16 steps.\n\nSkeletons:\n"
          + "\n".join(f"- {k}  [slots: {', '.join(v)}]" for k, v in SKELETONS.items())
          + "\n\nTASK:\n")


def render(step: dict) -> str:
    t = step["skeleton"]
    for name in SKELETONS.get(t, []):
        t = t.replace("{" + name + "}", str(step.get(name, "")).strip())
    return t


JUDGE_SCHEMA = {"type": "json_schema", "json_schema": {"name": "g", "strict": True, "schema": {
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


JUDGE_INSTRUCTION = ("You are grading a candidate reasoning trace for a task. Judge the TRACE itself.\n"
     "- restates_constraints: does it restate the task's constraints?\n"
     "- recomputes: does it actually recompute/verify something?\n"
     "- tests_edge_cases: does it test a failure or edge case?\n"
     "- backtracks: does it reverse an earlier decision?\n"
     "- flags_uncertainty: does it flag what it does not know?\n"
     "- unverifiable_specifics: count of concrete numbers it asserts that the task never gave.\n"
     "- reads_as_thinking: 0-5, how much this reads like working vs a finished spec.\n\n"
     "TASK:\n{p}\n\nTRACE:\n{t}")
