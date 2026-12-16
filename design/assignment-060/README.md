# Refuse an invalid first event during live discovery

A single unprojected event at position zero or a negative position
could produce a fresh empty page. An offset positive first position
could produce stale success despite an unusable starting anchor.
Nine deliberately altered copies across projectors 2, 3 and 4
reproduced the problem. The corresponding three valid controls were
correctly labeled stale.

[ADR 0037 O6–O8](../../decisions/0037-o3-mention-discovery.md) requires
valid anchors before continuation or scope checks. The shared
[anchor reader](../../src/nyx/discovery_index.py) retains metadata,
profile and readiness precedence, then reads at most the first event.
A nonempty discovery log must start at position one. Both positive
cursor identities must have nonempty text IDs and lowercase SHA-256
syntax. A malformed anchor reports unavailable. An SQLite text read
failure yields invalid index. No response contains a purported page
on refusal. Ready genesis and valid unpublished appends retain their
distinct outcomes.

[Live pages](../../src/nyx/discovery.py) reuse that first event for the
existing cursor. Detail handles now receive the same validation before
restart or success. There is no full-log fallback, payload read,
repair or cache. Interior gaps, missing rows, a syntactically valid
but incorrect hash and historical completeness still require
[explicit verification](../assignment-058/README.md).

## Reproduce

    python -B -m pytest -q tests/test_discovery_start.py tests/test_discovery_work.py

[Regressions](../../tests/test_discovery_start.py) initially showed
15 failures and one pass. A position-only correction passed those
tests. Independent review found that malformed text could escape
through detail reads and that malformed digest text could create
an unusable cursor. A further 24 tests exposed those cases. All
40 passed after the revision.

Independent checks used synthetic stores with 0, 1, 8, 9 and 64 events.
All 456 healthy pages, including 252 continuation tokens, and all 78
details matched the preceding revision by encoded length and digest.
The 48 empty pages used unchanged SQLite VM steps. In this sample
408 nonempty pages added one step with no extra statement. Detail
reads added one statement and 13 steps. Both automatic transactions
and caller savepoints survived. No payload query was observed.

Additional checks covered 42 malformed layouts, 21 mixed-profile
cases and 75 metadata failures. Page and detail refusals agreed on
48 invalid anchors, 24 invalid indexes and three invalid genesis
records in the metadata group. Three malformed schema versions
refused during read-only open. These measurements cover specific
Cloud examples. No general bound on SQLite plans follows.

## Validation and continuity

- [Parent #93](https://github.com/axendo79/ProjectNyx/pull/93) at `033209d85e507925724cf33ff353b3836d60afa2`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/29c38fea0fd241b99c595eb184050eda97081be8) on `codex/assignment-060`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-060).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 551 passed, 8 skipped in 70.01s (0:01:10). Full
  `python -B -m pytest -q -rs` recorded 3609 passed, 9 skipped in 738.47s (0:12:18).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 34 differences were documentation and measurement files.
  The fresh branch check recorded 1010 passed, 8 skipped in 88.62s (0:01:28)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-060`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `060`. Authority and integration decisions remain separate.
