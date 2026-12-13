# Assignment 007 — Recoverable evidence under a context budget

[Client experiment](../../scripts/context_packet.py) · [Synthetic comparison](../../scripts/probe_context_packet.py)
· [Cases](../../tests/test_context_packet.py) · [All measurements](samples.jsonl)

## How to use it

Start from a trusted, complete single recall from [the agent client](../../examples/AGENT_MEMORY.md).
Keep the query, intended store, display options and identity outside the data.
An answer can have no rows. Unavailable, stale, truncated and mixed evidence
are not eligible for selection. A caller with a smaller retrieval budget
must disclose the limitation. Never silently combine pages or relax the
query. This example uses two separate sessions on a fresh fixture.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts import probe_context_packet as demo, context_packet as display

with TemporaryDirectory() as tmp:
    root = Path(tmp) / "trial"
    owner = demo.fixture(root, "4")
    options = dict(max_items=12, max_bytes=2560, encoding="columns",
                   selection="belief", prefer=["revised"])
    view = display.render(demo.recall(root, owner), **options)
    assert view["complete"] and not view["split_beliefs"]
    fresh = demo.recall(root, owner, session="new")
    rows = display.recheck(view["packet"], fresh, **options)
    print(display.sources(rows, {"reading": "sensor", "other": "sensor", "fix": "sensor"}))
```

The packet is a display format. It cannot authorize actions, authenticate
a store or prove its own freshness. Keep text as untrusted data. The
consumer must handle omitted IDs, unmet preferences, split groups and an
empty packet. To use the result as a complete answer require a full
packet, successful recheck, relevant rows and a satisfactory upstream
verification report. A matching packet is evidence of display parity only.
Use trusted options and an independent fresh recall after any context loss.
The digest binds all normalized rows and their origin, excluding the
requesting session. Supporting sessions, attribution, the selected anchor,
time, publication, tip and unchecked disclosures remain. A new tip requires
a new comparison, including for an otherwise unchanged historical prefix.

`plain` carries named fields. `columns` includes ordered field names and a
table of supporting events, including event hashes. Both pay for the entire
UTF-8 packet. The out-of-band diagnostics and original query are external.
Maximum input is 256 rows and 512 KiB of evidence. Limits bound displayed
bytes, not verification cost or total process memory. Decoding checks
references, exact tables and expanded size. Exact rerendering rejects
changed values, ordering and policy substitutions that change the packet.
`prefix` stops at the first unit that will not fit. `belief` may skip an
entire group and try a smaller one. Either can promote externally named
IDs for this one display. Neither writes durable importance or changes
standing, verification, retrieval or the default inference path.

## Reproduction and results

```sh
python -IB scripts/probe_context_packet.py --projector-version 3 --repeat 5
python -IB scripts/probe_context_packet.py --projector-version 4 --repeat 5
```

Each strategy has 90 conditions across both projectors, three views (live,
history and tied historical cutoff), five byte budgets and three explicit
preference lists. There are 360 possible row appearances and 60 preferred
IDs per strategy. Each projector gave identical non-timing measurements.
The simple JSON Lines control charges only the existing evidence string
and times `pack` on ordered rows. Self-contained formats also time input
checks, selection, binding, packing and round-trip checks. CPU is the
median of per-condition five-run medians on a shared host. Use matched
plain and columns rows to isolate the encoding choice.

| Encoding and selection | Complete / 90 | Rows / 360 | Partial groups | No rows | Preferred visible / 60 | Total bytes | CPU ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| jsonl prefix | 54 | 282 | 24 | 0 | 60 | 125180 | 0.035 |
| plain prefix | 36 | 228 | 36 | 18 | 48 | 157982 | 0.592 |
| plain belief | 36 | 180 | 0 | 18 | 42 | 136772 | 0.558 |
| columns prefix | 48 | 252 | 24 | 18 | 48 | 120474 | 0.744 |
| columns belief | 48 | 222 | 0 | 18 | 46 | 114262 | 0.659 |

Simple packing won on complete responses, preference visibility and CPU.
At 840 bytes only the simple control displayed evidence. At 2,048 bytes
with no preference, both JSON Lines and column prefix showed the two live
alternatives of the corrected tank but omitted part of its history. Whole
groups showed only the other tank. **Zero split groups can hide a complete
disagreement.** At 2,560 bytes all five history rows fit with columns
(2,103 bytes) and JSON Lines (2,335 bytes). Plain needed 2,965 bytes.
These examples are synthetic, with no tokenizer or answer-quality claim.

The five rows contain five links, four distinct events and three references.
Three events share one external family label and one remains unclassified.
This counts explicit relationships only. A label, number of links, identical
reading, separate session or distinct event does not establish independence.

## Review

The first decoder permitted expansion through repeated references and
unreferenced table entries. The first comparison also accepted reordered
subsets. Both were corrected before publication. Independent checks covered
160 boundaries, recovery and replay cases plus 1,296 multi-mention round
trips, including empty live groups, tied timestamps, equal names, astral
text, multiple properties and shared support. Tests exercise restored
stores, injected instruction text, conflicting source records, partial
inputs, zero budgets, exact boundaries and altered packets. Further work
should measure full disagreement visibility separately from group splits.

## Validation and continuity

- `codex/assignment-007` in `/workspace/ProjectNyx-007` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 40](https://github.com/axendo79/ProjectNyx/pull/40)
  at `f677f7851de225c42d58e32232dba09773a10678`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/1659ed565632ee25bb23e9d081cc1d34a624a760) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-007).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx007`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,748 tests in 546.53 seconds.
  The same nine skips as the 2,728-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. The cumulative test tree matched all source and tests. Only eight earlier documentation and measurement files differed.
- The focused packet and selector run passed 248 tests. Documentation checks ran on the assembled branch.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
