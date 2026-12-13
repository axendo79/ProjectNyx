# Assignment 025 — Restore the selected named image

[Walkthrough](../../examples/local/README.md#backup-restore-and-investigate-interruption)
· [Trust boundary](../../examples/local/RECOVERY.md#restore-the-checked-image)
· [Checks](../../tests/test_named_backup.py)

## Why a second command needs its own check

Two named snapshots can both be healthy and still describe different
recovery points. After checking one label, an independent synthetic
trial exchanged it for another valid snapshot. The original home restore
then used the new contents. That command accepts a label without an
expected digest. It retains its existing behavior.

The new `restore-backup` command requires a previously saved backup
SHA-256, a database size cap and a fresh destination. It shares the
named inspection checks and uses the verified private image for the
entire restore. The archive is copied before SQLite opens anything.
It checks the selected digest before auditing and rebuilding the exact
applied discovery prefix on another private copy. Initialization uses
the ordinary single-agent restore and fresh credentials. No published
state is advanced. A failed restore can leave a partial destination.

The digest binds only the source database. Check the operator-controlled
home, projector, identity and profile separately. Neither the name nor
the file size proves origin or freshness. Protect the home, all ancestors,
temporary storage, receipt and host. These controls do not address
malicious host access. The portable independent pin remains mandatory
for the separate source-home-loss procedure.

## Evidence

Six regressions first failed because the bound restore was unavailable.
Run `python -B -m pytest -q tests/test_named_backup.py tests/test_local_recovery.py`.
Cases include two real snapshots, fresh keys, a missing or wrong
expected digest, a nested or existing destination, tied timestamps,
a pending append and exact retry after restore.

Independent synthetic review used projector 3 compact and projector 4
standard with four events at a shared recording time. The earlier image
had three published. Both the original and the fully published image
passed internal inspection. The switched label with the old digest
failed before SQLite or destination creation. Switching after verification
still restored the earlier staged image. Payloads including whitespace
in strict input and event hashes survived. Exact retry preserved the
pending state and explicit recovery reached four published on the copy.

In a second comparison, two valid images with different readings used
exactly 286,720 bytes each and had identical two-event publication
counts. The original digest rejected the switched label on both
projectors. The reviewer also checked the busy-home refusal, fresh
destination requirement, interrupted initialization, invalid selectors,
byte cap, CLI and profile limits.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 439,327 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.
The installed backup walkthrough confirmed position 2 and restored
the original reading and supporting hash. The runtime inventory still
matched after the restore.

- Commit `59ea747ca43ee741c69a327259cda69ea3a0f2ea`
- Archive SHA-256 `2872cbb29774b78b3152f0328b912231ecc514821e056d40a3ae24e0c0d0b32c`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Validation and continuity

- `codex/assignment-025` in `/workspace/ProjectNyx-025` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 58](https://github.com/axendo79/ProjectNyx/pull/58)
  at `b84a4caccd1ecd179b1078d33c08633af9819f48`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/59ea747ca43ee741c69a327259cda69ea3a0f2ea) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-025).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx025`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,964 tests in 861.43 seconds.
  The same nine skips as the 2,958-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fourteen earlier documentation and measurement files differed.
- 35 related named and portable recovery checks passed.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
