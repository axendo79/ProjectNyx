# Assignment 052 — Recover and compare offline observations

[Runner](../../scripts/offline_history.py) · [Tests](../../tests/test_offline_history.py)
· [Case definitions and measurement units](../assignment-051/README.md)

Use a trusted checkout with CPython 3.14, stable private ancestors and
fresh absolute paths. The examples use Bash variables. A supervising
process must independently retain each checkpoint line and final
result outside the report directory. Never infer the trusted pin from
the file under review.

```bash
python -IBS scripts/offline_history.py run "$FIRST"
python -IBS scripts/offline_history.py verify "$FIRST" "$FINAL_SHA"
python -IBS scripts/offline_history.py run "$SECOND"
python -IBS scripts/offline_history.py compare "$FIRST" "$FINAL_SHA" "$SECOND" "$NEXT_SHA" 25
```

The only file in each new directory is `offline.jsonl`. The header
records the report format and fingerprints. It is followed by exactly
six closed outcome records in fixed order and a final digest of all
preceding bytes. Each compact ASCII JSON line ends with LF. The pin
in the final result covers the entire file including the seal. Each
checkpoint pin covers only the complete prefix just flushed and synced.
The checkpoint count includes failed observations. A final checkpoint
with count six still requires a seal.

## Interruption

When a run exits early, provide the last independently saved checkpoint
digest and a new destination. Keep the interrupted directory unchanged.

```bash
python -IBS scripts/offline_history.py recover "$PARTIAL" "$PREFIX_SHA" "$FRESH"
python -IBS scripts/offline_history.py verify "$FRESH" "$RECOVERED_SHA"
```

The runner requires the same runtime, build and workload. It validates
all complete lines before creating the destination. It retains exact
observations, including failures, and runs only the remaining cases.
The new header records the prior prefix pin, retained count and number
of ignored bytes after the final LF. At most 4,096 trailing bytes
are permitted. No partial record is parsed or copied. The interrupted
original remains the evidence for those bytes. A complete additional
line, missing checkpoint, mismatched pin, incompatible runtime or
already sealed file cannot be resumed. Start a separate run if the
interruption occurred outside a recoverable boundary.

Keep both the output and the pins. These digests cannot authenticate
an untrusted producer. The procedure assumes sole access to each new
directory and a stable trusted source tree. It tests process exits.
It supplies no device power-loss guarantee or cleanup of abandoned
scratch directories. There is no scheduler or automatic retry.

## Comparison

The two complete reports must agree on runtime and workload. Runtime
covers the Python implementation and version, OS family, interpreter
integer width and SQLite version. Workload covers the case definitions,
scorer, history and example scripts, JSON examples and fixture. Build covers the
entire fixed source list. Implementation changes are allowed in a
comparison and reported by `build_changed`. Keep host, hardware, load
and power settings comparable separately.

Inspect the latest failed isolation check first, then source and record
failures, then adapter failures. A previously failed case passing now
is listed separately. Only two successes produce resource deltas.
A passing run with no comparable pairs supplies no cost comparison.
The final argument is an explicit threshold of 1 through 1,000 percent.
A new cost strictly above that relative increase requests a repeat.
When the baseline is zero, any increase qualifies. Costs use integer
arithmetic. A recommendation cannot diagnose a regression on its own.

The CLI exits zero on a passed result, one for failures or review
recommendations and two for usage or unavailable evidence. Verification
of a well-formed report containing failures exits one. The result
remains available with its list of failures. No command emits raw
input arguments, paths, hostnames, task content or captured exceptions.

## Cloud observations

Two consecutive complete sets under concurrent test load had identical
build, runtime and workload fingerprints. All outcomes passed. At a
25 percent threshold, the two final runs raised no repeat flags.
An earlier pair on the build before the destination guard crossed
that threshold for mock 3 CPU time, from 155,747,888 to 199,129,506 ns.
Both observations in that pair used identical code. Timing noise can
trigger a repeat. See the
[first run](first.jsonl), [second run](second.jsonl) and
[comparison](comparison.jsonl). These files contain synthetic
measurements only. No hardware or model conclusions follow.

Tests force a subprocess exit immediately after each checkpoint,
including zero and six. They check fresh destinations, retained failed
rows, mismatched digests, extra and incomplete bytes, substitutions,
redaction and threshold boundaries. Independent comparison checked
128 pairs against exact arithmetic. Review also found that manually
nested reports could be read despite the creation restriction. Both
reading and writing now check the ancestor directories. All 15
independent nesting probes were refused. A later packaging review
caught reserved basenames that could create a directory before a
refusal. Six regression cases now require refusal before creation. Repeated process exits during
recovery at counts two, four and six preserved every earlier outcome.

## Validation and continuity

- [Parent #85](https://github.com/axendo79/ProjectNyx/pull/85) at `ae82a39a503586cde72f94aada612add151ac2c5`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/4319c170f5c28147ba0667aef5dd2b618a3ec749) on `codex/assignment-052`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-052).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 269 passed in 13.78s. Full
  `python -B -m pytest -q -rs` recorded 3403 passed, 9 skipped in 538.33s (0:08:58).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 19 differences were documentation and measurement files.
  The fresh branch check recorded 418 passed in 46.24s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-052`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `052`. Authority and integration decisions remain separate.
