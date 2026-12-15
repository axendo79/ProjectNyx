# Assignment 041 — Reversible file intake

[Operator guide](../../examples/local/INTAKE.md) · [Application](../../scripts/intake.py)
· [Tests](../../tests/test_intake.py) · [Scale results](scale.jsonl)

## Boundary and recovery

[ADR 0031 section 3](../../decisions/0031-source-report-claims.md)
requires a reviewed writer binding and vocabulary for external content,
including the initial mention. Ordinary files have no such binding.
The application therefore records separate source snapshots and issues
no Layer A writes. An authenticated parent can read Nyx independently
and review its evidence alongside a document selection. The comparison
does not assign truth, verification, source independence or corrections.

A scan checks all earlier manifests and every referenced blob before
inserting any new bytes. It verifies the source inventory again before
publishing. A scan interrupted before commit left the previous revision
intact. In independent Linux checks a reader pinned at revision 1
remained there before and after a lost reply following commit. A new
reader saw 2 after commit and exact retry left it at 2. No power-loss
or native Windows durability claim follows.

Independent review found four initial defects. Component order disagreed
with full path order at a result cap. Eager directory listing defeated
the entry cap. In-place changes could produce a mixed revision. A later
scan could reinsert a missing historical blob. Regressions now check full
path order, stopping at the first excess entry, rollback on file changes
and refusal before any cross-collection repair. Independent checks also
covered FIFOs, dangling installation markers and lexical Windows paths.

## Independent source histories

Two invented collections contained 17 paths and 16 distinct sources per
revision. One CAD setting changed at the same size and timestamp. One
note disappeared and a historical appendix appeared. Repeating either
scan did not publish again. Four manifests covered 18 distinct byte
sequences. Each revision returned 27 expected occurrences for 34 queries
in the 12 literal sources. Five other files were explicitly outside
literal coverage. Historical results survived removal of the source
trees. Both forward projectors passed the separate parent-read check.
These small fixtures do not measure general retrieval quality.

## Cost of a scan

The [measurements](scale.jsonl) cover one run per size on a shared
Cloud Linux host. Each file contains 8,192 bytes. Each timing pair gives
process CPU and elapsed milliseconds. Peak resident KiB covers the whole
process. The database counts exclude SQLite sidecars. The initial and
unchanged scans both read all source bytes. The revision changes one file.

| Files | Initial elapsed ms | First search ms | Repeat search ms | Unchanged scan ms | Changed scan ms | Peak KiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 20.53 | 1.52 | 1.05 | 3.10 | 8.68 | 21,748 |
| 128 | 23.30 | 8.64 | 4.64 | 28.60 | 22.11 | 22,152 |
| 384 | 78.17 | 9.96 | 9.27 | 58.12 | 44.69 | 23,160 |

The exact same 293-byte hit survived the extra unrelated files.
The 128-file rescan took longer than first capture. Scanning and
verification costs grow with stored history. There is no background
retention policy or total catalog quota. Conversion of arbitrary files
into kernel events, live models and operational use remain out of scope.

Save the following as `scale.py` in a fresh directory. From the trusted
checkout run `python -IBS /path/to/scale.py 16` and repeat in fresh
processes for 128 and 384. Use Linux for the resource counters.

```python
"""Run the isolated literal staging probe once per size from a trusted checkout."""
from pathlib import Path
from resource import getrusage, RUSAGE_SELF
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
sys.path.insert(0,str(Path.cwd()))
from scripts import intake as app


def call(f, *args):
    cpu, wall = process_time_ns(), perf_counter_ns()
    answer = f(*args)
    return answer, [round((process_time_ns()-cpu)/1e6, 2),round((perf_counter_ns()-wall)/1e6, 2)]


def run(n, root):
    drop, stage = root / 'drop', root / 'stage'
    drop.mkdir()
    for i in range(n):
        text = 'Decision AX-26: cobalt' if not i else f'Trial {i}: undecided'
        (drop/f'ref-{i:04d}.txt').write_bytes(text.encode().ljust(8192,b'.'))
    app.initialize(stage)
    saved, capture = call(app.scan,stage,'lab',drop)
    size = (stage/app.DB).stat().st_size
    query = (app.search,stage,{'lab':None},'AX-26')
    answer, first = call(*query)
    repeated, second = call(*query)
    stable, rescan = call(app.scan,stage,'lab',drop)
    assert repeated == answer and answer['complete'] and answer['matches']==1
    assert answer['hits'][0]['path']=='ref-0000.txt' and saved['files']==saved['new_blobs']==n
    assert not stable['changed'] and not stable['new_blobs']
    (drop/'ref-0000.txt').write_bytes(b'Updated AX-27: teal'.ljust(8192,b'.'))
    revised, change = call(app.scan,stage,'lab',drop)
    assert revised['revision']==2 and revised['new_blobs']==1
    assert app.search(stage,{'lab':1},'AX-26')==answer and app.search(*query[1:])['matches']==0
    assert app.verify(stage,expected={'lab':revised['receipt']})['pinned']
    return dict(files=n, source_bytes=n*8192, database=[size,(stage/app.DB).stat().st_size],
                capture=capture,first=first,second=second,rescan=rescan,change=change,
                hit_bytes=answer['hit_bytes'],peak_kib=getrusage(RUSAGE_SELF).ru_maxrss)


with TemporaryDirectory() as temp:
    print(app.memory.encode(run(int(sys.argv[1]),Path(temp))))
```

## Validation and continuity

- [Parent #74](https://github.com/axendo79/ProjectNyx/pull/74) at `18e0085204a2736013346c3d92d2d96ffda42ba9`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/3bce8be3b1e6689264a27409838dbbf1f413d8e2) on `codex/assignment-041`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-041).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 26 passed in 5.19s. Full
  `python -B -m pytest -q -rs` recorded 3087 passed, 9 skipped in 554.94s (0:09:14).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The full suite ran on the implementation branch before commit.
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-041`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `041`. Authority and integration decisions remain separate.
