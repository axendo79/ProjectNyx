# Assignment 037 — Mixed selectors in one historical batch

[Agent client](../../scripts/agent_memory.py) ·
[Regression tests](../../tests/test_replay_mentions.py) ·
[Mixed results](mixed.jsonl) · [Large misses](sparse.jsonl) ·
[Single searches](single.jsonl)

## Boundary

A historical search used to traverse, decode and sort every mention for
each distinct selector. A batch with several queries now builds that
ordering once, lazily. It still visits the ordered rows for each new
selector. Known scope is checked before accessing the list. A yielded
mention is copied when the order is shared. Unmatched text is released
at batch exit, including failure. The existing per-selector matches stay
local to the view. Single searches and live index queries need no shared
inventory.

The service still verifies the whole input, constructs a fresh view at
the caller's one cutoff, reads all events and validates the suffix.
Different cutoffs require separate reads. The change only affects work
inside one experimental reader. The kernel, verifier, wire response,
source disclosures and budgets are unchanged.

## Results and costs

Two initial traversal tests found twelve inventories where two
independent views needed only two. A prototype keeping text for the
view lifetime passed those tests but retained 276,192 traced bytes
after a miss with 32 unrelated long labels. The parent retained 864.
Two lifetime regressions failed before limiting reuse to a batch.
The final standalone check returned to 864 for both projectors. The
same single-query hit workload had equal traced peaks and retained
bytes before and after.

A separate reviewer checked actual service batches, unknown scope,
tied cutoffs, equal text ordered by ID, literal wildcard characters,
astral prefixes, NFC and NFD, empty replay, caller mutation, exceptions
and retries. Weak references confirmed unmatched dictionaries were
released. The original store digest stayed fixed. The service returned
the same current and historical items at the same prefix.

Each mixed run used twelve queries with eleven selector keys. For
each of twelve cases, eleven complete mention inventories became one.
All complete response item hashes matched. Every context also matched
a linear scan over prebuilt rows from the inputs and write receipts.
That control wins on CPU throughout. It supplies only these contexts
from data already restricted to the cutoff. It provides no verification,
history reconstruction or evidence of completeness. All transitions in
this fixture precede or equal position 10. All selected rows fit.

The table gives median process CPU milliseconds across five fresh
calls in shared Cloud Linux. Batch uses a prepared replay. Replay
plus batch includes construction and suffix checks. Both exclude the
independent audit, caller transport and outer serialization. Each peak
measurement uses a separate call with Python allocation tracing.
The batch keeps its view alive when sampling retained bytes. Replay
plus batch has already released it. Compare like columns only.

| Projector | Tip | Cutoff | Mentions | Scan | Batch before | Batch after | Replay + batch before | Replay + batch after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 26 | 10 | 3 | 0.20 | 1.91 | 1.76 | 14.15 | 29.74 |
| 3 | 26 | 26 | 11 | 0.18 | 6.42 | 3.85 | 31.34 | 26.42 |
| 3 | 74 | 10 | 3 | 0.22 | 1.98 | 2.06 | 28.45 | 45.94 |
| 3 | 74 | 74 | 35 | 0.91 | 10.54 | 10.59 | 90.98 | 161.19 |
| 3 | 138 | 10 | 3 | 0.36 | 4.74 | 1.74 | 102.47 | 52.39 |
| 3 | 138 | 138 | 67 | 0.53 | 21.54 | 10.87 | 193.53 | 189.40 |
| 4 | 26 | 10 | 3 | 0.19 | 1.81 | 1.57 | 12.06 | 13.68 |
| 4 | 26 | 26 | 11 | 0.30 | 6.07 | 17.31 | 122.18 | 40.21 |
| 4 | 74 | 10 | 3 | 0.32 | 1.72 | 2.06 | 26.53 | 35.22 |
| 4 | 74 | 74 | 35 | 0.20 | 11.10 | 5.68 | 101.94 | 91.51 |
| 4 | 138 | 10 | 3 | 0.21 | 2.11 | 2.27 | 52.29 | 82.96 |
| 4 | 138 | 138 | 67 | 0.51 | 13.09 | 13.47 | 161.39 | 164.73 |

Batch CPU rose in six cases and replay plus batch CPU rose in seven.
Batch-only peak allocations rose in all twelve. The work count is
repeatable. These times give no basis for a general latency improvement.

A separate workload used twelve different misses over long, unrelated
mention-only labels. At 256 mentions the median batch CPU changed
from 86.79 to 7.28 ms on projector 3 and from 46.78 to 4.57 ms on 4.
The corresponding traced peaks changed from 1,234,328 to 1,213,192
bytes on both. No query here loads a candidate. The test isolates
repeated traversal and cannot predict whole-service throughput.

## Offline package

Two builds at `d213a31f3454e886db3e63ae10dd4329977d4fa7` produced
identical 45-entry archives of 460,970 bytes. The
[offline check](../../examples/local/PACKAGE.md) passed before and
after the installed smoke test with both projectors on Cloud Linux.

- Archive SHA-256 `67e206de3599186db8cf5c0fc67c420da231ffd57cee9d629ab60dff9d1c74bb`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Reproduce

Run `python -B -m pytest -q tests/test_replay_mentions.py`. For the
measurements use a trusted checkout at this assignment's two-commit
tip. Save the three Python listings below as `bench.py`, `single.py`
and `sparse.py` in a new temporary directory. In Bash, set `lab` to
that absolute directory and run from the repository root.

```bash
git show HEAD~2:scripts/agent_memory.py > "$lab/prior.py"
for file in bench single sparse; do
  PYTHONPATH="$PWD:$PWD/src" python -B "$lab/$file.py" "$lab/prior.py"
done
```

Each comparison imports the earlier client with the same kernel. The
order of the mixed and sparse comparisons is reversed for projector 4.
The scripts use disposable stores. Keep the stored comparison rows for
the original measurements.

### bench.py

```python
"""Run from a source checkout with PYTHONPATH=.:src. Compare against parent agent_memory.py."""
from contextlib import closing
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch
import sqlite3
import sys
import tracemalloc

from nyx import committed
from scripts import agent_memory as agent, probe_agent_memory as fixture

def measure(prepare):
    samples = []
    for _ in range(5):
        call = prepare()
        start = process_time_ns()
        result = call()
        samples.append((process_time_ns() - start)/1e6)
    del result
    call = prepare()
    tracemalloc.start()
    try:
        reply = call()
        current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return dict(cpu_ms=median(samples), peak=peak, retained=current)


def sample(previous, version, count, home):
    owner = agent.identity('survey-bot', version)
    agent.administer(home, owner, 'init')
    clock = [None]
    with closing(agent.Service(home, owner, 'survey', writable=True)) as service, patch.object(
            agent.writer, 'clock_now', lambda: clock[0]):
        rows, total = fixture.populate(service, count, False, True, clock)
    history = dict(fixture.QUERY, scope='history', max_items=8, max_bytes=2700)
    queries = [history, dict(history, mode='prefix'), dict(history, subject_id='pier'),
               dict(history, property_id='other'), dict(history, text='Harbor Annex'),
               dict(history, text='nomatch'), dict(history, scope='live'),
               *(dict(history, text=f'Beacon {i} 🛟') for i in range(5))]
    with agent.checked(home / agent.DB, owner) as args:
        for stop in (10, total):
            cutoff = list(args[2].values())[stop-1]['recorded_at']
            eligible = [row for row in rows if row['support'][0]['position'] <= stop]
            eligible.sort(key=lambda row: (row['text'], row['mention_id'], row['candidate_id']))
            def control():
                contexts = []
                for q in queries:
                    lines = []
                    for r in eligible:
                        if r['property_id'] != q['property_id'] or q.get('subject_id', r['subject_id']) != r['subject_id']:
                            continue
                        if q['scope'] == 'live' and r['ending']:
                            continue
                        if (r['text'] == q['text'] if q['mode'] == 'exact' else r['text'].startswith(q['text'])):
                            lines.append(agent.encode(r) + '\n')
                    contexts.append(''.join(lines))
                return contexts
            expected = control()
            result = dict(projector=version, tip=total, position=stop, control=measure(lambda: control))
            runs = [('before', previous), ('after', agent)]
            if version == '4':
                runs.reverse()
            for key, module in runs:
                def prepare():
                    view = module.View(*args, version, as_of=cutoff)
                    if view.position != stop:
                        raise RuntimeError('cutoff changed')
                    if key == 'after':
                        return lambda: view.batch(queries)
                    return lambda: [view.recall(**q) for q in queries]
                walk = committed.Snapshot.records
                counts = []
                def counted(snapshot, kind):
                    found = walk(snapshot, kind)
                    if kind == 'mentions':
                        counts.append(len(found))
                    return found
                with patch.object(committed.Snapshot, 'records', counted):
                    answer = prepare()()
                if len(counts) != (11 if key == 'before' else 1):
                    raise RuntimeError('unexpected inventory work')
                if [a['context'] for a in answer] != expected or not all(a['complete'] for a in answer):
                    raise RuntimeError('incorrect result')
                result[key] = dict(traversals=len(counts), mentions=sum(counts),
                                   sha256=sha256(agent.encode(answer).encode()).hexdigest(),
                                   batch=measure(prepare), replay_and_batch=measure(lambda: lambda: prepare()()))
            if result['before']['sha256'] != result['after']['sha256'] or args[0].total_changes:
                raise RuntimeError('result changed')
            print(agent.encode(result), flush=True)


if __name__ == '__main__':
    spec = spec_from_file_location('prior', sys.argv[1])
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    for version in ('3', '4'):
        for count in (8, 32, 64):
            with TemporaryDirectory() as tmp:
                sample(previous, version, count, Path(tmp) / 'lab')
```

### single.py

```python
from bench import *
from scripts import probe_first_recall as initial

def names(*_):
    for kind,subject,key,value in initial.inputs('wide', 32):
        yield kind, subject, key, value if kind != 'mention' else 'Harbor ' + 'm'*8192

def singles(previous, version, home):
    owner = agent.identity('survey-bot', version)
    agent.administer(home, owner, 'init')
    clock = [None]
    with closing(agent.Service(home, owner, 'survey', writable=True)) as service, patch.object(
            agent.writer, 'clock_now', lambda: clock[0]), patch.object(fixture, 'inputs', names):
        rows, total = fixture.populate(service, 32, False, True, clock)
    with agent.checked(home / agent.DB, owner) as args:
        for selection in ['miss','match']:
            q = dict(fixture.QUERY, text='unknown' if selection == 'miss' else 'Harbor',
                     mode='prefix', max_items=1, max_bytes=8192)
            results = dict(projector=version, selection=selection)
            for name,m in [('after',agent),('before',previous)]:
                def prepare():
                    view = m.View(*args, version, as_of=clock[0])
                    return lambda: view.recall(**q)
                a = prepare()()
                if a['returned'] != 0 or a['omitted'] != (32 if selection == 'match' else 0):
                    raise RuntimeError('unexpected answer')
                results[name] = measure(prepare)
            print(agent.encode(results),flush=True)

spec=spec_from_file_location('prior',sys.argv[1])
previous=module_from_spec(spec)
spec.loader.exec_module(previous)
for v in ('3','4'):
    with TemporaryDirectory() as tmp:
        singles(previous,v,Path(tmp)/'lab')
```

### sparse.py

```python
"""Fixed same-view miss workload, alternating execution order. Does not include verification or replay time."""
from bench import *

def sparse(previous, version, count, home):
    owner = agent.identity('survey-bot', version)
    agent.administer(home, owner, 'init')
    stamp = '2026-11-04T10:00:00+00:00'
    with closing(agent.Service(home, owner, 'survey', writable=True)) as s, patch.object(
            agent.writer, 'clock_now', return_value=stamp):
        for i in range(count):
            key = f'location-{i:03}'
            payload = dict(subject_id=key, mention_id=key, text=key+' 🛟'*512, link_state='constitutive')
            s.submit(dict(event_id=key, event_type='entity_mention_recorded', entity_refs=[key],
                          occurred_at=stamp, reference='labels', payload=payload))
    queries = [dict(fixture.QUERY, mode='prefix', text=f'nearby-{j}', max_items=4, max_bytes=2048)
               for j in range(12)]
    with agent.checked(home / agent.DB, owner) as args:
        if len(args[2]) != count:
            raise RuntimeError('incorrect log')
        out = dict(projector=version, tip=count)
        modules = [('before',previous), ('after',agent)]
        if version == '4':
            modules.reverse()
        for key, module in modules:
            def prepare():
                v = module.View(*args, version, as_of=stamp)
                if v.position != count:
                    raise RuntimeError('wrong prefix')
                if key == 'after':
                    return lambda: v.batch(queries)
                return lambda: [v.recall(**q) for q in queries]
            values = prepare()()
            if len(values) != 12 or any(r['mentions'] or r['returned'] or not r['complete'] for r in values):
                raise RuntimeError('expected empty result')
            out[key] = dict(**measure(prepare),sha256=sha256(agent.encode(values).encode()).hexdigest())
        if out['before']['sha256'] != out['after']['sha256']:
            raise RuntimeError('changed reply')
        print(agent.encode(out),flush=True)

spec = spec_from_file_location('prior',sys.argv[1])
previous = module_from_spec(spec)
spec.loader.exec_module(previous)
for version in ('3','4'):
    for count in (32,128,256):
        with TemporaryDirectory() as tmp:
            sparse(previous, version, count, Path(tmp)/'trial')
```

## Validation and continuity

An independent trial held position 17 through a same-cutoff append
between selectors. Fresh replay at 19 matched live results on both
projectors. Nine selectors covered tied IDs, literal wildcards, astral
text, case and distinct composed and decomposed spellings. Weak
references confirmed temporary rows were released after success,
unknown scope and retry. A separate check reproduced the 18 paired
hash comparisons and the counts of increased CPU and peak allocation.

- [Parent #70](https://github.com/axendo79/ProjectNyx/pull/70) at `7fe53780bdc79796c914a6552b4f532f69789a4c`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/d213a31f3454e886db3e63ae10dd4329977d4fa7) on `codex/assignment-037`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-037).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on the preserved pre-pause trial
  recorded 3047 passed, 9 skipped in 986.38s (0:16:26). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 24 differences were
  documentation and measurement records.
- Earlier focused checks passed (107). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 91 passed in 8.22s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-037`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/037`. Maintainer integration,
  authority markers and real device acceptance remain separate.
