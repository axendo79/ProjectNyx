# Assignment 015 — What disagreement survives a short context?

[Probe](../../scripts/probe_disagreement.py) · [Tests](../../tests/test_disagreement.py)
· [Original display experiment](../assignment-007/README.md)

A reader can see different values and still miss the original observation.
A display that never splits a group can hide every member of that group.
These are different failure modes. Keep the complete verified response
available for inspection. Do not infer consensus from the visible rows.

## Reproduce

```sh
python -IB scripts/probe_disagreement.py --projector-version 3 > pairs3.jsonl
python -IB scripts/probe_disagreement.py --projector-version 4 > pairs4.jsonl
python -B -m pytest -q tests/test_disagreement.py
```

Each selector produces 1,080 records. Sum the counts by method and
optionally stratify by `extra`, `view` or `preferred`. The Linux output
hashes with LF endings were

- 3 — `c2ded696b8f6e18becf85cea2570e5b4744c666ae30b45ce60e3d9496d4f1cf3`
- 4 — `b75beec9cf631fb9c6d8b7e093bfabfed38f3219b678b8d7f52ffe83a96dabb2`

Both selectors produced identical records after excluding the selector.
These are deterministic cases on a shared fixture. They are not independent
statistical replications. No model, durable preference or kernel changes.

## Trial design

Each fresh store has two distinct subjects with the same exact mention,
a mention without a claim, an excluded near name, and 0, 4 or 16 further
matching subjects. Reverse the two focal subjects' mention order. Read
current live candidates, current history and a tied recording-time prefix
before the correction and expiry. The same input clock function is kept
for the writer connection. Replacing it per event in an earlier trial
left the replay at the wrong prefix. The fixture check rejected that run.

Grade the two designated live candidate pairs at each cutoff. The first
pair includes the old station report and either the original or corrected
survey report. A second station report duplicates the first value. The
other pair is numeric zero and boolean false. An additional value expires.
Compare encoded JSON literals within a belief. A difference alone does
not establish logical contradiction, reliability, or falsity. The source
labels are external. Two station events have one declared family. Events
without a label stay unclassified, even if their references differ.

Use each budget of 1,024, 1,536, 2,048, 3,072 and 4,096 UTF-8 bytes with
and without an explicit preference for the old report. This preference
intentionally overlaps a labelled target. No other labels feed selection.
All methods start with the same complete audited recall. Item counts,
ending relations and support are checked before display. No partial row
is allowed. Compare methods within their respective formats first.

- JSONL uses index order. Recent uses latest support position first.
  Ranked promotes the first two distinct live values from each belief
  with alternatives. Explicit preference takes precedence. Only evidence
  lines count toward these budgets. Disclosures must travel separately.
- Prefix, belief and review use labelled column packets, including
  origin, completeness, omissions and an input digest in the budget.
  Prefix stops at the first row that cannot fit. Belief can skip a whole
  group to fit a later one. Review promotes distinct live representatives
  into the same priority tier as explicit preferences in original order.
  A requested row can still be displaced. Every nonempty packet is
  rechecked against the original input.

## Visibility per projector

Each method has 180 displays and 360 designated pairs. Both, one and
neither count exact IDs. Different counts focal beliefs showing at least
two unequal live literals from any candidates. Old and full count displays
with the designated old report and with all evidence respectively.
Ended counts displayed ended rows. Unknown sums unclassified support
events per display, counting repeats across displays.

| Method | Both | One | Neither | Different | Old | Full | Ended | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| JSONL | 159 | 94 | 107 | 171 | 137 | 24 | 63 | 402 |
| Recent | 132 | 98 | 130 | 144 | 102 | 24 | 36 | 518 |
| Ranked | 214 | 101 | 45 | 288 | 114 | 24 | 29 | 351 |
| Prefix | 164 | 54 | 142 | 176 | 113 | 44 | 54 | 475 |
| Belief | 174 | 0 | 186 | 174 | 101 | 44 | 51 | 447 |
| Review | 206 | 63 | 91 | 252 | 104 | 44 | 36 | 445 |

Without an explicit preference, JSONL exposed 84 designated pairs and
ranked exposed 80 of 180. With the preference those figures were 75 and
134. Review displayed the requested old candidate in 69 of 90 displays.
Ranked did so in all 90, but showed fewer ended rows overall than JSONL.
With 16 extra homonyms none of the six methods displayed a complete
answer at any tested budget. The earlier comparison had a different
workload and more complete answers under JSONL. Neither result warrants
a default or a claim about extraction accuracy.

An independent check covered 360 grades per selector with no extra names,
including exact value types, ending positions and source identities.
Removing grading and family constants left selection unchanged. Repeated
fresh stores with one extra name reproduced the full answers and 72
sample grades per selector. Tests include missing priority targets under
pressure, a duplicated source standing in for an original, stale input
refusal and zero-byte and complete displays.

## Validation and continuity

- `codex/assignment-015` in `/workspace/ProjectNyx-015` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 48](https://github.com/axendo79/ProjectNyx/pull/48)
  at `7c04dc2be9e6ac23cd57891b3b75c6d516cf38cd`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/76dc5165ef7920f562b0703229f21d8f4feb63d8) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-015).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx015`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,876 tests in 1144.73 seconds.
  The same nine skips as the 2,856-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative gate. Eight earlier documentation and sample files differed.
- All 18 focused checks passed after fixing the clock and separating the two visibility metrics.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
