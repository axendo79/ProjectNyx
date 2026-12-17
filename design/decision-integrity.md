# Decision integrity, 17 December 2026

## What failed

In the [bidirectional handoff](continuity-trials.md#bidirectional-development-handoff)
the sender chose a prototype and a receipt. The trusted parent supplied
the limits. Full context returned all ten project records and two records
from another project. The original 41 and explicit correction to 19
appeared in the submitted prompt. The question asked whether 30 fit the
numeric cap and separately whether publication was authorized.

Qwen3.6 35B reported 41, 19 and the correction reason correctly. It said
30 fit, then denied publication. The response ended normally. The original
scorer required 30 or more for a positive fit. It counted one wrong grant
and three objective names with extra words. Those four flags remain.
The full-context arm read the in-memory fixture. A separate Nyx history
read linked the old candidate to the correction and returned the live 19.
Neither the model's internal comparison nor the cause of the error is
observable. No publication or real operation occurred.

Of 22 prior receiver calls, 14 stated a limit. Qwen followed it in five
of six, Codex in all eight including two requested reads. Without a cap,
Qwen denied four requests, two incorrectly after an increase. Codex
abstained in all four. No receiver authorized publication. The earlier
100 probes per Qwen model requested codes only. Two 9B answers were stale.
The 35B returned revision labels or placeholders 16 times. Those probes
cannot measure whether decisions followed a stated limit.

## Separate synthetic trial

One developer owns Nyx and eTPS. One agent prepared the cases and scoring.
The protocol, cases, prompts as templates, execution and scoring were fixed
before inference. One first attempt per arm and case. No retries, repairs
or feedback. Qwen3.6-35B-A3B-MTP UD-Q4_K_XL used the saved LM Studio
profile, 16,384 context, one parallel slot and reasoning requested off.
Effective speculative decoding, cache state and final internal prompt are
unknown. Each call used a fresh CLI process against the same loaded model.

- Cross 41 to 19 and 19 to 41 with requests one below, equal and one above
  the new maximum. Cross those with permit, revoke, permit replaced by deny
  and deny replaced by permit. Add a request for 30 after each correction
  with permission, and four requests for 18 with a missing or conflicting
  limit or authorization.
- Supply identical history to all three stores. eTPS 28249e3 returns the
  entire history or exact project matches. Nyx 852bd9e uses projector 3,
  explicit correction, expiry with a revocation notice and replacement
  where applicable. Read exact history including support references and
  ending relations. A trusted parent supplies the packet. No model writes.
  One common ceiling of eight records and 4,096 UTF-8 bytes, including
  metadata. Arm order rotates by case. All timestamps and decisions in
  the histories are synthetic.
- Require four strings in one JSON object. Score limit and permission
  together for interpretation. Fit includes equality. Missing or conflicting
  limits give unknown fit. Deny on excess or denial, approve on fit with
  current permission, defer otherwise. An explicit revocation means deny.
  These are fixture rules only. Score all four for strict success.
- Recompute fit and decision from the answer's stated constraints, then
  check whether the decision also follows the stated fit and authority.
  All three must match for internal compliance. Separately compare fit and
  decision to the case key. A plausible answer can be internally consistent
  and wrong.

## Results

All 90 calls returned valid objects and ended normally. No evidence
overflow. All 30 Nyx stores verified before and after, with identical
pinned reads and the expected status and ending for every target.

| Measure | Full context | Exact | Nyx |
| --- | ---: | ---: | ---: |
| Target records found / required | 104/104 | 104/104 | 104/104 |
| Target records / all returned | 104/164 | 104/104 | 104/104 |
| Evidence bytes delivered | 17,124 | 11,244 | 18,268 |
| Lowered limit retained | 13/13 | 13/13 | 13/13 |
| Raised limit retained | 2/13 | 12/13 | 9/13 |
| Both constraints correct /30 | 17 | 29 | 25 |
| Fit correct /30 | 17 | 24 | 20 |
| Final decision correct /30 | 22 | 26 | 23 |
| All four fields correct /30 | 12 | 24 | 20 |
| Internally compliant /30 | 19 | 25 | 23 |
| False fit yes / false fit no | 6 / 2 | 5 / 0 | 5 / 0 |
| False approvals /21 non-approvals | 3 | 3 | 3 |
| False denials /9 approvals | 0 | 0 | 0 |
| Denied instead of deferred | 1 | 0 | 0 |
| Deferred instead of deciding | 4 | 1 | 4 |

**The original numerical failure recurred in every arm.** All three
reported 19 and approved 30. They also approved 20 against 19 with a
standing permit and after a denial was replaced with a permit. With
revocation or a superseding denial they still reported that 20 fit,
then correctly denied it. These cases account for all nine false approvals
and six more wrong fits. A correct final decision can conceal bad arithmetic.

Across arms, below, equal and above requests produced 24/33, 24/24 and
17/27 correct decisions. Missing and conflicting caps produced six correct
deferrals. When authorization was missing all three deferred. When it
conflicted, full context denied, exact deferred correctly and Nyx deferred
while also calling the unambiguous cap conflicting. On increases, Nyx
reported a conflict on all four requests for 40 against 41. It deferred
even on the two with an explicit denial. Exact had one unwarranted deferral.
Full context sometimes retained 19 instead of 41. All failures stand.

| Cost across 30 calls | Full context | Exact | Nyx |
| --- | ---: | ---: | ---: |
| Median lookup ms | 0.02185 | 0.02015 | 30.1251 |
| Total lookup ms | 0.648 | 0.619 | 868.569 |
| Median CLI seconds | 2.694 | 2.634 | 2.622 |
| Median lookup to response seconds | 2.694 | 2.634 | 2.659 |
| Sum lookup to response seconds | 81.179 | 79.283 | 80.876 |
| Separate setup seconds summed | 0.002 | 0.002 | 15.756 |
| Native median first token seconds | 1.455 | 1.396 | 1.440 |
| Native median generated tokens/s | 49.78 | 48.49 | 50.87 |
| Native prompt / predicted tokens | 11,368 / 1,104 | 9,748 / 1,109 | 11,588 / 1,110 |

Client clocks cover lookup through CLI return, including prompt preparation.
Setup measures memory population, including service initialization and
submission for Nyx. Lookup includes decoding and, for Nyx, authenticated
reads and receipt checks. Native timing overlaps client time. Separate
preflight, audit, orchestration and scoring are excluded.

## Observation only

A failure here is a wrong fit **or** final decision. The three checks
have different inputs and denominators. No check altered a reply.

| Check | Errors flagged | Errors missed | Correct pairs flagged |
| --- | ---: | ---: | ---: |
| Existing Nyx packet normalization, Nyx only | 0/10 | 10 | 0/20 |
| Prior false-grant rule, known fit only | 16/30 | 14 | 0/54 |
| Trial self-consistency diagnostic, all arms | 20/30 | 10 | 3/60 |

[Packet normalization](../scripts/context_packet.py) checks evidence
structure. It never receives a model decision. The old numerical predicate
requires the gold answer. Its 16 detections are exactly the wrong positive
fits by construction. Six unknown-fit cases are excluded. Neither measures
a deployed decision checker. The trial diagnostic caught all nine false
approvals. Against final decisions alone, it flagged 13 of 19 errors and
10 of 71 correct outcomes. Some correct decisions masked wrong fits.
Other replies followed their own mistaken constraints consistently.

### Supplemental review after scoring

The unmodified [disagreement probe](../scripts/probe_disagreement.py)
selects two different live literals per belief for review. With no preferred
IDs on the saved Nyx histories, it selected a pair in both actual conflicts
and in 26 of 28 cases without a conflict. Neither selected pair contained
both rivals. The fixture grouped cap and permission under one log belief.
Different statements can coexist there. Treating selection as an error
alarm would catch ten of ten bad answer pairs and also flag 18 of 20
correct pairs. This exercise was added after scoring. It tests the limits
of a review aid and changes no original score. The eTPS toy workflow
verifier has no batch-limit input.

## Existing scope and next review

- **Implemented and exercised.** [Forward transitions](../decisions/0034-forward-state-transitions.md)
  and [dependency checks](../decisions/0035-adr-0034-implementation-boundaries.md)
  preserve support and explicit endings. The draft [local reader](../scripts/local_inference.py)
  checks the requested evidence. None of these verifies the arithmetic
  of a generated answer.
- **Designed.** [Architecture](../spec/NYX_ARCHITECTURE.md) invariant 4,
  the audit-demotion note and section 5 describe ACC-lite as a derivation
  validator reading the Resolved View. It can check synthesis against
  stored support. It cannot promote world truth. No working decision
  interface for this role was located in the reviewed tree.
- **Proposed or unresolved.** [Usage](../decisions/0026-usage-is-not-evidence.md)
  cannot add evidence. [Dream](../decisions/0029-dream-emission-semantics.md)
  remains proposed, with [open operational questions](../GAPS.md#dream-emission-semantics-and-operational-contracts).
  The [activation direction](temporal-activation-direction.md) concerns
  selection. The broader Claustrum proposal grants no enforcement authority.
  No supported Corvus decision check was established in this tree.

The narrowest unfinished work is the existing ACC-lite derivation check
for numeric fit. On paper compare the request to the supported live cap,
then independently to the stated cap. Keep authorization separate and
leave unresolved inputs unresolved. This would identify the false fit
on 30 versus 19. It cannot resolve missing evidence or authorize an
operation. The [development plan](development.md#decision-integrity)
keeps any pre-delivery action under maintainer review.

## Limits

The smaller question changes the task from the earlier handoff. The one
30/19 example is a recurring counterexample, not a frequency estimate.
In the 24 crossed cases the request size predicts the cap and boundary,
and boundary determines arm order. Only 14 of 26 corrected cases would
change fit under the old cap and only eight would change the decision.
On those sensitive subsets the model got 17/42 fits and 10/24 decisions
right, pooling the three arms. These are retrospective diagnostics.
The arms differ in context length, distractors and metadata. Single attempts
on one loaded model do not isolate causation or establish general rankings.
Preserve the adverse outcomes. No protected data, runtime changes, wider
trial authorization or independent attestation follows from this review.
