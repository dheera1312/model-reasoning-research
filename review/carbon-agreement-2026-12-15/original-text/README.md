# Carbon and Astra · What was actually returned

This internal export preserves the readable provider fields returned for all 300 turns in the five selected Carbon runs and five Astra High runs. Each string in [provider-text.json](provider-text.json) comes from a saved API response and was compared exactly with the local capture. Each has a SHA-256 digest of its UTF-8 bytes. [The turn index](index.csv) includes missing fields and no-call responses. Model-written scratchpads, separate notes, and opaque continuation items are excluded. This is a verbatim record of available provider text. Private chain-of-thought fidelity is unknown.

| Model | All turns with text | Movement calls with text | Characters on movement turns |
|---|---:|---:|---:|
| Carbon | 84/87 | 43/43 | 191,095 |
| Astra High | 53/213 | 22/84 | 13,876 |

Each movement turn containing text had just one tool call. The Carbon text for 38 of 43 moves matches the saved client viewer exactly. Five displayed passages contain marked omissions. This private export includes those original passages, so it should stay internal. The screenshot from the bowl beside the ramekin is Carbon turn 2. Its 20,654 characters match the saved display. It ended without a tool call.

## What we tested

The separate historical study includes 242 reader replies from 25 distinct source responses. All readers used the source model. Carbon had 97 with state and 87 controls. Astra had 29 and 29. Some trials shared a control. The original receipts include 26 attempts to quote a previously written public alternative note exactly. All explicitly returned null, including ten Carbon and three Astra responses per condition. That measures abstention on this question, without providing a word-recovery rate for any hidden text. No new calls were made for this audit.

In [the paper’s evaluation and limitations](https://arxiv.org/html/2608.09867v1), sections 2.4 and 5.1, the authors compare token counts on 120 coding problems. The original private wording was unavailable to score. Section 5.2 reports that after provider disclosure the authors could no longer repeat the same attacks. The paper supplies no word-level score for either of these bowl models.

The [separate agreement report](../REPORT.md) scores consistency of stated reasons. Its numbers should not be used as a percentage of private words recovered.
