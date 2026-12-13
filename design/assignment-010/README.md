# Assignment 010 — Waiting behind another agent

[Reproduction script](../../scripts/probe_local_contention.py) ·
[Raw pairs](samples.jsonl) · [Automated checks](../../tests/test_local_contention.py)

## What to do

When a short request must be insulated from another agent's long read,
test **two dedicated homes and two supervisor processes**. Keep separate
credentials, databases and current startup receipts. Never point two
workers at the same store. This uses existing lifecycle controls with one
owner per home. A shared home is simpler and uses fewer processes.
Avoid assuming that a short query is cheap. A miss still pays for audit.
A client timeout does not confirm whether an earlier write committed.

No changes to server scheduling, database locks, verification, authentication
or the wire protocol. No public listener or cross-store transaction.

## How to repeat

```sh
python -IB scripts/probe_local_contention.py --projector-version 3 --distractors 0 27 59 --repeat 5
python -IB scripts/probe_local_contention.py --projector-version 4 --distractors 0 27 59 --repeat 5
```

Each probe builds two disposable compact agents. The leader performs a
full verified recall at 10, 64 or 128 events. The peer has 10 events.
Clients use real loopback HTTP. A one-way signal from the worker starts
a peer request when the leader enters dispatch. The recorded timestamps
show whether the peer actually entered or finished before the leader
returned. No delay is artificially added to the query. The shared worker
serializes dispatch, including operator status. Separate workers may run
at the same time. A busy host can still delay both.

Per setting we record five status and five recall pairs following warmup,
each including an unpaired control. The table shows medians in milliseconds.
Peer alone, paired and wait are the peer's recall. Wait covers client
start through peer dispatch entry, including transport. Status is paired
operator latency. CPU is leader dispatch process time for recall pairs.
Peak is the maximum observed Linux VmHWM in KiB per worker at dispatch
completion. These figures include runtime overhead and shared pages. They
cannot be added to estimate system memory. File bytes are for the leader
database after checkpoint. Finish counts both peer operations completed
inside a leader dispatch divided by those sent during it.

| Projector | Events | Workers | Peer alone | Paired | Wait | Status | Leader CPU | Leader peak | Peer peak | DB bytes | Finish |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | 10 | one | 25.23 | 48.73 | 24.35 | 20.02 | 24.05 | 31028 | same | 348160 | 0 / 10 |
| 3 | 10 | two | 23.62 | 26.64 | 0.45 | 1.37 | 20.72 | 29552 | 29544 | 348160 | 5 / 10 |
| 3 | 64 | one | 21.78 | 120.39 | 99.35 | 103.3 | 97.06 | 32404 | same | 1101824 | 0 / 10 |
| 3 | 64 | two | 19.81 | 23.73 | 0.26 | 0.8 | 96.61 | 32336 | 29552 | 1101824 | 10 / 10 |
| 3 | 128 | one | 23.09 | 225.73 | 207.17 | 206.04 | 202.22 | 40104 | same | 2215936 | 0 / 10 |
| 3 | 128 | two | 23.84 | 25.26 | 0.27 | 0.74 | 207.63 | 39048 | 29548 | 2215936 | 10 / 10 |
| 4 | 10 | one | 22.14 | 43.38 | 22.09 | 20.79 | 21.12 | 31040 | same | 348160 | 0 / 10 |
| 4 | 10 | two | 38.48 | 42.25 | 1.63 | 5.17 | 37.54 | 29560 | 29552 | 348160 | 8 / 10 |
| 4 | 64 | one | 24.25 | 121.56 | 97.99 | 104.36 | 97.6 | 32408 | same | 1101824 | 0 / 10 |
| 4 | 64 | two | 24.29 | 22.24 | 0.43 | 1.03 | 108.54 | 32336 | 29556 | 1101824 | 10 / 10 |
| 4 | 128 | one | 22.04 | 219.41 | 196.72 | 197.12 | 198.74 | 40108 | same | 2211840 | 0 / 10 |
| 4 | 128 | two | 32.51 | 69.05 | 0.53 | 0.68 | 214.05 | 39024 | 29560 | 2211840 | 10 / 10 |

At 128 events shared peer recall took 225.73 ms for projector 3 and
219.41 ms for 4. In separate processes those samples took 25.26 and
69.05 ms. Isolating the long request did not remove its CPU cost or guarantee
low latency for the peer. At 10 events several concurrent peer reads
finished after the leader even when separated. There is no service-level
objective or device recommendation inferred from this shared Cloud run.

## Checks and costs

- Both schedules returned the same complete responses as their serial
  controls. The independent expected live facts came from the fixture
  inputs. Response digests cover the complete returned object. Each agent's
  database hash matched before and after, and each passed a fresh audit.
- A separate 128-event trial also timed session listing. All 30 paired
  shared-worker requests waited for leader dispatch to finish. All 30
  separate-home peers completed first. This is bounded ordering evidence.
  See [the simpler exact stores](../assignment-004/evaluation.md) for a
  different comparison without historical verification.
- Measurements used the service dispatch under review. A later guard
  for invalid ancestor markers changed offline path handling. Repeated
  tests on the corrected path guard cover both worker configurations.
  Raw files omit keys, request text, local paths and port numbers.

## Validation and continuity

- `codex/assignment-010` in `/workspace/ProjectNyx-010` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 43](https://github.com/axendo79/ProjectNyx/pull/43)
  at `9b28be2ce1fbc75a2ec64178ed09788d96e28638`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/b85935ca80774fd9908ec5f3097e9e396108de56) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-010).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx010`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,789 tests in 700.34 seconds.
  The same nine skips as the 2,780-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. The corrected cumulative gate tree contained identical source and tests. Nine earlier documentation and measurement files differed.
- The initial contention and selector checks passed 239 tests. All 22 contention and packaging tests passed on the assembled branch.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
