# Assignment 008 — Referenced candidate missing from the index

[Reader](../../src/nyx/storage.py) · [Regression](../../tests/test_candidate_read_work.py)
· [Earlier comparison](../assignment-006/README.md)

The [forward read rules](../../decisions/0034-forward-state-transitions.md)
require complete live and retained sets. Both the parent and the earlier
unoptimized reader attempted to subscript a missing detail when a belief
still named a candidate. The call failed with an incidental TypeError.
A single guard now treats that internal disagreement like a mismatched
record and raises `ValueError("belief candidate differs from indexed candidate")`.

## Reproduce

Use disposable stores. Run
`python -B -m pytest -q tests/test_candidate_read_work.py`.
For the red comparison apply only the new test diff to the parent. The
fixture commits an ordinary transition history, then uses the tree
operations to change only the global candidate root. An absent leaf and
a present leaf containing JSON null are distinguished before reading.
Both differ from the referenced candidate. The test leaves every event,
belief and ending relation in place.

- The initial harness tried to list discovery handles on a writer. After
  switching to the required read-only connection, 16 cases reproduced
  the same TypeError. With the guard all 30 candidate tests passed.
- Both projectors and both set and discovery paths reject damaged live,
  replaced, corrected and expired candidates. Autocommit releases its own
  transaction, savepoints remain usable and readers report zero writes.
  A genuine missing named detail remains `None`. A missing named value
  retains its KeyError. No change to Layer A, verification, valid query
  results, schemas, recovery or report formats.
- Independent review compared 24 damaged copies. Only absent and JSON-null
  references changed diagnostic. Six healthy CLI and lab subprocess checks
  covered published, historical and absent beliefs with the same store hash
  before and after reads. An empty object still produces a KeyError.
  General malformed-record diagnostics remain a separate follow-up.

## Validation and continuity

- `codex/assignment-008` in `/workspace/ProjectNyx-008` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 41](https://github.com/axendo79/ProjectNyx/pull/41)
  at `d5f0746b508c78e1c1996ee8c2aec6d0a4dd52f6`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/6a5cb0769e969c3d87fa91c365f50c9c7e607ac1) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-008).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx008`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,764 tests in 582.54 seconds.
  The same nine skips as the 2,748-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. All code and tests matched the full-suite tree. The five differences were 007 documentation and display measurements.
- A further 146 reader, client and documentation tests passed on the assembled branch.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
