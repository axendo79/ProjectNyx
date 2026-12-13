# Assignment 001 maintainer acceptance package and development ledger

## Review decision

Review [draft 34](https://github.com/axendo79/ProjectNyx/pull/34) against
the main pin first. [Draft 35](https://github.com/axendo79/ProjectNyx/pull/35)
targets that exact reader branch. It contains slices 01–25, the two separately
authorized reader fixes and the changes from independent Cloud review.

| Question | Evidence and current status |
|---|---|
| What was ratified? | ADRs 0036 and 0037 were accepted jointly. Each authority file still says `Implementation: None`. |
| What was implemented? | The two draft branches contain the named reader corrections, strict projector and schema transition, discovery, replay, independent verifier and copy checks. See the commit receipts below. |
| What was checked independently? | Four separate Cloud reviews exercised reader behavior, strict admission and migration, discovery and offline verification using public history and synthetic stores. The cases and limits are listed below. |
| What needs a maintainer? | Reconcile the two branch tips and local history, evaluate the evidence and decide the two completion markers separately. No working store has been designated. |

This package supplies review evidence only. No authority files changed and
neither draft has been merged. There is no pending semantic decision for
the two reader corrections. No deployment, release or private data access
forms part of this work.

## Delivery receipts

The clean Cloud checkout `/workspace/ProjectNyx` (common directory
`/workspace/ProjectNyx/.git`) and remote main matched
`cc7a0e336fe033bf8c054fd77725126765c92236`. The non-shallow history had
245 reachable commits and passed full Git object verification. The checkout
initially had sample hooks only. A local executable pre-commit launcher runs
`bash .githooks/pre-commit` because the tracked script has mode 100644.
Git tracing confirmed invocation and documentation checks on the reader commit.

The joint V9 receipts are the following verified ancestors of the pin.

| Accepted decision | Ratification commit | Scope |
|---|---|---|
| [0036](../decisions/0036-strict-payload-keys.md) | `50297d7d53e88b2442ab3f5844e7e7bac5fb071a` | Strict profile and shared version contract, narrow 0035 amendment |
| [0037](../decisions/0037-o3-mention-discovery.md) | `1bf92a60fc7abb85614bf0b1783f754b2204c34b` | Public discovery |

Both decisions record ratification on 2026-10-22. The Git commits are dated
2026-10-23. The maintainer separately authorized implementation in Assignment
001 and confirmed continued partial commits with final markers reserved for
the maintainer. No runtime authorization check is implied.

## Reader evidence

Draft 33 at `bd09d84709fc705ea4c96a39107f9495b7783697` supplied the patch
and synthetic cases. All four source fingerprints and patch context matched.
Draft 29 at `c933dbe08e8caa2dd0d7f336b6e8b0b274918e5a` supplied deep-history
evidence only. Neither draft was merged.

On Git 2.56.1, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0, standalone
`pytest -q -rs` failed 24 imports of `scripts`. The README invocation
`python -m pytest -q -rs` passed 2,234 tests on the pin. Four original reader
failures reproduced, then 35 focused tests and 2,242 full tests passed on
the corrected source. The same nine skips cover legacy rebuild (1), ADR 0025
representation (4), ADR 0025 lineage (2) and legacy checkpoint disclosure (2).
The docs checker reported zero failures and 182 unchecked items.
Separate cold read-only opens verified unchanged database bytes on both healthy
and damaged synthetic stores. Existing backup, sole writer, crash and frozen
reader suites passed 84 cases with the legacy rebuild skip.

Reader commit `d4c0af9f6d0b6c9d0843c3d3e8832c1a4e28a23f` on
`codex/assignment-001-reader` is published in [draft 34](https://github.com/axendo79/ProjectNyx/pull/34).
The coordinator reported green CI for that reader change. The two adjacent
findings have separate regression coverage and a follow-up commit in draft 35.

## Contract branch

`codex/assignment-001-contract` stacks on the reader. Follow the
[dependency order](2026-10-14-adr-0036-0037-implementation-plan.md).
The ignored original acceptance drafts were unavailable. Cases in
`tests/test_contract_versions.py` are NEW from S1, T3 and V1–V2.
The 16 new profile checks initially failed on the absent module and four
report guards passed. With the implementation, 188 focused tests passed,
including the unchanged ADR 0032 selector guard.

Slice 01 separated the selector from runtime registration. Subsequent
commits integrated strict preparation, submit, retained appends, publication
and discovery in dependency order. Limited draft 33 signature cases were
bound to the actual O2/O9 APIs. Other new tests are NEW reconstructions from
the accepted clauses and review findings.

## Client and acceptance boundary

Clients must retain named IDs, all candidates, source spans, revision and
staleness. A report verifies what the artifact stated. No client can infer
an exhaustive search or a winner from the named response. A separate future
private Bridge task requires source-only review and separate authorization.
Before local acceptance reconcile the pins, branch ancestry, local divergence,
hooks and patch hashes in isolation. Repeat offline validation on the reconciled tree
before local acceptance. No working store is designated here.

## Development review and reproducibility

[Draft 35](https://github.com/axendo79/ProjectNyx/pull/35) targets the reader
branch. The accepted decisions, development changes and independent signoff
are separate. The maintainer retains final markers and store designation.
No decision or specification change is part of either draft. Use the pinned
commits above and the validation table below for reconciliation.

The installed environment is in the primary checkout. In a detached validation
worktree, activate that environment, set `PYTHONPATH` to the worktree's `src`
directory and run `python -m pytest -q -rs` from its root. Use
`python scripts/check_docs.py --status` for status and
`python scripts/check_docs.py --fix-none` for the documentation gate. The
offline tests use synthetic stores and public tracked history. The temporary
worktrees under `/workspace/scratch` share the Git common directory. The
primary worktree is the sole development branch writer. The migration fix
and subsequent cumulative validation images were compared by file content
before committing. The Git trace records the executable launcher and tracked documentation gate.

### Findings and regression witnesses

- The four draft 33 failures covered malformed JSON for projector 1 and a
  missing candidate-map node for projector 2 under both transaction owners.
  The [reader tests](../tests/test_report_reader_errors.py) also check causes,
  typed errors, missing names, invalid requests, savepoints and Layer A.
  Independent review separately reported stored JSON null versus an absent
  candidate and the named adapter retaining a transaction with
  `autocommit=True`. Both predate draft 33. On `897b610`, four null cases
  raised `KeyError` and four transaction cases saw position 2 instead of 3
  or leaked a subsequent adapter snapshot. All 43 focused reader tests
  passed after the separate ADR 0031 follow-up on draft 35. Draft 34 stays
  pinned to its original scope. The fix probes slot presence only on a
  decoded null and uses explicit SQL cleanup for an owned read transaction.
- Independent review of `0934fdd` identified two migration defects. Ten new
  tests failed, including two late failures in intermediate DDL. The corrected
  migration keys schema objects by type and name, refuses dependent custom
  indexes or triggers and validates both source tables against the old domain
  before writing. [Cases](../tests/test_migration_integrity.py) cover 4 with
  3/4 and 5 with 4, a same-name trigger/index collision and byte identity of
  both closed copies. The focused migration run passed 24 cases. Legacy
  fixtures construct physical 4/5 layouts directly. The 37-case repeat also
  checked schema-6 ownership and layout.
- [Strict transactions](../tests/test_joint_ownership.py) exercise explicit
  driver autocommit, rollback, caller savepoints, retry before readiness and
  restart. The first retry change broke a frozen recovery case. The corrected
  path keeps ordinary recovery on disabled frozen submissions. An enrolled
  retry and strict retrieval can return the original pair without publication.
  [Strict boundaries](../tests/test_strict_boundaries.py) cover locked input
  substitution, unchanged pending state, schema refusal and forged duplicates.
- [Discovery cases](../tests/test_discovery_edges.py) include mention-only
  subjects, equal text in reverse ID order, distinct properties before page
  limits, literal wildcard characters, supplementary Unicode, NFC/NFD,
  restart on mixed histories, invalid descriptors, same-prefix copies and
  rebuilds. All 27 passed. The transition cases check correction, replacement
  and expiry under both eligible versions, compare replay at each prefix and
  forbid writes to unchanged associations. [Audit mutations](../tests/test_discovery_audit.py)
  include equal-count substitutions with production paths disabled.
- [Process death](../tests/test_discovery_crash.py) covers 14 acknowledged
  target boundaries including the pending append, derived write groups,
  rebuild and publication before caller acknowledgment. Each child must reach
  its target before termination. Reopen checks progress, retries the retained
  request and verifies the recovered result independently. A first witness
  targeted insertion of existing progress and was corrected to target update.
  [Restore](../tests/test_discovery_restore.py) includes a damaged index inside
  a digest-consistent bundle and a valid isolated restore with equivalent
  pages after rebuild.

### Independent Cloud review and retests

The final review started on a clean `codex/assignment-001-contract` at
`897b610e4901c0fc9963e1bc42a286e9162f922c` with 2,549 passing tests
and nine skips on record. The original reader branch was left in place.
The implementation writer checked the cumulative source trees against the
tested snapshots. Independent reviewers ran their own probes and used
disposable stores. Their case counts overlap the suite and are reported separately.

| Boundary | Before the correction | After the correction |
|---|---|---|
| [Report reader](../tests/test_report_reader_errors.py) | Eight failures across versions 1 and 2 with and without caller savepoints | 43 focused passes. All 36 combinations of physical schema 4/5/6, projector 1/2, SQLite autocommit true/false/legacy and savepoint present/absent passed independent checks. |
| [Strict writing and transition](../tests/test_strict_review.py) | 13 failures across unowned writes, decodable non-text payloads and nested outputs | 105 focused passes. All nine unowned append, publication and rebuild attempts on versions 2–4 were refused. Both audits rejected eight published or pending strict payload corruptions. Nested outputs left the input usable. |
| [Discovery and verification](../tests/test_discovery_review.py) | 11 failures across genesis residue, invalid access paths, pending transitions and paired restore. One healthy control passed. | 41 focused passes. The verifier checks access paths independently, including table and key order. A later unsupported transition cannot suppress equality checks for an already published prefix. |
| [Historical restore](../tests/test_discovery_review.py) | Two missing superseded headers passed restore despite failed independent audits. A healthy control passed. | 42 focused passes across restore and related review cases. Nine independently damaged bundles on versions 2–4 were refused before any destination appeared. All input inventories and bytes survived. Three controls passed, including stale progress and a rebuild at an alternate time. |

A publication advanced from position 2 to 3 during a named read. The first
call stayed at 2. A caller-owned transaction kept that view until release.
The next independent snapshot saw 3. Independent checks also used a valid
multi-leaf commitment containing a null, compared typed exception identity
and cause, and verified unchanged Layer A rows.

Independent migration controls preserved both closed copies in ten malformed
row and dependent DDL cases. Two legacy histories with duplicate members
survived adoption, replay, retry without writing and strict audit. Independent
verifier probes also exercised 14 scenarios covering genesis, strict content,
stale publications and managed restore, including expected report-policy
refusal. A digest-consistent bundle may still be logically corrupt. Restore
checks retained branch links, superseded lineage, current records, lookup
headers, ending relations and membership for captured discovery publications.
The original evaluation time can differ between publications. It is excluded
from logical lineage equality.

The discovery reviewer built a tied-time log of 15 mentions and eight
observations. Independently sorted UTF-8 keys and distinct scoped properties
matched 249 live and 249 replay pages across versions 2–4. Cases included
literal `%_`, embedded NUL, supplementary characters, composed and decomposed
text, equal-text ties and pagination. The reviewer also checked savepoints,
read-only behavior, stale append, publication advance, same-count replacement,
rollback, recovery, version isolation and explicit disable.

**Verification limit.** O7 checks metadata and returned associations. On
a synthetic copy missing a subject, filtering for current subjects hid the
damaged join and yielded an empty page. The unfiltered query refused and
the O10 exhaustive audit detected the missing row. Use the audit to check
completeness before acceptance. The Cloud checks cover these fixtures only.
They supply no production-store evidence or assessment of private material.

### Public copy inventory and client boundary

Public mention text persists in O3 BLOBs and can remain in database pages,
WAL, rollback journals and free pages. Inventory backup bundles, restored
working copies, exports, serialized caches, response pages, cursors and
operator output. Cursors can contain both search and last-match text. Keep
managed report requests, manifests, policy, vocabulary definitions, artifact
references and software/policy revisions with their verified bundle. Removing
an index makes no erasure guarantee. Queries create no permanent cache or
usage record. Supply the caller-retained enrollment set on every restart.
Exhaustive replay audit is necessary to establish complete membership.

### Bounded public controls and synthetic work

Before the non-ADR cases, the frozen survey at
`a30e94acf0ef86f881a7d68b9d950aa3a6740656` yielded 92 verified public Git
blobs and 253 exact literal spans. Compare whole-blob byte substring matches,
SQLite FTS5 token matches and matching non-title extracted declarations.
The units below are revision entries. Tokenization and capitalization affect
the controls. These counts establish no relevance or memory-quality result.

| Text | Byte substring | FTS5 | Symmetric difference | Declaration substring |
|---|---:|---:|---:|---:|
| Accepted | 74 | 92 | 18 | 71 |
| Proposed | 18 | 27 | 9 | 16 |
| None | 29 | 40 | 11 | 17 |
| Implemented | 13 | 33 | 30 | 8 |

[Raw work observations](assignment-001-work.json) come from
`python -m pytest -q -s tests/test_discovery_work.py` on the runtime above.
Each synthetic event adds one new subject and one mention. The projector-2
prefix page size is two. First means a new read connection, with no OS cache
flush. Repeated means the next call on that connection. Both used the
mention text index. Examined range keys are witnessed by an instrumented
repeat with the same query plan. Key bytes count the visited mention IDs.
Change counts use SQLite total changes across publication and across one
full rebuild, separately. Timing includes concurrent Cloud test load.

| Mentions | Matches | Range keys | VM steps first / repeated | Response bytes | Publication / rebuild changes |
|---:|---:|---:|---:|---:|---:|
| 8 | 2 | 2 | 1493 / 1449 | 961 | 159 / 277 |
| 32 | 2 | 2 | 1613 / 1569 | 965 | 881 / 1577 |
| 32 | 16 | 3 | 1634 / 1590 | 1720 | 881 / 1577 |

Filters can examine additional associations and global property distinctness
can scale with matching rows. These small samples establish neither a latency
threshold nor a constant-work bound. Repeat on isolated synthetic stores
before drawing operational conclusions.

### Implementation validation receipts

Each line identifies a development commit on the stacked branches. The count
is from its full suite. Each run had the same nine skips detailed above.
Documentation gates reported zero failures, with 80 baseline and 102 design
items unchecked. These are implementation receipts. Independent Cloud checks are recorded above. Local reconciliation,
maintainer acceptance and both authority markers remain outstanding.

| Commit | Scope | Passed |
|---|---|---:|
| [`d4c0af9f6`](https://github.com/axendo79/ProjectNyx/commit/d4c0af9f6d0b6c9d0843c3d3e8832c1a4e28a23f) | Normalize candidate storage failures at the named report reader | 2242 |
| [`8ddb87a24`](https://github.com/axendo79/ProjectNyx/commit/8ddb87a24b3afc3a7dc8d5d8e3280d1b74f056da) | ADR 0036 slice 01 — separate explicit V2 profile selectors and record joint receipts | 2264 |
| [`103c14155`](https://github.com/axendo79/ProjectNyx/commit/103c14155247e29f0bf5a26d35ffd36140911bb0) | ADR 0037 slice 02 — supply exact O8 discovery DDL and constraint tests | 2282 |
| [`0934fdd28`](https://github.com/axendo79/ProjectNyx/commit/0934fdd28cf640a8fde0b39800a3616d232c365a) | ADR 0036 slices 02–04 — build the joint layout and migrate distinct copies atomically | 2296 |
| [`dd90b738d`](https://github.com/axendo79/ProjectNyx/commit/dd90b738d7b9e27008636cc9318e7652ffe19210) | ADR 0036 slice 05 — reject repeated decoded payload keys in source order | 2321 |
| [`37f7c251e`](https://github.com/axendo79/ProjectNyx/commit/37f7c251e81bbd7e463a56f62b618af50c97e783) | ADR 0036 slices 06–08 — check raw profiles at admission and verify exact strict-writer retries | 2338 |
| [`e48e7a54c`](https://github.com/axendo79/ProjectNyx/commit/e48e7a54cda976d5ddacde8a9909bd1d0fe16fe7) | ADR 0036 slices 09–10 — replay raw profiles and compare projector 3 and 4 prefixes | 2348 |
| [`c71a95595`](https://github.com/axendo79/ProjectNyx/commit/c71a95595c1ce5dae4d6d7cedf4b4cc020410440) | ADR 0037 slices 11–12 — enumerate complete membership and validate publication anchors | 2359 |
| [`d963e3504`](https://github.com/axendo79/ProjectNyx/commit/d963e3504335486432b79f84949bc3dac2d9b0f3) | ADR 0036 V6/V7 — reject dependent DDL and malformed rows before widening | 2369 |
| [`3c658679c`](https://github.com/axendo79/ProjectNyx/commit/3c658679c467c6079c3ab9015aabdabd846bf0e3) | ADR 0036 V3/V6 — require explicit schema 6 ownership and preserve physical legacy fixtures | 2382 |
| [`657a55c5e`](https://github.com/axendo79/ProjectNyx/commit/657a55c5ed7c5af267cd1599efb05e8f5943afbe) | ADR 0037 slices 13–15 — reconcile enrollment and atomically publish or rebuild selected pairs | 2395 |
| [`7bd90510e`](https://github.com/axendo79/ProjectNyx/commit/7bd90510e48293c811e1c018c5b6cb02d89b676f) | ADR 0036 V2–V5 — integrate strict admission and raw projector 4 with isolated publication | 2399 |
| [`d7e8f95a6`](https://github.com/axendo79/ProjectNyx/commit/d7e8f95a6ac94c7ab09d4db6c9ca6acf2a3a14fe) | ADR 0037 slices 16–20 — serve read-only literal pages, prefix handles and historical replay | 2449 |
| [`7b53ddc65`](https://github.com/axendo79/ProjectNyx/commit/7b53ddc659a85b13a86eec41745ea54326851e44) | ADR 0036 slice 21 — verify recorded strict payloads and projector 4 lineage independently | 2450 |
| [`2ffb53fbf`](https://github.com/axendo79/ProjectNyx/commit/2ffb53fbf29c9d19f6804cb29045dcf4240baf67) | ADR 0037 slice 21 — compare complete index membership against independent replay | 2475 |
| [`1d00f1353`](https://github.com/axendo79/ProjectNyx/commit/1d00f13539fa129bebff75cc027314ceec114d26) | ADR 0036 slice 22 — expose an optional read-only duplicate-key diagnostic | 2479 |
| [`f1082da02`](https://github.com/axendo79/ProjectNyx/commit/f1082da024af898c76bb3f601fc874277be1f871) | ADR 0037 slices 23–25 — validate restored memberships, process death and bounded index work | 2498 |
| [`16c574f0a`](https://github.com/axendo79/ProjectNyx/commit/16c574f0acfc240dbb919da6aedfa2ee880f0047) | ADR 0036 S5/V3/V7 — preserve transaction ownership, pending retries and working-copy proofs | 2513 |
| [`f45fa838c`](https://github.com/axendo79/ProjectNyx/commit/f45fa838c9d6a34e5b7a6b80529d7714d74ee1c4) | ADR 0037 O6–O10 — validate visible joins, cursor structure and mixed restart boundaries | 2541 |
| [`0b2fd2812`](https://github.com/axendo79/ProjectNyx/commit/0b2fd2812fed056a4906c317c84787abce57dbf9) | ADR 0036 S1–S6 — guard strict preparation, wrapper preflight and legacy store refusal | 2549 |
| [`8ee63aaa1`](https://github.com/axendo79/ProjectNyx/commit/8ee63aaa1397f1814abc47d3b7650123c37b1d24) | ADR 0036 adoption and initial validation documentation | 2549 |
| [`897b610e4`](https://github.com/axendo79/ProjectNyx/commit/897b610e4901c0fc9963e1bc42a286e9162f922c) | Original review snapshot with documentation and bounded query observations | 2549 |
| [`fe57d2881`](https://github.com/axendo79/ProjectNyx/commit/fe57d2881083465f6acb1010950ece9f7b721455) | ADR 0031 follow-up — distinguish JSON null and end owned reader transactions | 2558 |
| [`58ca26158`](https://github.com/axendo79/ProjectNyx/commit/58ca2615834cbf5f9d72cff1dc3fad53d48a2863) | ADR 0036 — enforce schema-6 ownership, strict payload text and safe output paths | 2571 |
| [`337dafeb9`](https://github.com/axendo79/ProjectNyx/commit/337dafeb9b0009cdafb2a51c69dd4b442c1c5c2b) | ADR 0037 — check access paths, prefix coverage and paired restore | 2583 |
| [`113b9e7b6`](https://github.com/axendo79/ProjectNyx/commit/113b9e7b6da3429f058190e5bec55341860b8f94) | ADR 0037 — validate retained links and historical lineage during restore | 2586 |

## Reconciliation and maintainer checkpoint

The last implementation commit in draft 35 is `113b9e7b6da3429f058190e5bec55341860b8f94`.
Its tree is `8f7ea2636286afffe26612969f8d2c8a4b3c28ad`. The final package commit updates
only README, GAPS, this ledger and the work observations. The reviewed source
and tests passed both `python -m pytest -q -rs` and a separate
`PYTHONPATH="$PWD:$PWD/src" pytest -q -rs` run with 2,586 passes
and the same nine skips each. Documentation checks and the tracked hook
reported zero failures. The 182 unchecked items remain outside those checks.
Collection retained every one of the original 2,558 test IDs. The 37 additions
comprise 36 new regression cases and one automatic ADR 0032 omission check
for the named reader helper. The final count is 2,595 including skips.
A separate run against the committed implementation passed 145 focused
cases covering readers, migration, ownership, retry, crash, audit and restore.

For a reproducible implementation patch with Git 2.56.1 use

```sh
git diff --binary cc7a0e336fe033bf8c054fd77725126765c92236 113b9e7b6da3429f058190e5bec55341860b8f94 > assignment-001.patch
sha256sum assignment-001.patch
```

Expected SHA-256 is
`538b94de8955bcc5954e7ebcd1015d4dc4da6c9547642b57029e0ac7010ef5ce`.
Applying this patch to a disposable index populated from the main pin
reproduced the implementation tree. Check ancestry and compare the exact
reviewed PR head against the reconciled branch before local acceptance.
Retain separate source backups, rerun the full suite and documentation gate
and audit any proposed working copy independently. Do not apply a patch over
a store or combine this patch with an already applied reader commit.

### Proposed one-line authority changes for maintainer review only

Neither change is staged. If accepted, each belongs in its own maintainer
authority commit. Each hash identifies that ADR's last implementation
commit in the table. Preserve the dependency order of the full stack.

[ADR 0036](../decisions/0036-strict-payload-keys.md)

```diff
-Implementation: None
+Implementation: Complete through (B) commit `58ca2615834cbf5f9d72cff1dc3fad53d48a2863`.
```

[ADR 0037](../decisions/0037-o3-mention-discovery.md)

```diff
-Implementation: None
+Implementation: Complete through (B) commit `113b9e7b6da3429f058190e5bec55341860b8f94`.
```

ADR 0031 slice 1 already has a completion record. The reader corrections
leave slice 1b deferred. No new authority or working-store decision is
requested for the reader.
