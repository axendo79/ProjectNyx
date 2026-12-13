# Assignment 005 — Portable recovery and local diagnostics

[Reproduce recovery](../../examples/local/RECOVERY.md) ·
[Tests](../../tests/test_local_recovery.py) · [Development state](../development.md)

## What changed

The host-relative backup in [PR 38](https://github.com/axendo79/ProjectNyx/pull/38)
requires the original deployment layout. The new offline
[export and restore commands](../../scripts/local_recovery.py) can restore
one isolated agent with no source home or original keys. The
[host check](../../scripts/local_check.py) reports feature support, key
inventory failures, pending publication and per-agent health. Optional
smoke runs use temporary loopback processes and simulated model responses.

The copy receipt commits to the format, profile, agent, explicit projector,
byte count and SHA-256 of the closed SQLite image. The expected pin is an
operator-held input. Inspection copies the exact number of bytes, compares
the digest and validates the staged image before recovery. The independent
verifier checks completeness and historical integrity. The existing discovery
restore proof then replays the applied prefix by position and checks logical
records, retained lineage, relationships, index rows and readiness. The
source is never reopened as a live database during import. Credentials are
reissued for the new deployment. Pending publication stays pending.

## Evidence

Branch `codex/assignment-005` starts at
`bd3e66b6920bf94ea4c31c79b540e0e7e90fae6b`. Worktree
`/workspace/ProjectNyx-005` shares `/workspace/ProjectNyx/.git`. The
[implementation](https://github.com/axendo79/ProjectNyx/commit/5dc4f52b9116d589c934492e50abf5df902e4a9f) uses the existing standard-library runtime.
No authority, kernel, schema or earlier branch changes. Prior marker and
integration work remains separate. See the
[branch review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-005)
for the head and current Windows checks.

- Cloud Linux used Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0. PR 38's
  final implementation gate passed 2,692 tests. The cumulative
  `python -B -m pytest -q -rs` run passed 2,711 tests in 454.76 seconds.
  The same nine skips covered one legacy crash case, four representation
  cases, two lineage cases and two legacy checkpoint disclosures.
  The focused service, recovery and selector run passed 264 tests.
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  Normal repository hooks, staged diff and status checks apply to each
  commit. Cloud validation logs, SHA-256 receipts, patch and bundle are
  under `/workspace/nyx005`.
- Both projectors passed genesis, five-event and pending restoration tests.
  An independent review verified pending 0/1 and 4/5 publications, tied
  cutoffs, strict raw whitespace, original receipts, exact retries, fresh
  credentials, absent source homes and unchanged external archive bytes.
  The Bash walkthrough recovered a disagreement, correction and expiry
  with the original home moved away and a byte-identical historical reply.
- Wrong selectors, identity, profile, size and pin, an older archive,
  a same-count fork, extra WAL, links and changed bytes with a rewritten
  checksum were refused. A valid digest cannot compensate for corrupt
  data. Independent trials also supplied new pins over damaged payloads,
  index memberships, roots and readiness. Verification still failed.
  Replacing the source after staging did not change restored evidence.
- The initial filesystem assertion treated a newly acquired service lock
  and SQLite WAL coordination files as persistent mutations. The revised
  check observes commit changes with a second read-only connection while
  comparing the deployment inventory. All 18 recovery tests passed.

## Boundaries

Only operator-controlled, disposable ordinary-agent deployments were used.
Profiles, history and admission rules are unchanged. There is no external
freshness service, key escrow, live-store adoption, cross-agent snapshot,
attested hardware result or remote endpoint. Distinguish successful
reconstruction from authority to use any particular archive. The
[decision register](../development.md) retains the outstanding controls.
