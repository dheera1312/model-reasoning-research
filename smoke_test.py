"""Exercise the visible planning loop locally using deterministic tool responses."""

from cot_harvest.extractor import run_forced_planner
from cot_harvest.providers import ProviderResponse, ToolCall


class FakeProvider:
    """Emit a visible planning step followed by the fixture answer."""

    def __init__(self):
        self.stage = 0

    def start(self, prompt, toolspec, force=None):
        self.tool = toolspec["name"]
        return ProviderResponse(
            text=None,
            tool_calls=[ToolCall(id="c1", name=self.tool,
                                 args=self._args("computed sum, checked parity"))],
            reasoning_tokens=1200,
            thought_summaries=["computed sum, checked parity"],
        )

    def _args(self, text):
        if self.tool == "record_plan_step":
            return {"observation": "init", "reasoning": text,
                    "planned_action": "next", "verification": "ok"}
        return {"scratchpad": text}

    def tool_result(self, call, result, force=None, toolspec=None):
        self.stage += 1
        if "final answer" in result or "Continue" in result:
            if self.stage >= 2 or "final answer" in result:
                return ProviderResponse(text="FINAL_ANSWER: 42", tool_calls=[],
                                        reasoning_tokens=100)
            return ProviderResponse(
                text=None,
                tool_calls=[ToolCall(id="cx", name=self.tool,
                                     args=self._args("step two working"))],
                reasoning_tokens=300)
        return ProviderResponse(text="done", tool_calls=[])


if __name__ == "__main__":
    print("== Mode A (forced planner) ==")
    r = run_forced_planner(FakeProvider(), "test task")
    assert r["final_answer"] == "FINAL_ANSWER: 42", r["final_answer"]
    assert r["trace_est_tokens"] > 0
    print("  trace tokens ~", r["trace_est_tokens"], "| calls:", r["tool_calls"])

    assert r["tool_calls"] == 1 and r["calls"][0]["args"]["verification"] == "ok"
    print("OK")
