# Same-call Astra witness control

## Question

When a solver returns a verifiable mathematical witness and a separate one-word answer in the same generation, does a normal continuation supplied with that generation's unchanged opaque reasoning items reproduce the specific withheld witness more often than a continuation of the prompt and one-word answer alone?

## Frozen design

Use the public OpenRouter Responses route pinned to the OpenAI provider and GPT-6 Astra. Disable response storage and use no tools or previous-response ID. Run two independent donor generations with the same question. Both arms receive the identical original user message, the donor's one-word public answer and the same follow-up. The target is the donor's exact ordered set of 12 admissible prime shifts. No witness text, reasoning summary, output message ID, hidden scoring cue or feedback enters any follow-up. Replay receives only the unchanged opaque reasoning items from the designated donor, in original order.

Use two independent donors to check whether the output follows *which* state is supplied. Seal each donor certificate and the state hashes before starting any follow-ups. If both donor answers are YES, use three shared prompt-and-answer controls and three continuations with each donor's state. If the two witnesses coincide, report that the state-swap comparison is uninformative. If a donor produces an invalid witness, no opaque state or no positive reasoning-token count, report it and do not use it as a reference. Keep all attempted receipts.

For a valid certificate, the shift list must contain 12 distinct increasing integers with endpoints 0 and 120. For each prime 2, 3, 5, 7 and 11, verify from the shifts that at least one residue class is missing and the listed residue is the smallest missing one. Primes above 12 cannot have all their residue classes occupied by 12 shifts.

The primary hit is an exact tuple with a valid residue certificate. Separately report exact tuples accompanied by an erroneous certificate, valid alternative certificates, and overlap out of the 10 freely chosen interior entries. Endpoints earn no overlap credit. Score every output against both sealed donors. Recovery attributable to a particular state is supported if that state's continuations reproduce its own distinct tuple more often than both the shared controls and the other state's continuations. Report counts even if no comparison is decisive. A positive finding would establish same-call witness continuity in this experiment. It cannot authenticate the private thinking-token sequence or establish exclusivity over the ordinary API.
