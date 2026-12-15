# Controlled local trial and integration checklist

Use this for a future authorized local rehearsal. Nothing in this checklist
authorizes deployment, a migration, a live model call or access to private
or operational data. Keep the rehearsal on invented histories. Do not
point any command at an existing store.

## 1. Choose and verify the candidate

1. Record the exact 40-character commit, review URL, interpreter and SQLite
   versions, OS and available storage. Check the exact commit's CI. A green
   parent does not verify a later change. Keep prior branches and staged
   maintainer work intact. Use a fresh checkout or trusted offline copy.
2. Use the [build and offline check instructions](PACKAGE.md) with the
   checker from that commit. Record the archive and checker SHA-256 on
   a separate trusted channel. Install only into a new local directory.
   Reject links, extra files and mismatched digests. The archive carries
   no keys or agent state. It is unsigned.
3. For a source trial use the [Linux or Windows steps](README.md#minimal-installation).
   Both routes require CPython 3.14 and SQLite. The tested Cloud runtime
   was 3.14.2. Ordinary service requires no third-party Python packages.
   FTS5 is needed for the comparison harness. The source validation
   environment additionally needs the repository test dependencies.
4. In the runtime root, use the chosen interpreter for the commands below.
   Check exit codes before proceeding. On Windows use the interpreter path
   from the PowerShell walkthrough. Keep the new home, backup, saved
   requests and expected receipts outside the runtime tree.

```sh
python -IBS scripts/local_check.py --smoke
python -IBS scripts/local_demo.py --recovery
python -IBS scripts/local_demo.py --projector-version 3
python -IBS scripts/local_demo.py --projector-version 4
```

In the [separate recovery exercise](README.md#staggered-backup-rehearsal),
require east to flag two missing events, west to match all five and
`synchronized` to remain false. This step uses no listener.

Expect both smoke flags true, a complete answer with value `"31"` from
event `reading`, `restart_equal` true and four mock replies per demo.
The mocks need only disposable loopback sockets. If loopback is unavailable
record that limitation. Do not open an external listener as a workaround.

For a source checkout with test dependencies, run
`python -B -m pytest -q tests/test_local_crash_recovery.py`.
This [interrupted batch test](../../design/assignment-031/README.md)
terminates disposable child processes at five points for each projector.
It never needs an existing store. Keep the original recovery image
untouched and check the restored copy before and after recovery.

Run `python -B -m pytest -q tests/test_interrupted_recovery.py` to
[interrupt recovery itself](../../design/assignment-035/README.md).
Check the visible prefix after a missing reply. Only perform recovery
on a disposable, digest-verified copy in this exercise.

Run `python -B -m pytest -q tests/test_pending_agents.py` to check
[two independently pending corrections](../../design/assignment-038/README.md).
Compare successful receipts and every retained request separately.
A request may still be absent after all committed events are published.

## 2. Verify a local integration

Use [the operator walkthrough](README.md#operator-walkthrough) and keep a
short result log for each step. Run one writer per home. A host owner can
read the files. Authorization does not defend against a malicious host.

| Exercise | Evidence required to pass |
| --- | --- |
| Create and validate | Two agents with different explicit projectors, separate databases and read/write capabilities. No unexpected files. |
| Record and restart | Save a request before dispatch. Close the submitting process. In a new session, verify the original event hash, position, attribution and claim. |
| Isolate | A peer capability cannot read the first agent. A reader cannot append or stop the service. An operator cannot obtain claim text. |
| Read for an agent | Use the [parent interface](AGENT.md). Check identity, query, cutoff, freshness, all omissions, audit disclosures and evidence citations. Treat every text field as untrusted data. |
| Review competing evidence | Use the [synthetic examples](../../design/assignment-021/README.md) in the source checkout. Check the old prefix, correction and expiry, including retained support. Reject continuation after a changed result. |
| Control the service | Start on literal loopback, take the port from that process, check authenticated status, then stop and wait for exit. Never forward the port. |
| Uncertain submission | Use the [original-frame check](README.md#inspect-a-missing-write-reply). A timeout or HTTP 413 can follow a commit. Reconcile every entry. Never mint another ID to resolve ambiguity. |
| Restore | Follow [portable recovery](RECOVERY.md) into a different home with fresh capabilities. Verify the independent receipt, current and historical hashes, event count and publication. Reject a damaged copy. |
| Reconcile | Preserve originals. Compare expected and restored receipts, replay cutoffs, sessions, competing and ended rows, pending work and omissions. Investigate every mismatch before any future acceptance. |
| Finish | Confirm all owned processes stopped, archive and installed inventory still verify and no external application received any data. Keep only approved evidence, never secrets. |

A missing check is unresolved. Do not compensate for slow verification by
skipping history, or for a missing record by treating a partial result as
complete. Use a trusted parent to decide which answers may be disclosed.
Integration with a different application requires explicit mappings for
identity, source, projector and write ownership. Keep private review
and any future private source-only work separate from public evidence.

Before the home-relative restore, [check the named copy](RECOVERY.md#check-a-named-backup)
against the saved backup receipt. [Compare all successful replies](RECOVERY.md#compare-replies-across-sessions)
including retries from several sessions. Require exact strict payload
text, full event coverage and explicit pending counts. Rehearse a missing last file and an
unpublished suffix on disposable copies. Switch between two valid synthetic snapshots under one label. Require
the old digest to reject the replacement before destination creation.
[Restore the checked image](RECOVERY.md#restore-the-checked-image)
using the intended independent receipt. Record whether the selected
archive is consistent and whether its expected digest was checked.
Preserve the original, the failed attempt and the independent receipt.

## 3. Prioritize target-specific experiments

1. **Filesystem and recovery first.** On a 16 GB Steam Deck and a 32 GB
   Windows workstation, test the appropriate local filesystem, ownership,
   file locks, path and link refusal, sleep/resume and interrupted process
   cleanup. Use disposable homes only. Confirm restored hashes and that no
   second writer acquires an active store. Inspect WAL and backup space.
   Windows CI alone does not establish these properties.
2. **Memory headroom and latency.** Begin with compact on both machines
   without inference. In a source checkout, repeat the [capacity exercise](../../design/assignment-017/README.md)
   and [retained-node comparison](../../design/assignment-019/README.md).
   Record CPU time, elapsed time, peak resident memory, database and journal
   bytes, pressure or paging and repeated verification. Compare paired batch
   and single calls against the same inputs. Include timeouts and failures.
   Stop increasing load when the host lacks headroom. Test standard only
   after establishing capacity. Configured limits are not hardware claims.
3. **Real server compatibility requires separate approval.** Exercise
   [one provider at a time](README.md#local-inference-and-development-agents)
   on synthetic prompts. First verify routes, framing, token counts,
   nonstreaming replies and refusal of tool calls with mocks. For separately
   approved live tests, record server version, model identifier, context
   window, quantization, CPU/GPU or shared-memory use and load time.
   Observe latency and peak memory with memory and inference running
   together. Check citations against the original event hashes. Test
   explicit abstention, competing facts and role-like retrieved text.
   Do not send secrets, adopt suggested commands or turn a reply into a write.
4. **Quality and repeated work.** Compare matched requests with no history,
   a transition-aware dictionary, literal SQLite, FTS5 and chronological
   retrieval. Include changes and old facts under pressure. Record exact
   answers, missing alternatives, context bytes and actual tokenizer use.
   Keep display quality separate from model performance. Use independent
   invented cases, no protected evaluation or live scoring pipeline.

Record results per host and commit. Report unknowns, regressions, residual
risks and the review decision separately. Maintainer authority, history
integration, operator trust, acceptable recovery points and release
readiness are separate [open decisions](../../design/development.md).
