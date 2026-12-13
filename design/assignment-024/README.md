# Assignment 024 — Inspect a named local backup before restore

[Operator guide](../../examples/local/RECOVERY.md#check-a-named-backup) · [Recovery code](../../scripts/local_recovery.py)
· [Regression checks](../../tests/test_named_backup.py)

## Interruption

On projectors 3 and 4 an interruption just before the identity manifest
left a database and a matching SHA-256 file. Live verification passed.
Restore failed and so did another backup with the same name. Repeating
the operation under a new label produced a restorable copy. A passing
live check cannot answer whether a specific backup finished.

The new offline `check-backup` command requires the home, agent and
label plus a positive database byte cap. Under the ordinary exclusive
lock it checks the inventory and copies exactly the admitted bytes
before any SQLite open. In external digest mode the selected database
must match the operator's saved backup SHA-256. Internal-only mode is
explicit and reports the absence of that check. Both use the existing
independent audit and exact applied-prefix restoration proof on a
private image. Neither opens the source database with SQLite, initiates
a restore or reconciles pending events. No file, hash, event ID or
exception content is emitted as part of the status report.

Trust the host, input directories, ancestors, interpreter and scratch
space. The usual lock file can remain in the service home. The check
cannot guarantee freshness, provenance of the supplied checksum, or
continued custody across a second command. Portable inspection still
requires the original independent export pin and fixed size. There is
no new mode to restore portable copies with an internal checksum.

## Evidence

Run `python -B -m pytest -q tests/test_named_backup.py tests/test_local_recovery.py tests/test_local_receipts.py`.
Ten initial cases failed on the absent command or function. The final
tests include an empty copy without its live store, a tied-time pending
append, a rehashed omission in the derived mention index, stopped-home
locking, exact size limits and refusal on a failed restore proof.
No Layer A update is necessary to simulate a damaged copy.

An independent review ran 29 direct and 13 CLI checks per selector.
The two-file partial image failed in both modes. A fresh five-event
copy with correction and expiry verified. Tests included missing and
conflicting mode choices, bad names, invalid metadata, a peer identity,
side files, a busy owner and three rehashed damage cases. Inventory,
content and modification times were preserved. Read-only files, a
separate reader and paths containing spaces and Unicode worked on
Cloud Linux. A simulated junction check is not native Windows testing.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 438,030 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.
The installed backup walkthrough confirmed position 2 and restored
the original reading and supporting hash. The runtime inventory still
matched after the restore.

- Commit `d146bee724e2e5cca279e39d632c806d985c99f1`
- Archive SHA-256 `757feaeb1ebfd33230abe6ebf7db2cda6efb57042de907f96413a76805fc77c7`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Validation and continuity

- `codex/assignment-024` in `/workspace/ProjectNyx-024` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 57](https://github.com/axendo79/ProjectNyx/pull/57)
  at `e368ec2d28ea41865b1ac2b4387847a27ae73074`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/d146bee724e2e5cca279e39d632c806d985c99f1) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-024).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx024`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,958 tests in 858.97 seconds.
  The same nine skips as the 2,947-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Seventeen earlier documentation and measurement files differed.
- 48 related receipt, backup and recovery cases passed.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
