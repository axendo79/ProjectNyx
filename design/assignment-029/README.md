# Assignment 029 — Recover two agents at different cutoffs

[Exercise](../../scripts/local_demo.py) · [Tests](../../tests/test_local_rehearsal.py)
· [Operator instructions](../../examples/local/README.md#staggered-backup-rehearsal)

## What a successful test detects

Run `python -IBS scripts/local_demo.py --recovery`. The script creates
a disposable compact home, uses six standard I/O subprocesses and
removes the temporary tree on exit. It accepts no existing paths,
contacts no inference server and starts no listener. Both agents use
the same labels, event IDs, sessions and candidate IDs. Their readings
and projectors differ. The strict input includes leading whitespace.

| Agent | Projector | Events in copy | Events at source | Latest receipts absent | Expected history |
| --- | --- | ---: | ---: | ---: | --- |
| east | 3 | 2 | 4 | 2 | 31 live at the earlier cutoff |
| west | 4 | 5 | 5 | 0 | 39 corrected, 13 live, 14 expired |

Both digest-bound restores must verify, issue disjoint credentials
across all roles and homes, deny the other agent's receipts and match
the receipts selected at backup. Each history must agree with the
original prefix hash, candidate values and statuses, ending event IDs
and supporting event IDs and hashes. Both original logs still match
their full sets of receipts. Neither restore advances publication.

An overall `ok` means this exercise detected the deliberate discrepancy.
East must return `attention` against the later receipts. Its image is
internally consistent and current for its **own** log. Without external
records the two later writes could be missed. `synchronized` is false.
There is no shared recovery point, multi-agent restore, source repair
or automatic replay of missing requests. Receipts and backup digests
here live only for the duration of the process. Real custody and host
protection remain separate operator responsibilities.

## Checks

Run `python -B -m pytest -q tests/test_local_rehearsal.py`.
Two initial tests failed before the new mode. Further negative tests
showed that checking only the same role missed reuse of another
agent's old key, and that a set of statuses missed a swap between two
claims. Both tests now reject the changed result. The service child
also runs without site imports.

An initial full run caught a violation of the ADR 0032 parser guard.
The first draft required a choice of recovery or a projector, leaving
the projector flag itself optional in the parser. The selectable demo
again requires an explicit projector with no default. The exact
`--recovery` invocation runs the fixed pair separately. No arguments,
partial switches and mixed forms fail. The guard and allowlists are
unchanged. The same early draft was in two later validation snapshots.
All affected snapshots require complete reruns before publication.

Independent review exercised a Unicode path with spaces and verified
cleanup, per-agent denial and disjoint keys. Injected faults included
a timeout, a truncated reply after submission, wrong digest, missing
checksum, dropped receipt and cross-role key reuse. Swapping statuses
and changing either a prefix or support hash also failed on the final
implementation. Failures returned only `unavailable` with nonzero exit.
These are synthetic checks on Cloud Linux. Windows and device behavior
need separate confirmation.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 452,312 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.

- Commit `d6ad9796064b73a5c3cacd7e4b0888d25ada9409`
- Archive SHA-256 `5ed10355544beac11c4d70953210327ea6cdcac67c5c86e1ef58ecda1ae9d790`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

The installed rehearsal also reported two restored events out of four
in the east and five out of five in the west. The ordinary demos each
recovered the original reading after restart and returned four mock
replies. The installed inventory still matched afterwards.

## Validation and continuity

- `codex/assignment-029` in `/workspace/ProjectNyx-029` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 62](https://github.com/axendo79/ProjectNyx/pull/62)
  at `40775fc89f67157098e56cdf456c3a9473134848`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/d6ad9796064b73a5c3cacd7e4b0888d25ada9409) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-029).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx029`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,990 tests in 1156.77 seconds.
  The same nine skips as the 2,985-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the corrected cumulative validation checkout. Thirteen earlier documentation and measurement files differed.
- 235 selector and rehearsal tests passed together on the corrected version.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
