# Measure the request before attempting transport

A trusted parent can now ask the [adapter](../../scripts/local_inference.py)
for the exact number of UTF-8 bytes that its selected provider would
receive in the HTTP body. The helper shares the real body encoder and
returns only counts and a fit flag. It never opens a connection, selects
a provider, retries, drops evidence or submits a request. Existing
over-budget refusals remain in force.

```python
from scripts.local_inference import prompt_size

settings = dict(provider='ollama', model='trial', port=1, profile='compact')
cost = prompt_size(settings, verified_answer, 'What changed?')
```

Use a complete answer obtained by the trusted parent from
`read_context`. Preserve the exact selection, its original disclosures
and the answer together. Verify the intended agent, session, projector,
prefix and application policy before any use. The helper does not
authenticate externally supplied dictionaries. It inherits abstention
for stale, incomplete, truncated and unavailable results. An overflow is
a successful measurement, with `fits=False`. Only an operator or the
calling application can decide how to narrow a new retrieval.

| Result | Meaning |
| --- | --- |
| encoded_bytes | Exact encoded request body, including provider options |
| limit_bytes | Selected profile's input byte cap |
| remaining_bytes | Available bytes, zero when at or over the cap |
| excess_bytes | Bytes over the cap, zero for a request that fits |
| fits | True at or below the cap |

The measurement includes the question, provider model label, system
message, selected position, scope, cutoff and all evidence lines with
support and ending relations. The surrounding parent packet retains
the original selector and audit metadata. Generation limits, tokenizer
capacity, transport framing, server templates and available hardware
are separate. This helper assembles the bytes in memory and sets no
new input size or process memory guarantee.

## Measurements

[Reproduce](REPRODUCE.md) the [observations](observations.jsonl) with
fixed synthetic histories. Both projectors used a corrected row, an
expired row and a live correction. The example question was
`What changed?` and the model label was `trial`. Values are bytes.
LM Studio, llama.cpp and OpenAI-compatible encodings agreed here.

| Profile and case | Context | Parent frame | OpenAI-compatible | Ollama |
| --- | --- | --- | --- | --- |
| Compact, body at cap | 3,225 | 7,600 | 8,192 | 8,205 |
| Standard, body at cap | 10,251 | 28,668 | 32,768 | 32,781 |
| Compact, frame over cap | 2,982 | 8,193 | 7,239 | 7,252 |
| Standard, frame over cap | 9,125 | 32,769 | 28,742 | 28,755 |

The last two examples used a larger parent allowance to retrieve the
answer. At one byte below that frame size the parent refused. A frame
size alone cannot establish prompt fit in either direction.

## Checks

    python -B -m pytest -q tests/test_prompt_size.py tests/test_parent_limits.py

[Fourteen regressions](../../tests/test_prompt_size.py) initially
failed on the absent helper and now pass. An independent encoder
and the prior adapter agreed on 80 cases. Of these 56 fit, 24 overflowed,
16 were exactly at the cap and 16 were one byte over. A further 176
negative comparisons included stale reads after four injected publication
interruptions, invalid configuration and earlier refusal classes.
HTTP and socket calls were trapped. Inputs and database digests
remained intact. No inference or hardware compatibility was tested.

## Validation and continuity

- [Parent #96](https://github.com/axendo79/ProjectNyx/pull/96) at `ad1a396f1017ff3d1734f354fd75694b80877405`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/2bb100378650511cf95e24c836b402179dd7929f) on `codex/assignment-063`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-063).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 297 passed in 112.06s (0:01:52). Full
  `python -B -m pytest -q -rs` recorded 3687 passed, 9 skipped in 648.97s (0:10:48).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 37 differences were documentation and measurement files.
  The fresh branch check recorded 1368 passed, 8 skipped in 111.47s (0:01:51)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-063`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `063`. Authority and integration decisions remain separate.
