# Align unindexed verification with the origin of replay

Zero denotes an empty applied prefix. An event with a nonpositive
position makes that representation invalid. A checkpoint could
identify the correct second or third event while hiding the invalid
start. Even a legacy store without a progress row could pass an
audit that had seen the omitted history.

The [verifier](../../scripts/verify_store.py) inspects the first
entry already read from the ordered log. For any supported projector
an event at or below zero triggers a coverage failure and unknown
freshness. Published and tip positions remain visible. A subsequent
discovery check still audits the inventory and avoids a duplicate
position finding. Strict and enrolled discovery keep their stronger
continuity requirement. Positive gaps on unindexed older stores
retain their prior treatment. No production reader, inferred
publication, fallback or new report field is used.

This is a separate audit correction for the
[replay boundary](../assignment-061/README.md) under
[ADR 0014 sections 8–10](../../decisions/0014-cross-belief-reducer-and-hash-lineage.md).
It does not authorize repair or any change to the completion markers.

## Reproduce

    python -B -m pytest -q tests/test_verify_origin.py tests/test_verify_store.py tests/test_discovery_positions.py

The [focused regressions](../../tests/test_verify_origin.py)
start with matching progress, missing legacy checkpoints and shifted
positive controls. Sixteen failures and four passes became twenty
passes. Positive controls include a shifted but correctly bound
checkpoint under each older projector.

An independent repeat compared 83 synthetic layouts. All 20 prior
inconsistent successes became refusals, including the eight previously
labeled current. All 39 empty or positive controls matched the old
reports. The other 24 malformed cases retained their prior diagnostics.
The command line and both Python entry points agreed.

Another 84 paired discovery comparisons included 42 combinations of
payload and access-path damage. All 72 positive-start reports matched.
Every detected position problem produced a single finding. In 16
already-invalid explicit discovery reports the position finding
appeared earlier. The verifier retains the other findings. These
comparisons concern known synthetic corruptions only.

## Validation and continuity

- [Parent #95](https://github.com/axendo79/ProjectNyx/pull/95) at `dac8b8a54c5ca8ba3712c92b40b679fb729ca926`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/adc9593d46b4a6f4aea6b265d5e4023773b2957c) on `codex/assignment-062`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-062).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 670 passed, 8 skipped in 55.75s. Full
  `python -B -m pytest -q -rs` recorded 3673 passed, 9 skipped in 755.94s (0:12:35).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 36 differences were documentation and measurement files.
  The fresh branch check recorded 1349 passed, 8 skipped in 112.43s (0:01:52)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-062`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `062`. Authority and integration decisions remain separate.
