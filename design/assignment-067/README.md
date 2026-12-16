# Read whitespace before JSON separators

A padded conversation export exposed the issue within the original
size limit. The standard JSON decoder accepts `[1 , 2]`. The
[field view](../../scripts/intake_views.py) then skipped one character
before consuming the space and landed on the comma. It reported the
valid document as invalid. This also affected object members and
JSON Lines records.

The cursor now consumes JSON whitespace, checks the comma and consumes
following whitespace before reading the next member. It still requires
the entire input to pass strict decoding first. Repeated keys, non-finite
numbers, invalid delimiters and partial documents remain unavailable.
No source is reformatted. The original byte ranges, content hashes,
limits and view identifiers remain in force.

## Repeat

    python -B -m pytest -q tests/test_intake_separators.py tests/test_intake_views.py tests/test_intake_chat.py

On the parent the [new tests](../../tests/test_intake_separators.py)
recorded 14 failures and nine passes. The revision passed all 23 cases.
They check object and array members, CRLF, mixed spacing, escaped
strings, UTF-8 spans, duplicate keys and readback from the stage.

An independent set used decoded values and offsets from the original
synthetic tokens. The numbers count combinations of templates and
padding, including repeated negative controls.

| Inputs | Parent correct | Revised correct |
| --- | ---: | ---: |
| Valid JSON | 42 / 343 | 343 / 343 |
| Valid two-record JSON Lines | 6 / 63 | 63 / 63 |
| Malformed JSON refused | 320 / 320 | 320 / 320 |
| Malformed JSON Lines refused | 208 / 208 | 208 / 208 |

All 1,675 scalar citations matched. Six padded downstream examples
became readable. Three compact controls retained their results and
three trailing-comma controls still refused without exposing a prefix.
The review checked 24 literal occurrences plus declarations, batch
equality, label citations and branch identity. Read-only stage hashes
matched. A padded 262,144-byte array recovered five body hits with one
unavailable message and one unsupported part. Larger exports remain
outside the whole-document field budget.

## Validation and continuity

- [Parent #100](https://github.com/axendo79/ProjectNyx/pull/100) at `f2f8da7bbf12105b59ce482a59b17e13c4a9f2ba`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/0fc3315d397a82840cb0e0711af8dd841072c944) on `codex/assignment-067`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-067).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 288 passed in 14.45s. Full
  `python -B -m pytest -q -rs` recorded 3775 passed, 9 skipped in 680.32s (0:11:20).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 47 differences were documentation and measurement files.
  The fresh branch check recorded 1542 passed, 8 skipped in 137.01s (0:02:17)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-067`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `067`. Authority and integration decisions remain separate.
