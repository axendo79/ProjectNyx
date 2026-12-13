# Nyx development state and decisions

This is a continuity record for reviewed development branches. Only the
specifications and accepted decisions supply kernel authority. Read
[AGENTS.md](../AGENTS.md), run `python scripts/check_docs.py --status`
and follow the repository reading order on each new checkout.

## Current state

The local application on `codex/assignment-004` descends from the exact
[Assignment 003 candidate](assignment-003/README.md). See the
[004 ledger and checklist](assignment-004/README.md) for the parent,
implementation, tests, measurement files and release limits. The pending
Assignment 001 authority work stays in a separate checkout. Do not change
that index, integrate branches, deploy a service or open operational stores.

Use one implementation writer and independent reviewers. Continue from
the latest verified branch tip after checking ancestry, all worktrees,
staged files, hooks and baseline receipts. Preserve earlier evidence.
Record exact checks, skipped cases, failure reproductions, open limitations
and the review link for each bounded change. Verify both current and
historical evidence after interruption. Publish only shareable results.

## Prioritized backlog

| Order | Evidence and next action | Exit check |
| --- | --- | --- |
| P0 | The 004 archive assumes an intact source home. Prepare portable recovery using an independently retained digest and explicit identity on a fresh synthetic target. | Recover with the original home absent. Reject substitution, missing files, old snapshots against a newer receipt, unsafe paths and corrupted evidence. Reissue local credentials. |
| P0 | Startup and layout checks do not diagnose every store or intended host. Add an offline preflight and disposable compatibility check. | Report version, feature and permission problems without exposing contents, changing a source or silently repairing it. |
| P1 | Historical verification dominates direct costs. Test removal of repeated work within a single verified prefix. | Show exact response and corruption parity including damaged historical nodes, publication changes and stale reads. Keep a slower trial isolated. |
| P1 | The literal client can hide contradictory readings under a byte ceiling. Evaluate client-side selection, compression and provenance diversity. | Compare explicit history, conflicting facts, common versus independent sources, known priority, lost context and stale evidence with simpler controls. Never silently omit a disagreement or change standing. |
| P1 | Serialized clients share one worker. Measure head-of-line delay, capacity limits, memory and durable growth on increasing generated histories. | Bound representative scale, isolate slow work where safe and preserve writer serialization. |
| P2 | Standalone developer and inference compatibility needs reproducible distribution and capability documentation. | Test offline installation and removal on supported runners. Record hardware and live-provider gaps separately. |
| P2 | Other applications may consume evidence and timing data. Check public interoperability interfaces if available. | Use optional versioned examples and invented data only. No required third-party service, protected evaluations or cross-project coupling. |

## Consolidated decision register

| Open decision | Safe work that can continue | Hold until resolved |
| --- | --- | --- |
| Maintainer integration order and ADR 0036/0037 completion | Review branches, tests and evidence | Marker commits and integration |
| Host trust, key custody, access control and operator responsibilities | Disposable local trials with explicit roles and redacted diagnostics | Live data, exposed listeners and remote credentials |
| Backup custody, freshness and retention objectives | Synthetic copy comparisons against external receipts | Production recovery guarantees, deletion or rollback policy |
| Admitted source types and application mappings | Existing ordinary synthetic observations and read-only adapter checks | New evidence classes or silently relabeled sources |
| Epistemic rules and importance | Temporary client review paths, display choices and reproducible comparisons | Durable priority, automatic invalidation, new truth or retention semantics |
| Target devices, models, evaluation independence | Mock replies, platform CI and public synthetic probes | Hardware claims, live model trials or protected evaluation access |

Keep private review details out of public records. Record any changed
decision only after explicit authorization and any required ratification.
