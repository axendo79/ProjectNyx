# Assignment 036 — When complete evidence will not fit

[Parent guide](../../examples/local/AGENT.md#diagnose-a-budget-refusal) ·
[Probe](../../scripts/probe_parent_limits.py) · [Regression tests](../../tests/test_parent_limits.py)
· [Four measurements](results.jsonl)

A small input can lead to an unanswerable request. Each synthetic
submission fit the local service. The largest was 16,867 UTF-8 bytes.
The parent refused every incomplete result without returning a
partial row, a partial answer or a suggested replacement query.

## Reproduce from the source checkout

```bash
for profile in compact standard; do
  for v in 3 4; do
    python -IBS scripts/probe_parent_limits.py --profile "$profile" --projector-version "$v"
  done
done
```

This uses the in-process supervisor, real SQLite writes, fresh audited
reads in a later session and offline request encoders. No listener or
inference endpoint runs. The fixed writer clock is set before opening
the writer. Projector 4 receives raw payload text. Independently formed
rows use supplied labels, values, event order and returned hashes.
The probe checks complete line bytes including support and compares
the database digest before and after the reads.

## Observations

Both projectors returned these counts. Byte totals for the first three
rows include the entire expected answer, even when the actual parent
returned no evidence. The fourth row is the successful UTF-8 context.
The last row includes the query, metadata, escaping and terminating LF.

| Input or output | Compact | Standard |
| --- | ---: | ---: |
| One more matching subject than allowed | 4,001 | 14,704 |
| One more candidate than allowed for one subject | 3,879 | 14,246 |
| Single row joining a long mention with a long value | 8,623 | 33,199 |
| Complete row with an astral character repeated in its value | 4,526 | 16,814 |
| ASCII parent frame for that complete row | 13,497 | 50,364 |

- In the first two cases the supervisor returned 8 of 9 or 32 of 33
  candidates. The parent returned `incomplete`. Increasing the item
  limit above the profile returned `limit`. An independently known
  subject recovered the last homonym with its support and prefix.
  It could not resolve the second case.
- Two separately admitted events produced the third row. The supervisor
  omitted the entire row. An exact query, a subject restriction and a
  short literal prefix with that restriction all failed to fit.
  A review page refused the incomplete answer. Prompt assembly also
  refused the raw truncated service result.
- The fourth case succeeded at exactly the measured frame size and
  failed one byte below it. All four mock adapter configurations refused
  to build the expanded prompt within their profile budgets. These are
  byte counts. Token counts and hardware behavior remain unmeasured.

Independent checks also observed a complete answer at the exact item
cap, a changed prefix after adding one subject and an oversized first
row concealing a smaller second row. An allowed request for the smaller
subject alone succeeded. No selection, paging or service limits changed.
A narrower successful answer only covers its stated scope.

## Validation and continuity

A new independent exercise on both projectors and profiles measured
432 UTF-8 evidence bytes and 1,227 frame bytes with the newline. Each
exact limit admitted the reply and one byte less refused it. All 16
adapter, profile and projector combinations accepted the exact prompt
cap and refused one byte over. Instruction-like text stayed in data.
A changed prefix refused and the database digest remained unchanged.

- [Parent #69](https://github.com/axendo79/ProjectNyx/pull/69) at `2e65e0f48b399149f014683354c8308c7787dbbf`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/35ffc48002ce1165ef075cdfd1a03dbdbaa3a1df) on `codex/assignment-036`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-036).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on the preserved pre-pause trial
  recorded 3039 passed, 9 skipped in 1068.71s (0:17:48). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 21 differences were
  documentation and measurement records.
- Earlier focused checks passed (261). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 88 passed in 14.28s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-036`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/036`. Maintainer integration,
  authority markers and real device acceptance remain separate.
