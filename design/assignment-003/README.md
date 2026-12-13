# Assignment 003 development record

[Run the client](../../examples/AGENT_MEMORY.md) · [Compare measurements](evaluation.md) · [Assignment 002](../assignment-002/README.md)

## Review boundary

This branch adds a local experimental agent process, two offline harnesses
and tests. It leaves the kernel, schema, reports, hooks, authority files
and previous assignments unchanged. The comparison uses disposable synthetic
observations only. No deployment, operational migration, external inference,
private source review or protected evaluation took place.

The branch `codex/assignment-003` starts at the clean [PR 36](https://github.com/axendo79/ProjectNyx/pull/36)
tip `93f4f973fc8c8fd03f56bad2e475f3c73dc5e1cc`. Full history includes main
`cc7a0e336fe033bf8c054fd77725126765c92236` and the accepted Assignment 001
development candidate `c89a193c1e30d0f483d3c7b3e7a2d708f0f47338`.
The development worktree is `/workspace/ProjectNyx-003` with common Git
directory `/workspace/ProjectNyx/.git`. The separate Assignment 002 worktree
stays at the base. Assignment 001's staged 0036 diff retains SHA-256
`9590d130bef69139ae056cf3a1f257676ac9b8588e85201e22121601d464c154`.
The earlier integration package, including the 0037 marker proposal, and
Assignment 002 evidence verified against their existing checksum lists.
ADRs 0036 and 0037 are accepted. The candidate implements them and their
maintainer completion markers remain pending. This work supplies no markers.

## Verification record

Cloud Linux on 2026-12-13 used Python 3.14.2 from the project environment,
SQLite 3.50.4, pytest 9.2.0 and Git 2.56.1. Run
`python -m pytest -q -rs` from the repository root. The full runs overlapped
in separate checkouts. The table covers the pin and the two implementation
snapshots. The final comparison snapshot was matched by SHA-256 across
all tracked and new non-ignored files before committing. Scratch iterations
are excluded. Each commit requires inspection of status, staged changes,
whitespace, docs and the normal tracked hook via the Git wrapper.

| Snapshot | Commit | Passed | Skipped | Seconds |
| --- | --- | ---: | ---: | ---: |
| PR 36 pin | [`93f4f973fc`](https://github.com/axendo79/ProjectNyx/commit/93f4f973fc8c8fd03f56bad2e475f3c73dc5e1cc) | 2633 | 9 | 468.52 |
| Client, demo and regressions | [`275e80f93c`](https://github.com/axendo79/ProjectNyx/commit/275e80f93c399b8a2fb955248caa437cac40e8e7) | 2657 | 9 | 463.75 |
| Retrieval, recovery and historical probes | [`812988b285`](https://github.com/axendo79/ProjectNyx/commit/812988b285f4cf5717ff8b066227a40693a75e61) | 2669 | 9 | 488.55 |

All three runs retained the same skips. One legacy crash case uses
`materialize_pending` instead of snapshot rebuild. Four verifier cases
require the ADR 0025 representation, two require ADR 0025 lineage and two
cover legacy checkpoint disclosure. There were no new skips. The initial
`python scripts/check_docs.py --status` located the applicable decisions and
gaps. At the pin, both implementation commits and final documentation
check, `python -B scripts/check_docs.py --fix-none --quiet` reported zero
failures with 80 unchecked baseline and 102 unchecked design items (182
total). A combined rerun of the docs checker tests and both new test
modules passed all 96 cases.

* The [client tests](../../tests/test_agent_memory.py) cover publication
  loss after append, matching and conflicting retries, stale reads, tied
  cutoffs, read-only queries, index omission and explicit recovery, checked
  archives, one snapshot across an advancing publication, and tracing
  through cycles and missing records. A failing three-case run demonstrated
  inconsistent scoping or literal whitespace handling and nonfinite raw
  numbers. These cases passed after the client corrections.
* Independent synthetic checks exercised both projectors with 107 tied
  events, 102 mentions and five candidates across the 100-row page boundary,
  NFC and NFD text, astral characters, literal percent and underscore and
  a one-byte budget. A reader pinned at position 8 could coexist with an
  independent audit at 9. The client therefore uses a single connection and
  transaction for verification and the response. An omitted mention gave
  a plausible empty indexed page but failed the full audit.
* Reviewers demonstrated weaknesses in the initial scorer with substituted
  values, sources, ending targets, positions, statuses and a duplicate
  retained row. The [regression tests](../../tests/test_probe_agent_memory.py)
  and independent reruns checked all six cases. A separate comparison
  matched 96 directly rendered contexts. Full verification reports agreed
  on missing historical headers, altered O3 text and four additional
  synthetic damage cases per projector. See the [limits](evaluation.md).
* Both demo profiles ran in a clean standard-library virtual environment
  without pip. The Bash guide recovered two recorded events, verified
  their origin and compared all five read responses across processes.
  The larger runs also compared every candidate after restoration.
* A separate scratch harness forced a writer subprocess to exit immediately
  before or after publishing a fourth committed event, on both profiles.
  An exact retry left the original SQL dump unchanged, with publication
  at 3 or 4 respectively. Recovery on the restored copy reached 4 in
  all four cases. Replay evidence stayed identical. Its publication
  metadata correctly advanced for the pending cases. This was a process
  interruption test on Cloud storage, with no power-loss simulation.

## Handoff

The [branch review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-003)
is scoped to the Assignment 002 base. Check its exact head and CI on
GitHub. The handoff comprises the cumulative Git history and this record.
Cloud receipts, a binary-safe patch against the pin and a Git bundle are
kept separately in `/workspace/nyx003`. The raw [retrieval](retrieval.jsonl)
and [verification](audits.jsonl) measurements travel with the branch.
Their respective SHA-256 values are
`ea37501d9d67960fada4854768636e989ace580a6548e5a475bfc6bf62297165` and
`afe8309c46beb87ec483e566f80d926d076b5d7ed6d078573dc5de6c941882c8`.

## Consolidated maintainer review

1. **Integration order.** Review this draft as a delta against PR 36.
   Keep Assignment 001's authority actions separate. Reconcile exact
   ancestor commits and rerun validation if that stack changes. There is
   no authorization here to merge or activate a service.
2. **Trust and interoperability.** Decide who controls identity, source
   classes, write authorization, backup custody, confidentiality, limits
   and the supported wire format before considering operational use.
   The client is opt-in and single-agent. Provider messages are mocks.
   The [public Bridge feedback](../2026-10-15-bridge-feedback-for-nyx.md)
   describes a discovery need. This interface covers mention lookup,
   scoped beliefs and candidate provenance. It offers no search over
   arbitrary values or guaranteed relevance. No public matching Bridge
   repository was available under the owner. Follow the
   [separate source-only criteria](../assignment-002/criteria.md) under
   independent authorization, pin both sides and keep private findings out
   of this tree. Reconcile call sites, source and retry identity, projector,
   receipts, error handling and restoration before any local acceptance.
3. **Epistemic behavior.** The caller owns proposed edges, weakening and
   withdrawal signals. An ending can prompt review even when other support
   remains. Require a decision on provenance, alternative support, cycles,
   authority and contested updates before any durable dependency or
   truth-maintenance rule. A review path cannot establish falsity.
4. **Priority and resource guarantees.** The preference list applies only
   to display. It may hide contradictory evidence under pressure. Durable
   importance, revocation, retention, deletion or guaranteed visibility
   need separate authority. Before setting performance targets, agree on
   a population, collision rates, histories, device budgets, acceptable
   omissions and latency percentiles. Keep full verification and explicit
   incomplete outcomes. The digest trial stays outside the service.
