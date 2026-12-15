# Assignment 038 — Two agents with pending corrections

[Regression](../../tests/test_pending_agents.py) ·
[Restore instructions](../../examples/local/RECOVERY.md) ·
[Interruption points](../assignment-035/README.md)

Run `python -B -m pytest -q tests/test_pending_agents.py` from a trusted
source checkout. The only stores are synthetic and disposable.

## Which backlogs can arise?

The earlier backlog asked for a longer pending suffix from one ordinary
writer. The forward append path requires the selected projection at
the preceding tip. The test stops after committing a correction through
`storage.append_submission` on the service's owning connection, before
publication. The same request returns its original pair. A new expiry
raises `ProjectionBehindError` without leaving a transaction open.
A separate reader sees no change to the log or publication.

This is a constraint on that append path. A service restart followed
by a **new** write can reconcile pending work first. Other projectors,
derived rebuilds and externally supplied histories need separate
analysis. This test never manufactures a longer suffix by editing
the database or changing the writer checks.

## Independent recoveries

East uses projector 3 and west uses 4. Each has its own writer. The
same event and candidate IDs refer to different original values, 31
and 39, in the two stores. Both clocks are fixed, so all recording
times tie. Morning sessions publish the label and two readings.
Each night session commits a correction and leaves the subsequent
expiry absent.

| Check on each agent | Tip | Published | Correction | Expiry |
| --- | ---: | ---: | --- | --- |
| After refused append | 4 | 3 | pending | absent |
| After restore and exact retry | 4 | 3 | pending | absent |
| After explicit recovery on the copy | 4 | 4 | published | absent |

Using the other agent's archive digest fails before creating the
destination. The correct digest restores one agent to a fresh home.
A request addressed to its peer is denied. Each copy retains the
original prefix and ordered Layer A rows. The current historical rows
preserve the distinct readings and writing sessions. Publishing east's
correction leaves west's copy pending.

After recovery, both sets of four committed receipts match. Inspecting
the saved expiry separately still returns `attention` and `absent_at_tip`
with `stale` false. That distinction matters when a client lost a reply.
Keep the original requests as well as successful receipts. Neither
report authorizes resubmission. The original stores remain pending and
both archive checksums stay unchanged.

Independent checks also refused a changed session or changed strict
payload spelling without writes. An exact retry required no clock
sample. On other disposable copies, explicitly submitting the previously
absent fifth request after recovery created one event. Its retry added
none. The earlier receipt set then showed one unrepresented event.
Including the fifth receipt restored coverage. The committed regression
keeps the refused expiry absent throughout.

## Validation and continuity

A separate process exited abruptly with both writers holding one
pending correction. Each fresh restore denied the old key and the
peer. An exact retry needed no clock sample. A reader pinned at three
remained there through explicit recovery to four. A distinct authorized
fifth submission and retry ended at five on each copy. The originals
and archive digests remained unchanged.

- [Parent #71](https://github.com/axendo79/ProjectNyx/pull/71) at `f11ff2934de3358b0e487c3fc1b97ee2b20d7279`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/e36b7768d680a62c92841a2393c03fb789d40aee) on `codex/assignment-038`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-038).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on a fresh cumulative validation worktree based on 033
  recorded 3048 passed, 9 skipped in 515.76s (0:08:35). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 15 differences were
  documentation and measurement records.
- Earlier focused checks passed (43). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 84 passed in 8.12s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-038`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/038`. Maintainer integration,
  authority markers and real device acceptance remain separate.
