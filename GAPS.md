# Known gaps

Findings and their **open, deferred, or resolved** status, checked against the code.
Refusal behavior is stated per finding; a logged gap does not imply that every
affected path already fails before append.

This file is the register. Where a gap carries enough reasoning that it must not be
relitigated, it has an ADR in `decisions/` and this file points at it.

> **Before entity-merge work, read [ADR 0013](decisions/0013-cross-belief-identity-semantics.md),
> then [ADR 0014](decisions/0014-cross-belief-reducer-and-hash-lineage.md) as amended by
> [ADR 0015](decisions/0015-candidate-scoped-verification.md), with current stage limits in
> [ADR 0023](decisions/0023-stage-two-contract.md).**
> ADR 0014 supersedes the recorded blocker in [ADR 0008](decisions/0008-fold-signature-cannot-express-cross-belief-events.md).
> The reducer seam is implemented for stage two; merge/split handlers remain unimplemented.

---

## External files and agent evidence — experimental

[File staging](design/assignment-041/README.md) supports explicit
source selection and a separate comparison with authorized Nyx reads.
It cannot admit external mentions, propositions or classifications.
Support for other writer vocabularies needs a separate decision.
Freshness relative to the original filesystem remains unchecked.
Verifying the full captured history costs time and storage on rescans.
[Decoded field search](design/assignment-042/README.md) covers selected
formats. Roles and sessions come from untrusted text. Escaped fields
can require a whole encoded field as evidence. No general export
schema, message identity or browser rendering is inferred.
[Document extraction](design/assignment-043/README.md) cannot establish
visual or whole-document completeness. PDF support needs a pinned
optional reader on Linux. Untrusted third-party documents, production
isolation, OCR and hardware validation remain outside this experiment.
[Association hints](design/assignment-044/README.md) can confuse unrelated
projects sharing a label. They compare strings within selected files.
There is no automated conflict resolution or evidence admission.
Review output can be much larger than its source even with few excerpts.
[Catalog recovery](design/assignment-046/README.md) checks an explicit
receipt map and archive digest. Independent custody, source freshness,
host security and power-loss durability remain operator concerns.
[Bounded context](design/assignment-047/README.md) limits encoded
response size. The intermediate review can refuse before the requested
response is assembled. Its cost still grows with the selected files.
[Source comparisons](design/assignment-048/README.md) show repeated
decoding of selected documents. Simpler controls tied intake accuracy
on the development fixture. No claim of a general retrieval advantage
or a shared measurement standard follows.
[Explicit batches](design/assignment-049/README.md) reuse verified
bytes within one selection. Repeated matching and out-of-budget
extractions still cost time. The 512-file batch was slower here.

[Operations compatibility](design/assignment-050/README.md) is limited to
invented inputs with a trusted record class and same-process receipt
custody. Application prefix exchange, deletion mapping, external
measurement governance and rates have not been adopted.

[Offline checks](design/assignment-051/README.md) use a public fixture
and mocked profiles. A successful run says nothing about live inference,
actual hardware, disk quotas or deployment isolation.

[Validation history](design/assignment-052/README.md) requires external
digest custody and stable private directories. Host load and hardware
can differ even when runtime and workload fingerprints match.

[Offline kit](design/assignment-053/README.md) integrity depends on a
trusted launcher, verified commit and independently held packet hash.
Target device testing and real inference still require separate approval.

[Review accounting](design/assignment-054/README.md) avoids encoding
whole documents twice. Duplicate occurrences still need separate
mutable results. Batching remained slower on one 512-file input.

[Conversation exports](design/assignment-055/README.md) support two
explicit JSON layouts on small pinned files. The generic field reader
can still join project declarations across sessions within one file.
Neither view verifies speaker identity or establishes a true branch.

[Strict historical replay](design/assignment-056/README.md) removes a
repeated production pass. Independent verification accepted synthetic
position gaps refused by strict replay and by full discovery rebuild.
A projector 3 agent could claim completeness while omitting an event.

[Strict audit](design/assignment-057/README.md) now checks positions for
projector 4 with or without discovery. A gap leaves freshness unknown.
[Discovery audit](design/assignment-058/README.md) also refuses gaps on
enrolled or explicitly requested older discovery histories.

[Enrolled rebuild](design/assignment-059/README.md) now checks the full
position range before replacing older discovery indexes. Nonpositive
rows also caused silent omissions on unindexed recovery.
[Empty-prefix reads](design/assignment-061/README.md) now refuse them.
[Unindexed verification](design/assignment-062/README.md) now refuses
all 20 previously accepted malformed examples. Positive sparse older
layouts retain their original treatment outside discovery.
Negative publication positions can prevent a client response after
successful retrieval of the exact pair. Response semantics remain open.

[Prompt sizing](design/assignment-063/README.md) checks the adapter
body separately from parent and evidence bytes. Tokenizer limits and
real server acceptance still require authorized target trials.

[Persistent worker measurements](design/assignment-064/README.md)
show lower traced allocation on one history after the lifetime fix.
Resident memory did not fall in the same comparison. Sustained
saturation and target-device behavior remain unverified.

[Support review](design/assignment-065/README.md) preserves supplied
alternatives under an explicit budget. It depends on a trusted reader.
Three fabricated metadata substitutions could remain internally
consistent. Loss of support leaves falsity undetermined.

[Digest validation](design/assignment-066/README.md) used less CPU
on two medium input sequences. Whole-query CPU results were mixed.
Concentrated histories still pay for repeated full map reconstruction.

[JSON separator handling](design/assignment-067/README.md) now accepts
valid padding before commas in the field reader and its dependent
views. The 256 KiB whole-document field limit remains.

[Conversation ranges](design/assignment-068/README.md) read explicit
records within a 1 MiB capture. Complete results concern the selected
bodies only. Oversized individual conversations, compressed inputs and
exports beyond the capture bound still require separate handling.

[Live traces](design/assignment-069/README.md) removed repeated root
reads on a pinned publication. Singleton allocation rose slightly and
complete operation timings were mixed under concurrent Cloud load.

[Historical reference checks](design/assignment-070/README.md) visit
fewer containers in repeated histories. Small samples took more CPU.
Extremely deep derived data can still reach Python's recursion limit.

[Live discovery](design/assignment-060/README.md) now refuses a bad
first position or malformed cursor identity. An interior gap requires
explicit verification. A bounded query cannot certify a whole log.
Windows metadata comparison and ZIP fixture portability are tracked in
[the 044 review](design/assignment-044/README.md). A local Linux simulation
cannot establish availability on a particular Windows filesystem.

## Historical audit cost — open

[Assignment 012](design/assignment-012/README.md) bounds reuse of short
key routes within a replay, separate from stored-tree checks. This
reduces duplicate route hashing. Full maps are still reconstructed at
each relevant prefix. Long concentrated histories retain high CPU and
allocation costs. Some measured cases used more CPU or memory with
routing reuse. No cross-audit cache or selective verification is enabled.
[Assignment 045](design/assignment-045/README.md) releases temporary leaf
lists previously retained by a local recursive function until cyclic
collection. The measured reduction in traced allocations does not
establish sustained process memory use on target devices.

## Direct candidate reads — missing-reference diagnostic resolved

[Assignment 006](design/assignment-006/README.md) reduced repeated reads
within a single set. [Assignment 008](design/assignment-008/README.md)
routes a missing or JSON-null indexed candidate referenced by a belief
to the existing mismatch ValueError. Genuine named misses are unchanged.
[Assignment 013](design/assignment-013/README.md) checks exact canonical
content and candidate keys for the two forward projectors. Empty objects,
rekeyed members and type substitutions in one index now fail. A named
read cannot detect a missing global key without a surviving reference
or an unrelated alias elsewhere. Independent full verification remains
necessary. [First recall measurements](design/assignment-030/README.md)
show fewer node reads when discovery detail reuses its own snapshot
and decoded belief. Every candidate still requires an index check and
relation lookup. [Scoped discovery cleanup](design/assignment-032/README.md)
releases temporary nodes on return. It reduced traced allocation peaks
with mixed CPU costs. Separate calls, wide searches and historical verification
can still be expensive.

## Local service deployment — open, experimental

The [operator guide](examples/local/README.md) documents a local supervisor
for dedicated synthetic homes. Per-agent credentials and writer ownership
separate requests and stores. The host owner controls files, keys and the
listener. Loopback has no server authentication or transport encryption.
The [read-only parent](examples/local/AGENT.md) binds a fresh local
recall to approved identity and query fields. Its log prefix does not
authenticate a copied response or prove its completeness.
The [dependency review](design/assignment-022/README.md) can return
direct supporting and ending event attribution at one cutoff. It cannot
establish external source independence or completeness of caller edges.
A [client display](design/assignment-033/README.md) separates shared
events and ending links on selected review paths. Omitted paths and
unrecorded source relationships remain outside its evidence.
Sessions share their agent's permissions. Hardware capacity, hostile local
tenancy, remote transport, operational key custody and multi-store disaster
recovery remain unverified. No operational adoption is implied.

The [source package](examples/local/PACKAGE.md) provides an offline
checkout-free installation for synthetic trials. Separate code, state and
receipts. A lone archive cannot authenticate itself. Broken markers in
ancestor directories are refused. The operator still controls the paths,
bootstrap script, interpreter and pin. No package signing, automatic updates
or system installation are implemented.

The [portable recovery trial](examples/local/RECOVERY.md) covers a lost
source home for one synthetic agent. The expected pin must be held
independently. It cannot authenticate the supplier or determine the latest
copy. Host checks can identify unavailable and pending stores separately.
They cannot establish safe deployment, real device capacity or protected
backup custody. The [named backup check](design/assignment-024/README.md)
can detect partial home-relative archives independently of live health.
A [restore by digest](design/assignment-025/README.md) rechecks a saved
SHA-256 and uses the verified private copy even if the label changes.
The older home restore does not bind the operator's expected bytes.
The [receipt comparison](design/assignment-027/README.md) checks all
saved successful replies against one audited snapshot, including strict
payload spelling. An external record can still be incomplete or outdated.
A [staggered recovery trial](design/assignment-029/README.md) detected
two missing events despite two valid backups. Separate per-agent
backups do not establish a common cutoff. [Two pending corrections](design/assignment-038/README.md)
can be recovered separately. A complete receipt set can still omit
a request that never committed. A [request journal check](design/assignment-039/README.md)
compares supplied attempts across sessions in one audited snapshot.
The caller must retain the originals. The check cannot identify the
committing attempt or exclude later commits.
[Exactly repeated requests](design/assignment-040/README.md) can
share a lookup during a single comparison. Each attempt still uses
input and output space. Full audit and parsing costs remain.

[Paired loopback trials](design/assignment-010/README.md) confirmed
that a busy worker delays every other client. Two independent homes and
processes can reduce this waiting at the cost of another resident worker.
There is no guaranteed response time, scheduled fairness or cancellation.
The [receipt diagnostic](design/assignment-014/README.md) checks an exact
saved submission against one audited snapshot. No match at that tip can
exclude a later commit. A [limited reply](design/assignment-016/README.md)
can follow publication or a pending append. An interrupted batch index
can survive the limit, but does not settle the outcome. The [response size check](design/assignment-020/README.md)
reduces discarded buffers on oversized ordinary replies. It adds work
to successful calls and does not bound the cost of creating the result.

[Profile measurements](design/assignment-017/README.md) cover 512 and
2,048 events on spread synthetic histories. Both ceilings permit an exact
retry. Full verification and replay still have substantial allocation and
CPU costs. A ceiling on event count cannot establish device capacity.

The [historical agent view](design/assignment-034/README.md) reuses its
own reconstructed ending map. It still walks the selected event chain
and checks all relevant candidates. A later view requires fresh work.
[Historical batches](design/assignment-037/README.md) can share one
mention ordering within the batch. This reduced complete traversals.
Mixed workloads still paid for full replay and took more peak memory
during the batch in the measured sample.

Bounded messages and result packing leave historical audit work dependent
on store contents. A mixed read batch shares a verified snapshot. An
ordered write batch can stop after individual commits, including an append
whose publication is still pending. Keep exact requests and trusted receipts.
[Five service interruption points](design/assignment-031/README.md) exercise
this distinction across both forward projectors. [Recovery interruptions](design/assignment-035/README.md)
also preserve the complete old or new publication on verified copies.
Host loss and power failure still require separate tests.
See the [costs](design/assignment-004/evaluation.md) and
[release decisions](design/assignment-004/README.md).

## Agent evidence and client limits — open, experimental

The [Assignment 003 client](examples/AGENT_MEMORY.md) exercises isolated
synthetic stores with explicit projectors 3 and 4. Full verification precedes
each read or batch. Context limits do not bound verification, replay, result
enumeration or process memory. Exhaustive literal retrieval can recover a
record that never fits the displayed context. An external preference can
also displace another live candidate. See the [measurements](design/assignment-003/evaluation.md).

[Opt-in memory telemetry](design/assignment-011/README.md) exercises
the public flat response-field shape using mock replies. External field
values remain untrusted. Interoperability with a real consumer, model
usage, extraction expense and scoring remain unverified.

The [context comparison](design/assignment-007/README.md) preserves whole
groups when requested and verifies exact rendering against fresh evidence.
Whole groups can still bury an entire disagreement. The
[pair visibility study](design/assignment-015/README.md) separates
visible literal differences from designated observations. No method
displayed every row under the largest tested number of homonyms.
A [multi-page review](design/assignment-021/README.md) can recover
all rows across a restart when the parent can still obtain the complete
answer. It does not solve upstream truncation or an oversized individual
row. [Parent limit tests](design/assignment-036/README.md) show that
a known subject can isolate a homonym. A single belief can still exceed
the item budget, and a complete row can still overflow a prompt.
The [display measurements](design/assignment-026/README.md)
show less speculative encoding. Evidence enumeration and the full audit
remain necessary. Simple rows returned more complete results in 007. In 015 the column
displays returned more complete results on a different workload. No default ordering,
retention policy or evidence-independence rule follows from this result.

Candidate dependencies and withdrawal or weakening signals are supplied by
the caller for one request. The resulting paths flag possible support loss.
They do not establish falsity, propagate state changes, authorize retention
rules or provide durable importance. No model, device or private Bridge
integration has been verified. Operational trust, identity, write policy,
resource limits and any semantic changes remain separate
[maintainer decisions](design/assignment-003/README.md).

## Cross-belief reducer — seam implemented; merge/split handlers pending

### The legacy `fold` signature cannot express a cross-belief event — resolved for projector "1"
**→ [ADR 0008](decisions/0008-fold-signature-cannot-express-cross-belief-events.md)** ·
Recorded blocker resolved by [ADR 0014](decisions/0014-cross-belief-reducer-and-hash-lineage.md)
(accepted 2026-09-08); stage-two seam implemented · `src/nyx/reducer.py`, `src/nyx/projection.py`

Projector "0" retains `fold(prior_view, envelope, payload, as_of) -> dict` and its
single-belief lineage. For projector "1", `project` dispatches to the snapshot
reducer in `src/nyx/reducer.py`, which returns one complete event delta. Mention
events need no belief, and one observation can affect multiple beliefs. The
public `project` return shape remains a belief mapping.

The superseding reducer and lineage contract is [ADR 0014](decisions/0014-cross-belief-reducer-and-hash-lineage.md).
Its stage-two seam, structured lineage, derived progress, atomic publication,
and recovery ship in `src/nyx/reducer.py` and `src/nyx/storage.py`, with coverage in
`tests/test_reducer_boundary.py`. Version "0" remains isolated.

ADR 0008 retains the historical finding and warning against ad hoc workarounds.
The former differing-state merge refusal is superseded by
[ADR 0015](decisions/0015-candidate-scoped-verification.md).
For the current unimplemented merge/split stage, see [ADR 0023](decisions/0023-stage-two-contract.md).

Proposed stage-three draft: [ADR 0027](decisions/0027-stage-three-authority-and-acceptance.md).

---

## Correctness gaps

### Live stage-two publication cutoff — RV1, resolved
**RESOLVED (2026-10-03):** `skeleton._record_stage_two` samples live evaluation
time after append using `_live_as_of`, including a tip clamped ahead of the clock
under [ADR 0030](decisions/0030-sole-writer-and-positional-fields.md).
It publishes the committed prefix before returning mention or belief results.
`ingestion.submit` preserves its caller's explicit recording-time cutoff under
[ADR 0010 §3b](decisions/0010-projection-parameters.md#3b-fold-takes-an-explicit-evaluation-time).
`tests/test_live_stage_two_publication.py` covers advancing real writer clocks,
tolerated clamping, both stage-two projectors, and complete returned-result
equality with replay at the publication time. Historical cutoffs remain intact.

### Redaction breaks the write path and replay
`src/nyx/storage.py` · Invariant 14 · unbuilt, **will fail loudly if reached**

Redaction and crypto-shredding are not implemented. Stored redacted rows explicitly
raise `NotImplementedError` through `integrity.decode_payload`; missing rows or
unmarked NULL content raise `IntegrityError`. Replay still cannot reconstruct a
redacted history. The specified typed REDACTED sentinel does not exist yet.
Integrity validation closes silent payload loss, not the redaction semantics gap.

Proposed redaction draft: [ADR 0028](decisions/0028-redaction-and-crypto-shredding.md).

### Read/replay integrity and append parity — resolved
**RESOLVED:** `src/nyx/integrity.py`, `storage.py`, `projection.py`, `reducer.py`,
`committed.py`, and `skeleton.py`; regression coverage in `tests/test_event_integrity.py`.
All versions verify payload content against the envelope's payload hash, stored
envelope hashes, predecessor associations, and existing envelope schema/taxonomy.
Full log reads and rebuilds refuse missing payload rows instead of dropping events
through an inner join. Pending publication checks the applied anchor and each
event it reads, without scanning the entire already-published prefix.

Legacy append now rejects invalid hashes/links and conflicting reused IDs or keys.
Low-level exact-pair append accepts only identical retained event/payload retries.
ADR 0030's ordinary writer compares retained semantic contents and returns the
original committed pair; the raw legacy wrapper retains the original event ID.
No hash formula or accepted event semantics changed.

### Report-detail candidate-load error classification — resolved
**Resolved P3:** Under [ADR 0031 section 8(g)](decisions/0031-source-report-claims.md#g-named-reader-adapter-inputs-and-exact-return-shape),
the initial named candidate read in `src/nyx/reports.py` now raises
`IntegrityError` for malformed projector-1 JSON and missing projector-2
candidate-map nodes. The four original synthetic cases failed before the
change under both transaction owners. [Reader regressions](tests/test_report_reader_errors.py)
check exact causes, identity of existing integrity errors, caller savepoints,
missing IDs, invalid requests and unchanged event and payload rows.
The adapter still accepts only projectors "1" and "2".

### Report reader null handling and transaction ownership — resolved

**Resolved in the follow-up to P3.** Under [ADR 0031 §8(g)](decisions/0031-source-report-claims.md#g-named-reader-adapter-inputs-and-exact-return-shape),
a present candidate slot containing JSON null has inconsistent provenance.
The adapter raises `IntegrityError` for this case and reserves `KeyError`
for a missing ID. With `autocommit=True`, a new call sees advancing publication
after an adapter-owned read. Caller transactions retain their pinned snapshot
until the caller ends it. [Synthetic regressions](tests/test_report_reader_errors.py)
exercise both projectors on read-only connections.

### SQLite read snapshot ownership — resolved for reviewed helpers

Assignment 002 found the same autocommit snapshot leak in store metadata,
publication status, retained event lookup, pending-log reads, legacy belief
status and report completion. These paths now use the existing read transaction
helper. [Tests](tests/test_read_ownership.py) cover advancement, failure and
caller savepoints without changing the underlying checks or return shapes.

### Typed identity freshness and `is_stale` — resolved for stage two
**RESOLVED:** `storage.read_identity_status` and its typed wrappers disclose
record presence, applied progress, and append freshness for versions "1"/"2".
Existing typed record readers warn on stale results, including unpublished `None`.
Unknown-subject absence conservatively uses the log tip. `projection.is_stale`
uses positions under ADR 0014. Legacy raw belief reads retain their original shape;
these fixes do not add a general retrieval subsystem.

### Version-2 snapshot read parity — resolved
**RESOLVED:** `committed.Snapshot.events()` returns the canonical event list and
`current_belief()` returns the complete belief, matching version "1". Internal
`current_header()` preserves indexed incremental writes. Both public contracts and
detachment are tested in `tests/test_event_integrity.py`; existing incremental-write
guards remain in `tests/test_incremental_commitment.py`.

### `project()` event dispatch — resolved for supported stages
`src/nyx/projection.py` · **RESOLVED**

Version "0" rejects unsupported event types before requiring `payload["belief_id"]`.
Version "1" dispatches to the complete snapshot reducer and supports mention
events and explicitly scoped observations. Unsupported event types still refuse;
their implementation limits are governed by [ADR 0023](decisions/0023-stage-two-contract.md).

### `as_of` / `projector_version` — resolved
**RESOLVED ([ADR 0010](decisions/0010-projection-parameters.md), commit `101007b`):** `project()` now
bounds `recorded_at` inclusively and selects a versioned fold from a registry;
unsupported versions raise. `fold()` receives an explicit evaluation time for
`projected_as_of`, and `updated_at` comes from the last included event's `recorded_at`.
Regression tests compare complete serialized views across incremental fold and replay at a shared evaluation time, and cover a single-belief live write. They do not establish whole-view equality for live materialized beliefs updated at different times; ADR 0012 defines and implements a separate explicit whole-view evaluation operation, described below.

---

### Whole-view equality across live materialized beliefs and replay
**RESOLVED ([ADR 0012](decisions/0012-whole-view-equality.md)):**
`storage.evaluate_whole_view(conn, as_of, projector_version="0")` reconstructs
from the log at an explicit shared evaluation time and selected projector version.
It leaves raw materialized rows and Layer A unchanged. Ordinary `read_belief()`
continues to read materialized state without replay.

All seven ADR acceptance cases are covered in `tests/test_whole_view_equality.py`,
including complete-field comparisons, historical cutoffs, and a controlled
time-dependent projector. Different timestamps on raw live materialized rows
remain expected; those rows are not automatically a shared-time snapshot.
ADR 0008's event-shape blocker is resolved by ADR 0014 and the stage-two seam is
implemented. The superseding verification boundary is in
[ADR 0015](decisions/0015-candidate-scoped-verification.md); remaining stage limits
are in [ADR 0023](decisions/0023-stage-two-contract.md).

---

## Schema / operational gaps

### Stage-two projector defaults — E2, resolved by ADR 0032
**Resolved:** [ADR 0032](decisions/0032-explicit-stage-two-projector-selection.md)
requires explicit stage-two projector selection and narrowly amends ADR 0025
section 1. Omission refuses before work; existing callers explicitly retain
their previous selection. An AST guard covers all Python under src/ and scripts/,
including private helpers, constant defaults, generated dataclass parameters
and future functions. Enumerated aliases are checked for existence and their
required/default-"0" contracts; parser options are matched exactly. Unrelated
parameter names are outside the guard; review checks for hidden selectors.
The explicit legacy default-"0" allowlist remains unchanged. This closes accidental selection,
not projector "1"'s measured whole-store ingestion cost.

### Writer concurrency and positional retries — E3/O1, resolved by ADR 0030
**Resolved:** [ADR 0030](decisions/0030-sole-writer-and-positional-fields.md)
separates retained semantic requests from writer-assigned positions. The writer
holds an OS-level lock beside the store; a second writer refuses, while read-only
opens neither acquire nor create the lockfile. Both clock checks run under the
append lock with a 120-second named constant, inclusive tolerance and clamping
without an increment. Refusal is typed and synchronous; recovery rechecks the
persisted tip automatically, without a latch. Committed retries compare every
caller-owned field, including all source.config, and return the original pair.
`tests/test_sole_writer.py` covers injected clocks/thresholds, field classification,
semantic conflicts, read-only access, restart, publication failure and lock release
after killing the owning subprocess. The kernel has no transport or
historical-import override. Assignment 004 demonstrates application-level
submission and recovery only for its own isolated synthetic homes.

### External source-report scope — O2, slice 1 resolved
**Resolved for ADR 0031 slice 1:** the accepted
[source-report contract](decisions/0031-source-report-claims.md) now ships a
startup-frozen vocabulary/public-input policy, writer-owned admission across
controlled producer routes, exact literal ADR extraction, durable import requests,
named report-detail reads and tested SQLite backup/restore. Every report retains
its closed vocabulary declaration and exact artifact/revision/source spans.
Observed-origin verification concerns what the artifact stated, never the
embedded proposition as world truth. Replay does not consult current policy;
property IDs remain exact opaque strings under ADR 0023. Coverage is in
[tests/test_report_acceptance.py](tests/test_report_acceptance.py) and the
ADR 0031 row of [README's decision-to-code map](README.md#decision-to-code-map).
Privileged database insertion and faithful acquisition/extraction remain outside
the writer's enforceable policy boundary, with separate tests documenting it.
**Open / deferred:** option (b)'s separate origin/state/projector contract,
slice-1b Git-report vocabulary/ingestion/capture, listing/indexing and protected
storage under proposed ADRs 0027/0028. Slice 1 supplies none of those decisions.

### Report backup and restore input consistency — resolved for reviewed cases

Under [ADR 0031](decisions/0031-source-report-claims.md), a managed
backup must preserve requests and release material with its store. Assignment
002 reproduced backup into its own request tree, late failure on a missing
empty request directory, reuse of occupied SQLite companion paths, malformed
digest handling and re-reading source files after validating a separate copy.
[Regression cases](tests/test_report_copy_integrity.py) check early refusal
and use of the checked image. A dangling link at either output name also
counts as occupied before resolution. Restore still requires a trusted quiescent
bundle and a fresh destination. Filesystem failure during output can leave
partial files. No atomic multi-file install or private protection is claimed.

<a id="listing-and-search-surface--o3-unbuilt"></a>

### Listing and search surface — O3, development review

**In review.** [Public discovery](src/nyx/discovery.py) and
[explicit publication](src/nyx/discovery_index.py) implement literal mention
queries and typed listings on the development branch. Independent Cloud
checks covered live and replay ordering, publication, audit and restore.
[Review regressions](tests/test_discovery_review.py) cover access paths,
genesis, stale publications and retained history. An index can omit rows
without an observable error on a filtered page. Use exhaustive verification
to check completeness. The [acceptance package](design/assignment-001.md)
records scope and copy inventory. The maintainer accepted candidate
`c89a193`. The separate completion marker remains pending.

Accepted [ADR 0037](decisions/0037-o3-mention-discovery.md) records a public
mention-discovery contract, with the shared version boundary in Accepted
[ADR 0036](decisions/0036-strict-payload-keys.md#shared-version-boundary).
The [O3 worksheet](design/2026-10-14-o3-listing-search-worksheet.md) and
[O3 design record](design/2026-10-14-adr-draft-o3-discovery.md) retain the
design and drafting history. Both were ratified jointly on 2026-10-22;
Assignment 001 separately authorized work in the
[25-slice plan](design/2026-10-14-adr-0036-0037-implementation-plan.md).

### Recall and context assembly — experimental client only

The [memory lab](examples/README.md) demonstrates session continuity for
invented fixtures. In [bounded tests](design/assignment-002/evaluation.md),
literal lookup preserved distinct identities. Unrelated labels, tokenization
and output limits affected work or which evidence reached the display.
A truncated display cannot prove absence, agreement or expiry.
The [criteria](design/assignment-002/criteria.md) separate recall,
importance-based retention and burial resistance. No ranking, recording of
usage, importance signal, garbage collection or Bridge integration is selected.

### Whole-store growth — O4, measurement available; retention deferred
**Measured concern / deferred retention:** the
[review, O4](design/2026-09-22-review-and-next-steps.md) supplies reviewer evidence
of 21,381 retained nodes, about 6.8 MB node content and a 12 MB database at
600 events. Those are supplied measurements, not a universal bytes-per-event
bound. The [whole-store probe](scripts/probe_store_scaling.py) measures ingestion,
verification, retained-node content and checkpointed database bytes separately
with one mention and five observations per subject. Its normal scales are
300/600/1200/2400 events; projector "1" can be capped or skipped. Full runs are
manual; only tiny smoke coverage is in pytest. ADR 0025 still retains historical
nodes. No garbage collection, growth threshold or retention policy is selected.
The [Step 0 measurements](design/2026-09-22-store-scaling.json), made on
Python 3.14.2 / Windows 11, retain 17,538 nodes at 600 events and 86,559 at 2,400;
the latter store is 48,660,480 bytes (20,275.20 bytes/event). These fixed fixture
IDs differ from the review's, so node counts are not asserted to match it.
The verifier's repeated publication-prefix copy is fixed and deterministically
tested, but total version-2 verification still scales superlinearly in this run
(14.84/48.10 seconds at 1,200/2,400 events). Those timings predate the verifier changes below;
the copy-count regression is not a claim of linear end-to-end verification.

**RV5 uniqueness scan resolved (2026-10-03):** independent replay maintains a
subject/property-to-belief index as beliefs are created, preserving the existing
duplicate-container and changed-association refusals under
[ADR 0022](decisions/0022-belief-container-uniqueness.md) and
[ADR 0023](decisions/0023-stage-two-contract.md). For 16/32 distinct pairs,
`tests/test_verify_store.py` counts 16/32 pair operations for both stage-two
projectors, replacing 120/496 comparisons. Malformed unhashable properties retain
the prior comparison path. This removes this quadratic scan, not all verifier
scaling costs; retained-node validation and lineage reconstruction remain.

**RV4 legacy publication loads resolved (2026-10-03):** projector "0" validates
publication progress in the existing transaction and reads only the target
belief consumed by its frozen one-belief fold. Ordinary submissions at 16/32
distinct beliefs now call `read_belief` 32/64 times instead of 392/1,552.
`tests/test_legacy_publication_scaling.py` compares complete SQL dumps, event
deltas and publication order against the former full-snapshot algorithm, for
individual and batch publication including corrections. Faults in belief or
progress writes roll back completely; retries agree with full replay. Unproven
progress still refuses. The legacy fold, serialization, hashes, cutoffs and
transaction boundaries remain under ADRs 0010, 0014 and 0032; golden fixtures
are unchanged. Other loading paths and stage-two publication are unchanged.

**Verifier routing repeat resolved (2026-10-03):** a 2,400-event cProfile run
spent 39.29 of 59.56 profiled seconds in 11,385,321 `merkle.route` calls, within
53.97 seconds of retained-tree membership validation. Routing bits depend only
on the exact immutable string key under
[ADR 0025](decisions/0025-incremental-result-commitment.md); the verifier now
caches them within each `Trees` audit. Every node, branch, root and lineage
check still runs. Deterministic retained-tree tests count 16/32 hashes at 16/32
keys instead of 263/1,058, and compare complete audit reports and reconstructed
maps against uncached routing. A fresh-store projector-2 probe at 600/1,200/2,400
events measured verification at 1.95/6.25/21.74 seconds before this cache and
2.18/6.12/17.89 seconds after it. These single-run timings vary with machine load;
they do not establish linear end-to-end work. Historical subtree enumeration,
branch membership checks and map copies still grow with retained content. No
retention policy, weaker check or new semantic rule is introduced.

**Verifier descendant predicate repeat resolved (2026-10-03):** retained-tree
audits cache routing extrema for each immutable node. ADR 0025 section 2's
prefix/side constraint is a contiguous interval, so testing both extrema is
equivalent to testing every descendant. Node visits, duplicate-key checks,
branch acceptance checks and independent root reconstruction remain in place.
At 64/128 keys, prefix-predicate operations fell from 4,223/16,713 to 1,264/3,020
for 316/755 retained branches: four operations per branch. Complete reports and
reconstructed maps match exhaustive routing for valid content and rehashed
retained branches with wrong prefix, wrong side or duplicate children. This
removes repeated predicate evaluation, not subtree map copies or retention.

**Verifier digest-syntax repeat resolved (2026-10-03):** within one immutable
node audit, digest syntax is validated once per distinct string, while each
invalid reference still reports its own existing failure. For 16/32 keys the
count fell from 212/540 to 76/179, including repeated malformed-child references.
Complete reports/maps match uncached validation. Non-string digests still
refuse; this cache changes no ADR 0025 hash, node, routing or root check.

**Verifier node-encoding repeat resolved (2026-10-03):** each retained node is
canonicalized once and the same canonical bytes supply both its SHA-256 and
raw-encoding comparison under ADR 0025 section 2. At 16/32 nodes serialization
calls fell from 32/64 to 16/32. Independent hash corruption and noncanonical
encoding still fail the named Merkle check. Complete stored content continues
to be decoded and authenticated; no stored digest replaces recomputation.

The Queue 2 projector-2 probe at 1,200/2,400/4,800 events measured verification
at 3.06/13.77/27.90 seconds before these three repeats were removed and
1.75/4.02/10.61 seconds after. Both runs used Python 3.14.2 / Windows 11
(`Windows-11-10.0.26200-SP0`). Before measured revision
`70ab04aaa57b5b69d158fc52db418a4b4907a55f`; after measured an uncommitted
working tree at HEAD `9d08ceb4eca60d41f574dbb6fd04f47d72c4ad12`, with the final
verifier change subsequently committed as
`cc16173f2d7ebc4fb444b7ae0c2a3445b7f8600c`. Exact commands from the repository
root were `.venv\Scripts\python -B scripts/probe_store_scaling.py --skip-projector-1 --sizes 1200 2400 4800 --json scratch/sol-c-scaling-before.json`
and `.venv\Scripts\python -B scripts/probe_store_scaling.py --skip-projector-1 --sizes 1200 2400 4800 --json scratch/sol-c-scaling-after.json`.
The unchanged raw results are retained as
[before](design/2026-10-03-verifier-scaling-before.json) and
[after](design/2026-10-03-verifier-scaling-after.json).
Retained node counts (39,181/86,559/188,969),
content bytes and checkpointed file bytes matched at every size; all stores
verified. Before cProfile at 4,800 events spent 30.45 seconds in descendant
predicates, 6.75 in digest syntax and 5.19 in canonical JSON (nested cumulative
costs, 69.10 seconds total), via
`.venv\Scripts\python -B scratch/sol-c-profile-verifier.py`, which profiled
verification only using the same sizes and projector selection. That process
loaded the before revision once, before source edits. Single-run timings are
machine/load dependent.
Subtree map copies and intersections remain; this is not a claim of linear
end-to-end auditing or a new retention policy.

**Projector-2 ingestion profile (2026-10-03):** the same 1,200/2,400/4,800-event
probe measured ordinary ingestion at 10.39/26.67/53.17 seconds (a second run:
12.06/23.54/53.73). Both runs used Python 3.14.2 / Windows 11
(`Windows-11-10.0.26200-SP0`): the first measured revision
`70ab04aaa57b5b69d158fc52db418a4b4907a55f`; the second measured an uncommitted
working tree at HEAD `9d08ceb4eca60d41f574dbb6fd04f47d72c4ad12`, whose verifier
code was subsequently committed as
`cc16173f2d7ebc4fb444b7ae0c2a3445b7f8600c` (ingestion code was unchanged).
Exact commands from the repository root were
`.venv\Scripts\python -B scripts/probe_store_scaling.py --skip-projector-1 --sizes 1200 2400 4800 --json scratch/sol-c-scaling-before.json`
and `.venv\Scripts\python -B scripts/probe_store_scaling.py --skip-projector-1 --sizes 1200 2400 4800 --json scratch/sol-c-scaling-after.json`;
raw results are retained as
[first run](design/2026-10-03-verifier-scaling-before.json) and
[second run](design/2026-10-03-verifier-scaling-after.json).
The isolated profile measured committed revision
`cc16173f2d7ebc4fb444b7ae0c2a3445b7f8600c` on the same Python/OS, using
`.venv\Scripts\python -B scratch/sol-c-profile-ingestion.py`. That wrapper
invoked `probe_store_scaling.main` with
`--skip-projector-1 --sizes 1200 2400 4800 --json D:\ProjectNyx\scratch\sol-c-ingestion-profile.json`
and profiled only production `prepare_mention`, `prepare_observation` and
`submit` call trees for ingestion, separately profiling verification. The raw
[ingestion profile costs](design/2026-10-03-ingestion-profile.json) retain the
selected operation counts and timings extracted from those cProfile results.
Isolated production preparation/submission cProfile call
trees took 17.15/39.98/84.73 seconds; node decodes counted
146,498/328,510/727,396, while transaction exits stayed at four per event.
At 4,800 events, indexed node loads took 37.20 profiled seconds, including
32.62 in decoding; transaction exits took 23.51 (nested costs). No mechanical
quadratic was established. Indexed changed-path work, authenticated loads and
retained-node publication are consistent with ADR 0025 sections 5/7, including
actual-height and database-index costs. Ingestion, publication boundaries,
retention, roots and bytes are unchanged; no policy or replacement algorithm
is inferred from these single-workload measurements.

<a id="deep-history-verification-and-projector-3-append-scaling--measured-no-fix-authorized"></a>

### Deep-history verification and projector-3 append scaling — full rebuild improved, scaling open

Assignment 002 authorizes performance work within existing contracts.
Under [ADR 0025 §2](decisions/0025-incremental-result-commitment.md#2-canonical-authenticated-map),
the verifier reconstructs each complete map by splitting sorted routes at
the first differing bit. Insertion and proof verification compute the key
route once per operation. [Regression cases](tests/test_full_map_audit.py)
compare complete roots, reports and operation counts. The two questions
below remain open. No incremental replay cache or reverse index was added.
The [retained branch change](design/assignment-019/README.md) shares
validated child references during stored-node checks. It still enumerates
requested maps and independently rebuilds every distinct declared root.
The [reference scan](design/assignment-023/README.md) avoids descending
into ordinary scalars. Full reconstruction still dominates the measured
128-event concentrated case. No general time bound follows.
The [encoding trial](design/assignment-028/README.md) measured
serialization separately from hashing and found exception differences
with encoder reuse. The common canonical serializer remains unchanged.

**Non-authoritative supplied measurements:** the Dot's 2026-10-08 stress audit
(source report STRESS_AUDIT_2026-10-08.md, Nyx baseline 73a9c00,
cloud Linux / Python 3.14.8) reported:

- Whole-store verify: 1.6 s at 1,000 events spread across many beliefs vs
  176 s at 1,000 and 757 s at 2,000 events concentrated on one belief
  (roughly quadratic).
- In the 1,000-event profile, ~93% of verify time is in `merkle.rebuild` (5,001 calls). Those calls include both per-collection replay rebuilds and retained-root validation (scripts/verify_store.py lines 249–257 and 467–475); they are not one call per event.
- Projector-3 append median: 41 ms at 1k events. A requested 10,000-event run completed only 2,518 events before timing out; the 97.59 ms median covers those completed events and is not a measurement at 10k depth.
- Full-belief reads: 1.9 s at 10k depth.
- Projector-2 appends (~5 ms) and named reads (~0.3 ms) stayed flat.
- The 10k steady verify hit a 4 GB virtual-address cap, which overstates
  resident memory, so that result is unresolved, not a finding.
- 100k/500k runs did not complete.

**Open questions:**

- Does an incrementally maintained tree inside the verifier's own replay
  preserve verifier independence?
- Does [ADR 0035's R9 predicate](decisions/0035-adr-0034-implementation-boundaries.md#2-dependency-check-for-transitions-adr-0034-r9)
  require a full scan or permit an index?

These supplied measurements authorize no fix; neither question is answered here.

### Corpus restriction — R4, policy in force; erasure unbuilt
**Public-corpus policy:** public corpus only until the erasure requirements
(Gate 3 of proposed ADR 0027 together with proposed ADR 0028 9 and 11) are
accepted, implemented and passed. This is the maintainer's
[2026-09-22 ruling](design/2026-09-22-review-and-next-steps.md#rulings-2026-09-22),
not a claim that those Proposed ADRs are ratified or their gates passed.
ADR 0002's plaintext storage remains in force. The restriction does not provide
encryption, deletion, private-data migration or a source-classification checker.
ADR 0031 slice 1 enforces reviewed public repository/full-commit/literal-prefix
inputs at startup and report admission; it does not implement those erasure gates.

### Rename identity — scoped subjects retained
**Implemented for literal ADR reports:** under ADR 0019's scoped bootstrap and
ADR 0023's stage limits, a renamed file remains a separate subject. Git's
rename/similarity result is only a report-scoped claim; it supplies no accepted
identity association or merge authority. ADR numbers are metadata/searchable
text, never identity. The [review's rename ruling](design/2026-09-22-review-and-next-steps.md#rulings-2026-09-22)
requires the `902467a` R092 rename from `0009-projection-parameters.md` to
`0010-projection-parameters.md`. The checked-in exact before/after/later-Python
blobs and frozen Git transcript are exercised by
[tests/test_report_rename.py](tests/test_report_rename.py), without Git access in
routine fixture tests. The importer reuses retained associations only for the
same repo-path scope; new paths bootstrap separate subjects and retain old
candidates. **Open / deferred:** Git-report ingestion/capture is slice 1b;
rename/similarity supplies no identity merge or association authority.

### Standalone replay verifier — resolved for shipped contracts

[scripts/verify_store.py](scripts/verify_store.py), covered by
[tests/test_verify_store.py](tests/test_verify_store.py), independently checks
envelope/payload commitments, genesis and predecessor links, recording-time
monotonicity and materialized event coverage. It reconstructs legacy and
stage-two contents from the log without normal read/projector validation.
For projectors "2" and "3", it rebuilds roots from leaves and checks retained headers
against independently reconstructed lineage under
[ADR 0025](decisions/0025-incremental-result-commitment.md). Projector "3" independently
reconstructs ordinary transitions and checks the complete relation inventory
against candidate live status, superseding events, ending event and log position
under [ADR 0034](decisions/0034-forward-state-transitions.md).
[tests/test_forward_verifier.py](tests/test_forward_verifier.py) covers deleted or
altered relations and self-consistently rehashed live-status mutations, independence
from production reducers, every-prefix parity and actual process-death recovery.
Full-log accounting reports events beyond validated stored publication progress
as pending without failing verification. Missing applied events and projected
references absent from the log fail coverage; unknown progress is not inferred
from timestamps or hashes. Evaluation-only time and unavailable
version-specific checks remain explicitly unchecked. This does not implement
redaction, merge/split or other deferred semantics. Architecture section 13's
unbuilt-verifier wording predates this implementation; the protected spec has
not been edited in this pass.

**RV3 idempotency commitment omission resolved (2026-10-03):** the verifier
independently assembles the V0 §1 / ADR 0003 formula from source actor ID,
occurred_at, unit separators and canonical payload bytes, using its existing
hashing primitives. The named `idempotency_key` check rejects a zeroed key even
when envelope and projection hashes have been recomputed consistently. Unavailable
payload content is explicitly unchecked for this formula. `tests/test_verify_store.py`
covers the corrupted fixture, clean stores for all projectors and independence
from the production idempotency helper; legacy numeric-history fixtures retain
their accepted TEXT-affinity verification behavior.

### Queue 6 mutation campaign: verifier scope and remaining escapes

**Recorded 2026-10-04; non-authoritative findings.** The bounded regressions in
[tests/test_mutation_campaign.py](tests/test_mutation_campaign.py) and the
reproducible [mutation generator](scripts/mutation_campaign.py) exercise all event
columns, payload rows, publications, checkpoints, Merkle content/hashes and append
freshness indexes using byte flips, row swaps, deletion, duplication and
self-consistent rehashes. Disposable copies alone have SQL constraints removed.

**Resolved checks:** append-side index reconstruction follows
[ADR 0014 §8](decisions/0014-cross-belief-reducer-and-hash-lineage.md#8-append-freshness-and-derived-progress)
and [ADR 0025 §1](decisions/0025-incremental-result-commitment.md#1-version-and-semantic-scope),
including pending events and both compatible stage-two indexes. Duplicate physical
map members/checkpoints no longer disappear into dictionary or first-row reads.
Typed link columns must agree with constitutive/no-confidence content under
[ADR 0021](decisions/0021-bootstrap-link-treatment.md). The verifier independently
checks the shipped envelope version and unique event/retry identities; an
unsupported, consistently rehashed version can no longer pass while production
log reads refuse it. Projector outputs and historical legacy admission are unchanged.

**Nine remaining mutation instances, four scope findings; no repair authorized:**

- `payloads.canonical_entity_id` can change from NULL to `"x"` in all three
  projectors without detection. This reserved key-binding metadata is outside
  the envelope/payload-content commitments; a binding, independent commitment or
  verifier policy for that metadata remains undecided. No key binding is inferred.
- Deleting or relabeling the legacy `derived_progress` row yields explicit
  unknown freshness, rather than a failed verifier exit. Existing legacy stores
  without checkpoints are already supported as unknown; distinguishing loss
  from an originally absent checkpoint requires an independently recorded basis.
  No checkpoint is reconstructed or guessed.
- Changing or swapping legacy `resolved_beliefs.projected_as_of` passes the
  standalone verifier. It explicitly excludes evaluation-only timestamps and
  has no requested shared evaluation time. [ADR 0012](decisions/0012-whole-view-equality.md)
  requires complete equality at a specified T, including that field; the replay
  campaign establishes it separately. Verification of a stored evaluation-time
  claim needs a defined input/basis, rather than a guessed T.
- Changing or swapping `entity_event_index.updated_at` passes. This is the
  uncommitted operational clock diagnostic, not an event-derived timestamp;
  Layer A cannot reconstruct its original value. Diagnostic authentication or
  an independently trusted copy requires a separate decision.

Minimal reproductions: `build(path, version, 17, 6)` then
`mutate(path, version, case)` and `classify(path, version, case)` from
`scripts/mutation_campaign.py`. The exact cases are
`payloads/canonical_entity_id/flip` (versions 0/1/2),
`derived_progress/projector_version/delete` and `/flip` (0),
`resolved_beliefs/projected_as_of/flip` and `/swap` (0), and
`entity_event_index/updated_at/flip` and `/swap` (0).
The complete run matrix and individual unchecked disclosures are recorded in
`scratch/sol-mutation-matrix.md`. Semantically unchanged index-row permutations
are controls, not escapes. None of these findings changes accepted authority.

**Queue 12 extension (2026-10-05):** the campaign now includes projector "3",
transition-generated stores and relation/live-status mutations. The full fixture
matrix has 407 cases: 331 caught, 66 controls and 10 escapes. All projector-3
relation and live-status mutations are caught. The additional escape is the same
`payloads/canonical_entity_id/flip` on version "3", extending the existing reserved
metadata finding to all four projectors; the other nine are unchanged. No repair
outside the task or binding decision is inferred. Results are retained in
`scratch/q12-c9-mutation-matrix.md` and `.json`.

### Queue 6 crash campaign: legacy rebuild API boundary

**Recorded 2026-10-04; existing scope limit, not a new recovery implementation.**
`storage.rebuild_projection(conn, as_of, "0")` refuses at
`src/nyx/storage.py:627`: projector "0" does not use the snapshot boundary.
The documented full-rebuild API covers the stage-two projectors; legacy
publication uses `materialize_pending`. [ADR 0014 §10](decisions/0014-cross-belief-reducer-and-hash-lineage.md#10-version-isolation)
preserves version "0", and [ADR 0025 §6](decisions/0025-incremental-result-commitment.md#6-proofs-replay-and-integrity)
defines version-2 full recovery. No legacy snapshot adapter or guessed rebuild
behavior was added. The dependent version-0 mid-rebuild kill point is skipped
with an explicit reason in [tests/test_crash_campaign.py](tests/test_crash_campaign.py).

[scripts/crash_campaign.py](scripts/crash_campaign.py) reproduces actual process
death before append commit, after append, mid-publication for every projector,
after publication before acknowledgment, and mid-rebuild for versions "1"/"2".
It checks reader isolation while the writer is paused, releases the OS lock by
killing the actual owner, verifies durable log prefixes, uses the supported
recovery paths, compares complete results with genesis replay, and retries every
retained request without duplication. The campaign's 280 kills across seeds
0–19 found no loss of committed events, partial publication, or duplicate retry.

### Stage 1 verifiability null/empty refusal — resolved
**Resolved under [ADR 0033 §3](decisions/0033-projector-0-value-and-verifiability-domain.md#3-verifiability-domain):**
Stage 1 now treats present null and empty-string verifiability as domain
violations and raises `IntegrityError`, matching ordinary and low-level legacy
append boundaries. Only an absent verifiability retains the missing-field
`ImmuneResult`; other required fields keep their existing missing-field behavior.
The all-boundary tests in `tests/test_legacy_admission_domain.py` cover both
observation and correction submissions and preserve event count and tip hash.

<a id="duplicate-key-payload-text-is-accepted-outside-canonical-writer-preparation"></a>

### Duplicate-key payload text in historical profiles

**In review for strict admission.** The development branch checks original
schema-"1" payload text under projector "4". Frozen schema-"0" history
preserves last-wins decoding. Exact-text authentication and independent
cross-language equivalence remain open. The evidence below describes the
earlier software at the time of the B2 review.

The [B2 findings](design/0027-b2-private-value-codec-ruling-brief.md#2-complete-call-site-inventory-and-external-payload-reachability)
record successful synthetic duplicate-key payload appends under projectors
"0", "1" and "2", with the submitted text retained unchanged and last-wins
decoded content returned on read. At that revision all **35 `json.loads` call sites** across
`src/nyx/` and `scripts/verify_store.py` omit `object_pairs_hook` (and the three
numeric parsing hooks); duplicate object keys therefore collapse last-wins under
the shared default decoder. The AST recount includes two calls on
`src/nyx/storage.py:575`; representative payload decoders are
`src/nyx/integrity.py:54`, `src/nyx/writer.py:82`, and
`scripts/verify_store.py:113`. The verifier's log checks accepted the same samples.

**Hash distinction:** `{"value":1,"value":2}` and `{"value":2}` have different
raw UTF-8 SHA-256 digests, respectively
`ef07538311c29ebdde0960d157b1222ff7f39622c0367ff23305a592d997dbda` and
`49c987621f206f09e5fbe23b516b55a36f838cb14867961f1d84a554d3a35b6b`.
Both decode to the same object and produce the **same Nyx canonical payload
hash**, the second digest above. They do not produce different accepted
`payload_hash` values. `events.py:114–115` hashes canonical object content;
`integrity.py:103–107,110–120` checks the supplied commitments against that
decoded/canonical content. Submitting a raw-text digest that differs from the
recomputed canonical digest would fail that check. This is parser information
loss, not a hash collision.

**Contract assessment:** [architecture Invariant 14](spec/NYX_ARCHITECTURE.md)
states:

> The constitutional guarantee is that nothing is *silently* rewritten. Envelopes retain event identity, order and payload/hash-chain commitments; payload content is stored separately.

The envelope-only `event_hash` scope does not mean payload content is unbound:
the envelope includes `payload_hash`. It does mean that the outer hash does not
independently authenticate the original payload text. [ADR 0002, Decision and
Rationale](decisions/0002-payload-stored-plaintext-in-v0.md#decision) governs
`build_event`'s canonical plaintext output and describes the envelope-only chain;
it does not define strict decoding of independently supplied payload text.
[ADR 0007, Context](decisions/0007-payloads-keyed-by-event-id-not-payload-hash.md#context)
records the canonical-content formula:

> `payload_hash = SHA256(canonical_json({belief_id, value, verifiability}))`

[ADR 0014 §5](decisions/0014-cross-belief-reducer-and-hash-lineage.md#5-lineage-covers-ancestry-and-result)
requires:

> Referenced observation and
> identity-event dependencies are identified by event ID and event hash so their
> recorded contents are covered as well as their names.

Its [§6](decisions/0014-cross-belief-reducer-and-hash-lineage.md#6-canonical-serialization)
also states:

> Lineage uses the shared canonical JSON discipline in src/nyx/hashing.py: sorted
> object keys, compact separators, preserved Unicode strings, and UTF-8 bytes for
> hashing.

ADR 0014 does not separately redefine `payload_hash` as a hash of raw input text
or specify duplicate-key rejection. [ADR 0025 §§1/3](decisions/0025-incremental-result-commitment.md#decision)
preserves Layer A hashes and complete logical dependency contents. The probes
retain the original Layer A text and replay the same decoded object; they do not
show an append-only rewrite or divergent replay under the shipped interpreter.
The stressed boundary is what "recorded contents" authenticates across parsers:
strict original-text identity is outside the demonstrated canonical-content
guarantee. This is an open hardening/interpretation boundary, not evidence that
the existing envelope or lineage hash formula was implemented incorrectly.

**Reachability:** the Python append API accepts caller-supplied
`Payload.ciphertext` text; it does not require provenance from Nyx's encoder.
`src/nyx/storage.py:306–328,350–355,370–405,481–503`,
`src/nyx/ingestion.py:56–65`, and `src/nyx/writer.py:64–96` expose this path.
The demonstrated caller changed text before its first ordinary append, without
direct SQL writes or changes to validation code. An external producer can thus
supply such text through an application using these APIs; this is not restricted
to a hostile writer editing the database. No remote/untrusted import endpoint
was demonstrated, and the shipped CLI is read-only. Exact retained-pair retries
and canonical stored Merkle-node checks remain separate rejection boundaries.

**Classification rationale:** the register separates implemented correctness
failures from open semantics and explicitly versioned contract changes. The
evidence establishes permissive input and a commitment-scope limitation; changing
that acceptance boundary requires a ratified decision. The original ruling
questions are in the
[B2 brief, questions 4/8](design/0027-b2-private-value-codec-ruling-brief.md#additive-ruling-questions-and-overlap-with-questions-17).
This entry supplies no fix or default.

Accepted [ADR 0036](decisions/0036-strict-payload-keys.md) records strict
payload-key admission under a new explicitly selected projector, preserving
old-profile interpretation and canonical-content commitments. The
[payload worksheet](design/2026-10-14-duplicate-key-payloads-worksheet.md) and
[strict-payload design record](design/2026-10-14-adr-draft-strict-payload-keys.md)
retain the design and drafting history. Its shared version boundary also
depends on Accepted [ADR 0037](decisions/0037-o3-mention-discovery.md).
Both were ratified jointly on 2026-10-22. Assignment 001 separately
authorized implementation under the
[25-slice plan](design/2026-10-14-adr-0036-0037-implementation-plan.md).
[Strict admission tests](tests/test_strict_boundaries.py) cover refusal before
publication and validation of retained text. Independent Cloud checks
confirmed refusal of unowned schema-6 writes, strict payloads stored as
BLOBs and migration outputs inside managed inputs. See the
[review regressions](tests/test_strict_review.py) and
[acceptance package](design/assignment-001.md). The maintainer accepted candidate
`c89a193`. The separate completion marker remains pending.

### Cross-language canonicalization and verifier independence remain unproven
**Open / decision-blocked:** the proposed private-codec and conformance contract
is incomplete; the existing Python hashing implementation remains in force.

`src/nyx/hashing.py:30` uses Python float formatting and omits `allow_nan=False`.
The [B2 cross-language findings](design/0027-b2-private-value-codec-ruling-brief.md#3-float-bytes-hashes-and-the-limit-of-verifier-independence)
record different Python/Node bytes and SHA-256 digests for `1e-6`
(`1e-06` / `0.000001`), `1.2345678901234567e20` and negative zero (`-0.0` / `0`).
Bare `NaN`/`Infinity` output is outside RFC 8259's JSON number grammar; Node's
strict JSON decoder rejects it. [RFC 8259 §6](https://www.rfc-editor.org/rfc/rfc8259).
This demonstrates a failure of cross-language **default** interchange, not that
another language is incapable of reproducing Python-compatible bytes. Current
evidence verifies the recorded Python runtime; cross-Python-version stability is
also unverified.

[ADR 0014 §§5–6](decisions/0014-cross-belief-reducer-and-hash-lineage.md#5-lineage-covers-ancestry-and-result)
and [ADR 0025 §§2–6](decisions/0025-incremental-result-commitment.md#2-canonical-authenticated-map)
bind complete logical content through the shared canonical serializer. Formatting
differences can propagate through payload commitments, Merkle roots and lineage.
No independent cross-language value/number and parser contract is supplied by
those accepted decisions. This is a portability/assurance gap, not a demonstrated
failure to reproduce the accepted frozen fixtures on the recorded runtime.

`scripts/verify_store.py:2–7` discloses shared hashing/Merkle primitives; its digest
at line 45 calls the same serializer and its payload parser at line 112 uses the
same default decoder. Its independent record reconstruction therefore does not
independently validate canonicalization or detect a shared parser interpretation.
Its recomputation claim remains valid within that stated scope; a passing result
is not cross-language conformance or independent cryptographic review.
Proposed [ADR 0027 Gate 2](decisions/0027-stage-three-authority-and-acceptance.md#gate-2-independent-protocol-review)
requires independent protocol findings, and
[Gate 3](decisions/0027-stage-three-authority-and-acceptance.md#gate-3-implementation-and-operational-assurance)
requires implementation evidence including frozen-vector conformance and parser
strictness. The present verifier alone establishes neither gate.

**Observed corpus:** the two existing seed stores contain 9 and 11 committed
events and no floats in the inspected stored JSON or SQL cells; the retained
`tests/fixtures/version0_ordinary.json` is also float-free. Python test fixtures
do contain floats: `test_reducer_boundary.py:297–305` canonicalizes snapshot value
`1.25`, and lines 196–210 prepare float-bearing invalid submissions. This supports
absence in the inspected persisted corpus, not a universal "no float ever
committed" claim. Float exclusion would not change those seed values, but is not
a no-op across the existing encoder/replay domain and helper fixtures.

**Bounded independent evidence (Queue 3):**
`tests/test_canonical_independence.py` implements a test-only Python encoder
without the shared canonical utility or Python JSON encoder. Known byte vectors
and 609 deterministic payloads (seeds 0, 1729, 20261003) match the accepted
serializer. A fault-injection test fails with the previous shared test helper
and passes with the independent encoder. The optional Node oracle in
`tests/fixtures/canonical_subset.js` independently orders object keys by Unicode
code point and reproduces the same UTF-8 bytes and SHA-256 digests; it passed on
Node v24.11.1. This covers null, booleans, safe integers within ±(2**53-1), Unicode
scalar strings (including controls, astral characters and distinct NFC/NFD
spellings), ordered lists and string-keyed objects. Integer-like object keys
also exercise lexical ordering rather than JavaScript enumeration order.
This is an evidence subset, not a new production admission restriction. Floats,
nonfinite numbers, larger integers, surrogate-containing strings, ambiguous
parser inputs, cross-runtime-version stability and the private/wire codec are
not covered by this comparison. The standalone verifier still uses its shared
primitives; no independent protocol review or Proposed Gate 2/3 closure is
claimed. The broader gap remains open and decision-blocked.

**Classification rationale:** closing the cross-language private codec and its
evidence requires unresolved B2 rulings under the Proposed contract, rather than
an already specified correctness fix. Questions 1–3/6–7/9–11 and the measurement
limits remain in the [B2 brief](design/0027-b2-private-value-codec-ruling-brief.md).
No codec, parser, hash or compatibility default is chosen here.

### Database schema versioning — resolved
**RESOLVED ([ADR 0011](decisions/0011-database-schema-versioning.md)):** `init_db()`
validates metadata on every new connection. Ordinary opens never create or stamp
metadata. Explicit `create=True` initializes only an empty database, with schema
and metadata in one transaction; non-empty creation requests refuse. Missing,
zero, unsupported, or malformed metadata refuses without repair or migration.
The ADR acceptance tests cover refusal without mutation and rollback on failure.
Automatic migrations remain outside scope; incompatible databases are rejected.
[ADR 0035 section 1](decisions/0035-adr-0034-implementation-boundaries.md#1-schema-versions-4-and-5)
is implemented: fresh creation uses 5, existing 4 opens unchanged, other versions
refuse, and explicit migration validates a distinct exact copy before adding the
relation table and updating metadata atomically. The section-1 amendment rebuilds
exactly `committed_nodes` and `committed_roots` with the schema-5 version-2/3
constraints in that same transaction, with every copied row verified unchanged.
No ordinary path invokes migration.
[tests/test_forward_schema.py](tests/test_forward_schema.py) covers migration and
source preservation; [tests/test_committed_schema_amendment.py](tests/test_committed_schema_amendment.py)
covers constraints, row preservation and failure after table rebuilding. The
existing schema/read suites cover versions and metadata.

### Timestamp canonicalization — boundary refusal resolved; spelling normalization open
`src/nyx/immune.py` · follow-on from
[ADR 0006](decisions/0006-occurred-at-comparison-is-instant-based-not-lexical.md)

**Boundary refusal resolved:** Immune Stage 1 rejects offset-less `occurred_at`
before the legacy writer opens storage. `events.build_event` validates supplied
event timestamps before hashing or ID allocation at the low-level pair boundary.
The ingestion preparers validate before writer lookups; `ingestion.submit` checks
retained semantic requests before publication or append. The stage-two skeleton
wrapper validates requests before opening storage. Ordinary callers cannot supply
recorded_at; the writer validates its injected clock samples. Append and
replay retain their integrity backstops in all versions. Regression coverage is in
`tests/test_timestamp_ingestion.py`.

Valid timestamp strings, including `Z`, `+00:00`, non-UTC offsets and fractional
precision, remain byte-identical. This closes ingestion-time refusal, not stored
string normalization to one UTC spelling. That representation change remains
outside the frozen-projector fix; compare-time normalization under ADR 0006 is
still required. The full Immune pipeline is not added to stage two.

---

## Undecided semantics (fail loud, on purpose)

### Backdated corrections
**→ [ADR 0005](decisions/0005-backdated-corrections-fail-loud-pending-semantics.md)** ·
raises `BackdatedCorrectionError`

A correction whose `occurred_at` predates the value it corrects is **refused**, pending a
decision: is a correction *newer information* (recency-governed → folds as provenance only)
or an *authoritative override* (takes the head regardless of date)? Settling it means
settling whether `occurred_at` on a correction is **event** time or **validity** time. The
raise is greppable so the decision, when made, finds every site that assumed it was open.

[ADR 0034 section 4](decisions/0034-forward-state-transitions.md#4-eligibility-checked-at-the-locked-pre-event-snapshot)
retains `BackdatedCorrectionError` for projector "3" corrections before a target's
recording-event occurred_at, with equality allowed and comparison as instants.
The projector-3 handler implements this event-time constraint, with acceptance
coverage in [tests/test_forward_correction.py](tests/test_forward_correction.py).
External valid-time semantics remain open.

### Origin → verification_state beyond `observed`
**→ [ADR 0004](decisions/0004-correction-appended-supersedes-via-superseding-events.md)** ·
`_state_for_origin` raises `NotImplementedError`

Only `observed` is mapped (ADR 0001). `user_stated` cannot reuse it: architecture §2's
user-stated split ("User asserted X" vs "X is true" — the user is a *source*, not ground
truth, outside preference claims) means it must earn its state differently.

**RV2 admission failure resolved (2026-10-03):** the shared legacy
`storage._append_legacy_locked` path invokes that existing unmapped-origin refusal
before inserting an event. Both `append_submission(..., "0")` and
`safe_append_event(..., "0")` preserve Layer A event count and tip hash on refusal,
at genesis and with a prior belief. `tests/test_legacy_origin_admission.py` covers
both value-setting event kinds, every unmapped origin, and subsequent observed
publication/replay. The origin-mapping decision remains open; no mapping or
historical replay rule is added.

### Candidate corrections and target eligibility
**A-G1 verifier origin taxonomy resolved (queue 13):** the independent log audit
checks the same five allowed origin labels as Layer A integrity, including expiry
and pending events. A consistently rehashed unknown-origin expiry fails schema
audit even when all derived commitments agree; recognized non-observed expiry
keeps its existing treatment. No origin-to-standing mapping is added. Coverage:
[test_queue13_origin.py](tests/test_queue13_origin.py), ADR 0034 sections 1/10
and the V0 section-4 envelope enum.

**Deferred:** [ADR 0018](decisions/0018-correction-supersedes-candidates.md) governs
candidate supersession; [ADR 0023 §5](decisions/0023-stage-two-contract.md#5-corrections-are-deferred-under-version-1)
governs the frozen stage boundary. Version "1" and "2" refuse corrections before
append and on replay, including explicit-target submissions. Version "0" retains
its implemented correction path and existing refusals.

**Implemented for projector "3" ordinary claims:**
[ADR 0034](decisions/0034-forward-state-transitions.md) supplies live-target
eligibility, one-belief scope, explicit correction/replacement/expiry operations,
retained history and the forward timestamp rule. Shared integrity admission of
the new event types is implemented, with frozen-reader coverage in
[tests/test_forward_event_types.py](tests/test_forward_event_types.py).
[ADR 0035 section 2](decisions/0035-adr-0034-implementation-boundaries.md#2-dependency-check-for-transitions-adr-0034-r9)
resolves the recorded dependency mapping. The predicate ships in
[transition_dependencies.py](src/nyx/transition_dependencies.py), with every
refusal and ordinary-check witness in
[test_transition_dependencies.py](tests/test_transition_dependencies.py).
Every correction, replacement and expiry invokes it at the locked pre-event
snapshot and on replay in [forward.py](src/nyx/forward.py). The ordinary successor
retains only its own direct-observation evidence and can itself be transitioned.
The correction/replacement/expiry acceptance suites cover closed payloads,
one-belief live-target eligibility, timestamps, unchanged count/tip on refusals,
forged replay and successor chains. [tests/test_forward_expiry.py](tests/test_forward_expiry.py)
contains the all-operation dependency matrix.

Live/retained named and cutoff reads, ending relation/event/position, atomic
publication, retry-after-expiry and cross-type collisions ship, covered by
[tests/test_forward_reads.py](tests/test_forward_reads.py) and
[tests/test_forward_retries.py](tests/test_forward_retries.py). Independent
verification and replay/mutation/crash campaigns include projector "3".
[scripts/transition_store.py](scripts/transition_store.py) implements ADR 0034
section 10 steps 1-3: source hash/backup, new-copy migration, every-position
equivalence with unchanged identities and own-lineage verification. Source
preservation and working-copy backup/restore are tested only on temporary fixtures
in [tests/test_store_transition.py](tests/test_store_transition.py).

**Deferred report corrections:** ADR 0035 section 3 requires every transition
including a report-scoped target to refuse at append and replay. Those refusals
ship. No report basis, extractor admission or correction-evidence mechanism is
inferred; their decision remains deferred.

### Projector 3 committed storage constraint — resolved

**RESOLVED (Queue 12 C2):** the accepted ADR 0035 section-1 committed-table
amendment supplies `CHECK (projector_version IN ('2', '3'))` for schema 5 and
the exact two-table row-preserving transactional migration. Both are implemented;
schema-4 tables retain their original constraint. Projector "3" is registered and
uses isolated rows in the shared committed representation. Complete ordinary-prefix
equivalence permits only the ADR 0034 section-1a differences and verifies each
version's own lineage. [tests/test_forward_projector.py](tests/test_forward_projector.py)
and [tests/test_committed_schema_amendment.py](tests/test_committed_schema_amendment.py)
cover those contracts. Frozen event bytes, hashes, lineage and derived results
remain unchanged on schemas 4 and 5. Historical scratch STUCK entries describe
the pre-amendment state and do not describe the current implementation.

### Existing-subject association and multi-user authority
**Blocked:** admissible association bases remain unratified under
[ADR 0019 §4](decisions/0019-identity-bootstrap.md#4-association-with-an-existing-subject-requires-an-admissible-basis).
Authority assumptions remain undecided under [ADR 0020](decisions/0020-multi-user-authority-undecided.md),
including a single operator handling different speakers' assertions. Stage two
refuses existing-subject associations at append and replay. Attribution and
constitutive bootstrap do not supply the missing authority decision.

### Mention correction
**Undecided:** [ADR 0019 §1](decisions/0019-identity-bootstrap.md#1-mention-recording-is-a-separate-event)
and [ADR 0021](decisions/0021-bootstrap-link-treatment.md) leave mention-correction
mechanics open. No handler ships; candidate-correction semantics do not fill this gap.

### Support attachment to an existing ClaimCandidate
**Out of scope pending decisions:** [ADR 0023 §2](decisions/0023-stage-two-contract.md#2-ordinary-observations-create-fresh-claimcandidates).
Claim continuity, targeting/applicability, verification effects, dependency history,
correction scope, and retry treatment are not supplied for support attachment.
Distinct observations reusing a candidate ID refuse at append and replay.

### Retention, coalescing, and temporal resolution
**Undecided:** retention/coalescing remains open under [ADR 0023](decisions/0023-stage-two-contract.md).
The lineage-scaling probe is reported in `README.md`; it authorizes no reduction
in lineage coverage. Temporal applicability and disagreement resolution remain
open under [ADR 0024](decisions/0024-no-authoritative-head.md). No aging-out,
latest-value selection, or value-based candidate compaction ships for version "1".

The repeated serialization and rebuilding of accumulated collections is
**resolved for projector "2"** by
[ADR 0025](decisions/0025-incremental-result-commitment.md). Canonical incremental
trees preserve all candidates, dependencies, and provenance paths; this settles
representation, not retention or coalescing. Version "1" remains frozen. Full
content reads still enumerate collections, and immutable historical tree nodes
are retained. Migration, collection reclamation, and checkpoints do not ship.

### Usage recording
**Boundary resolved; recording mechanics undecided:**
[ADR 0026](decisions/0026-usage-is-not-evidence.md) excludes Dream references,
retrieval exposures, and activation records from evidence and belief lineage.
It binds the non-authoritative activation direction in `design/`. Recording
location, durable authority, ordering, retention, recovery, configuration, and
usage replay remain unspecified. No usage recorder ships; submitting a usage
event to the world-evidence reducer refuses at append and replay.

### Dream emission semantics and operational contracts
**Proposed / decision-blocked; no implementation:**
[ADR 0029](decisions/0029-dream-emission-semantics.md) records a distinct emission
type, inseparable recall origin, exclusion from the reducer's Layer A event-domain
inputs, no promotion path, and process provenance that may prevent overcounting
but never create support. It consistently extends ADR 0026 without amending it.
These are proposed boundaries, not shipped Dream enforcement or a storage contract.

The complete open list is in
[ADR 0029's unresolved questions](decisions/0029-dream-emission-semantics.md#remaining-unresolved-questions):

- **Recording/durability:** concrete location outside Layer A, append-only versus
  mutable policy, durable authority, ordering, identity/retries, retention and
  recovery, including explicit resolution of Invariant 8.
- **Process-history replay/verification:** operation scope and checks establishing
  origin, identity, completeness and causal links. Emissions are excluded from
  belief replay; model regeneration is not an established history verifier.
- **Acquisition linkage/counting restrictions:** whether an observation records
  its initiating emission, where and with what authority/verification, and how
  restrictions remain deterministic within the Layer A input boundary. ADR 0021's
  constitutive mention/subject link supplies no default for this relationship.
- **Redaction/recall representation:** emission units, private dependencies, safe
  retained origin/causal records and unavailable recall; preserve counting
  restrictions without retaining protected content. Proposed ADR 0028's managed
  closure applies conditionally, with its own unresolved protocol/evidence gates.
- **Retrieval/activation provenance and feedback:** preserve the adopted generated,
  exposed (top-k), referenced (explicit citation) vocabulary; decide update timing
  and dedup, scope, credit assignment, cross-component feedback, candidate-generation
  bias and access for underexposed evidence, plus recording and replay. Denying the
  scorer a causal-provenance handle constrains this work without resolving it.
- **Dream instrumentation:** define Generative Flux over attempted cycles with
  `R_opportunity`/`R_zero`, non-deduplicated raw emission count `N`, and Inquiry
  Yield. Preserve pre-governance measurement so accuracy pressure cannot suppress
  generation upstream; no pre-recording filter is implied by process history.
- **Question/open-inquiry lifecycle:** distinguish retrieval-to-answer,
  missing-evidence acquisition-to-answer and insufficient-evidence preserved
  inquiry with expiry/indexing. Recording, scope, closure, expiry and recovery of
  open inquiries need decisions; acquisition does not settle them.
- **Spleen Dream yield:** operational inputs, calculation, consumers and relation
  to Inquiry Yield remain undefined; a metric must not give Dream salience the
  causal-provenance handle excluded by proposed ADR 0029 section 7.

Dependent implementation stops at these gaps. Existing projectors, accepted
stage limits and ADRs 0027/0028's Proposed status remain unchanged.

### Additional scalar belief reads
**Deferred:** [ADR 0024 §2](decisions/0024-no-authoritative-head.md#2-scalar-belief-requests-and-named-candidate-reads).
Common-value reads for multiple agreeing candidates are undecided. The code also
supplies no single-candidate scalar belief contract; `scalar_belief_value` refuses
multiple candidates and otherwise raises `NotImplementedError`. Named-candidate
value reads are implemented.

### Later link treatment and support-dependent verification transitions
**Blocked where unspecified:** non-constitutive link treatment is governed by
[ADR 0021 §3](decisions/0021-bootstrap-link-treatment.md#3-confidence-ceiling-computation);
the current reducer refuses it. Unspecified support-dependent demotion/restoration
transitions remain subject to [ADR 0015 §5](decisions/0015-candidate-scoped-verification.md#5-restrictions-follow-actual-dependencies).
The implemented candidate records and constitutive links do not supply those decisions.

---

## Noted, not acted on

- **RESOLVED (queue 13 B14): report restore mutated its input bundle.** Even a
  read-only SQLite connection can create WAL side files beside a WAL-mode main
  file. Restore now inspects an isolated copy, preserving the original bundle's
  complete byte inventory. [Mixed working-copy lifecycle coverage](tests/test_queue13_b14.py)
  checks tied prefixes, retained manifests, ordinary transitions and restored
  projector-3 relations/live sets under [ADR 0034 §10](decisions/0034-forward-state-transitions.md#10-event-types-frozen-readers-and-store-transition).

- **`idempotency_key` omits `event_type`.** V0 §1 defines it as
  `SHA256(source_id || occurred_at || canonicalize(payload))`. An observation and a
  correction with identical source, time, and payload still have the same key.
  Conflicting submissions now refuse instead of silently becoming one retry.
  The formula is explicit and unchanged; accepting both would require a decision.
  ([ADR 0004](decisions/0004-correction-appended-supersedes-via-superseding-events.md))
- ~~**Python version.** Runtime is **3.14.2**; `CLAUDE.md` says 3.11/3.12 ("the spec's earlier
  3.14 target was walked back"). Suite is green on 3.14. One of the two is stale.~~ **RESOLVED
  ([ADR 0009](decisions/0009-python-314-re-adopted-as-target.md)):** 3.14 re-adopted as the
  target. The downgrade P0 at `spec/NYX_ARCHITECTURE.md:435` was never enforced,
  3.14 is the only interpreter installed, and the suite is green on it.
  `CLAUDE.md` and that architecture P0 note were updated to match.
- **`gap_events` has no column.** Invariant 6 names four event classes a belief exposes
  (supporting, opposing, superseding, gap); `resolved_beliefs` now carries three. No
  `gap_recorded` handler exists yet, so this is an absence, not a decision.
- ~~**V0 §4's DDL is wrong about the `payloads` primary key.** Corrected in `schema.sql` per
  [ADR 0007](decisions/0007-payloads-keyed-by-event-id-not-payload-hash.md); the spec file
  itself still needs fixing.~~ **RESOLVED:** §4's DDL now matches `schema.sql`
  (`event_id` PRIMARY KEY, `payload_hash` NOT NULL + corroboration index), with an inline
  note pointing at ADR 0007.
