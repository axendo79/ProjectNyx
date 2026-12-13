# Assignment 027 — Compare successful replies at one verified snapshot

[Operator walkthrough](../../examples/local/README.md#backup-restore-and-investigate-interruption)
· [Interpretation](../../examples/local/RECOVERY.md#compare-replies-across-sessions)
· [Tests](../../tests/test_compare_receipts.py)

## Why compare the original replies

One synthetic history had five tied events in four sessions. Four
were published and a committed expiry was pending. Published session
listings omitted that last event. A replay at the shared cutoff included
it. Both were correct for their respective views. Five separate event
reads needed five audits, potentially spanning different publications.
Two strict stores could even have identical committed envelopes yet
different original JSON whitespace. The existing event hash commits to
the canonical payload hash and does not distinguish those spellings.

The offline check requires the selected home's agent writer key, the
operator's total byte cap and independently retained successful write
responses. It first parses bounded JSON Lines, rejects wrong roles and
conflicting duplicates, and retains per-ID comparisons in memory.
A single read transaction covers the independent verification,
attribution, applied position and two table scans. There is no database
access per receipt. The comparison uses temporary SHA-256 digests of the
complete envelope and payload objects serialized by the client, preserving
nested string contents. It accepts the two existing unredacted flag
representations, false and integer zero. The original writer session
also has to agree. No expected value comes from the destination.

The result separates missing, changed and unrepresented events, and
reports overall publication and matched pending counts. It deliberately
ignores the prior reply's transient publication observations and retry
flag when comparing committed facts. No event content, key, ID or
payload hash appears in its output. No retry, reconciliation or repair
is performed. Failed batches with committed prefixes still require
[original-frame review](../assignment-014/README.md).

## Evidence

Run `python -B -m pytest -q tests/test_compare_receipts.py tests/test_named_backup.py tests/test_local_receipts.py tests/test_local_recovery.py`.
Five cases first failed on the unavailable function and CLI. Two further
tests verify the input bound before database access and publication
advancing between capture and comparison. Both role and damage failures
are redacted. Synthetic restored homes retain pending state until
explicit recovery on the copy.

Separate review used actual service process replies on both projectors,
including a batch, exact retries, four sessions and a tied expiry.
5 distinct events matched and 2 duplicates were counted separately.
Publishing in another process during inspection left the first audit
at 4 of 5 published. The next comparison saw all 5. A same-count
substitution, mismatched payloads and writer sessions, strict whitespace,
CRLF, exact 524,288-byte reply and one byte over, total input and access
checks also passed. No external receipt is self-authenticating. A set
that omits both a newer event and its receipt cannot show what was lost.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 446,005 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.
The installed backup walkthrough confirmed position 2 and restored
the original reading and supporting hash. The runtime inventory still
matched after the restore.

- Commit `7d0826d0005cf2ff008d85d062aebc86b7e0589c`
- Archive SHA-256 `3d8c8b454376106ceeabc16a1634cb08049a188d996f056ad6d882e32a5728b2`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

The installed operator walkthrough compared both saved responses after
restoring the named image. Both matched, with no pending, missing,
unmatched or unrepresented events. One unchecked audit item remained
disclosed.

## Validation and continuity

- `codex/assignment-027` in `/workspace/ProjectNyx-027` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 60](https://github.com/axendo79/ProjectNyx/pull/60)
  at `e928a791e6d65f75e54c722f1ec3bee4421632f2`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/7d0826d0005cf2ff008d85d062aebc86b7e0589c) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-027).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx027`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,981 tests in 1048.17 seconds.
  The same nine skips as the 2,974-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fourteen earlier documentation and measurement files differed.
- 61 targeted receipt and recovery checks passed.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
