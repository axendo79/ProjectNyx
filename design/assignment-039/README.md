# Assignment 039 — Account for saved requests across sessions

[Operator example](../../examples/local/README.md#compare-saved-requests) ·
[Offline diagnostic](../../scripts/local_check.py) · [Tests](../../tests/test_request_journal.py)
· [Two pending agents](../assignment-038/README.md)

## Why check attempts?

Success replies and original requests answer different questions.
Four committed receipts can match a restored four-event store even
if the caller also tried to submit an expiry. The new offline check
aligns each supplied request with the retained log. It distinguishes
the absent expiry from a committed, unpublished correction. It issues
no writes. No journal is kept by the service.

The CLI accepts one local agent's writer key and reads the caller's
bounded JSON Lines on stdin. It checks roles before reading, consumes
and prepares the entire input before opening a database transaction,
then verifies the store, reads one publication anchor and compares all
entries on that snapshot. The one-frame diagnostic and journal share
the same parser and retained-event lookup. Projector 4 preserves
strict raw payload spelling. Neither lookup changes the writer clock,
reconciles an index or reserves an event ID.

## Interpret coverage

For a fresh two-event store containing A and B, assume A and B below
match the retained request semantics. A prime marks a different
session on the same ID. C has never been submitted.

| Supplied entries | Matched positions | Unrepresented IDs | Result |
| --- | ---: | ---: | --- |
| B, A, B | 2 | 0 | ok |
| A, A | 1 | 1 | attention |
| A, B′ | 1 | 0 | attention |
| A, B, B′ | 2 | 0 | attention |
| A, B, C | 2 | 0 | attention |

The report preserves every frame and entry in input order. It does
not claim that the journal order is the append order or identify which
attempt committed. Two conflicting entries may both be absent.
Only matching rows disclose a position and event hash. Do not use
absence, a matching hash, or a complete comparison alone as authority
to retry. No tool can prove that the operator supplied every attempt.

## Checks

Six initial comparisons failed before implementation. Run
`python -B -m pytest -q tests/test_request_journal.py tests/test_local_receipts.py tests/test_compare_receipts.py`.
The regressions cover one independent audit, concurrent append and
publication, partial and repeated work, identity conflicts, strict
whitespace, malformed tails, corruption, byte and occurrence limits,
role separation and read-only behavior.

A separate review compared compact projector 3 and standard projector
4 on real disposable homes. At the respective caps of 512 and 2,048
repeated single requests, the reports used 60,050 and 239,763 bytes
including LF. Each matched one position. Exceeding a cap, malformed
strict input and oversized frames failed before audit. A concurrent
recovery advanced publication from two events to three. Both copies
of the same frame still reported pending and absent states inside
the earlier transaction. A fresh check showed published and absent.

This diagnostic checks each occurrence, including retries. It can
cost more than comparing the successful receipts by table scan.
The input budget limits bytes consumed from stdin. It does not bound
the memory or execution time of independent verification.

## Repeated submissions

Run the lookup-count comparison at this assignment’s implementation commit.
A later optimization can change the expected lookup counts.

[Eight measurements](repeated.jsonl) use a five-event store and
repeat the two original session frames 1, 5, 25 or 100 times. Nothing
is resubmitted. CPU is the median process time in milliseconds across
five calls. Python allocation peaks come from a separate call. The
output size is compact ASCII JSON plus one LF. For the separate calls
it covers only their collected entry lists. Neither comparison includes
a subprocess launch.

At 25 attempts the journal needed one independent audit and 25 retained
lookups. Ten single-frame calls repeated the audit ten times. On the
shared Cloud worker those approaches took 24.34 and 115.73 ms on
projector 3, and 20.76 and 138.41 ms on 4. At 500 attempts the journal
returned 58,046 bytes on both projectors. Its traced peak was 771,523
and 805,894 bytes respectively. Comparing successful replies via table
scans took less CPU in both 500-attempt cases and returned 194 bytes.
That comparison has different inputs and cannot report individual
absent requests. Keep these small-log results separate from recovery
time or device capacity.

To reproduce, save this listing as `repeated.py` in a temporary
directory. From the source checkout run
`PYTHONPATH="$PWD:$PWD/src" python -B /path/to/repeated.py`.

```python
"""Read-only workload control on a small unique log. Use the service for original receipts."""
from pathlib import Path
from io import BytesIO
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch
from statistics import median
import tracemalloc, json
from scripts import local_memory as service, agent_memory as agent, agent_demo as demo
from scripts import local_check as check, local_transport as wire

def run(home, version):
    config=service.initialize(home, {'one':version}, 'compact')
    key=service.keyfile(home/'keys/write-one.key')
    samples=demo.submissions()
    packets=[]
    for session, names in [('day',['label','reading','other']), ('night',['fix','expire'])]:
        entries=[samples[name] for name in names]
        if version=='4':
            for item in entries:
                item['payload']=' '+agent.encode(item['payload'])
        packets.append(wire.encode(dict(session=session,agent='one',request=dict(op='submit_many',entries=entries))))
    with service.exclusive(home), service.Supervisor(home,config).serving() as server:
        replies=[server.dispatch(key,raw) for raw in packets]
    assert all(r['status']=='ok' for r in replies)
    db=service.store(home,'one')/agent.DB
    original=agent.checksum(db)
    expected=[check.receipts(home,key,f)['entries'] for f in packets]
    assert len(expected)==2
    for factor in [1,5,25,100]:
        journal=b''.join(x+b'\n' for x in packets)*factor
        receipts=b''.join(wire.encode(x)+b'\n' for x in replies)*factor
        def call():
            return check.compare_requests(home,key,BytesIO(journal),max_bytes=len(journal))
        def compare():
            return check.compare_receipts(home,key,BytesIO(receipts),max_bytes=len(receipts))
        def first():
            return [check.receipts(home,key,f)['entries'] for f in packets*factor]
        def measure(fn):
            timings=[]
            for i in range(5):
                start=process_time_ns()
                result=fn()
                timings.append((process_time_ns()-start)/1e6)
            del result
            tracemalloc.start()
            try:
                answer=fn()
                peak=tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            return dict(cpu=median(timings), peak=peak, output=len(wire.encode(answer))+1)
        with patch.object(check,'retained',wraps=check.retained) as ret, patch.object(
                agent.verify_store,'verify_connection',wraps=agent.verify_store.verify_connection) as audit:
            result=call()
            assert ret.call_count==factor*5 and audit.call_count==1
        assert result['frames']==expected*factor and result['status']=='ok'
        saved=compare()
        assert saved['status']=='ok' and saved['duplicates']==(factor-1)*5
        record=dict(version=version,events=5,requests=factor*5,journal=measure(call),replies=measure(compare))
        if factor<=5:
            assert first()==expected*factor
            record['separate']=measure(first)
        assert agent.checksum(db)==original
        print(agent.encode(record),flush=True)
for version in ('3','4'):
    with TemporaryDirectory() as tmp:
        run(Path(tmp)/'trial',version)
```

## Offline package

Two builds at `7172c2d9783a21adfdaebace20b02180fc359208` produced
identical 45-entry archives of 464,324 bytes. The
[offline check](../../examples/local/PACKAGE.md) passed before and
after the installed smoke test with both projectors on Cloud Linux.

- Archive SHA-256 `46b38bd20f390ea56d3299ef5e6ee293027d3870b10c7ea0ea16fe103dd41b20`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Validation and continuity

An independent resumption check exercised standard projector 3 and
compact projector 4 at the 2,048 and 512 occurrence limits, respectively.
Eighteen malformed tails per projector and oversized inputs refused
before the audit. Overlapping publication left the original reader
pinned. The check preserved both a pending exact retry and the distinct
outcome after explicit recovery.

- [Parent #72](https://github.com/axendo79/ProjectNyx/pull/72) at `f46130d63c191b896db5039a84efd57b5ab52a41`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/7172c2d9783a21adfdaebace20b02180fc359208) on `codex/assignment-039`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-039).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on a fresh cumulative validation worktree based on 033
  recorded 3062 passed, 9 skipped in 517.77s (0:08:37). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 16 differences were
  documentation and measurement records.
- Earlier focused checks passed (288). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 97 passed in 11.96s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-039`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/039`. Maintainer integration,
  authority markers and real device acceptance remain separate.
