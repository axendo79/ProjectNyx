# Search selected conversations in a larger export

The [records reader](../../scripts/intake_records.py) searches a
caller-selected interval of complete conversations in a captured
file up to 1 MiB. It never splits a message, rewrites an export,
decompresses an archive or follows a path found inside a document.
The [whole-file view](../assignment-055/README.md) and the original
256 KiB field decoder keep their limits.

## Disposable example

Run in a trusted checkout using synthetic data only.

```python
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts import intake, intake_records
sys.path.insert(0, 'tests')
from bench_exports import produce

with TemporaryDirectory() as tmp:
    home = Path(tmp) / 'stage'
    path = Path(tmp) / 'bench.jsonl'
    path.write_bytes(produce()[path.name])
    intake.initialize(home)
    pin = intake.scan(home, 'demo', path)['receipt']
    result = intake_records.search(home, 'demo', 1, path.name, expected=pin,
                                    framing='lines', layout='messages', first=9, last=12,
                                    term='Larch-7')
    print(result['status'], result['matches'], result['unchecked_bodies'])
```

This selection covers records 9 through 12, returns two body hits
and leaves eight records outside the search. The late correction
contains an escape. Its citation spans the original string field,
from byte 355490 up to but excluding byte 355606. Its message-level
session is `return-Ω`.
A title also contains the term. Titles cannot provide body matches.

The equivalent command for a retained disposable example is

    python -IBS scripts/intake_records.py "$STAGE" demo 1 bench.jsonl "$PIN" lines messages 9 12 Larch-7

Use an independently trusted receipt at the exact collection revision.
The file argument names a manifest entry. The scanner verifies its
original bytes, including padding. Reported sessions, roles, branches
and text are untrusted display data. Nothing grants authority, records
a correction or changes standing. The source remains retrievable even
when the selection cannot be decoded.

## Read the coverage before relying on a match

- Select `lines` for a .jsonl file with one conversation per physical
  line, or `array` for a .json array of conversations. Choose the
  `messages` or `mapping` layout explicitly. Number records from one
  and include both endpoints. Empty arrays have no selectable record.
  Array pointers still use zero-based indices. Line pointers include
  the original physical line number.
- Line endings can be LF, CRLF or CR. Each terminator counts toward
  that record. Lines outside the requested interval are never decoded.
  Each array member must independently pass strict field decoding,
  including duplicate-key checks, before any hits are returned. This
  costs more when requesting only one member. The punctuation scan
  locates boundaries. It cannot validate a member on its own.
- There are at most 4,096 records per file, 128 per selection and
  4,096 selected fields and entries each. Select up to 262,144 bytes of
  records. Array commas between members contribute to the half-open
  source interval `[start, end)` and are excluded from `selected_bytes`.
  No oversize record is subdivided. Record bounds, label positions and
  hit offsets are absolute byte positions in the captured source.
- Check status and `complete` together. Completeness concerns selected
  message bodies only. `unchecked_bodies` counts records outside that
  search, including all records on a refusal with a known total.
  Inspect omitted hits, unsupported parts, label issues and unresolved
  branches. A limited display may return a literal prefix of hits.
  A malformed selection returns no partial evidence. Invalid selectors
  or a budget too small even for the summary refuse the request.
  Document completeness is always false and freshness is unchecked.

## Independent evidence

    python -B -m pytest -q tests/test_intake_records.py tests/test_intake_chat.py

The [fixture](../../tests/bench_exports.py) was authored independently
before implementation. It includes 768 messages, a duplicate export,
a repeated group, a similar name, a quoted instruction and a later
correction. Three four-record intervals found three, two and two hits.
The search retains the similar name `Larch-70` as a literal match.
An ambiguous body in record six stays unavailable. A repeated key at
record seven in a separate copy invalidates any selected line interval
containing it. Historical branch labels survived restoration and a
separate process read both earlier and later revisions.

The first test expected a partially examined failed selection. The
test was corrected to require all bodies to be reported unchecked.
Two independent regressions then exposed a spurious first record for
empty arrays. Both now refuse the nonexistent interval. Of 36
independent ranges, 33 projected and three failed on duplicate keys.
All 53 hit spans and 159 attribution spans matched. An additional
42 framing intervals preserved 112 escaped citations. Eight mapping
intervals preserved 32 citations. Twelve malformed arrays refused.

## Exact 1 MiB histories

[Recorded samples](large.jsonl) use 32 groups. The first case selected
one record and found the late correction. The second selected eight
and returned four hits, with an unavailable ambiguous body. Selecting
nine records refused. Capture of one extra byte refused on both
formats without adding a revision.

| Format and records | Selected bytes | Output bytes | CPU ms | Elapsed ms | Traced peak bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lines 31 | 32,768 | 1,433 | 21.325 | 21.911 | 1,614,236 |
| Lines 25–32 | 262,144 | 3,264 | 82.648 | 93.054 | 4,129,552 |
| Array 31 | 32,768 | 1,402 | 251.562 | 297.310 | 2,010,812 |
| Array 25–32 | 262,144 | 3,143 | 220.159 | 220.468 | 4,129,484 |

[Reproduce](REPRODUCE.md) with one initial validation call, three
timed reads and one separate traced call. Output is compact ASCII JSON.
Timings are medians on shared Cloud Linux. Replacing whole-array
whitespace slices cut the single-record array sample from 3,149,291
to 2,010,812 traced bytes. These samples establish neither a general
speedup nor memory limits for a target machine.

## Validation and continuity

- [Parent #101](https://github.com/axendo79/ProjectNyx/pull/101) at `c190814c6458355f0780cb2b736395b1f0de2452`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/0a153f990a6fbc5b4b07a7ac4eb0f3fb5787906c) on `codex/assignment-068`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-068).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 308 passed in 14.39s. Full
  `python -B -m pytest -q -rs` recorded 3795 passed, 9 skipped in 707.21s (0:11:47).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 48 differences were documentation and measurement files.
  The fresh branch check recorded 1562 passed, 8 skipped in 130.40s (0:02:10)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-068`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `068`. Authority and integration decisions remain separate.
