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
Independent review remains pending.

## Contract branch

`codex/assignment-001-contract` stacks on the reader. Follow the
[dependency order](2026-10-14-adr-0036-0037-implementation-plan.md).
The ignored original acceptance drafts were unavailable. Cases in
`tests/test_contract_versions.py` are NEW from S1, T3 and V1–V2.
The 16 new profile checks initially failed on the absent module and four
report guards passed. With the implementation, 188 focused tests passed,
including the unchanged ADR 0032 selector guard.

Slice 01 separates new-envelope selection from recorded-profile decoding.
Neither this selector nor the discovery guard registers projector 4 or
enables schema 6. The strict preparation, submit and append selectors must
be exercised at their actual boundaries in slices 06–08. The five live
operations and historical replay require keyword-only projectors in slices
16 and 20. Bind the limited draft 33 O2/O9 cases there. The existing
specialized report importer and reader remain restricted to 1 and 2.

## Client and acceptance boundary

Clients must retain named IDs, all candidates, source spans, revision and
staleness. A report verifies what the artifact stated. No client can infer
an exhaustive search or a winner from the named response. A separate future
private Bridge task requires source-only review and separate authorization.
Before local acceptance reconcile the pins, branch ancestry, local divergence,
hooks and patch hashes in isolation. Repeat offline validation and independent
review before requesting final markers. No working store is designated here.
