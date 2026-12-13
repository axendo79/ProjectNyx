# Assignment 013 — Exact indexed candidate identity

[Storage](../../src/nyx/storage.py) · [Collection traversal](../../src/nyx/committed.py)
· [Synthetic cases](../../tests/test_indexed_candidate_identity.py)

## Why a second comparison is needed

[Assignment 008](../assignment-008/README.md) handles a missing global
candidate during set reads. Independent follow-up review found that a
present record could still mislead readers. A rehashed global leaf with
the wrong candidate ID was returned under the requested ID. A JSON null
leaf looked absent. A JSON object with no value could leak KeyError.
Python structural equality also treats `1`, `1.0` and `true` as equal and
does not distinguish `0.0` from `-0.0`. The canonical JSON bytes differ.

Under projectors 3 and 4, a named candidate now follows the global key and
the corresponding key in the candidate's belief on one read transaction.
Both committed values must match exactly. Named queries remain indexed.
The reader inspects the identity, value field and ending shape before
deriving relations. A set read already has the belief-local value, so
it compares that canonical encoding against the indexed leaf without
retraversing the collection. The full belief traversal checks the local
key and containing belief before canonical set construction can erase a
swapped key or collapse duplicate aliases. The same mismatch ValueError
covers both disagreements.

This does not scan for an unknown ID. A genuinely absent global leaf
still yields `None` for a named record or detail and KeyError for a named
value. A valid candidate can itself have a null value. These are distinct
from a present malformed leaf. Unrelated aliases, omitted rows without a
surviving reference and coordinated corruption of both sides still require
independent historical verification. No change to stored bytes, ordinary
writes, schema, report readers, prior selector behavior or eligibility.

## Evidence

Run `python -B -m pytest -q tests/test_indexed_candidate_identity.py`.
For the red comparisons use only the tests on the parent reader. All cases
use freshly generated disposable copies.

- The first 24 damaged cases failed on the old reader, with two healthy
  controls passing. Twenty failed to refuse at least one invalid read and
  four leaked KeyError or TypeError. The changes passed the focused tests.
- An independent 22-copy review reproduced the malformed shapes, numeric
  substitutions and retained-candidate cases. The corrected paths reject
  the 20 malformed present leaves and preserve genuine named-miss behavior
  on the two absent-leaf copies. A separate multi-prefix check included
  NFC/NFD and astral IDs. Named queries required no collection scan.
- That review found key-only reassignments on both the parent and the
  first trial. Renaming, aliasing or swapping local keys produced six
  additional red cases. After the key guard all 76 focused tests passed.
  The final full run below includes that guard. Tests check exact value
  bytes, transaction release, caller savepoint survival, zero writes,
  set and discovery consistency and exhaustive audit refusal.

## Validation and continuity

- `codex/assignment-013` in `/workspace/ProjectNyx-013` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 46](https://github.com/axendo79/ProjectNyx/pull/46)
  at `61fa192c123fcd812b9a47d6eec2d2ff2233738c`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/6be0fed8633723ebd2e62045c84f1dced8ab4148) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-013).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx013`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,842 tests in 686.92 seconds.
  The same nine skips as the 2,810-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. The cumulative validation checkout matched all source and tests. Eleven prior documentation and measurement files differed.
- The initial correction passed 154 reader and property tests. After local key checks, 12 repeated set and detail samples at 16, 64 and 128 events matched the 006 result hashes, root and node counts and relation checks.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
