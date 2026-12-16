# Assignment 047 — Select context with an explicit byte limit

[Context reader](../../scripts/intake_context.py) · [Independent cases](../../tests/intake_collection.json)
· [Regression tests](../../tests/test_intake_context.py) · [Operator example](../../examples/local/INTAKE.md)

## Selection contract for this experiment

Ask for a literal term or one explicit project and key. Choose one
snapshot per collection and pass all expected receipts to check against
trusted capture records. One [collection review](../assignment-044/README.md)
checks and projects the selected bytes. The response retains scope,
receipt, digest, path and coordinate type for each reading. All strings
are untrusted, including an imported role, project label and purported
instruction. A parent must keep these values separate from permissions,
paths, tool input and instructions. No model call or Nyx submission occurs.

- A literal selection counts every nonoverlapping match in the selected
  projections. The visible prefix is in collection, path and occurrence
  order. Omitted hits remain counted.
- A comparison returns every qualifying declaration or none. Both the
  project and the declaration have citations. If a byte or row budget
  prevents delivery, the answer still gives the count and whether there
  are different strings. `different=null` means no eligible group was
  found. A correction marker does not determine which value is current.
- Check `excluded_claims` for the same key in files with absent or
  ambiguous project scope. These cannot qualify. Completeness refers
  to eligible evidence in the selected profile, even when exclusions
  exist. `disabled` counts readable formats that cannot supply automatic
  declarations. Such a format prevents a complete comparison.
- `failures` counts unavailable, invalid, unsupported and oversized
  projections by status. Inspect `unrecognized`, `omitted` and
  `complete`. A missing declaration in a later capture gives no
  evidence of expiry, falsity or intent. Freshness against the original
  files remains unchecked. Whole-document completeness is never asserted.

The budget covers successful compact ASCII JSON, including escaping
and the envelope. Exclude the terminal newline and generic refusal
record from that count. The default is 32,768 bytes and 32 rows.
Upper bounds are 524,288 bytes and 256 rows. If even the metadata cannot
fit, Python refuses and the CLI exits nonzero with a generic record.
The cap does not bound the intermediate review, database work,
tokenized prompt, model context or process memory.

## Independent checks

Run `python -B -m pytest -q tests/test_intake_context.py`. The frozen
public development fixture was authored against the preceding reading
interface without querying Nyx for answers. It includes 13 literals
and eight comparisons, two collection revisions, two sessions, similar
project names, unsupported and malformed files, escaped text, copies,
conflicting settings and missing evidence. Each result was checked again
after a pinned backup and restore to a new directory.

All 21 matched their expected responses. The pressure query returned
two of six occurrences and disclosed the other four. In total 24 of
28 expected occurrences were delivered. Independent CLI checks repeated
every query at exact size and one byte below. An additional review
matched all six DOCX, ODT and PDF citations and checked seven successive
byte boundaries. Regressions cover a misleading complete HTML miss
and independent copies of project citations.

## Cost

[Scale observations](scale.jsonl) repeat the [044 synthetic series](../assignment-044/README.md)
with `context(stage, {'lab':1}, expected={'lab':pin}, term='fixture', limit=16, max_bytes=4096)`.
Every delivered literal matched the larger review's path, digest,
excerpt and offsets. At 512 files the response occupied 3,765 bytes
and reported 10 delivered and 502 omitted. The full review with its
16-hit limit used 391,259 bytes. Peak traced allocations for a repeated
context call were 3,442,501 bytes. A single first-call observation
took 62.6 ms. Reducing output left substantial verification and
extraction work. The sample does not predict model token consumption
or target device latency.

## Validation and continuity

- [Parent #80](https://github.com/axendo79/ProjectNyx/pull/80) at `5a2d3b7549eff62e86c05d67b41714b299bf8136`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/57e03155c2082e2c750978e7a1858eb3860472b9) on `codex/assignment-047`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-047).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 177 passed in 8.23s. Full
  `python -B -m pytest -q -rs` recorded 3248 passed, 9 skipped in 548.00s (0:09:07).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 9 differences were documentation and measurement files.
  The fresh branch check recorded 264 passed in 16.63s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-047`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `047`. Authority and integration decisions remain separate.

### Exact source newlines on Windows

[Run 49682295386](https://github.com/axendo79/ProjectNyx/actions/runs/49682295386)
passed the updated metadata and archive checks. One later fixture
expected a 21-byte prefix even though Windows text output inserted
CRLF and the reader correctly reported 22. The new fixture writes its
intended UTF-8 bytes explicitly. A separate two-input probe verified
the same literal in raw intervals [21,32) and [22,33). The fixture
correction followed this implementation gate. No source reader changed.
