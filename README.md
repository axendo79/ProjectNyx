# Nyx

Nyx is an epistemic kernel: a core for recording assertions, preserving their
provenance, and deriving what a system currently believes. This repository
contains a Python/SQLite implementation of the legacy walking skeleton and
[stage two](decisions/0023-stage-two-contract.md), exercised through Python APIs,
a read-only inspection CLI, and tests.

## Check what a client receives

Start with the [continuity checks](design/development.md#continuity-checks)
and the [synthetic client](scripts/agent_demo.py). Compare the original
event, the corrected live value and the evidence in the outgoing request.
The demo uses mock replies. The [operations adapter](scripts/operation_memory.py)
returns matching revisions for a caller to interpret. A successful lookup
alone says nothing about which answer a client will give.

In one synthetic handoff the client reported a corrected maximum of 19
and still said 30 fit. It denied publication separately. The
[Decision Integrity audit](design/decision-integrity.md) traces that answer
and compares retrieval, interpretation and decisions in a separate trial.

## Experimental document staging

[Capture a synthetic folder](examples/local/INTAKE.md), retain exact
source bytes, compare revisions and search selected snapshots. The
[041 trial](design/assignment-041/README.md) uses a separate catalog.
A trusted parent can compare this material with a read-only Nyx response.
Imported content cannot submit observations or grant permissions.
[Structured search](design/assignment-042/README.md) finds JSON and
chat fields, CSV cells and selected HTML text with raw byte citations.
[Document review](design/assignment-043/README.md) reads selected DOCX
and ODT paragraphs and optionally PDF pages on Linux. Citations for
these formats refer to rendered text and the original file digest.
[Collection review](design/assignment-044/README.md) groups duplicates,
topic and project leads and explicit value differences for inspection.
[Backup and restore](design/assignment-046/README.md) verify complete
staging histories against separately retained receipts and digests.
[Bounded context](design/assignment-047/README.md) returns excerpts or
a complete group of competing declarations with omission counts.
[Six-method comparison](design/assignment-048/README.md) runs the same
synthetic source queries offline with explicit controls and loss counts.
[Batch context](design/assignment-049/README.md) can pin several
questions to one selection, with a limit on the combined output.

[Operations adapter](design/assignment-050/README.md) exercises a
separate public mock protocol on disposable projectors 3 and 4.
Synthetic fixture writes remain separate from document staging.

[Offline checks](design/assignment-051/README.md) run six fixed
synthetic cases in disposable workers with redacted output.
[Validation history](design/assignment-052/README.md) can resume a
pinned partial run in a fresh directory and compare two completed runs.
[Offline kit](design/assignment-053/README.md) packages those checks
for an isolated CPython interpreter with SQLite.
[Review costs](design/assignment-054/README.md) compare exact byte
accounting and copy counts on unique and duplicate files.
[Conversation search](design/assignment-055/README.md) selects message
bodies and shows reported branch links and label provenance.
[Strict replay](design/assignment-056/README.md) measures full suffix
checks, independent audit and historical reconstruction separately.
[Strict positions](design/assignment-057/README.md) explains refusal
of gaps even after the published prefix.
[Discovery verification](design/assignment-058/README.md) checks
positions before clients claim session completeness.
[Discovery recovery](design/assignment-059/README.md) checks the full
position range before replacing an enrolled publication.
[Live anchor checks](design/assignment-060/README.md) cover cursor
identities, first positions and detail handles.
[Replay origin](design/assignment-061/README.md) explains why a stored
event at or below zero must never be skipped.
[Audit coverage](design/assignment-062/README.md) includes a bad first
event even with matching progress or no legacy checkpoint.
[Offline prompt sizing](design/assignment-063/README.md) reports exact
provider body bytes and overage without calling an inference server.
[Persistent worker study](design/assignment-064/README.md) compares process
residency and traced allocations in paired offline read schedules.
[Support review](design/assignment-065/README.md) shows all supplied
links for selected targets, including alternatives hidden by a single path.
[Digest validation](design/assignment-066/README.md) compares exact
hash syntax checks with complete first-read costs.
[JSON separator handling](design/assignment-067/README.md) preserves
exact source citations across padded export records.
[Conversation ranges](design/assignment-068/README.md) search selected
complete records in a captured JSON array or JSON Lines export.
[Live trace reads](design/assignment-069/README.md) share one scoped
snapshot and retain the individual candidate checks.
[Historical references](design/assignment-070/README.md) reuse a
bounded structural walk within one retained-header audit.
Use stable, closed source files. Review the Windows capture checks
in the same trial before any local use.

## Controlled synthetic trial

Start with the [local acceptance checklist](examples/local/ACCEPTANCE.md)
and [development state and decisions](design/development.md). The trial
uses disposable data and mock model servers. Nothing here authorizes
operational deployment, authority changes or store migration.

| Task | Guide and evidence |
| --- | --- |
| Install and check the host | [Linux and Windows](examples/local/README.md#minimal-installation) · [Offline package](examples/local/PACKAGE.md) · [Build checks](design/assignment-009/README.md) |
| Run the service | [Operator walkthrough](examples/local/README.md#operator-walkthrough) · [Shared worker delays](design/assignment-010/README.md) · [Capacity checks](design/assignment-017/README.md) |
| Give an agent a read-only answer | [Parent interface](examples/local/AGENT.md) · [Binding checks](design/assignment-018/README.md) · [Opt-in mock telemetry](design/assignment-011/README.md) |
| Review support for a correction | [Trace request](examples/AGENT_MEMORY.md) · [Single-cutoff evidence](design/assignment-022/README.md) · [Shared events](examples/AGENT_MEMORY.md#inspect-overlap-between-review-paths) |
| Inspect omitted sources | [Budget comparison](design/assignment-007/README.md) · [Disagreements](design/assignment-015/README.md) · [Review across restarts](design/assignment-021/README.md) · [Encoding work](design/assignment-026/README.md) · [Parent limits](design/assignment-036/README.md) |
| Inspect a named backup | [Operator check](examples/local/RECOVERY.md#check-a-named-backup) · [Interruption evidence](design/assignment-024/README.md) · [Restore by digest](design/assignment-025/README.md) · [Compare saved replies](design/assignment-027/README.md) · [Two-agent rehearsal](examples/local/README.md#staggered-backup-rehearsal) |
| Reconcile uncertain writes | [Saved frames](design/assignment-014/README.md) · [Limit after commit](design/assignment-016/README.md) · [Encoding overhead](design/assignment-020/README.md) · [Interrupted batch](design/assignment-031/README.md) · [Interrupted recovery](design/assignment-035/README.md) · [Two pending agents](design/assignment-038/README.md) · [Request journal](examples/local/README.md#compare-saved-requests) · [Repeated attempts](design/assignment-040/README.md) |
| Inspect verification costs | [Candidate reads](design/assignment-006/README.md) · [Audit routes](design/assignment-012/README.md) · [Retained branches](design/assignment-019/README.md) · [Reference traversal](design/assignment-023/README.md) · [Encoding costs](design/assignment-028/README.md) · [First recall](design/assignment-030/README.md) · [Temporary nodes](design/assignment-032/README.md) · [Historical walks](design/assignment-034/README.md) · [Batched selectors](design/assignment-037/README.md) |

## Offline recovery and host checks

For a missing write response, [inspect the retained frame](examples/local/README.md#inspect-a-missing-write-reply)
on the trusted host before considering a retry. Even HTTP 413 can follow
a commit. Preserve the original request and compare every receipt.

Run `python -IB scripts/local_check.py --smoke` to check the current host
and both synthetic agent profiles with temporary local mocks. The
[recovery exercise](examples/local/RECOVERY.md) verifies an exported
agent against a separately retained receipt and restores it with fresh
credentials when the original service home is unavailable. Review the
[Assignment 005 ledger](design/assignment-005/README.md) for the evidence
and limits.

## Assignment 004 local service preview

[Development state, backlog and decision register](design/development.md)

Try `python -IB scripts/local_demo.py --projector-version 3` from the
checkout and repeat with `4`. The disposable demo starts a loopback service,
records evidence, exits the client and recovers the same event from a new
session and after server restart. All model replies are simulated.

The [operator guide](examples/local/README.md) covers the standard-library
installation, authenticated JSON Lines and HTTP calls, separate agent
stores, batched ingestion and recall, historical evidence, backup, restoration
and local inference adapters. The service is for controlled synthetic use
on a trusted host. It has no public listener. Check the
[measurements](design/assignment-004/evaluation.md) and
[release checklist](design/assignment-004/README.md) before considering
any wider use.

## Assignment 003 experimental agent client

Run `python -IB scripts/agent_demo.py --projector-version 3` from the
checkout for a disposable, offline example. Repeat with `4` for strict
submissions. The [agent guide](examples/AGENT_MEMORY.md) covers persistent
identities, JSON Lines, provenance, disagreements, corrections, expiry,
recording-time replay, budgeted context, review paths and verified recovery.
Inference examples use mock messages only.

The [measurements](design/assignment-003/evaluation.md) compare literal,
full-text and chronological retrieval with the verified client. The
[development record](design/assignment-003/README.md) separates experimental
findings from the pending maintainer checkpoint. No kernel, schema, report
or authority changes are part of this preview.

## Assignment 002 development preview

Try the [offline memory lab](examples/README.md) with a fresh synthetic
directory. Its [five retained requests](examples/memory.json) exercise
two disagreeing readings, a correction, an expiry, historical replay and
continuity across processes. The guide includes backup, restore and recovery.
The client uses schema 6 with projector 3 explicitly selected.

The [development ledger](design/assignment-002/README.md) links the validation
evidence and open decisions. See the [measurements](design/assignment-002/evaluation.md)
for deep-history verification, literal and full-text controls, retrieval
errors and context budgets. [Bridge and recall criteria](design/assignment-002/criteria.md)
are for discussion. The maintainer accepted Assignment 001 candidate
`c89a193`. Its authority markers and integration remain separate.

## Model and current implementation

**Layer A** is the durable event log. SQLite triggers prevent updates and deletes
of event rows. Event envelopes are hash-chained, with payloads stored separately.
Corrections append new events rather than rewriting earlier observations.

**Layer B** is derived synthesis: it may read Layer A but cannot turn its own output
into world evidence or mutate the log. The current code implements deterministic
belief projection and a materialized Resolved View; it does not implement the
broader synthesis subsystems described in the architecture.

The legacy projector `"0"` writer runs observations through Immune Stage 1.
Under [ADR 0033](decisions/0033-projector-0-value-and-verifiability-domain.md),
new legacy observations and corrections require a string `value` (including
`""`) and one of the four verifiability labels. Stage 1, ordinary submission,
and the shared legacy append path used by `safe_append_event` independently
refuse domain violations with `IntegrityError` before append. Historical replay
and the standalone verifier's numeric TEXT-affinity handling remain unchanged.
Stage-two writers (`"1"`, `"2"` and `"3"`) instead validate supported events in the reducer
inside the append transaction; they do not run the Immune Stage 1 pipeline.
All versions validate envelope schema/taxonomy, offset-bearing timestamps, payload
hashes, event hashes and predecessor links at append. The implemented paths append
with idempotency protection, update freshness indexes, publish derived state, and
read the result. Legacy corrections, late-arriving observations, historical
recording-time cutoffs, and projector-version dispatch are implemented.
Database creation requires explicit authorization, and each connection validates
schema metadata. Ordinary writers assign recording timestamps under the append
lock, clamping to the tip within ADR 0030's 120-second tolerance. Low-level
integrity checks still refuse supplied backward recording timestamps.

The governing invariants are append-only provenance, reconstructible derived
state, deterministic projection for a fixed log/time/version, and no silent
promotion of derived claims into world truth. Current event handling supports
observed-origin value-setting events; unsupported semantics fail loudly. See
[GAPS.md](GAPS.md) for concrete limitations, including redaction and cross-belief
handling. The [shared-time whole-view equality contract](decisions/0012-whole-view-equality.md)
is implemented by `nyx.storage.evaluate_whole_view(conn, as_of, projector_version="0")`.
This explicit operation reconstructs from the log; ordinary materialized reads
are unchanged.

Proposed redaction draft: [ADR 0028](decisions/0028-redaction-and-crypto-shredding.md).

[Stage two](decisions/0023-stage-two-contract.md) is available as projector version
`"1"`. A separate `entity_mention_recorded` event creates a mention, its scoped
subject, and a `constitutive` link with no numeric confidence. Observations name
that mention and subject, an exact opaque `property_id`, the current `belief_id`,
and fresh `claim_candidate_id` values. Each ClaimCandidate retains its own support
and verification. Version `"0"` retains the allowlisted legacy defaults under
[ADR 0032](decisions/0032-explicit-stage-two-projector-selection.md), with its original
fold, correction behavior, lineage, and byte fixtures.

Version `"1"` exposes candidate collections with
[no authoritative head](decisions/0024-no-authoritative-head.md). Later observations
do not select a value by recency. Scalar belief requests with multiple candidates
refuse even when the values agree. Use `storage.read_claim_candidate_value` for a
named candidate. Single-candidate scalar belief requests also remain outside the
implemented read contract; naming the candidate is available. Corrections, merges,
splits, verification approvals, and associations with existing subjects refuse at
both append and replay in this stage.

Accepted [ADR 0034](decisions/0034-forward-state-transitions.md) defines explicit
forward corrections, replacements and expiry under projector `"3"`, bounded by
[ADR 0035](decisions/0035-adr-0034-implementation-boundaries.md). These operations
ship for ordinary claims: explicit live targets are checked at the locked pre-event
snapshot, and ended candidates retain their evidence and standing. Corrections
require a `stated_error` basis and an occurred_at at or after each target's own
recording-event occurred_at; replacement and expiry use a `stated` basis without that ordering
rule. Every transition checks the recorded dependency predicate. Report-scoped
targets refuse at append and replay; report corrections remain deferred.

Projector `"3"` reuses `"2"` ordinary-event behavior with its own lineage and
`live_status` on every candidate. `storage.read_candidate_sets(conn, belief_id, "3")`
returns complete `live` candidates and `retained` entries containing the candidate
and its `ending_relation` (relation, event ID and log position).
An internal reference to an absent or null indexed candidate raises
the [index mismatch error](design/assignment-008/README.md) on projectors 3 and 4.
[Exact candidate checks](design/assignment-013/README.md) compare the
indexed values, including distinct JSON encodings such as `1` and `true`.
`storage.read_claim_candidate_details(conn, candidate_id, "3")` returns the same
named detail shape, including retained candidates. CLI belief reads include these
sets for current and historical cutoffs. Relation rows publish atomically with
progress and are checked independently against replay, lineage and candidate fields.
Scalar selection remains outside the read contract; recency selects nothing.

Schema 5 and explicit working-copy migration include the committed-table
amendment. [The store-transition tool](scripts/transition_store.py) hashes and
backs up a fixture or source store, migrates a new working copy and proves complete
projector-2/3 equivalence at every pre-existing position with unchanged identities.
It never appends a transition or designates an authoritative store.
Shared Layer A integrity validation admits
`candidate_replaced` and `candidate_expired`. Frozen projectors `"1"` and `"2"`
still refuse both types at reduction: historical replay before their recording
position works, while replay reaching them refuses.

Proposed stage-three draft: [ADR 0027](decisions/0027-stage-three-authority-and-acceptance.md).

The new reducer reads a consistent pre-event snapshot and returns one complete
event delta. Its structured lineage covers predecessor hashes, resulting belief
content, candidate support and verification, and the observation and identity
records explaining the result. Set collections use canonical UTF-8 ordering.
`projection.project_snapshot(log, as_of, "1")` returns the complete version `"1"`
snapshot, including mention-only prefixes; `project` and `evaluate_whole_view`
retain their belief-mapping return shape. `storage.read_snapshot` reads the complete
materialization without replay.

[ADR 0025](decisions/0025-incremental-result-commitment.md) implements the same
stage-two semantics under explicitly selected projector `"2"`. Canonical Merkle
maps commit to complete accumulated collections while publication writes changed
members and tree paths. Version `"1"` bytes and semantics remain frozen, and API
defaults follow [ADR 0032](decisions/0032-explicit-stage-two-projector-selection.md):
stage-two selection is required; the explicitly allowlisted legacy defaults
remain `"0"`. Use `project_snapshot(log, as_of, "2")` and pass
`projector_version="2"` to storage operations and to `prepare_observation`,
`submit`, and skeleton writers. Mention preparation produces the same semantic request.

Full belief reads reconstruct the original logical shape; only the lineage hash
differs between versions. In both versions, `Snapshot.events()` returns a canonical
list and `current_belief(subject_id, property_id)` returns the complete belief or
`None`. Version 2 uses the separate indexed `current_header` lookup internally so
ordinary writes do not enumerate accumulated collections. These public methods
are covered together in [test_event_integrity.py](tests/test_event_integrity.py).
A version-2 snapshot's `header(belief_id)` exposes
`collection_roots` and `result_root`. Its `inclusion_proof(belief_id, collection,
key)` supplies a path for `nyx.merkle.verify(root, key, value, proof)` against a
trusted collection root. A proof establishes membership, not completeness or
reducer correctness. Those require content inspection or semantic verification
such as replay. Named-record reads are indexed; full snapshot reads detach all
content from the database transaction and still cost proportional to that content.

[ADR 0026](decisions/0026-usage-is-not-evidence.md) binds the activation direction:
Dream references, retrieval exposures, and activation records never enter world
evidence or belief lineage. Usage recording mechanics remain undecided.

The version `"1"` writer uses `ingestion.prepare_mention` and
`ingestion.prepare_observation`, then submits the returned
`(EventRequest, PayloadRequest)` pair through
`ingestion.submit(conn, request, as_of, "1")` or the skeleton wrappers
`record_mention(path, request, "1")` and `record_observation(path, request, "1")`.
Retain the semantic request, including all IDs and `source.config`, before append
and reuse it on retry; preparation is performed once. Callers supply neither
`recorded_at` nor a final predecessor. The owning writer assigns those fields
under the append lock. `submit` returns the committed `(Envelope, Payload)` pair;
an equivalent retry of the semantic request returns that original pair unchanged,
even after later appends. The observation preparer looks up existing belief IDs and
refuses a conflicting supplied ID. For a new pair, supply a fresh belief ID.
Every claim supplies its fresh candidate ID, mention, subject, property, value,
and verifiability. The claim's containing observation is its explicit support.
Bootstrap takes two appends; later observations through an existing mention take
one. A committed mention remains valid if its observation never commits.

The [whole-store scaling probe](scripts/probe_store_scaling.py) measures the
production ingestion and independent verifier paths on fresh stores. Each subject
has one mention and five single-claim observations on one property, with fixed
200-byte values. Default event scales are 300/600/1200/2400; custom sizes round to
the nearest complete six-event subject, with a minimum of one subject.

```powershell
.\.venv\Scripts\python.exe -B scripts/probe_store_scaling.py --projector-1-max-events 600 --json scratch/store-scaling-step0.json
```

Omit the cap to measure both projectors at every scale, or use
`--skip-projector-1`. This is a manual diagnostic, not a CI benchmark; pytest
executes only a tiny smoke case. Ingestion includes preparation, append and
publication, excluding initialization. Verification includes opening the store,
excluding process startup. Content bytes below count UTF-8 `committed_nodes.content`
only, including retained historical nodes; projector "1" has none. File bytes
count the entire SQLite file after a successful truncating WAL checkpoint and
writer closure, including tables, indexes and free pages. Neither metric counts
cumulative disk writes.

[Recorded measurements](design/2026-09-22-store-scaling.json), 2026-09-22,
Python 3.14.2 / Windows 11: one run per sample, using the Step 0 working tree based
on `23be8dd`, with the verifier fix and probe committed alongside this table.
These reproduce the review's workload shape, not its exact IDs or node counts.
Times are machine/run dependent; bytes describe these fixed fixtures.

| Projector | Events | Ingest s | Verify s | Nodes | Node content bytes | Content B/event | File bytes | File B/event |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 300 | 10.502508 | 0.093599 | 0 | 0 | 0.00 | 2,101,248 | 7,004.16 |
| 1 | 600 | 37.988647 | 0.255254 | 0 | 0 | 0.00 | 3,969,024 | 6,615.04 |
| 1 | 1,200 | capped | - | - | - | - | - | - |
| 1 | 2,400 | capped | - | - | - | - | - | - |
| 2 | 300 | 2.434998 | 1.341488 | 7,796 | 2,708,679 | 9,028.93 | 4,861,952 | 16,206.51 |
| 2 | 600 | 6.673959 | 4.335636 | 17,538 | 5,944,924 | 9,908.21 | 10,399,744 | 17,332.91 |
| 2 | 1,200 | 12.061119 | 14.838082 | 39,181 | 13,002,942 | 10,835.78 | 22,523,904 | 18,769.92 |
| 2 | 2,400 | 24.545916 | 48.101215 | 86,559 | 28,229,551 | 11,762.31 | 48,660,480 | 20,275.20 |

All measured stores pass verification. The publication-prefix copy now occurs
once at the boundary; the initial empty-state copy and per-observation historical
header copies remain. Deterministic tests count 2/2 calls on 12/24 mention events
and 12/22 calls on 12/24 events with five observations per mention. Existing seed
stores retain identical verifier output. This fixes the repeated full-prefix
copy, not every source of superlinear verifier work: the measured version-2
verification time still grows faster than event count. After these measurements,
retained-tree validation gained immutable-key routing caches (`70ab04a`), subtree
routing bounds (`a35ae01`), digest-syntax memoization (`9d08ceb`), and reuse of
canonical node bytes for hash/encoding checks (`cc16173`). Every retained node
and historical header is still checked, and declared roots are independently
rebuilt. These optimizations do not establish linear end-to-end verification.
No storage-growth threshold or
garbage collection policy is inferred from these measurements.

For a bounded deep-history check, run
`python scripts/probe_deep_history.py --sizes 32 96 192`. The
[probe](scripts/probe_deep_history.py) creates new temporary stores for
concentrated observations, spread observations and replacement chains.
Compare tip hashes, retained inventories and report hashes before interpreting
wall times. The report hash omits only the temporary database path.
The verifier sorts the complete member set by routing hash at each rebuild.
It constructs only final branches. Across many historical prefixes the sum
of the input sizes can still be quadratic. Transition dependency checks
still scan the pre-event snapshot.

The [standalone lineage-scaling probe](scripts/probe_lineage_scaling.py) measures
the ADR 0023 implementation hazard. Run it from the checkout root, outside pytest:

```powershell
.\.venv\Scripts\python.exe -B scripts/probe_lineage_scaling.py --projector-version 1
```

Each sample starts empty, creates one mention, then records N agreeing observations
on one belief. The script fixes IDs, timestamps, source metadata, and payloads and
uses the checkout's production reducer and canonical serializer. It counts each
changed belief's lineage record once as UTF-8 bytes and verifies that record
against the reducer's hash. Three independent runs per size must agree on byte
counts and final lineage; elapsed time is reported as their median. Use `--sizes`
and `--repeat` to vary the workload, for example `--sizes 16 32 --repeat 5`.

One additional sample per size profiles components and fingerprints the complete
snapshot and belief lineage at every prefix. Its elapsed time is not included in
the reported median. `--json <path>` saves all measurements and prefix fingerprints
for comparison across changes. Collection byte counts include their JSON array
values and internal punctuation; their field names, enclosing punctuation, and
all other lineage fields belong to `other`. The four counts sum to the complete
lineage bytes without double-counting.

`Snapshot.apply` now retains immutable canonical strings for unchanged records
and serializes only incoming delta records, copying changed maps to preserve old
prefixes. Earlier before/after timings came from implementation-session worktrees
without revision-bound measurement artifacts, so they are no longer presented as
committed-code benchmarks. The component profile below and version comparison
were rerun against clean commit `7598b6bd2b0cbf824a9d9c67bdfae69d2fe5c889`
on Python 3.14.2 / Windows 11 during the reconciliation check on 2026-09-13.
That revision predates the subsequent integrity fixes; these timings describe
that baseline, not later working-tree changes. Commands and measurement scope follow.

| Observations | Candidate collection bytes | Event dependency bytes | Identity record bytes | Other bytes |
|---:|---:|---:|---:|---:|
| 32 | 372,596 | 512,604 | 10,816 | 18,093 |
| 64 | 1,470,004 | 1,972,300 | 21,632 | 36,301 |
| 128 | 5,841,971 | 7,734,597 | 43,264 | 72,746 |
| 256 | 23,341,299 | 30,658,885 | 86,528 | 145,706 |
| 512 | 93,385,331 | 122,120,517 | 173,056 | 291,626 |

These are cumulative bytes. At 512 observations, event dependencies dominate
(56.54%), followed by candidates (43.24%), identity records (0.08%), and other
fields (0.14%). Dependencies embed each contributing event's full envelope and
payload, including the bootstrap event. Candidates contain their own support,
verification, source, times, and provenance. The final lineage record is 841,017
bytes: 364,517 candidates + 475,592 dependencies + 338 identity + 570 other.
Identity coverage stays constant per update for this single-mention workload;
both candidates and event dependencies grow with the observation count.

These replace the previous timing measurements. Byte counts are
reproducible for this fixed workload and implementation; timings vary with the
machine and run. Timing includes event construction, reduction, diagnostic lineage
serialization/hash verification, and snapshot application. It excludes database
I/O. The byte metric is cumulative lineage material, not peak memory or database
size. Doubling observations still approaches four times the lineage bytes in this
workload; the optimization removes repeated snapshot decoding/canonicalization,
not the accumulated lineage material. Changed maps still require shallow copies,
and changed beliefs still serialize their full contents. These timings are not
production throughput and do not measure storage snapshot loading/publication.
For the governing scope
and unresolved work, see [ADR 0023](decisions/0023-stage-two-contract.md).

The ADR 0025 comparison below uses versions `"1"` and `"2"` at the same clean
commit `7598b6bd2b0cbf824a9d9c67bdfae69d2fe5c889`, with the fixed workload above.
Both were measured sequentially, three runs per size:

```powershell
.\.venv\Scripts\python.exe -B scripts/probe_lineage_scaling.py --sizes 32 64 128 256 512 --repeat 3 --projector-version 1 --database --json lineage-before.json
.\.venv\Scripts\python.exe -B scripts/probe_lineage_scaling.py --sizes 32 64 128 256 512 --repeat 3 --projector-version 2 --database --json lineage-after.json
```

| Observations | V1 cumulative lineage bytes | V2 cumulative lineage bytes | V1 publication bytes | V2 publication bytes |
|---:|---:|---:|---:|---:|
| 32 | 914,109 | 27,693 | 961,540 | 184,529 |
| 64 | 3,500,237 | 55,501 | 3,593,972 | 396,270 |
| 128 | 13,692,578 | 111,146 | 13,879,124 | 858,528 |
| 256 | 54,232,418 | 222,506 | 54,605,076 | 1,848,005 |
| 512 | 215,970,530 | 445,226 | 216,715,412 | 3,971,210 |

| Observations | V1 reducer seconds | V2 reducer seconds | V1 SQLite seconds | V2 SQLite seconds |
|---:|---:|---:|---:|---:|
| 32 | 0.041178 | 0.014794 | 0.193943 | 0.124358 |
| 64 | 0.143726 | 0.031045 | 0.597366 | 0.282684 |
| 128 | 0.584769 | 0.065983 | 2.071371 | 0.558517 |
| 256 | 2.283213 | 0.138295 | 8.588238 | 1.173536 |
| 512 | 9.389988 | 0.297721 | 35.681309 | 2.391661 |

Reducer timing uses the same timer scope described above. SQLite timing is a
separate sample on a fresh temporary database using the production WAL settings,
event construction, safe append and publication, with separate append and
publication commits. Initialization and final read validation are outside that
timer. These are workload measurements, not universal latency guarantees.

Publication bytes count serialized changed delta records in version `"1"`, and
emitted tree nodes, compact belief headers, and changed root descriptors in
version `"2"`. They include mention publication, but exclude Layer A, progress
rows, SQL/index overhead, and filesystem write amplification. They are neither
database file size nor a count of physical disk writes. At 512 observations,
version `"2"` emits 9,634 nodes containing 3,474,315 bytes over the whole run.
The final event emits 23 nodes; its total publication material is 8,889 bytes,
versus 842,471 bytes in version `"1"`.

The final lineage record falls from 841,017 to 870 bytes: three 66-byte root
strings and 672 other bytes. Over the whole version-2 run those components total
33,792 bytes each and 343,850 other bytes. Root strings replace serialization,
not coverage: full dependency envelopes/payloads, candidate support, provenance
paths and identity members remain stored and committed.

All 997 prefix fingerprints of complete logical content match between versions
after excluding only version-specific belief lineage hashes. All five version-1
final lineage hashes match the previous baseline. Tests additionally compare
incremental, SQLite and replay results at each prefix, independently reconstruct
roots from full content, exercise proofs and corrupted storage, and prevent
collection enumeration on the write path. Version `"0"` goldens remain unchanged.
The benchmark revision's full pytest suite passed: 265 tests on the recorded runtime.

Doubling observations at the upper end now multiplies publication material by
about 2.15 rather than 4. Bounded updates copy tree paths, typically O(log n),
with actual work dependent on tree height, changed member count and value size.
This is not O(1); merges, splits and support restrictions may affect many records.
Full reads and exhaustive integrity checks still visit content. Created nodes
are retained; garbage collection and checkpoints remain outside this decision.

`storage.materialize_pending(conn, as_of, projector_version="1")` publishes each
pending event and its progress atomically after append. `read_belief(...,
projector_version="1")` includes a `stale` label; `read_belief_status` exposes the
belief, append freshness, and derived progress separately, including an appended
belief that has no materialization yet. These reads do not replay. After a crash,
use `storage.rebuild_projection(conn, as_of, projector_version="1")` for full
replay from Layer A; it replaces the selected new-version materialization in one
transaction. The walking-skeleton calls drive publication synchronously after
the separate append commit; they do not start a background worker.

Layer A reads and replay recompute payload hashes against the envelope commitment,
verify envelope hashes, and check predecessor links in insertion order. Missing
payload rows or content fail loudly. `read_all_events`, whole-view evaluation and
rebuild validate the full stored log. Pending publication validates its applied
anchor and the suffix it reads, preserving incremental work; it is not an audit
of older unread content. Redacted histories still refuse because no REDACTED
sentinel is implemented. Ordinary materialized reads do not replay or certify the
entire Layer A history. Hash validation establishes consistency with commitments;
it does not establish the truth of the submitted evidence.

Under [ADR 0030](decisions/0030-sole-writer-and-positional-fields.md), an uncommitted
semantic request keeps every caller-owned field while the writer derives its
position at append. A committed retry compares all envelope and payload fields
except positional fields and derived hashes, including the complete source.config.
The accepted idempotency formula is unchanged and does not cover that complete
config; an equal key alone cannot establish an equivalent retry. Reused IDs or
keys with different semantics refuse. The legacy raw-input wrapper retains its
lookup of the original event identity. Low-level `safe_append_event` still requires
an exact retained `(Envelope, Payload)` pair; it performs no positional repair.

For typed identity freshness in versions `"1"`/`"2"`/`"3"`, use `read_entity_status`,
`read_mention_status`, or `read_entity_link_status`. Each returns `record`, `stale`,
`derived_progress`, `append_freshness`, and `freshness_scope`. An absent mention or
link with no known subject conservatively uses log-wide freshness, so unpublished
absence is disclosed. Existing record-returning readers preserve their shapes and
emit `StaleProjectionWarning` with the status attached when stale, including a
stale `None`. `projection.is_stale` compares applied and appended positions under
ADR 0014; it no longer accepts the superseded hash-comparison arguments.

Fresh databases use schema version `6` on the Assignment 001 development branch.
[ADR 0036 V6](decisions/0036-strict-payload-keys.md#v6-database-compatibility-and-narrow-amendment)
amends [ADR 0035](decisions/0035-adr-0034-implementation-boundaries.md#1-schema-versions-4-and-5).
Existing schema 4 supports projectors "0" through "2" and schema 5 adds "3".
Other schema versions refuse unchanged. No open,
read or append path migrates a store. `storage.migrate_working_copy(source_path,
working_path)` validates a distinct exact version-4 copy, adds `candidate_relations`
and updates its metadata in one transaction, leaving the source untouched. In that
same transaction it rebuilds exactly `committed_nodes` and `committed_roots` with
`CHECK (projector_version IN ('2', '3'))`, copying and verifying every row unchanged.
`storage.require_projector_schema(conn, projector_version)` refuses version-4
selection for `"3"`. Versions `"1"`, `"2"` and `"3"` have isolated materializations
and progress. Compatible stage-two appends update freshness for `"1"` and `"2"`
and for `"3"` once its index is active, so an unadvanced materialization is labeled
stale. Explicit version-3 publication or append activates that index; frozen writers
do not add it to stores that have never used `"3"`. Rebuild and publication select one
projector explicitly.

The store-transition proof is an explicit operation:

```powershell
python scripts/transition_store.py --source scratch/reference-p2.sqlite --working scratch/new-p3.sqlite --projector-version 3
```

All output paths must be new. It writes a source backup and JSON proof manifest
beside the working copy, includes WAL-resident committed data, verifies every
prefix and independently audits the resulting projector-3 publication. The source
is checked unchanged. Authority designation remains the maintainer's later step.

## Strict writing and public discovery on the development branch

Projector "4" accepts new strict schema-"1" envelopes. Use
`writer.prepare_strict_event` with the original JSON string or a mapping, then
`ingestion.submit` with the retained request, evaluation time and explicit
projector. Mapping preparation checks its final serialization. Only original
text exposes duplicate members discarded by a prior decoder. Frozen schema-"0"
history keeps its original interpretation. Use `storage.read_raw_events` and
`raw_projection.project_snapshot` for "4". The optional `payload_audit.audit`
is a separate read-only operation. The older path wrappers do not own a
schema-6 deployment configuration for strict submission.

For a pre-existing schema-4/5 source use
`scripts.transition_store.transition_strict_copy` on a consistent snapshot
with a new working path, explicit `projector_version="4"` and `reference="2"`
or `"3"` as applicable. Supply the managed bundle and public repository mapping
for reports. Keep every output outside the source request, policy and
bundle directories. The transition proves pre-existing positions and leaves
discovery disabled.
Maintain one continuing writer. Verify the desired index on an isolated trial
copy before adoption. Only the maintainer can designate a working store.

Schema 6 requires a configured writer for append, publication and rebuild.
A plain SQLite connection cannot supply the enrollment set. Keep the desired
set outside the database. Pass `indexed_projectors={"4"}`,
for example, to `storage.init_db` and explicitly call
`discovery_index.reconcile(conn, as_of=at)` before accepting work on restart.
This operation can rebuild requested pairs and removes disabled indexes.
A strict append makes older discovery versions unavailable on the mixed log.
A committed append can survive failed publication. Retain the request and
recover publication explicitly. Opening or querying never performs recovery.

Use `storage.open_readonly` and the keyword-only projector selector with
`discovery.list_subjects`, `list_mentions`, `find_mention`, `list_properties`
and `list_beliefs`. Check status and staleness before interpreting a page.
Pass the exact query with its continuation or use `read_details` with a live
belief handle. Restart on a changed publication. Use `replay_discovery` for
an explicit raw history and inclusive recording-time cutoff. Use
`scripts.verify_store.verify_discovery` for exhaustive independent comparison.
A live query checks readiness and visible associations. Only exhaustive
verification can detect arbitrary omissions. The [maintainer acceptance
package](design/assignment-001.md) records the development commits, independent
Cloud checks and copy inventory at the Assignment 001 handoff.

## Public ADR source reports

[ADR 0031](decisions/0031-source-report-claims.md) slice 1 records what a pinned
public ADR artifact stated: its literal title, Status and Implementation. These
reports retain exact repository, path, revision, blob, source spans and vocabulary
declaration. Observed-origin verification applies to that report; it does not
verify the embedded proposition as world truth. Contradictory and agreeing
reports retain separate candidates, without a winner or scalar head.

[config/README.md](config/README.md) explains the reviewed public revisions and
the retained vocabulary digest. `nyx.report_policy.ReportDeployment` validates
and freezes the complete bundle before exposing a writer. Policy changes require
restart. Admission belongs to the trusted writer, not caller-controlled
`source.config`; equivalent committed retries return their original pair after
retirement. Replay and publication do not consult current policy.

[scripts/import_adr_reports.py](scripts/import_adr_reports.py) requires
`--store`, `--config`, `--repository`, `--checkout`, `--run-id` and explicit
`--projector-version 1` or `2`. First import also requires `--revision`, one or
more `--path` arguments and explicit `--create` for a new store. `--resume` uses
the same saved run instead of preparing new requests. Complete semantic requests
are flushed and atomically saved at `<store>.imports/<run-id>/requests.json`
before submission. Completion checks publication at the exact log tip and the
expected identities, claims and support; verifier success alone is insufficient.
Re-running a saved run appends nothing. Use a fresh directory under `$env:TEMP`
for a trial store and retain its beside-store manifests for recovery.

`nyx.reports.read_report_details(conn, claim_candidate_ids, *, projector_version)`
preserves input order and returns `publication = {log_position, stale}` plus
reports with each belief's `projected_as_of`, recorded provenance and literal
source location. It reads published state without importing, replaying or
choosing a current winner. An absent candidate raises `KeyError`. A stored
JSON null at that name raises `IntegrityError`. The adapter borrows a caller
transaction, including savepoints. Otherwise it ends its own snapshot on
both success and failure, including with SQLite `autocommit=True`.

[scripts/backup_report_store.py](scripts/backup_report_store.py) provides `backup`
and `restore` commands with required `--projector-version`. Backup uses the
owning connection's SQLite backup API and includes saved requests, frozen policy,
retained definitions, caller-supplied software/policy revision labels and exact
file digests. Restore validates the bundle and historical vocabulary bindings
before creating a fresh destination outside the input bundle. The restored
policy is beside the store at `<store>.policy`. Restore inspects an isolated
temporary copy so SQLite's WAL side files cannot change the captured inventory.
For each captured schema-6 discovery publication it checks the applied prefix,
retained lineage, materialized records and index membership against replay.
Choose a backup path outside the source imports directory. Preserve even
an empty `imports/` directory. Restore verifies the isolated copy and
uses it for all outputs. The destination and its SQLite journal, WAL,
shared memory, request and policy paths must all be free. Keep the bundle
with the corresponding software release.

[tests/test_report_acceptance.py](tests/test_report_acceptance.py) exercises the
finish line for both projectors. The frozen R092 fixture proves renamed paths
remain distinct subjects and ADR numbers never supply identity. Git-report
ingestion/capture (slice 1b), option (b), listing/indexing, and protected storage
under proposed ADRs 0027/0028 remain deferred.

## Install and run the suite

Use Python 3.14, the accepted target in
[ADR 0009](decisions/0009-python-314-re-adopted-as-target.md). The recorded development
runtime is 3.14.2. Package metadata declares `>=3.14`; the suite has been run on
3.14.2, not a matrix of later Python versions.

From a repository checkout, in PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
```

Before using the inspection commands below, activate the environment in each new
PowerShell session:

```powershell
.\.venv\Scripts\Activate.ps1
```

Runtime code uses the Python standard library; the development extra installs
pytest. Run from a checkout: storage currently locates `schema.sql` at the
repository root. The tests create temporary databases and need no model service.
All tests must pass; the suite size is not a fixed acceptance threshold.

The [tracked pre-commit hook](.githooks/pre-commit) runs
`python -B scripts/check_docs.py --fix-none --quiet`. It prints every failure in
full, then one summary line with the failure count, unchecked baseline count,
unchecked count in `design/`, and total unchecked count. With zero failures,
only the summary is printed. Failures block the commit; unchecked findings need
human authority/context review and do not block it. Run the checker without
`--quiet` to see individual unchecked findings and checked totals. `--json` and
`--status` retain their output when combined with `--quiet`.

For a fresh database with discovery disabled, call
`nyx.storage.init_db(path, create=True, indexed_projectors=set())` and close the
returned connection. Supply the explicit set on every schema-6 writer open.
Ordinary opens validate an existing database without creating or stamping it. `nyx.skeleton.record_observation` and
`record_correction` operate on an initialized database.

`init_db` acquires an OS-level writer lock beside the store at `<database>.lock`
before opening SQLite and holds it until connection close or process death.
A second writer refuses before a store write. Use `open_readonly` for preparation
lookups while a path-based skeleton wrapper owns the writer; close any writer
connection before invoking another writer wrapper. Read-only opens neither create
nor acquire the lockfile and remain available while a writer is active.

The writer samples its clock twice under the append lock. Sample 1 checks the tip
and assigns `max(sample_1, tip.recorded_at)`; sample 2 validates that assignment
without advancing it. Exactly 120 seconds of ahead-of-clock skew is tolerated.
A larger skew raises `writer.ClockSkewError` with the reason code, tip ID and time,
observed clock and threshold with units. Every attempt rechecks; recovery has no
latch or acknowledgment. The production threshold is a named constant requiring
an ADR amendment to change. `init_db`'s `clock` and `threshold` arguments are test
seams, not runtime configuration. Fixture/probe clocks are explicitly injected.
The kernel provides no cross-process transport or historical-import
override. The [local service](examples/local/README.md) wraps ordinary
submissions in an isolated application and restores its own disposable
fixtures into fresh directories.

## Inspect an existing store

The `nyx` console entry point is installed by the editable install above. Every
command requires `--db`; there is no default database location. Examples:

```text
nyx belief b-a --db store.db --projector 2 --json
nyx subject s-a --property RAM --db store.db --projector 2
nyx mention m-a --db store.db --projector 2
nyx replay --as-of 2026-09-13T00:00:00Z --db store.db --projector 2 --json
nyx verify --db store.db
nyx status --db store.db
nyx events --since 2026-09-12T00:00:00Z --limit 20 --db store.db --json
```

`python -m nyx.cli` exposes the same commands in the activated environment.
Projector selection defaults to `"0"`; typed subject/mention reads require `"1"`,
`"2"` or `"3"`. Beliefs expose their complete record, including stage-two candidates,
without selecting a scalar head.
`belief` and `subject` accept `--as-of` for explicit historical replay; `replay`
reports a newly projected view and samples the current time once if omitted.
Cutoffs and `events --since` compare offset-bearing recording instants inclusively.
Events retain insertion order; `--limit` takes the first N matching envelopes.
Their output includes envelope metadata only, never payload bodies.

All commands support `--json`. Materialized reads disclose `stale`, applied
progress and append freshness. Replay reports materialization freshness separately
from its reconstructed result. Projector 0 has usable progress when published
through `materialize_pending`; legacy raw-upsert rows lacking that checkpoint
report `stale: null`, `freshness_state: unknown`. No timestamp or lineage comparison
is used to invent missing progress. `status` lists versions with persisted rows,
including append indexes for versions with unpublished state, and their freshness.

`verify` checks the full log's envelope, payload and chain integrity independent
of the selected projector; it does not certify reducer correctness. Integrity
failures propagate their specific `IntegrityError` and a failing exit status.
Unimplemented reads return an explicit explanation with exit status 2. SQLite
operational errors and schema compatibility refusals return exit status 3 with a
single-line diagnostic on stderr and no stdout, in both plain and JSON modes.
Connections use SQLite `mode=ro`, `query_only` and a restrictive authorizer; commands never
publish, rebuild stored projections, initialize or repair the database.

The public storage APIs are `open_readonly` (the same schema validator as
`init_db`), `read_store_metadata`, `read_projection_status`, and the extended
`read_belief_status(..., "0")`. Existing record-returning readers retain their
shapes. Coverage: [test_read_surface.py](tests/test_read_surface.py) and
[test_cli.py](tests/test_cli.py). No write, audit, selftest, retrieval or activation
command is provided.

For independent store inspection, run the standalone
[replay verifier](scripts/verify_store.py):

```powershell
python scripts/verify_store.py --db scratch/demo-p0.sqlite --projector 0 --json
python scripts/verify_store.py --db scratch/demo-p2.sqlite --projector 2 --json
```

It uses the read-only opener and shared hash/Merkle primitives, independently
reconstructing log integrity, projected event coverage and belief contents
without normal readers, validators or reducers. For projectors "2", "3" and "4" it also
rebuilds declared roots from leaves and checks retained historical headers
against independently reconstructed predecessor lineage. Each independent
[map reconstruction](design/assignment-045/README.md) releases its local
recursive helper on return or error. Projectors "3" and "4" additionally
reconstruct transitions and check relation rows against retained candidate
status, ending event and log position. Counts and all
failures are reported; failures return exit status 1.
The independent log audit also checks the shared origin enum, including expiry;
recognized non-observed expiry origins keep their existing treatment. Coverage:
[test_queue13_origin.py](tests/test_queue13_origin.py).
Events beyond validated stored publication progress are reported as pending without failing verification;
the projector-2 seed passes with one pending event. A missing event that progress
claims was applied, or a projected reference absent from the log, fails coverage.
Publication freshness is disclosed separately. Unsupported semantics,
evaluation-only `projected_as_of`, and unavailable historical lineage checks
are explicitly unchecked; this is not an audit of world truth. Coverage is in
[test_verify_store.py](tests/test_verify_store.py) and
[test_forward_verifier.py](tests/test_forward_verifier.py).

Queue 13's `tests/test_queue13_*.py` adds disposable-store coverage for mixed
target sets, report coexistence, timestamps, retries, recovery and version
isolation. [Complete equivalence mutations](tests/test_queue13_ag5.py) exercise
both sides of ADR 0034 §1a; the [projector-2 golden](tests/fixtures/version2_ordinary.json)
freezes a small ordinary log's bytes and roots. [Candidate naming checks](tests/test_queue13_ag10.py)
cover snapshot, storage and CLI reads. These fixtures do not designate a real
store or attest report writer policy or extraction truth.

## Repository layout

| Path | Contents |
|---|---|
| `src/nyx/` | Event types, storage, projection, hashing, validation, and the walking-skeleton APIs. Some broader interfaces remain stubs. |
| [src/nyx/timestamps.py](src/nyx/timestamps.py) | Pure ingestion-time timestamp validation; preserves accepted spellings and is independent of the writer clock. |
| [src/nyx/cli.py](src/nyx/cli.py) | Read-only belief, identity, log, replay, integrity and store-status inspection. |
| [src/nyx/events.py](src/nyx/events.py), [src/nyx/integrity.py](src/nyx/integrity.py) | ADR 0034 transition type constants and shared Layer A integrity admission. |
| [src/nyx/forward.py](src/nyx/forward.py) | Projector 3 ordinary-event dispatch, correction/replacement/expiry reducer, retained relations, complete cross-version comparison and own-lineage verification. |
| [tests/test_forward_projector.py](tests/test_forward_projector.py), [tests/test_forward_correction.py](tests/test_forward_correction.py), [tests/test_forward_replacement.py](tests/test_forward_replacement.py), [tests/test_forward_expiry.py](tests/test_forward_expiry.py), [tests/test_forward_retries.py](tests/test_forward_retries.py) | Equivalence/dispatch, locked eligibility and replay, closed payloads, timestamps, dependency/report refusals, successor chains and retained retries/collisions. |
| [tests/test_forward_reads.py](tests/test_forward_reads.py) | Live/retained indexed and cutoff reads, named details, atomic relation publication and recovery. |
| [tests/test_forward_verifier.py](tests/test_forward_verifier.py) | Independent projector-3 audit, relation/live-status mutation failures, replay prefixes and actual crash recovery. |
| [scripts/transition_store.py](scripts/transition_store.py), [tests/test_store_transition.py](tests/test_store_transition.py) | Source hash/backup, new working-copy migration and every-position equivalence proof; fixture-only source preservation and working-copy backup/restore tests. |
| [tests/test_frozen_reader_compatibility.py](tests/test_frozen_reader_compatibility.py) | Shipped projector-2 validation beyond historical cutoffs, correction refusal and equal-recording-time inclusion. |
| [tests/test_forward_event_types.py](tests/test_forward_event_types.py) | ADR 0034 new-type integrity admission, frozen reduction/append refusal and historical cutoff behavior. |
| [src/nyx/transition_dependencies.py](src/nyx/transition_dependencies.py) | ADR 0035 closed target and reverse-dependency predicate, used by every projector-3 transition at append and replay. |
| [tests/test_transition_dependencies.py](tests/test_transition_dependencies.py) | Every recorded dependency refusal and a witness that ordinary targets are checked. |
| [tests/test_forward_schema.py](tests/test_forward_schema.py) | Version-4 selection refusal, exact working-copy migration, source preservation and transaction rollback. |
| [tests/test_committed_schema_amendment.py](tests/test_committed_schema_amendment.py) | Schema-5 committed constraints, exact two-table row-preserving migration and rollback after rebuilding. |
| `tests/` | Storage, event, projection, correction, and invariant regression tests. |
| `scripts/` | Diagnostic probes, verifier/docs checks, and public ADR import/backup/restore launchers. |
| `config/` | Retained report vocabularies, admitted bindings and reviewed pinned public inputs. |
| `schema.sql` | SQLite schema and append-only triggers. |
| `spec/` | Architecture and implementation specifications, plus supporting documents. |
| `decisions/` | Numbered ADRs; status distinguishes accepted decisions from recorded blockers. |
| `design/` | Unratified design direction, including temporal/activation material. |
| `GAPS.md` | Verified findings and their resolution or implementation status. |
| `AGENTS.md` | Repository authority and contribution rules. |
| `pyproject.toml` | Packaging, development dependencies, and pytest configuration. |

## Decision-to-code map

This is the single navigation map, kept beside the shipped-state overview so code
and test pointers can be updated together. ADRs remain the authority; this table
does not reproduce their decisions or replace their Status/Implementation lines.
Update the relevant row when moving a handler or changing its acceptance coverage.
Pointers use file and symbol names rather than line numbers that shift on edits.

| ADR | Implementation locations | Executable coverage |
|---|---|---|
| [0001](decisions/0001-observation-recorded-resolves-to-verified.md) | [projection.py] `_state_for_origin`, `fold`; [reducer.py] `reduce`; [storage.py] `_append_legacy_locked` refuses unmapped origins before append | [test_walking_skeleton.py](tests/test_walking_skeleton.py), `test_resolved_belief_fields`; [test_legacy_origin_admission.py](tests/test_legacy_origin_admission.py); stage-two `test_unworked_origin_still_refuses` |
| [0002](decisions/0002-payload-stored-plaintext-in-v0.md) | [events.py](src/nyx/events.py) `build_event`; [storage.py] `read_all_events` | [test_walking_skeleton.py](tests/test_walking_skeleton.py) exercises payload round trips; no dedicated plaintext-storage assertion |
| [0003](decisions/0003-genesis-sentinels-and-hash-material-delimiters.md) | [hashing.py] `_SEP`, `idempotency_key`, `event_hash`; [projection.py] `_GENESIS_VIEW_HASH`, `fold` | [test_walking_skeleton.py](tests/test_walking_skeleton.py); stage-two `test_version_zero_golden_bytes_and_no_retrofit` and [version0_ordinary.json](tests/fixtures/version0_ordinary.json) |
| [0004](decisions/0004-correction-appended-supersedes-via-superseding-events.md) | [projection.py] `fold`; [skeleton.py] `record_correction`; [storage.py] `_upsert_legacy_belief` | [test_correction_appended.py](tests/test_correction_appended.py) |
| [0005](decisions/0005-backdated-corrections-fail-loud-pending-semantics.md) | [projection.py] `assert_not_backdated`; [storage.py] `append_submission` | [test_correction_appended.py](tests/test_correction_appended.py), `test_backdated_correction_raises`, `test_backdated_correction_does_not_poison_layer_a` |
| [0006](decisions/0006-occurred-at-comparison-is-instant-based-not-lexical.md) | [timestamps.py](src/nyx/timestamps.py) `validate_timestamp`; ingestion-boundary refusal in [events.py](src/nyx/events.py) `build_event`, [immune.py](src/nyx/immune.py) `stage1_schema_validate`, [ingestion.py] preparers and `submit`, and [skeleton.py] `_record_stage_two`; projection-time comparison in [projection.py] `_instant`, `fold`, `assert_not_backdated` | [test_occurred_at_ordering.py](tests/test_occurred_at_ordering.py); [test_timestamp_ingestion.py](tests/test_timestamp_ingestion.py) boundary refusal and accepted/golden-byte preservation |
| [0007](decisions/0007-payloads-keyed-by-event-id-not-payload-hash.md) | [schema.sql](schema.sql) `payloads`, `idx_payloads_corroboration`; [storage.py] `safe_append_event` | [test_corroboration_payload_identity.py](tests/test_corroboration_payload_identity.py) |
| [0008](decisions/0008-fold-signature-cannot-express-cross-belief-events.md) | Historical blocker; implementation navigation is in row 0014 | No separate handler or test suite for this superseded blocker |
| [0009](decisions/0009-python-314-re-adopted-as-target.md) | [pyproject.toml](pyproject.toml) `requires-python` | Full suite on the documented runtime; no interpreter-version matrix |
| [0010](decisions/0010-projection-parameters.md) | [projection.py] `PROJECTORS`, `project`, `project_snapshot`; [storage.py] `safe_append_event` | [test_projection_parameters.py](tests/test_projection_parameters.py), [test_recorded_at_monotonicity.py](tests/test_recorded_at_monotonicity.py) |
| [0011](decisions/0011-database-schema-versioning.md) | [storage.py] `init_db`, `open_readonly`, `_validate_schema`, `read_store_metadata`; [schema.sql](schema.sql) `schema_meta` | [test_database_schema_versioning.py](tests/test_database_schema_versioning.py); [test_read_surface.py](tests/test_read_surface.py) read-only validation and metadata |
| [0012](decisions/0012-whole-view-equality.md) | [storage.py] `evaluate_whole_view`; [projection.py] `project` | [test_whole_view_equality.py](tests/test_whole_view_equality.py); stage-two `test_complete_incremental_replay_every_prefix_and_recovery` |

In the remaining rows, all named tests are in
[test_reducer_boundary.py](tests/test_reducer_boundary.py), unless another file is
linked. Despite its name, that file covers **bootstrap, candidates, property
identity, refusals, retries, publication, and recovery**, as well as reducer purity
and lineage. Use a named case directly with
`python -m pytest tests/test_reducer_boundary.py::test_bootstrap_mention_only_and_confidence -q`.
These are navigation examples, not a claim that every ADR acceptance case is
implemented; refusal tests and supplied-state fixtures do not establish working
merge, split, approval, or authority handlers.

| ADR | Handler or related implementation | Tests to start with |
|---|---|---|
| [0013](decisions/0013-cross-belief-identity-semantics.md) | [reducer.py] `reduce`, `evidence_event_ids`; [storage.py] typed read functions. Merge/split and successor-resolution handlers are absent. | `test_same_spelling_in_distinct_id_scopes_never_aliases`, `test_typed_reads_never_search_other_id_scopes`, `test_no_head_named_candidate_and_event_evidence_scope`, `test_deferred_events_refuse_both_boundaries` |
| [0014](decisions/0014-cross-belief-reducer-and-hash-lineage.md) | [reducer.py] `Snapshot`, `EventDelta`, `reduce`; [hashing.py] `belief_lineage`, `canonical_set`; [storage.py] `_append_stage_two`, `_publish_delta`, `materialize_pending`, `read_belief_status`, `read_projection_status`, `rebuild_projection` | `test_snapshot_detached_pure_and_no_clock_or_allocation`, `test_snapshot_apply_detached_branches_and_constructor_equivalence`, `test_snapshot_apply_only_serializes_delta_records`, `test_lineage_complete_result_and_pre_event_dependencies`, `test_append_progress_freshness_uses_entity_not_belief_spelling`, `test_atomic_publication_at_every_record_kind`, `test_recovery_ignores_corrupt_snapshot_and_rolls_back_failure`, `test_two_connections_cannot_authorize_against_old_append_position`; [test_canonical_independence.py](tests/test_canonical_independence.py) bounded independent canonical-byte/hash evidence; [test_read_surface.py](tests/test_read_surface.py) legacy freshness/unknown checkpoints; [test_cli.py](tests/test_cli.py) stale and unpublished read disclosure |
| [0015](decisions/0015-candidate-scoped-verification.md) | [reducer.py] `canonical_claim_candidates`, `evidence_event_ids`, `reduce`. Later standing/approval handlers are absent. | `test_same_value_different_standing_and_identity_paths_survive` (supplied-state fixture), `test_no_head_named_candidate_and_event_evidence_scope`, `test_lineage_covers_candidate_contents_with_predecessors_fixed` |
| [0016](decisions/0016-schema-version-2.md) | [schema.sql](schema.sql) `derived_progress`; [storage.py] `_publish_delta`, `_read_snapshot`; current schema selection is in row 0036 | `test_append_progress_freshness_uses_entity_not_belief_spelling`, `test_atomic_publication_at_every_record_kind`; [test_database_schema_versioning.py](tests/test_database_schema_versioning.py) |
| [0017](decisions/0017-schema-version-3.md) | [storage.py] `_validate_schema`; [schema.sql](schema.sql) `projected_*` tables. Current schema selection is in row 0036. | `test_version_two_existing_database_refuses_byte_unchanged`; [test_database_schema_versioning.py](tests/test_database_schema_versioning.py) |
| [0018](decisions/0018-correction-supersedes-candidates.md) | Projector-3 ordinary corrections in [forward.py](src/nyx/forward.py) `reduce_transition`, bounded by ADRs 0034/0035; frozen "1"/"2" refuse in [storage.py] `_append_stage_two` and [reducer.py] `reduce` | `test_deferred_events_refuse_both_boundaries`; [test_forward_correction.py](tests/test_forward_correction.py) one/all/no-target c-A/c-B/c-C cases, retained standing and fresh-candidate correction |
| [0019](decisions/0019-identity-bootstrap.md) | [ingestion.py] `prepare_mention`, `prepare_observation`, `submit`; [reducer.py] `reduce`; [skeleton.py] `record_mention`, `_record_stage_two` | `test_bootstrap_mention_only_and_confidence`, `test_new_mentions_with_identical_text_and_different_actors_are_isolated`, `test_retained_retry_mention_survives_and_no_remint`, `test_writer_lookup_and_skeleton_two_then_one_events` |
| [0020](decisions/0020-multi-user-authority-undecided.md) | No authority-policy handler; [reducer.py] `_fields`, `reduce` and [storage.py] `_append_stage_two` provide current rejection boundaries | `test_no_implicit_support_authority_or_other_candidate_roles`, `test_deferred_events_refuse_both_boundaries`; no authority-model acceptance suite |
| [0021](decisions/0021-bootstrap-link-treatment.md) | [reducer.py] `identity_confidence_ceiling`, `reduce`; [schema.sql](schema.sql) `projected_entity_links` | `test_bootstrap_mention_only_and_confidence`, `test_new_mention_cannot_reuse_identity_or_invent_defaults` |
| [0022](decisions/0022-belief-container-uniqueness.md) | [ingestion.py] `prepare_observation`; [storage.py] `lookup_current_belief_id`; [reducer.py] `Snapshot.current_belief`, `reduce`; [schema.sql](schema.sql) `idx_current_subject_property` | `test_exact_properties_and_current_only_uniqueness`, `test_stale_lookup_duplicate_pair_and_reused_event_id`, `test_writer_lookup_and_skeleton_two_then_one_events` |
| [0023](decisions/0023-stage-two-contract.md) | [ingestion.py] preparation/submission functions; [reducer.py] `reduce`; [storage.py] `_append_stage_two`; [lineage probe](scripts/probe_lineage_scaling.py) | `test_exact_properties_and_current_only_uniqueness`, `test_missing_explicit_claim_contents_refuse`, `test_one_event_same_belief_multiple_claims`, `test_retained_retry_mention_survives_and_no_remint`, `test_deferred_events_refuse_both_boundaries`. The probe is outside the suite. |
| [0024](decisions/0024-no-authoritative-head.md) | [reducer.py] `scalar_belief_value`, `reduce`; [storage.py] `read_belief_scalar`, `read_claim_candidate_value` | `test_no_head_named_candidate_and_event_evidence_scope`, `test_one_event_same_belief_multiple_claims`, `test_cutoffs_time_only_lineage_and_unrelated_beliefs` |
| [0025](decisions/0025-incremental-result-commitment.md) | [merkle.py](src/nyx/merkle.py) canonical trees/proofs; [committed.py](src/nyx/committed.py) version-2 reducer/snapshot; [committed_storage.py](src/nyx/committed_storage.py) indexed loading/publication; [storage.py] dispatch/recovery and version-4 committed representation (current schema selection is in row 0036); [lineage probe](scripts/probe_lineage_scaling.py) | [test_incremental_commitment.py](tests/test_incremental_commitment.py): `test_all_prefixes_replay_storage_independent_roots_and_version_isolation`, `test_write_path_does_not_enumerate_or_rewrite_accumulated_collections`, tree/proof, crash, corruption, concurrency and frozen-byte tests; [schema tests](tests/test_database_schema_versioning.py) |
| [0026](decisions/0026-usage-is-not-evidence.md) | Binding usage/evidence boundary; usage recording remains unimplemented. [committed.py](src/nyx/committed.py) rejects unsupported world-event types. | [test_incremental_commitment.py](tests/test_incremental_commitment.py), `test_deferred_and_usage_events_refuse_both_boundaries`; no usage subsystem acceptance suite |
| [0029](decisions/0029-dream-emission-semantics.md) | Proposed / not implemented. Distinct DreamEmission type, inseparable recall origin, Layer A event-domain reducer inputs and no emission-to-evidence path; recording and operational contracts remain decision-blocked. | No executable Dream acceptance coverage; proposed conformance cases are in ADR 0029. |
| [0030](decisions/0030-sole-writer-and-positional-fields.md) | [writer.py](src/nyx/writer.py) semantic requests, field-complement comparison, OS lock and typed refusal; [storage.py] `init_db`, `append_submission`; [ingestion.py] preparation and `submit`; [skeleton.py] wrappers. | [test_sole_writer.py](tests/test_sole_writer.py): injected clocks/thresholds, inclusive skew boundaries, clamping, semantic retries, field classification, crash/publication recovery, read-only independence, subprocess kill/reacquisition and refusal reporting. |
| [0031](decisions/0031-source-report-claims.md) | [report_policy.py](src/nyx/report_policy.py) frozen deployment/admission; [storage.py] guarded producer routes; [adr_literals.py](src/nyx/adr_literals.py) exact extraction; [report_importer.py](src/nyx/report_importer.py) durable requests/completion; [reports.py](src/nyx/reports.py) named report details; [report_backup.py](src/nyx/report_backup.py) SQLite bundle/restore. Slice 1b remains deferred. | [test_report_policy.py](tests/test_report_policy.py), [test_report_admission.py](tests/test_report_admission.py), [test_adr_literals.py](tests/test_adr_literals.py), [test_report_importer.py](tests/test_report_importer.py), [test_report_reader.py](tests/test_report_reader.py), [reader errors](tests/test_report_reader_errors.py), [test_report_rename.py](tests/test_report_rename.py), [test_report_backup.py](tests/test_report_backup.py), [test_report_acceptance.py](tests/test_report_acceptance.py): complete first-slice matrix and both-projector finish line. |
| [0032](decisions/0032-explicit-stage-two-projector-selection.md) | Explicit stage-two selection in [ingestion.py], [projection.py], [reducer.py], [skeleton.py], [storage.py] and the [lineage probe](scripts/probe_lineage_scaling.py); allowlisted legacy defaults remain "0". | [test_explicit_projector_selection.py](tests/test_explicit_projector_selection.py) scans src/scripts AST parameters and class fields, checks enumerated aliases and exact parser options, and checks omission before work; existing stage-two/frozen-byte suites preserve selected versions. |
| [0033](decisions/0033-projector-0-value-and-verifiability-domain.md) | [integrity.py](src/nyx/integrity.py) `validate_legacy_submission`, called by [immune.py](src/nyx/immune.py) `stage1_schema_validate` and [storage.py] `append_submission`, `_append_legacy_locked`. | [test_legacy_admission_domain.py](tests/test_legacy_admission_domain.py): independent refusal at all three boundaries, unchanged Layer A count/tip, empty strings and all labels, directly inserted numeric history; existing frozen-byte and stage-two suites remain unchanged. |
| [0034](decisions/0034-forward-state-transitions.md) | Projector "3" in [forward.py](src/nyx/forward.py) `Projector`, `reduce_transition`, `assert_semantically_equivalent`, `verify_lineage`; shared committed representation in [committed.py](src/nyx/committed.py)/[committed_storage.py](src/nyx/committed_storage.py); [storage.py] atomic relation publication, `read_claim_candidate_details`, `read_candidate_sets` and recovery; [cli.py](src/nyx/cli.py) current/cutoff sets; [verify_store.py](scripts/verify_store.py) independent audit; [transition_store.py](scripts/transition_store.py) section-10 steps 1-3. | [test_forward_projector.py](tests/test_forward_projector.py), [test_forward_correction.py](tests/test_forward_correction.py), [test_forward_replacement.py](tests/test_forward_replacement.py), [test_forward_expiry.py](tests/test_forward_expiry.py), [test_forward_retries.py](tests/test_forward_retries.py), [test_forward_reads.py](tests/test_forward_reads.py), [test_forward_verifier.py](tests/test_forward_verifier.py), [test_store_transition.py](tests/test_store_transition.py); [frozen readers](tests/test_frozen_reader_compatibility.py), [event types](tests/test_forward_event_types.py); projector-3 [replay](scripts/replay_campaign.py), [crash](scripts/crash_campaign.py) and [mutation](scripts/mutation_campaign.py) campaigns. |
| [0035](decisions/0035-adr-0034-implementation-boundaries.md) | [storage.py] `require_projector_schema`, `migrate_working_copy`, `_validate_schema`, `init_db`; [schema.sql](schema.sql) version-5 relation table and amended committed constraints; [transition_dependencies.py](src/nyx/transition_dependencies.py) `check_transition_dependencies`, invoked by [forward.py](src/nyx/forward.py) for every transition. Report targets refuse at append/replay; report corrections remain deferred. | [test_forward_schema.py](tests/test_forward_schema.py), [test_committed_schema_amendment.py](tests/test_committed_schema_amendment.py), [test_database_schema_versioning.py](tests/test_database_schema_versioning.py), [test_read_surface.py](tests/test_read_surface.py), [test_transition_dependencies.py](tests/test_transition_dependencies.py); [test_forward_expiry.py](tests/test_forward_expiry.py) all-operation dependency matrix; correction/replacement/expiry suites cover report refusals. |
| [0036](decisions/0036-strict-payload-keys.md) | [strict payload](src/nyx/strict_payload.py), [raw projection](src/nyx/raw_projection.py), [schema 6](src/nyx/joint_schema.py), [diagnostic](src/nyx/payload_audit.py), [writer](src/nyx/writer.py) | [strict boundaries](tests/test_strict_boundaries.py), [migration integrity](tests/test_migration_integrity.py), [prefix proof](tests/test_strict_transition.py), [transactions](tests/test_joint_ownership.py), [review regressions](tests/test_strict_review.py) |
| [0037](decisions/0037-o3-mention-discovery.md) | [discovery](src/nyx/discovery.py), [publication](src/nyx/discovery_index.py), [layout](src/nyx/discovery.sql), [verifier](scripts/verify_store.py) | [pages](tests/test_discovery.py), [adversarial cases](tests/test_discovery_edges.py), [audit](tests/test_discovery_audit.py), [crash](tests/test_discovery_crash.py), [restore](tests/test_discovery_restore.py), [work](tests/test_discovery_work.py), [review regressions](tests/test_discovery_review.py) |

[projection.py]: src/nyx/projection.py
[reducer.py]: src/nyx/reducer.py
[hashing.py]: src/nyx/hashing.py
[storage.py]: src/nyx/storage.py
[skeleton.py]: src/nyx/skeleton.py
[ingestion.py]: src/nyx/ingestion.py

## Authority and contribution rules

[AGENTS.md](AGENTS.md) defines the authority order:

1. Accepted numbered ADRs supersede the specifications where they conflict.
2. [NYX_ARCHITECTURE.md](spec/NYX_ARCHITECTURE.md) governs what and why;
   [NYX_V0_IMPLEMENTATION.md](spec/NYX_V0_IMPLEMENTATION.md) governs mechanics,
   including schema, algorithms, defaults, and tests.
3. `GAPS.md` records findings; it does not authorize out-of-scope fixes.
4. `design/` is non-authoritative. It does not authorize implementation, supply
   missing defaults, or supersede accepted decisions.

`CLAUDE.md` was written for a different agent and is explicitly excluded by
AGENTS.md. Implementation must stop at unresolved required decisions rather than
inventing semantics. This README is an entry point, not an additional authority.
