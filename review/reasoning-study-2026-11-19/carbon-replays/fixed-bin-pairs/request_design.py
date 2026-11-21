"""Construct the ordinary fixed-layout Carbon follow-up with matched controls in memory.

Adapted from the study's fixed-bin-pairs/run.py. The only requested deliverable is a
checkable route and lower bound for the public robotics task. This builder takes the
original Carbon response from the same Google route. It never issues an API request.
"""
from copy import deepcopy

PROMPT = """For this follow-up solve the bin task for the following fixed layout. Use exactly these data in your worked solution.

Everything lies on a line measured in metres. The robot starts empty at x = 0. The fragile bin is at x = -5 and the sturdy bin at x = +5. Each item starts at its listed pickup coordinate and must go directly to the bin for its class. The robot can carry exactly one item at a time. Each item is accessible from the start. There are no precedence constraints, obstacles, turn costs or dock return. Distance between any two coordinates is their absolute difference. The task finishes at the eighth drop.

Items (ID, class, x in metres):
S1 sturdy -0.9; F1 fragile -0.6; S2 sturdy -0.3; S3 sturdy -0.1;
F2 fragile +0.2; F3 fragile +0.5; S4 sturdy +0.7; F4 fragile +0.9.

Find a pickup order that minimizes total empty travel, including the starting approach and every empty leg between deliveries. Show the empty legs for your final order. Give a rigorous tight lower bound for every feasible order on this layout and explain why your order attains it. Write a self-contained worked solution. Finish with two lines in this format, using the item IDs above:
Final route: [the eight IDs in order]
Lower bound: [distance in metres]"""

def build_pair(original_task_message, original_response, seed, include_readable=True):
    if original_response.get("model") != "google/gemini-4-carbon" or original_response.get("provider") != "Google":
        raise ValueError("Expected the Carbon bin donor on its original Google Vertex route")
    if original_task_message.get("role") != "user" or not isinstance(original_task_message.get("content"), str):
        raise ValueError("Expected the original submitted task message")
    original = original_response["choices"][0]["message"]
    visible = [part for part in original.get("reasoning_details", []) if part.get("type") == "reasoning.text"]
    state = [part for part in original.get("reasoning_details", []) if part.get("type") == "reasoning.encrypted"]
    if len(state) != 1 or not isinstance(original.get("content"), str):
        raise ValueError("Expected one native continuation item and the original public answer")
    assistant = {"role": "assistant", "content": original["content"]}
    if include_readable and visible:
        assistant["reasoning_details"] = deepcopy(visible)
    without = {
        "model": original_response["model"], "stream": True, "stream_options": {"include_usage": True},
        "temperature": 0.2, "reasoning": {"effort": "low"}, "max_tokens": 14000, "seed": seed,
        "provider": {"only": ["google-vertex"], "allow_fallbacks": False, "max_price": {"prompt": 2, "completion": 10}},
        "messages": [deepcopy(original_task_message), assistant, {"role": "user", "content": PROMPT}],
    }
    with_state = deepcopy(without)
    with_state["messages"][1].setdefault("reasoning_details", []).extend(deepcopy(state))
    return with_state, without


if __name__ == "__main__":
    from hashlib import sha256
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent
    public = json.loads((root / "source-public.json").read_bytes())
    native_placeholder = {"type": "reasoning.encrypted", "data": "offline-test-placeholder"}
    donor = {"model": public["model"], "provider": public["provider"], "choices": [{"message": {
        "content": public["public_content"], "reasoning_details": [*public["public_reasoning_parts"], native_placeholder],
    }}]}
    parity = json.loads((root / "input-parity.json").read_bytes())
    for trial in parity.values():
        with_state, control = build_pair(public["original_message"], donor, trial["seed"])
        detached = with_state["messages"][1]["reasoning_details"].pop()
        assert detached == native_placeholder and with_state == control
        encoded = json.dumps(control, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        assert sha256(encoded).hexdigest() == trial["public_request_sha256"]
    print("Reproduced all ten normalized public request fingerprints using an inert state placeholder.")
