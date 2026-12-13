# Memory lab for disposable fixtures

This experiment uses the [Nyx APIs](../scripts/memory_lab.py) from a complete
source checkout. It records two incompatible readings, corrects one and expires
the other. Each command starts a new process. Only the store and your retained
[requests](memory.json) cross that boundary. There is no model, network client,
automatic extraction or background worker.

Use a trusted, empty scratch location and synthetic input. Keep this store
separate from source reports, Bridge and operational data. Contents, source
metadata, backups and terminal output are plaintext. The lab marker protects
against accidental path selection. It provides no authentication or isolation
from a concurrent filesystem writer.

## Install and check the checkout

Use a full checkout of the reviewed branch and record its exact commit. Run
from the repository root throughout. Keep `schema.sql`, `src/`, `scripts/`
and `examples/` together. Python 3.14.2 with SQLite suffices for this offline
source installation. The retrieval comparison also needs SQLite FTS5.
For the full developer suite use the [editable install](../README.md#install-and-run-the-suite)
and run `python -m pytest -q -rs` and `python scripts/check_docs.py --fix-none`.
Use a fresh environment and approved dependency sources.

The following smoke test uses Bash. It needs no package downloads.

```bash
set -eu
git rev-parse HEAD
area=$(mktemp -d)
printf 'Keep this scratch directory for the next session: %s\n' "$area"
python3.14 -m venv --without-pip "$area/runtime"
py="$area/runtime/bin/python"
"$py" -I -B -c 'import sqlite3,sys; print(sys.version, sqlite3.sqlite_version)'
nyx_lab() {
    "$py" -I -B scripts/memory_lab.py --lab "$area/live" --projector-version 3 "$@"
}
nyx_lab init
nyx_lab submit label
nyx_lab submit reading
nyx_lab submit other > "$area/other.json"
cutoff=$("$py" -I -B -c 'import json,sys; print(json.load(sys.stdin)["committed"]["recorded_at"])' < "$area/other.json")
nyx_lab find North --mode prefix
nyx_lab list tank
nyx_lab belief temperature
nyx_lab submit fix > "$area/fix.json"
nyx_lab submit expire
nyx_lab submit fix > "$area/retry.json"
nyx_lab belief temperature > "$area/current.json"
nyx_lab belief temperature --as-of "$cutoff" > "$area/history.json"
nyx_lab verify
```

Check the discovery response for `status`, `stale`, `end` and `next_cursor`.
Follow the same query with `--limit` and `--cursor` until the end. Restart
after a publication invalidates a cursor. A failed or stale page cannot
establish absence. A prefix of `North` finds the mention `sensor` for
`tank`. Its listing identifies belief `temperature`. Search is literal
and case sensitive. It operates on mention text.

| After | Live values | Retained candidates | Evidence |
| --- | --- | --- | --- |
| label | none | none | A mention can exist without a belief. |
| reading | 31 | none | Direct observation from synthetic-meter. |
| other | 31 and 14 | none | A disagreement remains visible. |
| fix | 13 and 14 | first | Correction targets first and supplies a basis. |
| expire | 13 | first and second | The second candidate has an explicit expiry event. |

The current result includes provenance paths and the supporting event IDs.
Inspect `belief.event_dependencies` and `candidates.retained[].ending_relation`
to trace the change. The original values remain in history. The cutoff above
uses the committed recording timestamp at position 3. An occurrence timestamp
does not select that prefix. Equal recording times include every tied event
in log order. Read the reported position.

For other invented cases pass `submit ID --catalog FILE` with the same
JSON shape. Each ID denotes one complete retained request. Supply fresh IDs
for new events and candidates, and the recorded belief ID for a current
subject/property. Preserve source configuration, targets and basis. Keep
the original catalog and receipts outside the lab directory. The client
refuses duplicate JSON keys before decoding, even though this fixture uses
the ordinary projector 3 profile. It does not enable projector 4.

## Continue in another session

Return to the same checkout, set `area` to the printed directory and run
the following commands. Both output directories must be new siblings of
the live directory. Stop concurrent users before making a backup.

```bash
set -eu
py="$area/runtime/bin/python"
nyx_store() {
    directory=$1
    shift
    "$py" -I -B scripts/memory_lab.py --lab "$directory" --projector-version 3 "$@"
}
nyx_store "$area/live" backup "$area/archive"
nyx_store "$area/archive" restore "$area/restored"
nyx_store "$area/restored" verify > "$area/verified.json"
nyx_store "$area/restored" belief temperature > "$area/restored.json"
"$py" -I -B - "$area" <<'PY'
import json
from pathlib import Path
import sys
def read(name):
    return json.loads((Path(sys.argv[1]) / (name + '.json')).read_bytes())
for field in ('committed', 'payload'):
    assert read('fix')[field] == read('retry')[field]
assert read('current') == read('restored')
assert read('verified')['ok'] and read('verified')['event_count'] == 5
assert read('history')['position'] == 3
assert {c['value'] for c in read('history')['candidates']['live']} == {'31', '14'}
assert [c['value'] for c in read('current')['candidates']['live']] == ['13']
assert not read('current')['stale']
print('Verified five events, history, identity retry and restored evidence')
PY
```

Keep the complete archive directory, including its hidden marker and digest,
with the Git revision and separate retained requests. SQLite backup captures a
consistent image. The digest checks accidental change. Keep a trusted copy of
the digest separately if needed. A failed output can leave partial files.
Use a fresh destination for another attempt. Never open the archived database
in place for inspection. Restore verifies a scratch image first.

## Recover and diagnose

- An uncertain append can already be committed. Retry the exact same request.
  Compare the envelope and payload. The returned status can reflect later work.
  A conflicting ID or key refuses. A retry leaves pending publication alone.
- New work audits the store, reconciles projector 3 and appends under the
  sole writer. Publication follows in a separate transaction. Reconciliation
  and full audits are intentionally expensive in this short-lived client.
- Compare `verify` freshness, the published status and recorded-time replay.
  A valid store can have pending events. If Layer A is intact and the issue
  is pending work or damaged derived rows, keep an independent copy first.
  On a disposable working lab run `nyx_store "$area/restored" recover`
  followed by `nyx_store "$area/restored" verify`. Check the event count,
  tip, applied position, candidate sets and original evidence. Recovery
  rebuilds the selected publication from the log. Never edit a log row.
- On checksum, log, schema or source disagreement, stop writes, preserve
  evidence and return to a verified earlier archive in another directory.
  An archive cannot recover requests lost after its cutoff.
- For a managed ADR report store use the separate
  [report bundle procedure](../README.md#public-adr-source-reports), including
  release files, complete request manifests, policy and repository bindings.
  The lab archive does not capture those dependencies.

The [subprocess tests](../tests/test_memory_lab.py) cover a deleted discovery
row, pending retries, conflicting requests, failed restore and cross-session
equality. The [evaluation](../design/assignment-002/evaluation.md) measures how
much retrieved evidence survives a fixed display budget.
