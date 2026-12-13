# Assignment 011 — Opt-in, mock-only memory measurements

[Demonstration and reader](../../scripts/local_telemetry.py) ·
[Tests](../../tests/test_local_telemetry.py) · [Open decisions](../development.md)

## Interoperability boundary

This is a worked example of the optional `memory_telemetry_field` interface in
[the public eTPS live-adapter guide](https://github.com/axendo79/eTPS/blob/main/docs/v0.2/LIVE_ADAPTER.md#arm-comparison-and-optional-memory-telemetry-2026-09-30)
(Git blob `dc667e7d6492071db35e41aadd368e1a8d5e3bc8`). Only the published
interface is used. There is no dependency, harness invocation, evaluation
workload, live generation, model assessment, end-to-end compatibility
claim or benchmark score. This developer-created trial cannot establish
independent evaluation results. It leaves provider requests, default
responses and the Nyx service unchanged.

```sh
python -IB scripts/local_telemetry.py --projector-version 3
python -IB scripts/local_telemetry.py --projector-version 3 --field x_nyx_trial
python -IB scripts/local_telemetry.py --projector-version 4 --field x_nyx_trial
```

The first command leaves the field undeclared. The result has an empty
diagnostic object for each mock. In the other commands, an application
could declare `{"memory_telemetry_field":"x_nyx_trial"}` in its harness
configuration. This declaration is never included in a model request.

The demo submits five synthetic events, closes the writer and opens a
separate read session via the local process. Each request includes one
complete recall with history. The client checks the exact evidence array
in the generated message, builds a new simulated response, sends the chat
request to a disposable mock and compares the recorded request with the
expected body. The telemetry reader uses the original simulated response
bytes. It does not rewrite provider traffic or load any journal.

## Accounting

Both projectors and four mock routes produced the following counts on
this fixture. Durations vary by host.

| Field | Result and scope |
| --- | --- |
| `beliefs_injected` | One distinct belief across three candidate rows, including retained evidence |
| `injected_chars` | 1,605 characters in the serialized JSON evidence array inside the user message, including JSON escaping |
| `nyx_context_bytes` | 1,492 UTF-8 bytes in the original evidence lines |
| `nyx_request_bytes` | 2,236 for the three OpenAI-style mock routes and 2,249 for Ollama, measured over each entire encoded body |
| `nyx_rows` | Three displayed candidate records |
| `nyx_retrieval_seconds` | Client monotonic interval around the local read, including transport and verification |
| `extraction_calls` | Zero. The fixture uses explicit structured ingestion |
| `extraction_prompt_tokens`, `extraction_completion_tokens`, `extraction_seconds`, `facts_rejected` | Null. No such observations were supplied |

Character counts, wire sizes and durations are distinct. No tokenizer
estimate or generation rate is inferred. Missing observations never
receive numeric credit. No prompt, retrieved text, identity, key or
evidence identifier is included in the generated metrics.

## Handling other diagnostic objects

`observe(raw, field)` takes a trusted literal top-level field name.
Dotted names are literal. Undeclared fields add nothing. No response
body (`None`) is unavailable. A decoded object without the key is
missing. Empty bytes, malformed JSON, duplicate keys, invalid Unicode,
unsupported value types and nonfinite numbers are invalid. The local
reader caps input at 65,536 bytes. A valid field contains a flat object
with text keys and finite numbers, text or null. Booleans, nested arrays
and objects invalidate the entire field. Unknown strings and negative
diagnostics are preserved verbatim. This reader does not sanitize them.
Treat returned data as untrusted and keep it outside prompts, decisions,
authorization and automatic logging.

Independent review checked 32 cases across live, historical, replay and
subject-scoped reads. It compared the exact JSON span, counts, latency
units, byte counts, literal field handling, opt-out and privacy of the
generated metrics. All eight opted-in mock exchanges returned valid
diagnostics and all eight undeclared exchanges omitted them.

## Validation and continuity

- `codex/assignment-011` in `/workspace/ProjectNyx-011` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 44](https://github.com/axendo79/ProjectNyx/pull/44)
  at `feeda620211e08f9682a99a300e645f035b854c8`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/8d734e90a391d8ed3c2e81c23a8c9df749559ad8) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-011).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx011`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,806 tests in 740.15 seconds.
  The same nine skips as the 2,789-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative gate tree. Nine prior documentation and measurement files differed.
- All 250 focused interface and selector checks passed.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
