# Assignment 018 — Bind a read-only answer to the local caller

[Interface](../../examples/local/AGENT.md) · [Source](../../scripts/local_inference.py)
· [Synthetic tests](../../tests/test_bound_context.py)

The earlier model formatter expects a trusted result. An independent
synthetic comparison showed that a copied response with swapped agent,
session and projector could still be formatted. A removed opposing row,
duplicate inner field or mismatched tip could also pass that formatter.
Those changes were made after the service returned. The test did not show
unauthorized access through the service.

The new parent path takes one explicit, bounded recall, checks a read
capability for just the enrolled agent and projector and dispatches
locally. There is no dynamic operation, writer activation, model request,
credential discovery or network transfer. The parent controls approved
selectors, paths, limits and session. The helper checks binding and
freshness, parses and re-encodes the entire row set, checks per-row
scope, property and literal matching and rejects partial or empty results.
The CLI counts the single trailing LF in the output limit. It uses the
existing packet validation module, now included in the offline inventory.

This is an application boundary for a trusted host. The trusted dispatch
and full audit establish completeness. A coherent narrower answer at an
identical log prefix cannot be detected solely by examining the returned
rows. Never use this as authentication for arbitrary external results.
Neither the formatter nor a role label provides prompt-injection immunity.
The calling application must control what evidence can be disclosed and
which actions may follow. Other agents and projects need no Nyx dependency
if their parent performs this step.

Independent subprocess checks on each projector refused 14 altered
response shapes, wrong roles, malformed, incomplete, stale, empty and
changed-prefix cases. They preserved literal role-looking text and
provenance, including across an interrupted publication and recovery.
No logical store, data version or ownership change was observed.
The first bound omitted the final LF. The updated 1,858-byte case fitted
exactly, while 1,857 and 64 produced 36-byte refusals. Values 63 and
524,289 exited with argument errors and no stdout. No model or live
external agent was used.

## Offline package check

Two builds at the implementation commit produced identical 45-entry
archives of 429,737 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.
The installed agent example returned 1,246 bytes and recovered the original
source on the second read with the pinned prefix.

- Commit `2cb2a8db8b1ea7480a65c09607f6d1b02bd01602`
- Archive SHA-256 `81c4e6f8266607a53091871177d299c4f741f5331ba989d4408ad01256af8fe5`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Validation and continuity

- `codex/assignment-018` in `/workspace/ProjectNyx-018` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 51](https://github.com/axendo79/ProjectNyx/pull/51)
  at `316ab6725ed47f2e183be29d8cf97b2245fcf26a`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/2cb2a8db8b1ea7480a65c09607f6d1b02bd01602) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-018).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx018`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,898 tests in 1080.54 seconds.
  The same nine skips as the 2,891-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Nine parent documentation and measurement files differed.
- The related context, service, telemetry and packaging suite passed 77 checks before the LF correction. All six focused checks passed with the final framing.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
