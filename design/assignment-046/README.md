# Assignment 046 — Restore a pinned collection history

[Recovery commands](../../scripts/intake_recovery.py) · [Tests](../../tests/test_intake_recovery.py)
· [Disposable exercise](../../examples/local/INTAKE.md)

## Scope and trust

Back up a nonempty, separate staging catalog to a new directory.
Restore only to another new directory. There is no operation on
a Nyx kernel store. Use disposable synthetic inputs and stable trusted
ancestors. Provide exclusive control of destination names and keep the
archive closed and immutable during inspection or restore.

Retain the latest receipt for every collection through a separate
trusted channel at capture. Provide all of them to each command and
retain the SHA-256 returned by a successful backup separately as well.
A digest or expected receipt list supplied by a potentially compromised
source cannot establish authenticity or currentness. Hashes are not
encryption. A SQLite copy can contain free space and historical bytes.
Restrict the whole directory. No new privacy or retention policy is
implied. An archive cannot establish the current filesystem state.

## Copy and recovery boundary

The reader opens one source transaction, checks schema and SQLite
integrity, replays the receipt chains, verifies all referenced blobs,
checks for orphans and requires an exact latest receipt map. SQLite
backup reads this pinned view, including committed WAL frames. Do not
copy just the live main file. A later writer can advance the source.
A successful copy establishes only the requested prefix.

The new directory first receives a protected pending database name.
An archive also contains a fixed `ARCHIVE` marker so ordinary staging
commands refuse it. After copying, check the full destination and close
all handles before renaming the pending file to `nyx-intake.sqlite`.
Backups use rollback-journal format and contain no sidecars. Inspection
checks the two-file inventory, regular single-link files, marker,
SQLite read and write versions, digest, exact page extent, schema,
integrity, history and expected receipts. It checks archive bytes again
on success. Only a confirmed closed archive gets an immutable SQLite
open. The recovered destination uses WAL for subsequent captures.

An interrupted transfer can leave a reserved directory without a
published database. It can also finish publication before the caller
receives an answer. Keep the attempt and logs. Never rename a pending
file by hand, reuse the directory or replace the source. Inspect a
published archive only with independently available pins and digest.
If the reply was lost and the digest is unavailable, make a fresh
backup from the trusted source. Verify a recovered catalog against all
expected receipts before use. A failed command can leave a new attempt
directory. No guarantee about power loss, disk controllers, hostile
host processes, network filesystems or directory durability follows.

## Verification

Run `python -B -m pytest -q tests/test_intake_recovery.py`. Independent
tests held a reader at revision 2 and included a committed WAL-only
revision 3 in a 254-page snapshot. A writer published revision 4 after
page 128. Restoration reconstructed the three pinned revisions including
duplicates and removed files. Rescanning reproduced revision 4. Pending
deletes were excluded. Process exits inside the transfer, before
publication and after publication preserved the source. Fresh retries
succeeded. No hardware power failure was simulated.

Review reproduced sidecar creation on rejection of a WAL-mode archive
even with a read-only SQLite connection. Header checks now precede
SQLite. Review also found duplicate digest arguments, trailing damage
and an interrupted database that could itself be ingested. New tests
require refusal. Independent reruns checked all six operation and exit
combinations, 21 invalid digest argument lists, truncation and appended
bytes including a whole extra database, links, unexpected sidecars,
missing history, modified schema and malformed markers. Failed archive
checks left the tested inventories and contents unchanged.

## Validation and continuity

- [Parent #79](https://github.com/axendo79/ProjectNyx/pull/79) at `56ac695c64d62654f405bbd278aeea9637401f91`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/6a1670a1e751d3cb2abcaa6cc2b64e84a3814787) on `codex/assignment-046`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-046).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 142 passed in 5.82s. Full
  `python -B -m pytest -q -rs` recorded 3213 passed, 9 skipped in 536.01s (0:08:56).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source. A subsequent Windows ZIP fixture correction retained all seven byte hashes on Linux and passed separate document tests before the fresh branch check.
  Its 7 differences were documentation and measurement files.
  The fresh branch check recorded 229 passed in 15.78s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-046`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `046`. Authority and integration decisions remain separate.
