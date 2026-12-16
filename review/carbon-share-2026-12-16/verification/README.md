# Carbon verification • 16 December 2026

[Production playback](https://exabite-traces.fly.dev/t/hr8mAx5CqNS1vbqefTjZk3xZjd0i/) · [Companion evidence](https://exabite-traces.fly.dev/v/LUkhC4Vk1l-WtP6r2emdyYhMn7HNjF-4/) · [Check the reviewed version](https://exabite-traces.fly.dev/v/LUkhC4Vk1l-WtP6r2emdyYhMn7HNjF-4/#verify)

The playback now contains the two longer excerpts that were checked in the preview. Its 13 media assets and all other data are unchanged. The companion has its own unlisted address. Anyone with that link can view it and jump to playback. It is absent from the playback page. No new model requests or third-party detector uploads were made.

## Interpretation for the team

The defensible finding is that the reconstructed passages scored more like open-model working than the corresponding summaries in each of the 11 paired middle windows of 64 words. Five turns were ineligible. In absolute terms two of those 11 scored above zero. Three of the 12 replay windows score positive if the minimum length requirement is applied to the replay only. Do not conflate the two denominators. None of this answers how many words came from the private transcript. Each turn is nested in the same simulation. No confidence interval for generalization is warranted.

The open control uses 25 related samples in five problem families. The classifier comparisons use held-out families. The test on Carbon uses aggregate character counts fitted to the full open set. Scores can change with excerpt length, vocabulary and format. Carbon has no calibration against true Carbon text. No current reference authenticates private words. The supplied opening is outside the main central 64-word windows. Recentring after dropping the opening still shifts the windows and changes the comparison to 10 of 11.

The separate test of source matching selected the right original provider summary for 4 of 9 movement passages. Removing the unusually long turn 2 and refitting produced 2 of 8. The label-permutation comparison is descriptive. The decision matching and source matching tests both reuse visible decisions, so neither constitutes independent provenance.

## Source and tests

- Protocol.md was hashed before computing the exploratory source alignment. match.py reads the live-page build, the saved response files and previous checksum manifest. It computes comparisons without another inference.
- metrics.py checks original command and response IDs, score tables, text boundaries and the Qwen control. summary.json is the page input. The 16 SHA-256 hashes in the turns array refer to the exact displayed passages.
- app.jsx and style.css produce Carbon-evidence.html via build.sh. qa.cjs checks 320, 375, 768 and 1440 px, five word counts, scores, movement interpretations, live or offline checks, changed-file rejection and exports. deep.cjs checks the 15 possible time links. Turn 5 has no summary. live_status.py checks both deployed files, headers and hashes.
- Playback verification is bounded to the reviewed page and scores. It cannot verify undisclosed provider data. The public JSON contains model counts, statistical aggregates and reference digests. No raw provider responses are served by the evidence app.
- The separate replay trial scores use the retained set. The longer matched test and shorter test have different questions and rubrics. Keep them separate from this page's retrospective motion grades.

The actual generation and restoration records are private. Share the two URLs only. See also the earlier independent reference comparison protocol in the original audit package if a trusted reference becomes available.
