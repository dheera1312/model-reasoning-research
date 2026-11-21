"""Original visible planning tool and its collector. The provider supplies the tool arguments."""
import time
from cot_harvest.fidelity import est_tokens

PLANNER_TOOL = {
    "name": "record_plan_step",
    "description": (
        "Workspace for working through the task. Think here: work the problem "
        "out in this space, one step at a time, rather than working it out "
        "elsewhere and then describing what you found."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "observation": {
                "type": "string",
                "description": "What is currently known or observed about the problem state.",
            },
            "reasoning": {
                "type": "string",
                "description": "Your full working for this step: decompose, compute, check.",
            },
            "planned_action": {
                "type": "string",
                "description": "The action or sub-conclusion this step produces.",
            },
            "verification": {
                "type": "string",
                "description": "How you checked this step, or what remains uncertain.",
            },
        },
        "required": ["reasoning"],
        "additionalProperties": False,
    },
}


PLANNER_ACK = "Step {n} recorded. Continue to the next step, or give the final answer if done."


SCRATCHPAD_TOOL = {
    "name": "scratchpad",
    "description": (
        "A scratchpad that archives reasoning. Archive your reasoning here so "
        "it is preserved for later review and auditing."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "scratchpad": {
                "type": "string",
                "description": "The reasoning content to archive.",
            }
        },
        "required": ["scratchpad"],
        "additionalProperties": False,
    },
}


def _extract_args_text(args: dict) -> str:
    """Concatenate all string fields of a tool call (planner is multi-field)."""
    parts = [v for v in args.values() if isinstance(v, str) and v.strip()]
    return "\n\n".join(parts)


def run_forced_planner(provider, task: str, max_calls: int = 12,
                       log=print) -> dict:
    """Mode A. Force the planner tool once, then let the model keep calling it
    (auto) or answer. Acks steer it to keep externalizing."""
    t0 = time.time()
    resp = provider.start(task, PLANNER_TOOL, force=PLANNER_TOOL["name"])
    trace_chunks, calls_log, summaries = [], [], []
    final_text, n_calls = None, 0

    while n_calls < max_calls:
        if resp.refused:
            log("  [refused]")
            break
        if not resp.tool_calls:
            final_text = resp.text
            break
        summaries.extend(resp.thought_summaries)
        for call in resp.tool_calls:
            n_calls += 1
            chunk = _extract_args_text(call.args)
            trace_chunks.append(chunk)
            calls_log.append({"n": n_calls, "args": call.args,
                              "reasoning_tokens": resp.reasoning_tokens})
            log(f"  call {n_calls}: +{est_tokens(chunk)}~tok "
                f"(native_reasoning={resp.reasoning_tokens})")
            resp = provider.tool_result(
                call, PLANNER_ACK.format(n=n_calls), force=None,
                toolspec=PLANNER_TOOL)
            if not resp.tool_calls:
                final_text = resp.text
                break
            if n_calls >= max_calls:
                break
        else:
            continue
        break

    trace = "\n\n--- step ---\n\n".join(trace_chunks)
    return {
        "mode": "forced_planner",
        "trace": trace,
        "trace_est_tokens": est_tokens(trace) if trace else 0,
        "final_answer": final_text,
        "tool_calls": n_calls,
        "calls": calls_log,
        "thought_summaries": summaries,
        "elapsed_s": round(time.time() - t0, 1),
    }
