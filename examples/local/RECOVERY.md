# Recover a synthetic agent without the original home

The [local service](README.md) supports home-relative archives. This separate
offline tool exports a closed SQLite snapshot with a fixed three-file inventory.
It can verify or restore a selected agent after the original deployment is
unavailable. It does not require its credentials, descriptor or other stores.

**Keep the receipt under independent trusted custody.** A digest can reject
changed bytes or an older snapshot against a newer receipt. Anyone who can
replace the receipt as well as the archive can substitute both. There is no
external timestamp, signature, encryption or automatic rollback witness.
Never compute your expected pin from an archive you received. Choose the
intended recovery point before opening it. The service does not know whether
a newer valid archive exists.

## Check the host and local state

From the checkout, with the minimal interpreter in the [guide](README.md),
run `python -IB scripts/local_check.py`. Add `--smoke` to create temporary
projector 3 and 4 homes, exercise independent client processes and use
disposable loopback mocks. Add `--home ABSOLUTE_PATH` for a read-only layout,
key inventory and independent verification check on a dedicated synthetic
deployment. Smoke mode never uses that directory for its trial.

A zero exit means the requested checks passed. The host report gives Python,
SQLite, platform and optional comparison FTS5 availability. FTS5 is unnecessary
for ordinary service. The deployment report distinguishes configuration or
key failures, an unavailable store and a verified but pending publication.
It gives agent names and counts without event content, keys or exception
messages. Treat these reports as operator data. Each agent has its own read
snapshot. There is no simultaneous multi-agent consistency guarantee. SQLite
can create shared-memory or empty WAL side files during read-only access.
No health check reconciles, migrates, appends or starts the target service.

## Export and restore exercise

This Bash walkthrough uses a fresh directory and the standard library.
It uses a local receipt file for demonstration only. Keep that file separate
from transport and replace the example with independent secure custody in
any future deployment design. Use an absolute path for the interpreter if
`python3.14` is outside your PATH. Run from a trusted checkout.

```bash
set -euo pipefail
trial=$(mktemp -d)
python3.14 -m venv --without-pip "$trial/env"
py="$trial/env/bin/python"
ctl=("$py" -IB scripts/local_memory.py)
copy=("$py" -IB scripts/local_recovery.py)
home="$trial/original"
archive="$trial/export"
restored="$trial/recovered"
"${ctl[@]}" init --home "$home" --profile compact --agent sensor=4 --agent peer=3
"$py" -IB - <<'PY' > "$trial/requests"
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from scripts.agent_demo import submissions
for event in submissions().values():
    print(json.dumps(dict(agent='sensor', session='initial', request=event)))
PY
"${ctl[@]}" stdio --home "$home" --key-file "$home/keys/write-sensor.key" < "$trial/requests" > "$trial/writes"
echo '{"agent":"sensor","session":"reader","request":{"op":"recall","text":"North tank","mode":"exact","property_id":"temperature-C","scope":"history","max_items":8,"max_bytes":4096}}' > "$trial/read"
"${ctl[@]}" stdio --home "$home" --key-file "$home/keys/read-sensor.key" < "$trial/read" > "$trial/before"
"$py" -IB scripts/local_check.py --home "$home"
"${copy[@]}" export --home "$home" --agent sensor --archive "$archive" > "$trial/receipt"
mv "$home" "$trial/kept-away"
read -r bytes pin < <("$py" -IB - "$trial/receipt" <<'PY'
import json, sys
from pathlib import Path
record = json.loads(Path(sys.argv[1]).read_bytes())
assert record['status'] == 'ok' and record['tip'] == 5 and not record['stale']
receipt = record['receipt']
assert receipt['format'] == 'nyx-local-export/1'
print(receipt['db_bytes'], receipt['pin'])
PY
)
args=(--archive "$archive" --agent sensor --projector-version 4 --profile compact --db-bytes "$bytes" --pin "$pin")
"${copy[@]}" inspect "${args[@]}"
"${copy[@]}" restore "${args[@]}" --destination "$restored"
"$py" -IB scripts/local_check.py --home "$restored"
"${ctl[@]}" stdio --home "$restored" --key-file "$restored/keys/read-sensor.key" < "$trial/read" > "$trial/after"
cmp "$trial/before" "$trial/after"
"$py" -IB - "$trial/after" <<'PY'
import json, sys
from pathlib import Path
answer = json.loads(Path(sys.argv[1]).read_bytes())
assert answer['complete'] and answer['retained'] == 2 and answer['live'] == 1
assert answer['position'] == answer['tip'] == 5
print('Restored one agent with all three readings and both endings')
PY
```

In PowerShell 7 use the same arguments with the interpreter from the Windows
[installation instructions](README.md). The following assumes the operator
has already obtained a trusted export receipt, stopped the writer and set
`$archive`, `$receiptPath` and a **new** absolute `$destination`. Check the
expected agent and profile against independently recorded deployment details.

```powershell
$record = Get-Content -Raw -LiteralPath $receiptPath | ConvertFrom-Json
if ($record.status -ne "ok" -or $record.receipt.format -ne "nyx-local-export/1") {
    throw "Unrecognized receipt"
}
$pinned = @("--archive", $archive, "--agent", "sensor", "--projector-version", "4",
            "--profile", "compact", "--db-bytes", $record.receipt.db_bytes, "--pin", $record.receipt.pin)
& $python -IB scripts/local_recovery.py inspect @pinned
if ($LASTEXITCODE -ne 0) { throw "Archive verification failed" }
& $python -IB scripts/local_recovery.py restore @pinned --destination $destination
if ($LASTEXITCODE -ne 0) { throw "Restore failed" }
& $python -IB scripts/local_check.py --home $destination
if ($LASTEXITCODE -ne 0) { throw "Review publication or store health" }
```

## Verification and limits

* Stop service first. Export takes the home lock and uses SQLite backup.
  Select a new local directory outside every deployment. The files are
  `identity.json`, `agent.sqlite` and `sha256`. They contain plaintext
  evidence and can include mention text in derived pages and free space.
  Protect the source, WAL and journals, archive, receipts, new home, temporary
  copies and returned evidence. This workflow is limited to dedicated
  ordinary synthetic agent stores. It cannot preserve managed report bundles.
* The receipt binds the exact DB digest and byte count, external agent,
  projector, service profile and format using SHA-256 of compact sorted
  UTF-8 JSON. `inspect` and `restore` require the external selection, byte
  count and pin. Both reject extra entries, links, wrong identity or size
  and compare the private staged image with the receipt before opening SQLite.
  The trial then checks the log, full historical commitments and discovery
  inventory independently and compares restored state against exact prefix
  replay. Raw projector 4 text is preserved, including whitespace.
* Restore rechecks the pinned copy, creates a fresh single-agent home and
  issues fresh keys. No input path can come from a model or an API request.
  The operator must control all ancestors, scratch space and receipt files.
  Plan space for several database copies. Keep a failed export or partial
  target out of service and retry into a new directory.
* A pending tip is explicit. Compare published and appended positions even
  if recording timestamps tie. An exact retry must leave pending publication
  alone. For a verified pending copy, use `local_memory.py recover` only
  against the restored working directory. Recheck health, point-in-time
  answers, event hashes, current and retained rows against trusted records.
  No automatic promotion, snapshot selection or source mutation occurs.
