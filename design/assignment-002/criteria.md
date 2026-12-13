# Recall and Bridge compatibility review

Discussion draft against ProjectNyx `c89a193c1e30d0f483d3c7b3e7a2d708f0f47338`. No new authority or implementation. These are proposed checks on public or invented cases. No Bridge source, private corpus or model was accessed.

## What can be checked today

The [published Bridge feedback](../2026-10-15-bridge-feedback-for-nyx.md) §§1–6 predates joint ratification. ADRs 0036 and 0037 are accepted. The reviewed development branch has code and tests, with maintainer completion markers still pending. O3 supports exact and prefix **mention** searches and typed listings. It supplies neither a search over every candidate value nor a relevance ranking. Discovering an ID, recovering the associated history, displaying it and answering from it are distinct outcomes.

| Question | Neutral fixture and observation | Basis |
|---|---|---|
| Can the client recover an old record by name? | Record an early label for a component and its stated voltage. Add unrelated records. At a fixed publication, follow the typed ID to the complete candidate and its establishing event. Compare fields against the fixture before and after replay or rebuild. | ADRs 0023–0025, 0037 O1/O10 |
| Can pagination bury a matching record? | Put the target last in UTF-8 order among many equal-text hits on distinct subjects. Compare all pages with an independently enumerated fixture list, once per mention ID. Record its position, pages traversed and first-page presence separately. A later page may be correct. | ADR 0037 O2–O6 |
| Does the client preserve context under pressure? | Give two components the same label, one with two agreeing and one disagreeing claims. Include a mention-only subject. Check identity, separate candidates, shared source relationships and provenance through display. For ordinary claims under 3/4, check live and retained sets with ending events before and after replacement or expiry. | ADRs 0024, 0034 §7, 0035 §3, 0036 V2 |
| Can a client tell incompleteness from absence? | With a pending append, disclose the global tip and published prefix. After publication, restart an invalidated traversal. Distinguish a valid empty page from unknown scope, unavailable index and a missing named candidate. | ADRs 0031 §8(g), 0037 O4–O7 |
| Can repeated retrieval alter standing? | Read an unrelated item repeatedly. Compare Layer A, verification, evidence membership, candidate sets, lineage and progress before and after. None may change through retrieval. | ADR 0026, ADR 0037 O11 |

For a prospective importance or burial study, label the designated target in the fixture independently of Nyx. Vary insertion age, unrelated volume, near-identical labels and page boundary separately. Keep a matched baseline and compare target recovery, source completeness, distractor substitutions and work to first correct evidence. If a bounded display is supplied, record exactly which identities, conflicts and sources reach it. Preserve the distinction between a retained but unseen item and a missing item. A paraphrase or value-only cue outside the mention match contract is a separate open capability. No first-page guarantee, importance weight, cutoff or performance threshold follows.

## Proposed acceptance criteria

These are evaluation requirements for a future review. They supply no defaults.
Use fixtures with an independently written list of expected IDs, source spans,
polarity, relationships, recording cutoffs and known omissions. Publish the
query set and budgets before running each comparison.

### Epistemic recall

For every supported exact or prefix cue, enumerate at a fixed publication.
Require exact equality to the fixture's matching IDs and complete source paths
for every displayed assertion. Keep a claim, a report about a claim and an
inference distinguishable. Preserve disagreements and dependencies even when
the text agrees. Require zero substitutions of a corrected or expired value as
a current assertion. Replay at a prior cutoff must recover the earlier state.
Require an explicit partial-result signal on truncation, stale publication or
unavailable evidence before testing any answer generator. Score correct IDs,
complete sources, contradictions surfaced, false absence and unsupported
answers separately. Keep unsupported paraphrases in a separate stratum.

### Importance-based retention

A future proposal must define who can designate, challenge, expire and revoke
a designation, with scope, provenance and conflict handling. In an external
test manifest, mark an old, rarely read item and pair it with a frequently
read decoy of equal text. Reverse labels in a second run. Compare availability
and full provenance before and after load, restart, backup and replay.
Require unchanged Layer A, lineage and verification standing under designation,
read frequency and withdrawal. No label may resurrect expired evidence or
erase a correction. Specify how resources are bounded when all items qualify,
and how the client learns that a requested guarantee cannot be met. Any
priority guarantee, storage tier or use of durable labels requires authority.

### Burial resistance

Cross insertion age with 0, 8 and 32 unrelated labels, then add equal-label
collisions and vary page sizes around the target position. Include a matched
control with reversed order, a missing target and a tied recording cutoff.
Require equality to independent enumeration at every stable prefix, even
when the target sorts last. Require explicit restart on an invalidated
cursor. Report page number, time and work until the first correct evidence,
source coverage and competing claims lost at each byte budget. Compare simple
exact, full-text and recency controls under the same labels. Exhaustive access
and visibility in a limited context are separate tests. A first-page or
latency target needs an agreed population and threshold.

## Bridge compatibility questions

The public repository search for `nyx-bridge` under `axendo79` returned no
matching public repository. No private repository was queried. Integration
is unverified. A future separately authorized, source-only Bridge review
should pin an approved source snapshot, compare its call sites and data shapes
to the checklist, and run only invented deliveries against disposable stores.
Keep that review and any private findings outside this public tree. Before
any local acceptance, reconcile the exact Nyx and adapter commits, writer
configuration, receipts, backup inventory and read semantics with the
maintainer. Never designate a working store as part of that review.


The public feedback describes earlier adapter behavior.

1. **Delivery identity.** Can two equal messages with different public IDs remain distinct while exact retries preserve the original event IDs? Check public position, exact content digest and extractor identity separately from Nyx recording order and canonical payload commitments. A digest alone cannot establish speaker authority.
2. **Batch boundary.** Can an invalid operation prevent submission of its batch while keeping rejection distinct from empty extraction? A valid multi-event delivery can leave a committed prefix. Check retained requests and per-event retries. Choosing all live targets is adapter policy.
3. **Uncertain receipt.** Distinguish ingestion failure, uncertain receipt finalization and later presentation failure. Verify what the adapter can safely resume or must disclose. Nyx supplies no durable delivery journal or general batch transaction.
4. **Evidence display.** Compare the complete source and checkpoint relationships before and after compact rendering, including alias resolution, ending relations, rejected and empty deliveries. Public checkpoints and Layer A positions differ. A report establishes what a pinned artifact stated. Specialized report reads stay on 1/2.
5. **Isolation.** Review how adapter output, receipt and store paths are kept outside protected source and input trees. An explicit schema open and writer lock alone cannot establish this.
6. **Discovery and restart.** Check explicit schema-6 enrollment, named detail handles at the same prefix and recovery after restart. Compare O3 results against independent enumeration of a public fixture. Preserve the distinction between UTF-8 listing order and assertion chronology. No support for private indexing follows.

## Decisions still open

Who may designate importance, with what scope, duration and revocation? What counts as a relevant cue, and what evidence must remain visible under a budget? Which omissions require disclosure or abstention? What target population, cost budget and success thresholds would justify a quality claim? Durable usage recording, activation, ranking, coalescing, expiry by age, world-valid time and native delivery receipts each need their own applicable authority. See [GAPS](../../GAPS.md) under retention, usage recording and O3, plus ADRs 0024, 0026 and 0037 O12. None of these choices can be inferred from the feedback.
