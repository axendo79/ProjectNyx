# Assignment 004 review and release checklist

[Operator guide](../../examples/local/README.md) · [Measurements](evaluation.md) ·
[Earlier development record](../assignment-003/README.md)

**Decision requested** — review the isolated application as a candidate
for further controlled trials. The evidence covers disposable synthetic
use. Operational adoption, remote exposure, production stores, releases
and deployment remain outside this review.

## Development ledger

Branch `codex/assignment-004` starts at the reviewed input for this task,
[PR 37](https://github.com/axendo79/ProjectNyx/pull/37) head
`d43d73401fc1fe7291953dbeb5400a6447e495d3`. GitHub and the clean local
checkout agreed and the parent CI run passed. The Cloud development
worktree is `/workspace/ProjectNyx-004` with common Git directory
`/workspace/ProjectNyx/.git`. History was complete. The parent stack
includes Assignment 002 at `93f4f973fc8c8fd03f56bad2e475f3c73dc5e1cc`,
Assignment 001 at `c89a193c1e30d0f483d3c7b3e7a2d708f0f47338` and
main at `cc7a0e336fe033bf8c054fd77725126765c92236`.

No authority or kernel change is included. The separate staged ADR 0036
diff retained SHA-256
`9590d130bef69139ae056cf3a1f257676ac9b8588e85201e22121601d464c154`.
The earlier integration receipts including the ADR 0037 marker proposal,
the Assignment 002 evidence and the Assignment 003 evidence passed their
original 11, 47 and 51 checksum entries respectively. The existing
maintainer marker checkpoint remains independent of this trial.

### Validation

Linux Cloud, 2026-12-13. Python 3.14.2, SQLite 3.50.4, pytest 9.2.0 and
Git 2.56.1. No runtime dependency installation. The project interpreter
ran `python -B -m pytest -q -rs` with each checkout's own sources.
A separate cumulative gate included the final smoke harness and complete
mixed-task evidence check. Before commit, the development tree was
compared to that gate with SHA-256 over all tracked and new non-ignored
files. Scratch iterations are excluded from the results below.

| Snapshot | Passed | Skipped | Elapsed seconds |
| --- | ---: | ---: | ---: |
| PR 37 pin | 2669 | 9 | 498.39 |
| Service and integration examples | 2692 | 9 | 574.05 |

All nine skips were unchanged. One legacy crash case uses
`materialize_pending`, four cases require the ADR 0025 representation,
two require ADR 0025 lineage and two concern legacy checkpoint disclosure.
The focused local service and selector run passed 245 checks.
`python -B scripts/check_docs.py --status` located the accepted decisions
and open gaps. `python -B scripts/check_docs.py --fix-none --quiet` reported
zero failures with 80 unchecked baseline and 102 unchecked design
items (182 total). Status, staged diff, whitespace and the normal pre-commit hook
were checked for each commit.

The [implementation](https://github.com/axendo79/ProjectNyx/commit/c155d265dcdd6da5f79627effcc38d01e1005b8d) includes the [supervisor](../../scripts/local_memory.py),
[transport](../../scripts/local_transport.py), [inference adapter](../../scripts/local_inference.py),
[demo](../../scripts/local_demo.py), [probe](../../scripts/probe_local_memory.py),
[tests](../../tests/test_local_service.py) and provider examples. See
[the review branch](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-004)
for the exact published head and Windows CI result. The Cloud handoff
directory `/workspace/nyx004` retains logs, checksums, a patch and a
complete Git bundle. Public [measurement samples](samples.jsonl) have
SHA-256 `11b9a3b65d818e0501ea539408e87894df92972f533ee08bdc7a1903d3d1a291`.

## Checked in the synthetic trial

- [x] Create a new deployment with explicit profiles, mutually distinct
  capabilities and dedicated stores. Deny a mismatched principal, role,
  unknown operation, unrelated path and second writer. Both transports
  validate the generated key inventory before service.
- [x] Preserve per-store writer exclusion across sessions. A read-only
  standalone process holds no store writer lock. A write pipe owns the
  selected database. The HTTP owner acquires all configured writers at
  startup. Duplicate concurrent submissions yielded one original receipt.
- [x] Reject oversized input, ambiguous framing, malformed JSON, nonfinite
  replies, duplicate keys and truncated replies. Exercise item, batch,
  event, context and response bounds. Simulate an instruction embedded in
  retrieved data. No execution or automatic write follows a model reply.
- [x] Reproduce the original seven failing ownership, key, retry and HTTP
  cases and a further standalone process lock failure. Retest corrections
  with independent synthetic review. A removed discovery row prevents
  ordinary verified reads and new work. A previously committed retry can
  still recover its original receipt. Explicit recovery on a working
  copy restores the derived inventory. Damaged event evidence is refused.
- [x] Test session continuity, disagreements, receipt conflicts, forward
  correction, expiry, retained endings, recording-time replay and mixed
  reads. Compare actual rows with the generated labels independently of
  comparisons between single calls and batches.
- [x] In a separate Cloud harness, exit the owning process immediately
  before or after publication of a fourth committed event, on each
  projector. All four callers saw an uncertain receipt. Exact retry left
  the source at publication 3 or 4 respectively. A verified archive,
  fresh restore and reconciliation reached position 4 with the replayed
  evidence. Source and peer SQL dumps were unchanged. Power failure and
  physical disk loss were not simulated.
- [x] Complete the standard-library Linux walkthrough in a new environment
  without pip. Verify the read hash after restore, reject an altered backup,
  rotate credentials on restore and compare pipe and HTTP responses.
  Start and stop temporary loopback processes with all four mock providers.
- [x] Compare dictionary, indexed SQLite, FTS5 and global chronological
  display at five sizes per projector. Preserve independent verification
  and record the resource and evidence limits of each measurement.

## Required before any operational release

- [ ] Reconcile the exact parent chain, earlier marker actions and review
  decisions. Check the current head's Windows CI, rerun Linux and Windows
  smoke and restore tests at the intended integration revision and confirm
  the target interpreter, database build, local filesystem and permissions.
- [ ] Approve the operator, file protection, key distribution, rotation,
  revocation and custody procedure. Define a trusted server identity and
  a protected channel before even considering a remote listener. This
  candidate deliberately supports local loopback and pipes only.
- [ ] Approve each application's identity and evidence mapping. Confirm
  exact event identities, source attribution, retry semantics and projector
  selection in a separately authorized synthetic adapter trial. Preserve
  the application boundary for untrusted content and model/tool decisions.
  No bearer key or private input belongs in a model prompt.
- [ ] Measure the actual model and device under bounded load. Set process
  memory, storage, request rate, timeouts and interruption policies.
  Test disk-full behavior, damaged media, client cancellation and recovery
  on the target system. The single worker can block unrelated agents.
  A byte budget cannot bound complete verification work.
- [ ] Require trusted receipts independent of the data volume. Rehearse
  restore from an independently protected copy, including uncertain writes
  and explicit rollback detection. Decide backup scope, consistency across
  agents, retention and acceptable recovery times. A local archive alone
  cannot meet these goals.
- [ ] Establish separate decisions for any changes to evidence standing,
  source admission, persistent importance, automatic support withdrawal
  or truth maintenance. Display order and external review signals remain
  temporary. This implementation changes no epistemic rule.
