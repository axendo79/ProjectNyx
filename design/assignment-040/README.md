# Assignment 040 — Repeated requests in one journal

[Operator instructions](../../examples/local/README.md#compare-saved-requests) ·
[Checks](../../tests/test_request_journal.py) · [Paired measurements](results.jsonl)

## What can be shared?

Every request is parsed and prepared before the independent store
audit. For journals containing repeated event IDs, the comparison
can reuse a lookup only when **both complete frozen request records**
compare equal in the same audited transaction. They include the
actor and session, reference, event identity, payload and original
strict payload spelling. Equal event IDs, equal idempotency keys or
equal Python hash values alone cannot establish equivalence.

A repeated result has its own dictionary. The cache stays inside the
call. Conflict, missing and pending rows remain visible in order.
All-distinct IDs use the original direct path. No durable cache,
admission change, new role or relaxed verification is involved.

## Checks and tradeoffs

Two tests initially observed eight and ten lookups where exact
pair reuse requires four and five. Repeat with
`python -B -m pytest -q tests/test_request_journal.py`.

An independent comparison on projectors 3 and 4 matched complete
report bytes for journals of 59 and 77 attempts using 20 and 29
lookups respectively. It included forced equal hash values for both
request record types, numeric and Boolean differences, Unicode
forms, changed sessions and strict whitespace. No result dictionaries
aliased. A publication advancing inside a comparison left it pinned.
Fresh calls saw the new publication and refused subsequent synthetic
index damage before issuing any lookup.

The [samples](results.jsonl) cover 10, 64 and 128 distinct submissions
on each projector. The journal cycles through the original frames up
to 128 or 512 attempts. The report for each case matched the direct
implementation, including every repeated row. The full audit ran
inside each measured comparison. The small table gives median process
CPU milliseconds over six runs alternating execution order. Traced
allocation peaks were sampled separately.

| Projector | Distinct | Attempts | Direct ms | Revised ms | Direct lookups | Revised lookups |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 10 | 10 | 24.30 | 20.52 | 10 | 10 |
| 3 | 10 | 128 | 90.95 | 31.34 | 128 | 10 |
| 3 | 10 | 512 | 184.25 | 112.32 | 512 | 10 |
| 3 | 64 | 64 | 231.59 | 224.49 | 64 | 64 |
| 3 | 64 | 128 | 267.84 | 276.57 | 128 | 64 |
| 3 | 64 | 512 | 417.16 | 408.31 | 512 | 64 |
| 3 | 128 | 128 | 249.17 | 255.88 | 128 | 128 |
| 3 | 128 | 512 | 421.33 | 340.99 | 512 | 128 |
| 4 | 10 | 10 | 34.37 | 28.76 | 10 | 10 |
| 4 | 10 | 128 | 73.95 | 32.47 | 128 | 10 |
| 4 | 10 | 512 | 230.00 | 81.93 | 512 | 10 |
| 4 | 64 | 64 | 139.56 | 147.97 | 64 | 64 |
| 4 | 64 | 128 | 195.15 | 174.38 | 128 | 64 |
| 4 | 64 | 512 | 365.78 | 192.09 | 512 | 64 |
| 4 | 128 | 128 | 396.88 | 430.20 | 128 | 128 |
| 4 | 128 | 512 | 438.21 | 349.98 | 512 | 128 |

Revised CPU was higher in one of ten repeated-input cases, and peak
traced bytes were higher in three. The six all-distinct cases had
identical lookup counts and mixed costs. This shared-host workload
cannot establish a general speedup. The operator still pays for every
frame, full verification and every row of output.

## Standard profile at 2,048 attempts

[Six paired runs](pressure.jsonl) checked ordered request journals at
the standard occurrence limit. The inputs cycle over complete original
frames for 16, 128 or 512 published events. A fresh process for each
implementation performs three comparisons. Projector 3 runs the direct
reader first and projector 4 runs it second. Each reader audits the
whole store on every call. Each result has 2,048 entries in the original
order with complete publication coverage. Canonical JSON digests matched
across readers and calls. The database digest stayed unchanged.

| Projector | Events | Main DB bytes | Direct first wall ms | Reuse first wall ms | Direct peak KiB | Reuse peak KiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 16 | 413,696 | 359.44 | 112.73 | 30316 | 30176 |
| 4 | 16 | 413,696 | 564.83 | 199.41 | 30944 | 30188 |
| 3 | 128 | 2,215,936 | 408.9 | 242.08 | 38124 | 38124 |
| 4 | 128 | 2,211,840 | 631.62 | 335.43 | 38124 | 38124 |
| 3 | 512 | 10,067,968 | 1109.94 | 1045.09 | 64976 | 65144 |
| 4 | 512 | 10,072,064 | 1288.33 | 956.84 | 65280 | 65176 |

Each `calls` entry gives process CPU ms, elapsed ms and resident KiB
after dropping the reply and forcing garbage collection. The two clocks
cover the in-process comparison, including parsing, audit and output
size validation. They exclude interpreter startup, input transfer,
digest verification and garbage collection after the call. First call
does not imply cold filesystem caches. The main file excludes sidecars.
The output count includes an LF. Linux lifetime peak RSS comes from
`getrusage`. Sampled resident memory comes from `/proc/self/status`.
These approximations can differ even for the same process. In the
16-event cases a resident sample exceeded the reported peak. Do not
derive an allocation delta or a hard limit from those counters.

First calls were quicker with reuse in these six shared-host samples.
At 512 events a comparison still took about one second, and the reported
peak rose for projector 3. Each 512-event output occupied 243,433 bytes.
The observations cover audited journal comparisons only. They do not
predict ordinary recall latency or service capacity.

### Repeated process use

A [second run](steady.jsonl) used only 512 events, 16 comparisons
per worker and the same 2,048 attempts per comparison. All four report
digests matched the first run for their projector. The table gives
resident KiB after calls 1 and 16. Median CPU covers all 16 calls.

| Projector | Reader | First KiB | Last KiB | Median CPU ms |
| --- | --- | ---: | ---: | ---: |
| 3 | Direct | 40,084 | 53,804 | 1,067.13 |
| 3 | Reuse | 41,420 | 59,776 | 954.56 |
| 4 | Direct | 42,948 | 57,380 | 1,448.68 |
| 4 | Reuse | 39,220 | 51,452 | 1,099.33 |

Each final resident sample exceeded the first. The direction of the
difference between readers varied by projector. The measurements
cannot identify live objects, allocator retention or the behavior
without forced collections. Profile the verifier and object lifetimes
separately before attributing the growth to any component.

### Repeat on Cloud Linux

Use trusted source checkouts at the 039 and 040 implementation commits.
Save the listing as `pressure.py` in a fresh directory. Run
`python -IBS pressure.py /absolute/039 /absolute/040` with CPython
3.14.2. For the second run change `range(3)` to `range(16)` and
`[16,128,512]` to `[512]`. The fixture uses disposable homes.
The initial trials used the same code on cumulative validation trees.

```python
"""Cloud Linux. Run with both 039 and 040 checkout roots, in that order."""
import gc
from hashlib import sha256
from io import BytesIO
from itertools import cycle, islice
import json
from pathlib import Path
from resource import getrusage, RUSAGE_SELF
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns, perf_counter_ns
from unittest.mock import patch

def load(root):
    sys.path[:0] = [str(root), str(root / 'src')]
    global local, memory, check, fixture
    from scripts import local_memory as local, agent_memory as memory
    from scripts import local_check as check, probe_agent_memory as fixture
    assert Path(check.__file__).resolve().parent == root / 'scripts'

def resident():
    return int(Path('/proc/self/status').read_text().split('VmRSS:')[1].split()[0])

def worker(root, home):
    load(root)
    token = local.keyfile(home / 'keys/write-survey-bot.key')
    data = sys.stdin.buffer.read()
    hashes, samples = set(), []
    for _ in range(3):
        cpu, wall = process_time_ns(), perf_counter_ns()
        answer = check.compare_requests(home, token, BytesIO(data), max_bytes=len(data))
        wall = perf_counter_ns()-wall
        cpu = process_time_ns()-cpu
        assert answer['requests'] == 2048 and answer['status'] == 'ok'
        assert answer['tip'] == answer['matched'] == answer['published']
        assert len(answer['frames']) == 2048
        for i, (row,) in enumerate(answer['frames']):
            assert row['position'] == 1 + i % answer['tip']
        raw = memory.encode(answer).encode()
        hashes.add(sha256(raw).hexdigest())
        reply = len(raw)+1
        del raw, answer, row
        gc.collect()
        samples.append([round(cpu/1e6,2), round(wall/1e6,2), resident()])
    assert len(hashes) == 1
    print(memory.encode(dict(digest=hashes.pop(), output=reply, calls=samples,
                             peak_kib=getrusage(RUSAGE_SELF).ru_maxrss)))

def case(roots, home, version, size):
    owner = memory.identity('survey-bot', version)
    local.initialize(home, {'survey-bot':version}, 'standard')
    path = local.store(home, 'survey-bot')
    frames, clock = [], [None]
    service = memory.Service(path, owner, 'survey', writable=True)
    submit = service.submit
    def record(fields):
        frame = dict(agent='survey-bot', session='survey', request=dict(fields,op='submit'))
        frames.append(memory.encode(frame).encode()+b'\n')
        return submit(fields)
    try:
        with patch.object(memory.writer,'clock_now',lambda:clock[0]),patch.object(service,'submit',record):
            _, count = fixture.populate(service, (size-10)//2, False, True, clock)
    finally:
        service.close()
    assert count == size == len(frames)
    data = b''.join(islice(cycle(frames), 2048))
    db = path / memory.DB
    original = memory.checksum(db)
    result = dict(version=version, events=size, db_bytes=db.stat().st_size, input_bytes=len(data))
    order = list(zip(['direct','reuse'],roots))
    for label, root in (order if version=='3' else order[::-1]):
        args = [sys.executable, '-IBS', __file__, 'worker', root, home]
        result[label] = json.loads(subprocess.check_output(args,input=data))
        assert original == memory.checksum(db)
    assert result['direct']['digest'] == result['reuse']['digest']
    print(memory.encode(result), flush=True)

if sys.argv[1]=='worker':
    worker(Path(sys.argv[2]), Path(sys.argv[3]))
else:
    roots = [Path(arg).resolve() for arg in sys.argv[1:]]
    load(roots[1])
    for size in [16,128,512]:
        for version in ['3','4']:
            with TemporaryDirectory() as directory:
                case(roots,Path(directory)/'home',version,size)
```

## Offline package

Two builds at `3082079df2ab6e1002033d7754557dd51e8beba3` produced
identical 45-entry archives of 464,883 bytes. The
[offline check](../../examples/local/PACKAGE.md) passed before and
after the installed smoke test with both projectors on Cloud Linux.

- Archive SHA-256 `a66d6ddb8c5bf2020d61bc0fdb6a6c9e6df7190f9abf835e3c6e03ef3be3e083`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Reproduce the measurements

At this review's two-commit tip, save the listing as `compare.py`
in a fresh temporary directory. In Bash set `lab` to its absolute path.
Use a trusted source checkout. Both clients use the same kernel.

```bash
git show HEAD~2:scripts/local_check.py > "$lab/parent.py"
PYTHONPATH="$PWD:$PWD/src" python -B "$lab/compare.py" "$lab/parent.py"
```

```python
from importlib.util import module_from_spec, spec_from_file_location
import sys
from contextlib import contextmanager
from io import BytesIO
from itertools import cycle, islice
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import process_time_ns
import tracemalloc
from unittest.mock import patch
from scripts import local_memory as local, agent_memory as client, local_check as check
from scripts import probe_agent_memory as fixture

spec = spec_from_file_location('prior', sys.argv[1])
prior = module_from_spec(spec)
spec.loader.exec_module(prior)

def run(home, version, size):
    config = local.initialize(home, {'survey-bot':version}, 'compact')
    root = local.store(home, 'survey-bot')
    path = root / client.DB
    owner = client.identity('survey-bot',version)
    key = local.keyfile(home / 'keys/write-survey-bot.key')
    clock = [None]
    frames = []
    with client_service(root,owner,clock,frames) as service:
        rows, total = fixture.populate(service,(size-10)//2,False,True,clock)
    assert total==size and len(frames)==size
    original = client.checksum(path)
    def operate(reuse, data):
        module = check if reuse else prior
        return module.compare_requests(home,key,BytesIO(data),max_bytes=len(data))
    for count in sorted({size,128,512}):
        if count<size: continue
        journal=b''.join(islice(cycle(frames),count))
        with patch.object(prior,'retained',wraps=prior.retained) as review:
            expected = operate(False,journal)
            calls = review.call_count
        assert calls==count and expected['status']=='ok'
        with patch.object(check,'retained',wraps=check.retained) as review:
            merged = operate(True,journal)
            calls = review.call_count
        assert calls==size and merged==expected
        if count>size:
            merged['frames'][0][0].clear()
            assert merged['frames'][size][0]==expected['frames'][0][0]
        samples = {True:[],False:[]}
        for i in range(6):
            for mode in ([True,False] if i%2 else [False,True]):
                start=process_time_ns()
                answer=operate(mode,journal)
                samples[mode].append((process_time_ns()-start)/1e6)
                assert answer==expected
        result=dict(version=version,distinct=size,count=count)
        for mode,name in [(False,'direct'),(True,'reuse')]:
            tracemalloc.start()
            answer=operate(mode,journal)
            peak=tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            result[name]=dict(cpu_ms=median(samples[mode]),peak=peak,lookups=size if mode else count)
        assert client.checksum(path)==original
        print(client.encode(result),flush=True)


@contextmanager
def client_service(root,owner,clock,frames):
    service=client.Service(root,owner,'survey',writable=True)
    submit=service.submit
    def record(fields):
        frames.append(client.encode(dict(session='survey',agent=owner['agent'],request=dict(fields,op='submit'))).encode()+b'\n')
        return submit(fields)
    try:
        with patch.object(client.writer,'clock_now',lambda:clock[0]),patch.object(service,'submit',record):
            yield service
    finally:
        service.close()

for v in ['3','4']:
    for n in [10,64,128]:
        with TemporaryDirectory() as tmp:
            run(Path(tmp)/'trial',v,n)
```

## Validation and continuity

The resumption comparison forced hash collisions. Whole report digests
matched on projector 3 with 32 attempts and 16 retained lookups and on
projector 4 with 36 attempts and 17 lookups. Every result row remained
distinct. A change of publication during comparison was visible only
to the next read.

- [Parent #73](https://github.com/axendo79/ProjectNyx/pull/73) at `6a8a55ecc15a952620d12f97edb8b1be988fe21b`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/3082079df2ab6e1002033d7754557dd51e8beba3) on `codex/assignment-040`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-040).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on a fresh cumulative validation worktree based on 033
  recorded 3066 passed, 9 skipped in 519.57s (0:08:39). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 20 differences were
  documentation and measurement records.
- Earlier focused checks passed (44). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 101 passed in 11.53s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-040`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/040`. Maintainer integration,
  authority markers and real device acceptance remain separate.
