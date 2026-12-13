# Assignment 001 development ledger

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
The coordinator reported green CI. Two adjacent findings remain open below.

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
hooks and patch hashes in isolation. Repeat offline validation and independent
review before requesting final markers. No working store is designated here.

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
before committing. The Git
trace records the executable launcher and tracked documentation gate.

### Findings and regression witnesses

- The four draft 33 failures covered malformed JSON for projector 1 and a
  missing candidate-map node for projector 2 under both transaction owners.
  The [reader tests](../tests/test_report_reader_errors.py) also check causes,
  typed errors, missing names, invalid requests, savepoints and Layer A.
  Independent review separately reported stored JSON null versus an absent
  candidate and the named adapter retaining a transaction with
  `autocommit=True`. Both predate draft 33 and remain open. The strict and
  discovery tests cover their own API boundaries.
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

### Implementation validation receipts

Each line identifies a development commit on the stacked branches. The count
is from its full suite. Each run had the same nine skips detailed above.
Documentation gates reported zero failures, with 80 baseline and 102 design
items unchecked. These are implementation receipts. Final independent
acceptance, local reconciliation and both authority markers are outstanding.

| Commit | Scope | Passed |
|---|---|---:|
| [`d4c0af9f6`](https://github.com/axendo79/ProjectNyx/commit/d4c0af9f6d0b6c9d0843c3d3e8832c1a4e28a23f) | Normalize candidate storage failures at the named report reader | 2242 |
| [`8ddb87a24`](https://github.com/axendo79/ProjectNyx/commit/8ddb87a24b3afc3a7dc8d5d8e3280d1b74f056da) | ADR 0036 slice 01 — separate explicit V2 profile selectors and record joint receipts | 2264 |
| [`0934fdd28`](https://github.com/axendo79/ProjectNyx/commit/0934fdd28cf640a8fde0b39800a3616d232c365a) | ADR 0036 slices 02–04 — build the joint layout and migrate distinct copies atomically | 2296 |
| [`dd90b738d`](https://github.com/axendo79/ProjectNyx/commit/dd90b738d7b9e27008636cc9318e7652ffe19210) | ADR 0036 slice 05 — reject repeated decoded payload keys in source order | 2321 |
| [`37f7c251e`](https://github.com/axendo79/ProjectNyx/commit/37f7c251e81bbd7e463a56f62b618af50c97e783) | ADR 0036 slices 06–08 — check raw profiles at admission and verify exact strict-writer retries | 2338 |
| [`e48e7a54c`](https://github.com/axendo79/ProjectNyx/commit/e48e7a54cda976d5ddacde8a9909bd1d0fe16fe7) | ADR 0036 slices 09–10 — replay raw profiles and compare projector 3 and 4 prefixes | 2348 |
| [`d963e3504`](https://github.com/axendo79/ProjectNyx/commit/d963e3504335486432b79f84949bc3dac2d9b0f3) | ADR 0036 V6/V7 — reject dependent DDL and malformed rows before widening | 2369 |
| [`3c658679c`](https://github.com/axendo79/ProjectNyx/commit/3c658679c467c6079c3ab9015aabdabd846bf0e3) | ADR 0036 V3/V6 — require explicit schema 6 ownership and preserve physical legacy fixtures | 2382 |
| [`7bd90510e`](https://github.com/axendo79/ProjectNyx/commit/7bd90510e48293c811e1c018c5b6cb02d89b676f) | ADR 0036 V2–V5 — integrate strict admission and raw projector 4 with isolated publication | 2399 |
| [`7b53ddc65`](https://github.com/axendo79/ProjectNyx/commit/7b53ddc659a85b13a86eec41745ea54326851e44) | ADR 0036 slice 21 — verify recorded strict payloads and projector 4 lineage independently | 2450 |
| [`1d00f1353`](https://github.com/axendo79/ProjectNyx/commit/1d00f13539fa129bebff75cc027314ceec114d26) | ADR 0036 slice 22 — expose an optional read-only duplicate-key diagnostic | 2479 |
| [`16c574f0a`](https://github.com/axendo79/ProjectNyx/commit/16c574f0acfc240dbb919da6aedfa2ee880f0047) | ADR 0036 S5/V3/V7 — preserve transaction ownership, pending retries and working-copy proofs | 2513 |
| [`0b2fd2812`](https://github.com/axendo79/ProjectNyx/commit/0b2fd2812fed056a4906c317c84787abce57dbf9) | ADR 0036 S1–S6 — guard strict preparation, wrapper preflight and legacy store refusal | 2549 |

For the code and test snapshot before the final documentation receipts,
`git diff --binary cc7a0e3 0b2fd28` yielded SHA-256
`f0f1df5781079bb92ccfdd879b8a7e822bb6701a5294ef703c4d00e273eff6c0`
with the Git version above. Draft 35 includes the reader in its ancestry.
Review draft 34 first. Preserve commit identities when reconciling the two
branches. Repeat full offline validation against the reviewed tree before
designating a working copy. Neither draft authorizes a merge or deployment.
