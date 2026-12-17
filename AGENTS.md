# ProjectNyx - Agent Instructions

Runtime: Python 3.14.2 in .venv. Tests: run the full pytest suite (`pytest -q`); all tests must pass.

## Authority
- spec/NYX_ARCHITECTURE.md is authoritative for what and why.
- spec/NYX_V0_IMPLEMENTATION.md is authoritative for how: schema, algorithms, defaults, tests.
- Accepted ADRs in decisions/[0-9][0-9][0-9][0-9]-*.md supersede the spec where they conflict.
- GAPS.md lists findings and their open or resolved status. Do not fix a gap outside your task scope.
- CLAUDE.md is a pointer to this file.

Accepted specifications and ADRs govern implementation. Material under `design/` is non-authoritative and may be analyzed or drafted when requested. It does not authorize implementation, supply missing defaults, or supersede accepted decisions. When implementation requires an unresolved decision, stop the dependent work and report it. Ratification must be recorded explicitly before implementation proceeds.

## Required reading order
Before consulting specification mechanics, read in this order:

1. Run `python scripts/check_docs.py --status` to locate the relevant ADR chain and open gaps, then read only the README sections, ADRs and GAPS entries that bear on the task.
2. [README.md](README.md) for shipped state and the [decision-to-code map](README.md#decision-to-code-map).
3. The applicable numbered ADR chain, including referenced amendments and superseding ADRs. An ADR's **Status** line governs its standing; use its **Implementation** line for current implementation status. Body text may describe decision-time state and must be read subject to those status markers and later accepted ADRs.
4. [NYX_ARCHITECTURE.md](spec/NYX_ARCHITECTURE.md), then [NYX_V0_IMPLEMENTATION.md](spec/NYX_V0_IMPLEMENTATION.md), subject to that ADR chain. Check [GAPS.md](GAPS.md) before dependent implementation; silence in a specification alone does not establish a gap until the applicable ADRs have been read.

For merge work, the required chain is [ADR 0013](decisions/0013-cross-belief-identity-semantics.md), then [ADR 0014](decisions/0014-cross-belief-reducer-and-hash-lineage.md) as amended by [ADR 0015](decisions/0015-candidate-scoped-verification.md), with stage limits in [ADR 0023](decisions/0023-stage-two-contract.md).

## Task classes

- A: mechanical (docs, links, renames, cleanup, CI fixes).
- B: bounded implementation of an accepted ADR with stated acceptance tests.
- C: audit (adversarial review, invariant search).
- D: authority (ADR drafting, rulings, semantic choices — stage per the ADR commit protocol).

A task is class D if it would implement or change behavior covered by the GAPS.md section "Undecided semantics (fail loud, on purpose)" or by any Proposed ADR; stop and report rather than proceeding. For any other open gap a task touches, read that GAPS.md entry before proceeding and stop if it names an unresolved decision.

## Standing rule
Build the accepted specifications and ADRs; do not redesign them or fill unresolved decisions. Never edit anything under
spec/ or decisions/. If you believe the spec is wrong, stop and report it;
do not implement your alternative.

## ADR commit protocol
For every future ADR, keep authority and implementation changes separate.
When the maintainer explicitly authorizes authority edits, use this protocol:
The maintainer commits authority changes with NYX_AUTHORITY_COMMIT=1; agents must never set it.

- **(A) Authority:** all edits under decisions/ and spec/. Stage only the
  authorized authority change, show `git status --short` and `git diff --cached`,
  then stop. The maintainer commits it; wait for their confirmation before
  continuing with implementation. Never commit authority files yourself.
- **(B) Implementation:** code, tests, README, GAPS and other non-authority docs.
  A (B) change never edits decisions/ or spec/. After the maintainer confirms
  the authority commit, implement, validate and commit only (B) files.
- After each (B) commit, stage a separate one-line (A) change marking that ADR's
  Implementation complete and citing the (B) commit hash. Show the status and
  staged diff, then stop for the maintainer's commit. Never include this marker
  in the implementation commit.
- Before every commit, inspect `git status --short` and the staged diff.
  Never mix different ADRs' work in one commit; finish each ADR in dependency order.
- Never use `--no-verify` or otherwise bypass a commit hook. If a hook refuses
  a commit, stop and report its output; do not work around it.

## Gap protocol
If the spec is silent on a decision your task requires, STOP and report the gap.
Do not infer, do not pick a reasonable default, do not leave a placeholder. A
halted task with a clearly stated gap is a success. A completed task built on a
guessed decision is a failure that costs more to unwind than it saved.

Halt cases (NYX_V0_IMPLEMENTATION.md section 7): backdated corrections;
origin-to-state transitions beyond observed; unspecified cross-belief verification
transitions. ADR 0014 supersedes ADR 0008; its reducer seam, lineage, progress,
publication, and recovery ship under projectors "1", "2" and "3"; projector "2"
uses incremental commitments (ADR 0025), and projector "3" adds ordinary-claim
forward corrections, replacements, and expiry (ADRs 0034/0035).
For the superseded differing-state merge refusal, see
[ADR 0015](decisions/0015-candidate-scoped-verification.md).
Merge and split handlers remain unimplemented; current stage limits are governed by
[ADR 0023](decisions/0023-stage-two-contract.md).

## Invariants
Event-sourced store. Layer A is append-only. fold is equivalent to
replay-from-genesis, an executable invariant rather than an aspiration. Any
change that makes replay non-deterministic is wrong regardless of what it fixes.

## Recovery for a fresh agent

As of 17 December 2026, follow the reading order above. Check HEAD,
worktree state and actual PR ancestry. Main cc7a0e3 is the merged baseline.
The development stack runs from #34 through #104 at 852bd9e on
codex/assignment-070. Separate review lines #29 and #33 do not replace it.
Newer documentation PRs do not change runtime status.

Use the [install steps](README.md#install-and-run-the-suite) with SQLite
FTS5. The December 17 Windows suites passed 2,234 tests on main and 3,816
on the draft, each with nine projector-specific skips. Use separate environments.
The durable log preserves provenance. Recency cannot settle a contradiction.
Trace one corrected candidate to original support and its ending under ADRs
0034 and 0035. The supplied reason cannot establish a model diagnosis.
Keep the R4 public-corpus restriction in [GAPS](GAPS.md). Use invented cases.

Next compare the decision-to-code map with the selected revision. On the draft
read the existing prioritized backlog in design/development.md and inspect the
070 depth regression before proposing performance work. The maintainer owns
integration order, missing authority markers and unresolved semantics.
No merge or migration follows from a passing test.
See the [December trials](design/continuity-trials.md) and the
[decision audit](design/decision-integrity.md) for handoff limits.
The saved numerical error has been reviewed. Check a recorded decision
against the supported cap and the client's stated cap separately.
Preserve first attempts. Offline checks grant no operational authority.

## Close every development assignment

Update the current status and recovery notes before closing work. Record
base and development revisions, changes, failed and rejected alternatives
with reasons, checks and skips, dependencies, unresolved risks, owner
decisions and the smallest safe next step. Preserve previous findings.
Separate proposal, authorization, implementation and verification. Exclude
private records and credentials. For read-only tasks provide the update
separately and flag pending documentation. A handoff grants no authority.
