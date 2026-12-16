# Review alternative dependencies without choosing a truth value

A trace selects one path to each flagged candidate. In this
[public synthetic graph](../../tests/support_routes.json), removing
the link from `right` to `first` leaves **the entire trace response
unchanged**. Yet the two targets now have nine simple paths back to
a signal or an ending instead of eleven. A display built from the
two selected paths alone also loses the left observation and correction
event. An assistant cannot infer the unselected links from that response.

[Support review](../../scripts/support_review.py) takes the original
graph and asks a trusted, read-only parent for a single verified
trace including sources. The parent supplies a function accepting a
request dictionary and returning the corresponding service reply for
the chosen identity. Keep its capability out of imported data.

```python
from scripts.support_review import review

packet = review(read, agent='tester', session='review', projector_version='3',
                dependencies={'summary': ['a', 'b'], 'a': ['original']},
                signals={'original': 'weakened'}, targets=['summary'],
                max_bytes=8192)
```

Use IDs from that agent. Add `as_of` with an explicit offset to inspect a
historical prefix. The [tests](../../tests/test_support_review.py)
show the complete disposable supervisor setup for both projectors.

- Read `dependencies[x]` as a supplied list of possible supports for
  `x`. The graph is a caller hypothesis. Signals are external. Neither
  is written back or taken as proof. Paths can share evidence.
- The JSON text includes all direct links reachable from the targets,
  even through cycles or unflagged nodes. It retains event references
  for direct observations and endings, selected paths, cycle members,
  origin, remaining unchecked findings and the total supplied node
  count. A null selected path means no flag was reached.
- The digest binds the encoded request, response and ordered targets.
  It excludes the byte allowance and the resulting display. Keep the
  original inputs and verified response for review. No claim content,
  private input or retrieval instruction is required in the display.
- A stale publication, missing candidate anywhere in the request,
  inconsistent support or role, wrong identity or insufficient bytes
  refuses the display. The request allows 64 combined dependency keys,
  links and signals and up to 64 distinct targets. Encoded request,
  reply and display ceilings are 32,768, 524,288 and 524,288 UTF-8
  bytes respectively. The caller can lower the last ceiling. There
  is no partial graph fallback or enumeration of all simple paths.

## Reproduce and interpret

    python -B -m pytest -q tests/test_support_review.py tests/test_trace_overlap.py tests/test_trace_sources.py

The independent author supplied a ten-node fixture, explicit path
lists and source IDs. The new display preserved 13 edges and all seven
direct or ending event references in 3,274 bytes per projector in the
reviewer's sessions. The selected-path display took 1,973 bytes.
Changing one hidden edge changed the bound digest. The 22-node
layered case represented 1,024 paths with 40 links and one originating
event in 3,459 bytes. Its verified trace was 21,804 bytes. Both
examples refused one byte short. These counts depend on literal IDs
and attribution. The display cannot replace the complete trace.

Independent checks included 48 seeded graphs per projector, disconnected
cycles, all ten individual targets, multibyte identifiers and offset
spellings. Correction, replacement and expiry each covered three targets.
On both projectors an interruption after append left the published
view stale. After restart the display refused it and preserved historical
positions three and four. Read-only database hashes matched.

The prototype rejected a valid one-space event ID and accepted
inconsistent fields in fabricated replies. Four initial regression
failures covered attribution and opaque IDs. Two subsequent failures
covered a direct observation without a prior mention. All now pass.
Independent repeat rejected 48 of 51 substitutions per projector and
all four additional contradictory provenance or transition examples.
A valid multi-target transition still passed.

**Trust boundary.** The helper cannot authenticate a callback. A changed
non-prefix hash, a changed session present only on an ending event and
a substituted ending type with the successor outside the graph could
each remain internally consistent. Use the actual verified reader over
a trusted channel. Treat all returned labels as data. A potential loss
of support establishes neither falsity nor independence. No inference,
invalidation, durable dependency, retention rule or change to the trace
API is introduced.

## Validation and continuity

- [Parent #98](https://github.com/axendo79/ProjectNyx/pull/98) at `ec9a8e4d07414016358d1542b82bd48c42b28259`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/5ce45c4e7419ef998445f28aada65239e07bf0cf) on `codex/assignment-065`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-065).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 112 passed in 32.69s. Full
  `python -B -m pytest -q -rs` recorded 3742 passed, 9 skipped in 638.90s (0:10:38).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 43 differences were documentation and measurement files.
  The fresh branch check recorded 1457 passed, 8 skipped in 167.69s (0:02:47)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-065`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `065`. Authority and integration decisions remain separate.
