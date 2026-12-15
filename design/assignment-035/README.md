# Assignment 035 — Interrupted recovery on a verified copy

[Process test](../../tests/test_interrupted_recovery.py) ·
[Prior batch interruptions](../assignment-031/README.md) ·
[Recovery guide](../../examples/local/RECOVERY.md)

Run `python -B -m pytest -q tests/test_interrupted_recovery.py` from
a source checkout with pytest installed. All homes are disposable.

## What can a reader see?

The first session names a subject. The second records two readings
and a correction. All four events have the same recording time. A
synthetic interruption leaves the correction committed but unpublished.
The parent saves an archive and binds each restore to its SHA-256.
A separate uninterrupted recovery provides the expected final state.

On each fresh copy, a child process runs the ordinary offline recovery.
Test-only instrumentation reads the transaction and exits immediately
with code 81 and no service response. These observations agreed on
projectors 3 and 4. The progress and discovery columns report the
child's view. The last column comes from a separate, newly opened reader.

| Exit point | Transaction open | Applied | Discovery position | Ending rows | Visible position |
| --- | --- | ---: | ---: | ---: | ---: |
| Cleared enabled index | yes | 3 | none | 0 | 3 |
| Rebuilt two events | yes | 2 | 2 | 0 | 3 |
| Entered COMMIT trace callback | yes | 4 | 4 | 1 | 3 |
| Commit returned, reply lost | no | 4 | 4 | 1 | 4 |

A reader pinned before recovery kept the complete prior view throughout.
After each exit the test inspects the saved request, verifies historical
attribution and compares every table with the appropriate complete
snapshot, including duplicate counts. An explicit recovery on that
copy must then match the uninterrupted result. The test also compares
ordered event and payload rows with row IDs, every original table and
the original archive digest. It uses permitted reads without expanding
the read-only SQL allowlist.

A separate Cloud check held each child at its exit marker. A second
owner could acquire neither the service lock nor the store writer lock
until the child died. Both could be acquired afterwards. That timing
check is independent of the eight committed regression cases.

## Operator consequence

A missing reply does not establish whether publication advanced. Inspect
the prefix and the retained request in a fresh reader. Preserve the
original and the trusted digest. Rehearse recovery on a verified copy
and verify it before making any decision about use. These are Linux
process exits. Power loss, filesystem durability and other operating
systems still need separate evidence.

## Validation and continuity

A separate Cloud Linux process test exercised a tied pending expiry
after seven published events. During the second relation insert,
fresh and pinned readers still saw seven events and five endings.
After a committed recovery lost its reply, fresh readers saw eight
and six. The pinned reader remained at seven, including through
another recovery. Ordered Layer A rows and the archive digest matched
on both projectors.

- [Parent #68](https://github.com/axendo79/ProjectNyx/pull/68) at `7569b002745405a54b28178aa1f38247ae2ed878`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/5eb99efd8a4c40573a5ddd4d3dd48bdbc78b7ce0) on `codex/assignment-035`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-035).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on the preserved pre-pause trial
  recorded 3034 passed, 9 skipped in 1024.74s (0:17:04). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 20 differences were
  documentation and measurement records.
- Earlier focused checks passed (53 related and 8 final). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 91 passed in 13.10s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-035`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/035`. Maintainer integration,
  authority markers and real device acceptance remain separate.
