# What a fresh Gemini 4 Carbon stream revealed

Capturing the complete HTTP response body before JSON parsing recovered provider-exposed text that the project's structured export previously dropped. None of the three completed streams contained a verifiable private thinking-token sequence. OpenRouter's generation receipts identify Google AI Studio as the upstream provider for all three. The direct Google Interactions request returned HTTP 403. A model metadata request identified a billing restriction on the configured Google project.

## What arrived

| Fresh generation on the eight-item bin task | Plaintext reasoning characters | Reported reasoning tokens | Model charge |
|---|---:|---:|---:|
| Chat Completions, medium effort, include reasoning | 8,231 | 4,829 | $0.074178 |
| Chat Completions, medium effort, exclude reasoning | 0 | 4,212 | $0.061158 |
| Responses API, plain task prompt, detailed reasoning display requested | 2,114 | 1,168 | $0.018672 |

Total model charges were $0.154008. The chat requests used the same bin prompt, scratchpad-and-answer schema and decoding settings. Only the reasoning display switch differed. They are separate generations. The Responses call omitted the scratchpad instruction and used a lower output limit to inspect a second API surface. Character counts and token counts have different units.

## What the engineering proved

- The capture script wrote an identity-encoded SSE response body to disk as it arrived. It parsed JSON only after the connection closed. Each saved body has a SHA-256 receipt. The capture boundary is the client-visible HTTP body after TLS and HTTP transfer framing.
- In the include run there were 17 typed reasoning-text delta events before the first answer-content delta. The legacy reasoning alias and typed field reconstructed to exactly the same 8,231 characters. The separately requested scratchpad had 533 characters and the answer 8,459. One opaque reasoning entry was present.
- The raw text journal preserved all 8,231 characters. Historical reading-copy normalization produced 8,179. The old structured export kept only the scratchpad and answer. The updated structured collector also keeps ordered plaintext provider parts. Offline replay verified those exports for both include and exclude responses, down to the UTF-8 text. Excluding display yielded an empty list in the new export, with the 575-character requested scratchpad and 6,219-character answer still present.
- On the Responses endpoint, five reasoning-text deltas reconstructed to the exact 2,114-character reasoning text in the completed response for that generation. The 2,976-character answer also matched its streamed deltas. This endpoint labeled the readable part reasoning_text and sent a separate opaque entry. Its logprobs lists were empty. The field inventory and generation metadata supplied no private sampled token IDs or independent private transcript.
- The standard-library event parser and the OpenAI SDK independently reconstructed the Chat Completions bodies. The SDK used 127-byte reads to test independence from network chunk boundaries. The API field inventories are in each verification.json. The earlier local sampler positive control was rechecked separately against a pinned tokenizer and independently decoded its original ID arrays.

## What further runs would require

These captures establish exactly what these routes delivered. They do not establish byte-level identity with Carbon's private reasoning. Repeating a generation, changing its prompt, or producing a longer explanation supplies no reference for that claim. A decisive future experiment would need an authorized same-generation private reference. Google describes user-visible thought summaries and opaque continuity signatures separately from full thought-token accounting. [Gemini thinking documentation](https://aistudio.google.com/docs/thinking#pricing) · [OpenRouter response fields](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens).

## Recheck with no model spend

On November 19 we queried OpenRouter's generation endpoint again for all three saved IDs and inspected the full responses, including the nested `provider_responses` records. Each ID matched its stream. The nested records contained routing fields such as provider, model, status and latency. The three receipts reported 4,829, 4,212 and 1,168 reasoning tokens respectively. None returned their identities or ordered text. These were metadata reads with zero new model generations. [Generation endpoint schema](https://openrouter.ai/docs/api/api-reference/generations/get-generation)

Two other leads were checked against their documentation. Google's request-response logging schema records API requests and responses. Its logprobs tutorial scores the chosen output token and alternatives, demonstrated on a classification answer. Neither documents a private thinking-token export for Carbon. Google's Carbon launch describes internal chain-of-thought monitoring. We found no published unsummarized reference tied to one of our generations. [Logging schema](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/request-response-logging) · [Logprobs tutorial](https://developers.googleblog.com/unlock-gemini-reasoning-with-logprobs-on-vertex-ai/) · [Carbon launch](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/)

The Carbon model card lists hosted distribution channels and describes API access for downstream providers. Google's connected on-premises offering lists Gemini 2.5 Flash as its supported model and provides API endpoints inside a confidential VM. Its attestation covers the VM and software environment. We found no customer-facing Carbon sampler or receipt that can verify a proposed private token sequence. Section 3.4.3.3 of the Carbon safety report describes Google's own evaluations of thinking turns and publishes aggregate results. [Carbon distribution](https://deepmind.google/models/model-cards/gemini-4-carbon/) · [On-premises deployment](https://docs.cloud.google.com/distributed-cloud/gemini-on-gdcc/latest/docs/how-it-works) · [Carbon safety report, p. 44](https://storage.googleapis.com/deepmind-media/gemini/gemini_4_carbon_safety_report.pdf#page=44)

The GitHub edition includes the visible deltas, original capture hashes, reconstructed outputs, request settings, and verification receipts. Run `python3 tools/verify_visible_streams.py` from the repository root to check the visible fields. The original wire bodies remain in the research workspace.
