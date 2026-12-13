# Assignment 002 development record

[Run the memory lab](../../examples/README.md) · [Review measurements](evaluation.md) ·
[Check recall and Bridge criteria](criteria.md)

## Scope and parent

The maintainer accepted the Assignment 001 **development candidate**
`c89a193c1e30d0f483d3c7b3e7a2d708f0f47338`. Assignment 002 starts there in
`codex/assignment-002`. Its worktree is `/workspace/ProjectNyx-002`, with
common Git directory `/workspace/ProjectNyx/.git`. Full history, clean start,
the executable pre-commit wrapper and its tracked target were checked.
The public main pin was `cc7a0e336fe033bf8c054fd77725126765c92236`.
The reader branch stayed at `d4c0af9f6d0b6c9d0843c3d3e8832c1a4e28a23f`.

The [previous handoff](../assignment-001.md) remains the record for that work.
The separate marker worktree stayed at the accepted candidate. Its staged
0036 full-index diff SHA-256 is
`9590d130bef69139ae056cf3a1f257676ac9b8588e85201e22121601d464c154`.
All eleven archived integration files verified against their original
checksums, including the proposed 0037 patch. Assignment 002 contains no
authority edits. Neither these results nor a passing check commits the markers.

## Validation ledger

Python 3.14.2, SQLite 3.50.4, pytest 9.2.0 and Git 2.56.1 ran on the
published Linux Cloud workspace. The project virtual environment supplied
the interpreter. Each validation tree selected its own source first.
The starting docs status located the accepted chain and unresolved questions.

Run `python -m pytest -q -rs` from the root. Each cumulative implementation
snapshot ran the entire suite with slow-test reporting. Independent validation
trees allowed long runs to overlap. Before each commit, all tracked and new
non-ignored file contents were compared against the tested snapshot by SHA-256.
The docs checker, staged status, diff, whitespace check and normal repository
pre-commit hook were required for each commit. Scratch logs of superseded
client prototypes are excluded from the table.

| Snapshot | Commit | Passed | Skipped | Elapsed (s) |
| --- | --- | ---: | ---: | ---: |
| Accepted parent | [`c89a193c1e`](https://github.com/axendo79/ProjectNyx/commit/c89a193c1e30d0f483d3c7b3e7a2d708f0f47338) | 2586 | 9 | 1034.44 |
| Complete map audit and routes | [`45cad400a5`](https://github.com/axendo79/ProjectNyx/commit/45cad400a564af2585c0c03a2345f83549698245) | 2595 | 9 | 1189.13 |
| Report copy consistency | [`e8672d24a4`](https://github.com/axendo79/ProjectNyx/commit/e8672d24a445bfd4db1ee37f301cdb374ae9c142) | 2603 | 9 | 1199.92 |
| Reader snapshot ownership | [`c9db2ffc75`](https://github.com/axendo79/ProjectNyx/commit/c9db2ffc751779a9e90fc838a5f2799dafc7f64c) | 2616 | 9 | 1199.87 |
| Reserved output names | [`dd7d1db928`](https://github.com/axendo79/ProjectNyx/commit/dd7d1db92815ba1c407d770a50bb46c0c0f016b9) | 2618 | 9 | 1090.13 |
| Memory lab and retrieval probe | [`4ec361786e`](https://github.com/axendo79/ProjectNyx/commit/4ec361786eca2c718cd24d4cfd57a5f809fa88aa) | 2633 | 9 | 731.62 |

All runs kept the same nine skips. One legacy crash case uses
`materialize_pending` in place of the snapshot rebuild. Four cases exercise
only the ADR 0025 representation, two exercise only ADR 0025 lineage, and
two concern legacy checkpoint disclosure. The docs command was
`python -B scripts/check_docs.py --fix-none --quiet`. During the implementation
gates it reported zero failures, 80 baseline and 102 design items unchecked.
Unchecked findings require human context. They do not count as passing checks.

## Evidence and limits

1. **Complete Merkle reconstruction.** Eight tests initially failed on the
   missing independent builder and a ninth isolated redundant routing. The
   final focused verification run passed 145 cases with eight pre-existing
   skips. The [results](evaluation.md) separate wall time, operation counts,
   equivalence, residual unchecked fields and open scaling questions.
2. **Report backup.** Eight reproduced cases cover self-nesting, absent empty
   request directories, three occupied SQLite companion names, two isolated
   copy checks and malformed digest values. The focused suite passed 56.
   Two more cases reproduced dangling output links at backup and restore.
   All 28 copy, backup and end-to-end acceptance cases then passed. A fresh
   name, trusted files and a quiescent writer remain prerequisites. The
   bundle is neither authenticated nor installed atomically.
3. **Reader ownership.** Twelve failures and one existing pass preceded 84
   passing focused checks. The six affected paths are metadata, publication
   status, retained-event lookup, pending-log reads, legacy belief status
   and report completion. The existing helper ends its own explicit read
   transaction, including on failure. Caller transactions and savepoints
   retain their snapshots until the caller ends them.
4. **Experimental client.** Independent testing caught a prototype that
   reconciled pending work on conflicting retry. A red regression confirmed
   the unintended change of publication. The writer now checks exact identity
   before any reconciliation for possible retries. At a pending suffix,
   accepted and rejected retries preserved full SQL dumps. Explicit recovery
   then matched replay. A second check refused occupied output links,
   hard-linked or extra archive members, missing digests and changed bytes.
   An out-of-range UTC conversion now produces a structured command error.
   The first complete client run caught two projector selector names
   outside the ADR 0032 inventory. The helpers now use `projector_version`.
   No allowlist or guard changed. The focused rerun passed 225 checks.
   The fresh smoke test and retrieval comparisons matched previous results
   including callback counts. Only timings varied. The table includes the
   corrected full run.
   The standalone [smoke test](../../examples/README.md) ran in a clean
   no-pip virtual environment, including verify, restore and explicit recovery.
5. **Evaluation.** The public calibration rechecked 92 Git blobs and 253
   literal spans. The [station comparison](evaluation.md) and independent
   [workshop timeline](timeline.md) report exact errors, byte budgets,
   timings and repeated SQLite work. Repeating the timeline matched all
   six checkpoints and callback counts. A simple lookup with an ending
   dictionary matched Nyx on this small transition task.

## Consolidated maintainer review

- Keep the Assignment 001 marker commits and integration sequence separate.
  The proposed draft base is `codex/assignment-001-contract` at the exact
  reviewed candidate. Preserve the parent history. After that work lands,
  compare the branch base and resulting trees, reconcile documentation,
  repeat full tests, docs checks and the synthetic smoke test, and review
  CI on the actual integration candidate. No merge or deployment is implied.
- Decide separately whether to authorize incremental verifier replay and
  an R9 reverse index. The current full reconstruction and scan remain the
  reference. A replacement would need per-prefix equivalence, unchanged
  detection and explicit completeness, crash and recovery criteria.
- Define any extra commitment for reserved payload metadata, legacy progress
  loss or operational clocks before treating those as verifier failures.
- Review [client requirements](criteria.md) before choosing importance,
  retention, ranking or display guarantees. Keep Bridge source reconciliation
  as a separately authorized task. No private material, deployment, store
  migration, usage recording or unratified memory policy is part of this work.
