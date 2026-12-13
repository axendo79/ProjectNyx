# Assignment 026 — Avoid encoding rows that cannot be displayed

[Client](../../scripts/agent_memory.py) · [Display](../../scripts/context_packet.py)
· [Checks](../../tests/test_review_pages.py) · [Before](before.jsonl) · [After](after.jsonl)

## Scope

An independent review of six mixed 12-query batches on both projectors
found a single audit per batch and zero SQL on warmed repetitions in
the same view. The first read and audit dominated. Broader caching was
not justified. There were two local sources of repeated serialization.

- JSON Lines packing encoded an extra row even when no items or bytes
  remained. The packer stops before that call now. It still counts every
  omitted row and stops at the first whole line that cannot fit. A zero
  budget is valid. Packing operates on prepared JSON rows and does not
  validate the contents of omitted rows.
- [Review pages](../assignment-021/README.md) encoded tentative frames
  repeatedly, including every earlier and later page on each advance.
  The new pass uses the byte lengths of the exact revalidated JSON lines
  and counts commas between elements. The empty wrapper size depends
  only on the two decimal count widths and the complete flag for a given
  query, budget and answer. An actual encoded empty wrapper supplies
  that size. Every row must still fit in the computed partition.

Only the preceding and requested pages need full serialization during
an advance. Each actual size must match the calculated size. The previous
offset helps locate a candidate frame. Accept it only if the trusted
parent's retained string exactly matches the whole recomputed frame.
Any edited field, whitespace, repeated key, stale answer or changed
binding fails. Neither retrieval, complete source validation, permissions,
the need for a fresh answer nor the wire format changes.

## Reproduction

Run `python -B -m pytest -q tests/test_review_pages.py tests/test_agent_memory.py tests/test_context_packet.py tests/test_disagreement.py tests/test_bound_context.py`.
The first six failures reproduced extra line and frame encoding.
Two follow-up failures counted encoding inside both the continuation
parser and the test observer. The final parser reads the offset without
re-encoding and still checks exact equality. The observer now measures
only production encoding. A separate baseline encodes entire candidate
pages and compares partition boundaries across decimal width changes.

The following display-only experiment uses the 021 branch and the 026
implementation. The display code was unchanged between 021 and 025.
Use a separate clean synthetic checkout for each revision. Run the same
code in both. Keep the answer fixed for the display measurement only.
Real continuation requires the parent to obtain fresh evidence.

```bash
python -B - <<'PY'
import hashlib,json,sqlite3,sys,time,tracemalloc
from statistics import median
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from scripts import agent_memory as memory, context_packet as display, probe_disagreement as fixture

def sample(answer, items, budget):
    def series():
        frames = []
        last = None
        for _ in range(answer['returned'] + 1):
            last = display.review_page(answer, max_items=items, max_bytes=budget, previous=last)
            if last is None:
                return frames
            frames.append(last)
        raise RuntimeError('no end')

    counts = []
    encode = memory.encode
    def track(obj):
        text = encode(obj)
        if isinstance(obj,dict) and obj.get('format') == 'nyx-review-trial/1' and obj['rows']:
            counts.append(len(text.encode()))
        return text
    with patch.object(memory, 'encode', track):
        result = series()
    times = []
    for _ in range(5):
        start = time.process_time_ns()
        data = series()
        times.append((time.process_time_ns()-start)/1e6)
        assert data == result
    tracemalloc.start()
    try:
        assert series() == result
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return dict(projector=answer['projector_version'], rows=answer['returned'], items=items,
                budget=budget, pages=len(result), nonempty_encodes=len(counts),
                generated_bytes=sum(counts), cpu_ms=times, python_peak=peak,
                series_sha256=hashlib.sha256(encode(result).encode()).hexdigest(),
                python=sys.version.split()[0],sqlite=sqlite3.sqlite_version)

with TemporaryDirectory() as temp:
    for version in ('3','4'):
        answer=dict(fixture.answers(Path(temp)/version,version,16,False))['history']
        answer['query']=dict(fixture.QUERY,max_items=32,max_bytes=32768)
        for items,budget in [(4,1800),(10,6400),(32,32768)]:
            print(json.dumps(sample(answer,items,budget)),flush=True)
PY
```

The table pairs counts before and after per complete series, including
the final end check. Encodes and generated bytes cover nonempty frame
encodings only, including tentative and rechecked frames. They are not
network traffic. Peak bytes are traced Python allocations over a separate
series. CPU is the median of five uninstrumented series in milliseconds.
Every series returned the same exact frames as the baseline.

| P | Bytes | Items | Pages | Old encodes | New encodes | Old bytes | New bytes | Old peak | New peak | Old CPU | New CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 1800 | 4 | 12 | 442 | 24 | 718302 | 38414 | 243204 | 235555 | 37.53 | 27.69 |
| 3 | 6400 | 10 | 3 | 92 | 6 | 272336 | 24540 | 199368 | 196779 | 15.34 | 8.33 |
| 3 | 32768 | 32 | 1 | 46 | 2 | 274738 | 21450 | 232099 | 228114 | 8.4 | 3.27 |
| 4 | 1800 | 4 | 12 | 442 | 24 | 718302 | 38414 | 243681 | 238117 | 42.06 | 22.19 |
| 4 | 6400 | 10 | 3 | 92 | 6 | 272336 | 24540 | 198650 | 197834 | 12.26 | 8.51 |
| 4 | 32768 | 32 | 1 | 46 | 2 | 274738 | 21450 | 231961 | 227517 | 12.72 | 4.34 |

The client still validates all rows, repeating that work on each call.
Peak allocations changed little in this exercise. No end-to-end time
or device capacity conclusion follows from these display measurements.

## Independent comparisons

The final client matched 4,636 capped packing cases and 1,575 review
frames, including 99, 100, 101 and 112-row display-only inputs. Both
versions refused 32 oversized partitions and 160 invalid continuations.
Larger synthetic inputs exercised the pure function outside service
profile limits. No service limits were raised.

Six authenticated mixed batches produced identical wire bytes. For
the wide observation with a 29,180-byte request, line encodings fell
from 22 to 14 across twelve queries. The generated line bytes fell
from 181,932 to 63,312. This measures avoided work on excluded rows.
It cannot bound memory for result assembly or full verification.

## Validation and continuity

- `codex/assignment-026` in `/workspace/ProjectNyx-026` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 59](https://github.com/axendo79/ProjectNyx/pull/59)
  at `ee320250a0b39363f9e3f26ea414ec9053b8057b`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/8ce1218cfd95c84c87d2014fc4cebfdb7b54f07a) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-026).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx026`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,974 tests in 877.97 seconds.
  The same nine skips as the 2,964-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Thirteen earlier documentation and measurement files differed.
- 80 targeted checks passed.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
