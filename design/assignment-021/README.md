# Assignment 021 — Inspect every source after losing the display

[Operator guide](../../examples/local/AGENT.md) · [Display code](../../scripts/context_packet.py)
· [Round-trip checks](../../tests/test_review_pages.py)

In the [015 study](../assignment-015/README.md) every tested single
display missed at least one row with sixteen additional homonyms.
The trusted parent can now offer several short views of the complete
verified result. This changes no retrieval ordering, evidence standing,
retention or authorization. It cannot recover a row missing from storage
or from the upstream result.

## Rehearsal

Run `python -B -m pytest -q tests/test_review_pages.py`. Both projectors
use a disposable standard-profile deployment with identical names,
a near name, a mention without a claim, repeated sources, competing
observations, a correction and an expiry. Back up the first home. Restore
an isolated copy with a fresh capability. Use a separate process and new
reader session to recover the first frame and inspect subsequent frames.
Reassemble the displayed rows and compare their exact JSON, including
event IDs, hashes, source sessions, literal values and ending relations.
The 23-row result is reconstructed in its original order.

The helper partitions complete rows and includes origin, unchecked fields,
query, counts before and after, two budgets and a digest of the source
in each frame. A frame is complete only when it contains every row.
The final frame can have zero remaining rows and still be incomplete
on its own. Before showing even the first page, check that every row
can fit individually. There is no silent skip or truncation. On each
advance, recreate the preceding exact frame from a fresh complete answer.
A different reader session is allowed. Changing a supporting session,
publication, query or display allowance prevents continuation.

Independent checks on both projectors used a 45-event history. The live
deployment's history answer contained 9,885 bytes of evidence lines. The
entire read response occupied 12,283 ASCII bytes with LF. With four items
and 1,800 UTF-8 bytes per display, 12 frames recovered 23 rows. The
earlier replay took 11 frames for 22 rows. The reviewer also tested
foreign frames, incorrect roles, changed requests returning identical
rows, a new reader process, exact-fit and one-byte-short boundaries, and
an advancing tip. The earlier replay's prefix and lines stayed unchanged
after two appends, but its new tip correctly invalidated the old frame.

This is a tradeoff. The parent must retain the exact prior display
securely and obtain a complete answer again after losing local context.
Reading again repeats verification. Each display repeats metadata and
may split a disagreement. The display budget covers only its UTF-8
string. A wrapper, prompt, tokenizer and any framing need their own
allowances. An oversized individual row stops the sequence. The parent
must handle that explicitly. No consumer or external model was evaluated.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 434,519 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.
The installed read-only example returned 1,246 bytes with the original
source on recheck. The checklist demos on projectors 3 and 4 each
recovered the reading after restart and verified four mock replies.
The installed inventory still matched after both demos.

- Commit `d22c53444e5b61d2d92712eba2da43935d998ab3`
- Archive SHA-256 `c55f3e2f20b41e9604a329b51722c2c7a3f17f35a5214f5caf761451cb2cf88a`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Validation and continuity

- `codex/assignment-021` in `/workspace/ProjectNyx-021` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 54](https://github.com/axendo79/ProjectNyx/pull/54)
  at `de9f7b6e692aa3e3c4c259d90264d77a24a8bf9e`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/d22c53444e5b61d2d92712eba2da43935d998ab3) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-021).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx021`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,927 tests in 871.60 seconds.
  The same nine skips as the 2,919-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fifteen earlier documentation and measurement files differed.
- 50 related checks passed, including restart, replay, restored-copy and changed-source cases.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
