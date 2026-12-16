# Assignment 051 — Disposable offline checks

[Runner](../../scripts/offline_checks.py) · [Tests](../../tests/test_offline_checks.py)
· [One Cloud Linux run](smoke.jsonl)

Run from a trusted checkout with CPython 3.14. The first command runs
all six public synthetic cases. Repeat a single category with the
second command. No model, endpoint, user input file, installed runtime,
optional PDF wheel or scheduler is involved.

```bash
python -IBS scripts/offline_checks.py
python -IBS scripts/offline_checks.py --case isolation --case mock-4
python -B -m pytest -q tests/test_offline_checks.py
```

Each selection starts a fresh interpreter with isolated imports, no
standard input, a disposable working directory and temporary storage.
The parent permits only the fixed case names. It discards child
diagnostics and reads at most 4,097 bytes from a temporary output file.
It accepts at most 4,096 bytes and checks the exact fields, types and
case counts. This bounds the parent read. Trusted worker code and
adequate scratch space are required. There is no disk quota, process
sandbox or guarantee of cleanup following abrupt termination.

The parent emits one JSON line per case and continues after a failed
case. A failure exposes only its category, failed status and worker
or timeout reason. The wait limit is 180 seconds per child. Exit codes
are zero for all passed, one for any failure and two for usage errors.
Treat missing results as unfinished. Retain only the closed output
records. Internal worker mode is for the parent process.

## What is checked

- Sources uses four captured revisions and 21 questions from the
  [fixed comparison](../assignment-048/README.md). It verifies ordered
  evidence, receipts, role and session labels, literal excerpts,
  project citations, omissions and uncertainty before restoring an
  offline snapshot. All 21 response encodings must agree on the
  restored copy. The first pass delivered 24 of 28 occurrences, with
  four deliberately omitted under the query limit. Freshness remains
  unchecked and the results are untrusted.
- Isolation tests the difference between a role string and a project
  declaration attached to a claim. It also requires five refusals
  involving the wrong owner, protected paths, a bad receipt or a
  destination collision. It rechecks the original pinned catalog.
- Mock 3 and 4 write five fixture events including correction and
  expiry, reopen a session and require the exact corrected value,
  candidate and support from event four. They check the system and
  user roles, full evidence and question, model selector and generation
  budget in eight encoded requests per projector. Ollama, LM Studio,
  llama.cpp and OpenAI-compatible profiles use synthetic replies.
  No connection is opened. Device names identify example profiles.
- Records 3 and 4 use the [operations client](../assignment-050/README.md).
  Each expects two exact records in order in each of two new sessions.
  Four logical writes produce seven underlying event appends.

## Reading observations

Wall and CPU nanoseconds measure the worker exercise with Python
allocation tracing enabled. They exclude interpreter startup and outer
cleanup. Peak traced bytes omit native allocations and other processes.
Storage bytes count the primary SQLite file at the observation point
only, excluding sidecars, temporary data, metadata, backups and copies.
This can understate both stored content and total disk usage.

Queries, retrieved rows and omitted rows count the main pass. Restored
checks are additional work. Recovery time covers restore with
verification before replaying questions. Context bytes sum compact
encoded source answers, both isolation answers or all eight serialized
mock requests. Record lookups assemble no model context. Writes count
logical captures, submissions or supplied records. Zero means the
category did no such work. Compare only like cases.

The first cumulative suite included the initial 050 selector and
failed its ADR 0032 check. It recorded 3,362 passes and nine skips.
The full suite ran again with the corrected parent.

Two reviewers reproduced false passes in the first implementation
including role promotion, missing user evidence and blank excerpts on
both copies. Fifteen new regression tests failed before correction.
The revised probes rejected those changes, altered freshness, forged
support, malformed records and invalid arguments. Separate reviewers
confirmed all six genuine outcomes. These checks exercise a fixed
development set. They measure neither human effort nor model quality.

## Validation and continuity

- [Parent #84](https://github.com/axendo79/ProjectNyx/pull/84) at `9884e0a10e06b4c2334b02647541037b625c7df7`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/ba382c5eefa6840ce62dadcbec0d05fd1ed2c4d9) on `codex/assignment-051`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-051).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 260 passed in 13.50s. Full
  `python -B -m pytest -q -rs` recorded 3368 passed, 9 skipped in 558.57s (0:09:18).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 17 differences were documentation and measurement files.
  The fresh branch check recorded 383 passed in 28.16s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-051`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `051`. Authority and integration decisions remain separate.
