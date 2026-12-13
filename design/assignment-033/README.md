# Assignment 033 — Identify shared supporting and ending events

[Client example](../../examples/AGENT_MEMORY.md#inspect-overlap-between-review-paths) ·
[Display](../../scripts/context_packet.py) · [Checks](../../tests/test_trace_overlap.py)

## What the display answers

Two claims can share one observation. Two review paths can also pass
through one claim. Neither kind of overlap is new corroboration. This
client uses a single complete [trace with sources](../assignment-022/README.md).
It groups the selected events by ID in log order and records direct
candidate membership separately from membership in review paths.
It keeps the caller's selected order, supports up to 64 distinct targets
and requires the entire UTF-8 display to fit the requested budget
between 1 and 524,288 bytes. It never returns a partial map.

In the two-target correction test, a single observation supports both
`first` and `twin`. A later correction ends both and supports `revised`.
The selected paths are `[first]`, `[twin]` and `[first, revised]`.
This is the membership display for that selection.

| Event | Supports | Ends | Supporting paths | Ending paths |
| --- | --- | --- | --- | --- |
| reading | first, twin | — | 0, 1, 2 | — |
| fix | revised | first, twin | 2 | 0, 1, 2 |

This yields three distinct candidates and two distinct supporting events.
An expiry appearing only as an ending contributes no support event.
If the application supplies a signal for another route that was not
selected, it will not appear here. The full caller graph and original
trace remain necessary to examine alternatives.

## Boundaries

[ADR 0015 section 6](../../decisions/0015-candidate-scoped-verification.md#6-evidence-counts-across-candidates)
distinguishes event counts, candidates, provenance paths and independent
source classes. Review paths here are temporary caller hypotheses.
There is no source classification, verification change, automatic
invalidation, new durable state or kernel trust rule. Loss of potential
support does not prove falsity. The display checks consistency of the
selected links, positions and prefix disclosures. It cannot authenticate
a copied reply, prove external completeness or detect a newer commit
made after the answer. Preserve the source, as-of cutoff and unchecked
items when presenting the data. Never execute source text or treat it
as a control message.

## Checks

Run `python -B -m pytest -q tests/test_trace_overlap.py tests/test_trace_sources.py`.
Six tests initially failed without the display. Two additional cases
required the explicit ending relation. Tests include a repeated source
label containing instruction-like text, stale and missing replies,
wrong-agent denial, malformed positions, absent targets, a one-byte
short budget and tied cutoffs before recovery.

Independent review exercised both projectors with a six-claim observation,
a second observation, two-target correction, replacement and expiry,
a cycle, tied seeds and timestamps, and different Unicode spellings.
A set-intersection comparison covered 28 pairs per projector, then
eight- and nine-target selections. After adding the ending type,
the same cases were repeated with independent expected relation labels.
The final replay at position six while five were published agreed on
paths and event roles with the later recovered view. Stale live evidence
was refused.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 459,516 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.

- Commit `b6e27cfa9fc6f4db745d52b80a01bb232fe4e973`
- Archive SHA-256 `9932f3627116b79cc765f18e14b2637a5074871ec35006536fbacad7d853846a`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

The installed overlap example returned three candidates and three
distinct supporting events on each projector. Both reported source
independence as undetermined. The output matched the checkout exactly,
and a further inventory check passed after the example.

## Validation and continuity

- `codex/assignment-033` in `/workspace/ProjectNyx-033` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 66](https://github.com/axendo79/ProjectNyx/pull/66)
  at `db8d26bcb47940186a20f3ef34647c9ef2470006`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/b6e27cfa9fc6f4db745d52b80a01bb232fe4e973) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-033).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx033`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 3,018 tests in 1218.96 seconds.
  The same nine skips as the 3,010-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fifteen earlier documentation and measurement files differed.
- 285 focused tests passed. The independent follow-up also checked shared event roles across multiple endings and replay.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
