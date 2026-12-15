# Assignment 042 — Search decoded fields with original citations

[Reader](../../scripts/intake_views.py) · [Independent cases](../../tests/collection_cases.py)
· [Tests](../../tests/test_intake_views.py) · [Operator guide](../../examples/local/INTAKE.md)

## What a match means

Select `text-fields/1` explicitly by invoking the separate reader. It
projects verified bytes without altering the original intake manifest
or promoting a statement to a Nyx claim. Unsupported, malformed and
oversized files have no searchable prefix. The result counts all omitted
files and lists the first sixteen diagnostic entries. A result can be
complete for the requested text fields while excluding metadata,
markup, comments, attributes, hidden elements and object keys. It does
not certify validity of an entire format or visibility in a browser.

- Plain UTF-8 text and Markdown keep literal matching.
- JSON values use JSON Pointer paths. Null, Boolean and numeric literals
  retain their source spelling. Keys are path components, never commands.
  Duplicate decoded keys, nonfinite numbers, invalid Unicode and NUL
  refuse. A JSON Lines locator includes the one-based physical line.
  For an object with direct string `content`, its string `role` is an
  untrusted label. The nearest explicit `session` supplies a string or
  clears the label. Nested content arrays are ordinary JSON values.
- CSV uses the comma and double-quote dialect. The first row counts as
  record 1. Quoted fields retain the full encoded token as the citation,
  including quotes and any embedded CRLF. A formula remains text.
- HTML uses Python's parser on a restricted set of text nodes. No
  resource fetching, layout engine, script execution or CSS computation
  occurs. A match cannot cross an element boundary. Entity expansions
  refer to the raw entity bytes, even if a match selects just one of two
  decoded characters. Ambiguous self-closing hidden tags, unfinished
  buffered fragments and invalid character references refuse.

The UTF-8 `start` and `end` delimit the original raw bytes. For
`unit=field` the whole encoded field is the citation, excluding JSON
string delimiters. `character` is the zero-based decoded match position
in its field or node. The excerpt may be clipped. Data is always
untrusted, including a source that claims a system or assistant role.

The profile admits up to 256 KiB per file. Structured results allow
4,096 parts per source. JSON has a depth bound of 48 edges. CSV also
uses the interpreter's field-size ceiling, 131,072 characters here.
Results are ordered by collection, full relative path and source
occurrence. The schema and admission policy of Nyx are unchanged.

## Verification

Run `python -B -m pytest -q tests/test_intake_views.py` on the source
checkout. The independent cases contain two 17-path revisions spanning
physics, engineering, historical records, CAD settings, unresolved
software work and conversations. The literal-reader control checked
27 exact spans per revision. The separately selected fields profile
produced 36 expected hits over 34 searches, including five decoded
citations checked against their source bytes. The two sets cover
different representations. A raw escape or markup term need not be
present as decoded text.

Early reviews exposed misleading markup joins, a shadowed session label
and lingering JSON object references. After correction, 2,401 small
entity sequences yielded 31,164 checked byte spans. Additional cases
included 480 content values, 1,080 table fields, 50 HTML nodes and
20 malformed suffixes. A failed file returned no partial text.

In a separate Cloud allocation check a 200,005-byte node with one entity
used 29,410,185 peak traced bytes with a per-character map and 1,248,864
with a sparse map. Eight 127-kB JSON results previously remained
reachable until cyclic collection. None survived dropping caller
references after breaking the local recursive closure. The checks
isolate those fixtures and do not establish a general memory bound.

## Validation and continuity

- [Parent #75](https://github.com/axendo79/ProjectNyx/pull/75) at `dfda0d290d99089451de3eaec749d8f4c1f16dcb`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/f67cc2d7507eb97b8551887ed2f5a0fc4366a277) on `codex/assignment-042`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-042).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 56 passed in 2.32s. Full
  `python -B -m pytest -q -rs` recorded 3123 passed, 9 skipped in 549.38s (0:09:09).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [040](https://github.com/axendo79/ProjectNyx/pull/74) plus
  the ordered implementation patches had identical source and tests.
  Its 6 differences were documentation and measurement files.
  The fresh branch check recorded 139 passed in 8.42s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-042`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `042`. Authority and integration decisions remain separate.
