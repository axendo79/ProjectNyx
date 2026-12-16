# Assignment 044 — Find related files and disagreements for review

[Application](../../scripts/intake_review.py) · [Independent labels](../../tests/association_cases.py)
· [Regression tests](../../tests/test_intake_review.py) · [Walkthrough](../../examples/local/INTAKE.md)

## How to read a review

`review/1` joins selected snapshots from a single staging catalog, with
one revision per collection. An optional expected receipt map covers
every selected collection. Use a separate trusted record of those
receipts. The reader checks the selected histories and blob digests
in one read transaction, then releases it before extraction. Run the
full catalog audit separately to check other blobs. The reader cannot
tell if files have changed since capture.

A document number is a zero-based position in the report. Compare
collection, revision, path, receipt and SHA-256 across reports.
`duplicates` groups identical bytes even across extensions. A local
cache reuses a selected projection only within one report and only
for the same digest and lowercase suffix. Distinct paths retain their
own citations. One copy does not independently corroborate another.

The trusted caller supplies optional literal topic and project rules.
They can match ordinary prose in any supported body or field. Each
rule records its first match per document. `topics` groups explicit
and suggested labels for browsing. Inspect signal kind for the basis.
`project_leads` is separate from explicit `projects`. A rule hit
cannot qualify a file for a value comparison. The rule, extraction and
association functions are separate from storage. No classifier runs
on ingest and no conclusion is stored.

### Explicit declarations

If a source already contains lines of the following form, the reader
can flag different strings for inspection.

```text
project: bracket
topic: clearance
claim: offset = 0.22 mm
correction: offset = 0.25 mm
```

A label or key is one lowercase ASCII letter followed by up to 47
lowercase ASCII letters, digits, underscores or hyphens. Grammar and
spacing are exact. Values have at least one non-whitespace character
and at most 1,024 UTF-8 bytes. Exact comparison preserves case, spaces,
units and Unicode composition. A difference might be typographic,
historical, a unit change or an error. A correction is only a marker.
No target, chronology, truth, priority, withdrawal or overwrite follows
from it. No file is authoritative.

Declarations must occupy an entire line of text, a selected Office
paragraph line or a line of a decoded field. All parts of a file share
its project scope. JSON and JSONL `role` and `session` subtrees
remain searchable but cannot supply signals. HTML nodes can split a
word. PDF page text can lose layout. Those two projections only
support literal matches and caller-supplied leads. Compare the
[fields](../assignment-042/README.md) and [body](../assignment-043/README.md)
citation conventions before presenting results.

A single distinct valid project permits comparisons. Missing or
ambiguous scope excludes a document while keeping its signals.
Repeated identical declarations are preserved. Malformed lines
beginning with a recognized prefix increment `unrecognized` and
prevent a complete result. A malformed project line also prevents
scope assignment. Groups are keyed by project and key, with
`[document, signal]` references and a `different` flag. A singleton
group is possible. Grouping identical labels across selected
collections may connect unrelated records. Select scopes deliberately.

### Limits

At most 16 collections, 512 files and 16 MiB of source bytes including
duplicates. The earlier reader limits apply individually. At most four
distinct PDF worker candidates per review, 16 rules per kind, 1,024
UTF-8 bytes per needle, 256 returned literal hits and 2 MiB of compact
ASCII JSON before the terminal newline. A smaller report budget is
accepted. Overflows refuse the report. A hit limit truncates the
ordered excerpt list while counting all matches. The returned
`complete` concerns requested projections and literal matches only.
Inspect per-document statuses, declaration scope and unsupported
content. `document_complete` is always false. Any excerpt, field,
label or path is untrusted data and must never drive an action.

## Checks and cost

Run `python -B -m pytest -q tests/test_intake_review.py`. Independent
labels predate the implementation. Both revisions and all 56 raw
citations matched, including escaped fields, accents and quoted CSV.
The first review flagged clearance and a composition difference in
a label. The second flagged orientation alone. Retrieval of the first
revision reproduced the report after the files were removed.

The review exposed false assignments from chat metadata and split
HTML text. Seven metadata matches remained searchable after exclusion
from classification. Another review exposed repeated prefix encoding
of 62,714,400 bytes for a single 46,401-byte paragraph. The revised
reader builds at most one offset map and one digest per cited body
unit. Independent checks verified 3,714 rendered citations.

[Scale observations](scale.jsonl) use 8, 64, 256 and 512 unique Markdown
files named by three-digit index starting at zero. Each contains four
LF-terminated lines, `project: frame-{i%4}`, `topic: cad`,
`claim: offset = {i%5} mm` and `fixture {i}`. Scan as `lab` and
call `review(stage, {'lab':1}, expected={'lab':pin}, term='fixture', limit=16)`.
The first call measured elapsed and process CPU nanoseconds. A second
equal call measured peak traced Python allocations. All four groups
retained every reference. The 512-file run took 51.6 ms and produced
391,259 JSON bytes for 31,122 source bytes despite the 16-hit limit.
This is a review artifact. It is too large for many model contexts.
One Cloud sample per size cannot predict target hardware performance.

## Validation and continuity

- [Parent #77](https://github.com/axendo79/ProjectNyx/pull/77) at `e8a58d60b5083d0eb88d0d8a1ada4a896f208b38`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/27a0bb7f23eff99bf68f6c24a511f6086078b05b) on `codex/assignment-044`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-044).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 104 passed in 3.54s. Full
  `python -B -m pytest -q -rs` recorded 3171 passed, 9 skipped in 522.90s (0:08:42).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [040](https://github.com/axendo79/ProjectNyx/pull/74) plus
  the ordered implementation patches had identical source and tests.
  Its 8 differences were documentation and measurement files.
  The fresh branch check recorded 187 passed in 9.80s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-044`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `044`. Authority and integration decisions remain separate.

## Windows capture and portable ZIP fixtures

[Windows run 041](https://github.com/axendo79/ProjectNyx/actions/runs/49678397945),
[042](https://github.com/axendo79/ProjectNyx/actions/runs/49678898213)
and [043](https://github.com/axendo79/ProjectNyx/actions/runs/49679445328)
failed when comparing path and open-handle metadata. The original
compound check did not identify the differing field. A separate
[portability change](https://github.com/axendo79/ProjectNyx/commit/0915439789cf363600eaf777390d4730b16844bf)
keeps exact device and nonzero file identity, size, modification time,
regular-file, link and reparse checks. On Windows it compares change
or creation time separately within each API. It checks the path again
after opening. A change within either view still refuses publication.
Synthetic tests exercise cross-view skew and changes during capture.
Use only closed, stable inputs under trusted ancestors.

The 043 run also exposed ZIP name normalization in a test writer.
Windows can replace a backslash before writing the archive. The revised
fixture inserts the intended name directly in both headers. All seven
malformed archives have identical SHA-256 digests to the original
Linux inputs, including when simulating Windows name normalization.
This test-only correction leaves the archive reader unchanged.

The additional implementation gate on Cloud Linux recorded 119 focused
passes and 3186 passed, 9 skipped in 539.06s (0:08:59). Docs checks reported zero failures,
80 baseline and 102 design items unchecked. The portable fixture was
verified separately after the full implementation gate. See the
stacked draft's Windows checks for native results. Linux simulation
alone cannot confirm the original Windows discrepancy.
