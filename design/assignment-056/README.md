# One production pass for strict historical replay

A projector 4 historical agent query performed a full independent audit,
read validated raw pairs, then validated those same pairs again in the
production snapshot. Whole-view evaluation and rebuild repeated the
production check too.

The private loader in [storage](../../src/nyx/storage.py) checks the
selected projector, schema and contiguous positions. Its only consumers
verify all original pairs. Public raw reads still validate before return.
Production replay checks the entire log once before reducing an inclusive
cutoff. The agent still runs its own independent audit in the same read
transaction. No reusable trust token, cutoff shortcut, event rewrite or
change to the independent verifier is involved.

[ADR 0036](../../decisions/0036-strict-payload-keys.md) S6 and V5 govern
this change. Projectors 0 through 3, the pure replay API, append and
publication behavior retain their existing contracts. The maintainer's
completion markers remain separate.

## Correctness

The [regressions](../../tests/test_strict_replay_work.py) produced seven
failures and one pass on the prior code after correcting fixture and
connection ownership. All eight passed with the change. Independent
instrumentation compared twelve combinations of projector, history and
cutoff. On projector 4 the production content, payload, envelope and
chain checks fell from two full passes to one. Independent verification
still inspected each event. The projector 3 controls were unchanged.

A separate comparison covered 39 cases including response and receipt
equality with the same database label, rollback, mixed old duplicates,
payload whitespace and malformed suffixes. It also reproduced a prior
limitation on deliberately constructed copies. Independent verification
can accept positions 1, 2 and 7 when only two events are published.
Strict storage replay refuses that log. An enrolled projector 3 client
can omit a session event while claiming completeness. Track strict and
discovery audit changes independently. Never infer validity from a
matching entry count.

## Early history measurement

[Reproduction](REPRODUCE.md) and [raw measurements](paired.jsonl).
Each synthetic mention-only store had three events at the inclusive
cutoff with tied timestamps, then a later suffix. Four alternating
pairs used fresh interpreter processes. Each size had one response
digest and one complete snapshot digest across all eight runs.

Values are median before / after. First query measures the service
read including independent audit, excluding interpreter startup.
View measures construction of a historical view inside an already
audited snapshot. A separate construction measured peak traced Python
allocations, rounded to bytes. System caches may be warm.

| Events | First wall ms | First CPU ms | View wall ms | View CPU ms | Peak traced bytes |
| --- | --- | --- | --- | --- | --- |
| 8 | 22.05 / 21.29 | 22.03 / 21.27 | 2.09 / 1.59 | 2.08 / 1.58 | 62,480 / 61,227 |
| 64 | 57.94 / 51.32 | 57.78 / 51.22 | 5.73 / 3.70 | 5.72 / 3.70 | 204,618 / 193,752 |
| 128 | 126.58 / 126.64 | 126.57 / 126.52 | 12.53 / 6.09 | 12.53 / 6.07 | 357,842 / 344,106 |

At 128 events, View CPU time fell by roughly half in this sample.
End-to-end first query CPU time was essentially unchanged. The service
still performs complete verification. These small shared-host trials
establish neither resident memory savings nor a device latency bound.

## Validation record recovery

A Cloud tool refresh detached the original pytest session. Its full
log reached 100% and recorded the totals below. The process exit code
was unavailable. Input hashes, all skip lines against the original
baseline and the documentation check were verified separately. The
branch tests were run with a new session.

## Validation and continuity

- [Parent #89](https://github.com/axendo79/ProjectNyx/pull/89) at `b4c2504aec8bef82c51b244660c6b477087af853`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/008a311e770d55d1a2ce86a38e394975d0ff381f) on `codex/assignment-056`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-056).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 626 passed in 45.17s. Full
  `python -B -m pytest -q -rs` recorded 3494 passed, 9 skipped in 611.64s (0:10:11).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 28 differences were documentation and measurement files.
  The fresh branch check recorded 618 passed in 51.21s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-056`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `056`. Authority and integration decisions remain separate.
