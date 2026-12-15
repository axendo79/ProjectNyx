# Run a local Nyx memory service

Use the [controlled trial checklist](ACCEPTANCE.md) to record an
installation, integration and recovery rehearsal on a future target.

This is a controlled experiment for a trusted owner and disposable synthetic
observations. One process serves up to sixteen agent identities, each with a
separate SQLite database, projector and pair of keys. Sessions are labels
within an agent. Read and write keys can see **all sessions of that agent**.

Start with the [self-contained demo](../../scripts/local_demo.py). It launches
the server, submits a label and a reading from one process, waits for that
process to exit and reads from a new process and session. It checks a peer
has no events, restarts the server, compares provenance and exercises four
local chat integrations using a disposable mock server.

For offline diagnostics and a portable per-agent copy that can be verified
without the original home, use the [separate recovery tool](RECOVERY.md).
Keep its receipt independently.

For a standalone runtime built from a pinned commit, follow the
[offline package procedure](PACKAGE.md). Start a separate home outside
the extracted tree. The checkout procedure below remains available.

## Minimal installation

From a trusted checkout of this branch, use CPython 3.14.2 with SQLite
including FTS5 for the comparison. The scripts load the adjacent checkout.
No wheels, model, API key, pip installation or external network are needed
for this demonstration. Use a private local directory on a single machine.
Avoid shares, synchronized folders, mounted remote drives and linked paths.

### Linux and Bash

Use the installed interpreter's absolute path if `python3.14` is outside
your PATH. Keep the shell variables for the walkthrough.

```bash
set -euo pipefail
lab=$(mktemp -d)
python3.14 -m venv --without-pip "$lab/env"
py="$lab/env/bin/python"
"$py" -IB -c 'import sys, sqlite3; print(sys.version, sqlite3.sqlite_version)'
"$py" -IB scripts/local_demo.py --projector-version 3 > "$lab/three.json"
"$py" -IB scripts/local_demo.py --projector-version 4 > "$lab/four.json"
"$py" -IB - "$lab/three.json" "$lab/four.json" <<'PY'
import json, sys
from pathlib import Path
for arg in sys.argv[1:]:
    trial = json.loads(Path(arg).read_bytes())
    assert trial['restart_equal'] and trial['evidence']['complete']
    assert len(trial['mock_replies']) == 4
    row = json.loads(trial['evidence']['context'])
    print(trial['projector_version'], row['value'], row['support'][0]['event_id'])
PY
```

Expect `3 31 reading` and `4 31 reading`. Each demo removes its temporary
service after stopping the two loopback listeners.

### Windows and PowerShell 7

Use an existing Python 3.14 installation on a local NTFS volume and a
private temporary directory. Confirm the interpreter reports the intended
version. The following example leaves the virtual environment in the
temporary directory for the next check.

```powershell
$ErrorActionPreference = "Stop"
$lab = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
py -3.14 -m venv --without-pip (Join-Path $lab "env")
if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
$python = Join-Path $lab "env\Scripts\python.exe"
& $python -IB -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version)"
foreach ($p in @("3","4")) {
    $result = & $python -IB scripts/local_demo.py --projector-version $p
    if ($LASTEXITCODE -ne 0) { throw "demo failed" }
    $trial = $result | ConvertFrom-Json
    if (!$trial.restart_equal -or !$trial.evidence.complete) { throw "incomplete demo" }
    ($trial.evidence.context | ConvertFrom-Json).support
}
```

The repository's Windows CI runs the Python integration tests. Verify
filesystem permissions and process cleanup separately on any target OS.
No physical Steam Deck or Windows workstation was exercised in Cloud.

## Staggered backup rehearsal

From the runtime root run `python -IBS scripts/local_demo.py --recovery`.
Use the same interpreter path as above. This standard I/O demonstration
needs no listener, model, keys or existing data from the operator.
It creates two synthetic agents and recovers their named copies in
separate new homes. It removes the whole temporary exercise on exit.

Expect exit zero, `status` equal to `ok` and `synchronized` false.
East must report two of four events restored and `attention` when
compared with its later receipts. West must report all five and `ok`.
Both check out against the receipts held at their individual cutoffs.
An internally sound backup can still miss a later correction.
[Check the evidence and limits](../../design/assignment-029/README.md)
before a manual recovery trial.

## Operator walkthrough

These commands use the Bash variables from the install step. The home must
be new, absolute, outside other Nyx deployments, with an existing parent.
Choose a projector for every agent. The profile and enrollment remain fixed
for the deployment. Do not edit the generated descriptor or repoint a store.

```bash
ctl=("$py" -IB scripts/local_memory.py)
root="$lab/service"
"${ctl[@]}" init --home "$root" --profile compact --agent observer=3 --agent peer=4
"${ctl[@]}" validate --home "$root"
"${ctl[@]}" verify --home "$root" --agent observer
cat > "$lab/request" <<'JSON'
{"agent":"observer","session":"morning","request":{"op":"submit_many","entries":[{"op":"submit","event_id":"label","event_type":"entity_mention_recorded","reference":"meter/name","occurred_at":"2026-10-10T12:00:00Z","entity_refs":["tank"],"payload":{"mention_id":"sensor","subject_id":"tank","text":"North tank","link_state":"constitutive"}},{"op":"submit","event_id":"reading","event_type":"observation_recorded","reference":"meter/1","occurred_at":"2026-10-10T12:01:00Z","entity_refs":["tank"],"payload":{"claims":[{"subject_id":"tank","mention_id":"sensor","property_id":"temperature-C","belief_id":"temperature","claim_candidate_id":"first","value":"31","verifiability":"externally_checkable"}]}}]}}
JSON
cat > "$lab/query" <<'JSON'
{"agent":"observer","session":"evening","request":{"op":"recall","text":"North tank","mode":"exact","property_id":"temperature-C","scope":"live","max_items":4,"max_bytes":2048}}
JSON
"${ctl[@]}" stdio --home "$root" --key-file "$root/keys/write-observer.key" < "$lab/request" > "$lab/receipts"
"${ctl[@]}" stdio --home "$root" --key-file "$root/keys/read-observer.key" < "$lab/query" | tee "$lab/first"
```

`stdio` runs a standalone supervisor. EOF releases ownership. The two
commands use different client lifetimes. Inspect each receipt. Preserve
the exact original request **before sending**, even for a local pipe.

### Inspect a missing write reply

Use the same saved one-line frame and the enrolled agent's write key
on the trusted host. Close stdin after the frame. This optional read-only
check works for `submit` and `submit_many`. It audits the whole store and
does not cancel a running request. To check the preceding example, run

```bash
"$py" -IB scripts/local_check.py --home "$root" \
  --receipt-key "$root/keys/write-observer.key" < "$lab/request"
```

Compare the two published event hashes and positions with the original
receipts. Exit zero requires a fresh snapshot and all entries published.
Exit one with `attention` requires checking `tip`, `published`, `stale` and
each entry in input order. Keep the original requests for every outcome.

| Entry | Action |
| --- | --- |
| `published` | Compare the retained hash and position. Check for a pending tail. |
| `pending` | Preserve the append and follow the recovery procedure below. |
| `absent_at_tip` | Quiesce outstanding writes and check again. A later commit is possible. |
| `unmatched` | Stop resubmission and reconcile identity and contents with the caller. |

A `limit` reply (HTTP 413 on loopback) can result from an oversized input,
admission limits or an oversized **response after commit**. An
`uncertain_index` identifies where an attempt stopped. The entry may
already be committed. Even repeated exact retries can exceed the reply
limit without an index. Inspect all original entries, including the prefix.
See the [recovery cases](../../design/assignment-016/README.md).

For `denied` or `unavailable`, verify access and store health separately.
No result authorizes an automatic retry. See the [limits](../../design/assignment-014/README.md).

### Compare saved requests

A [repeat comparison](../../design/assignment-040/README.md) still
reports every attempt. Within the same audited snapshot only identical
prepared request pairs can share a lookup. Changing the session or
strict payload spelling requires a separate comparison. Keep every
original frame even if the caller expects a retry.

For several sessions belonging to one agent, use the trusted parent's
original request frames. Keep those files private. To repeat the
walkthrough's two-entry frame twice **without submitting it**, run

```bash
cat "$lab/request" "$lab/request" | "$py" -IBS scripts/local_check.py --home "$root" \
  --journal-key "$root/keys/write-observer.key" --max-journal-bytes 65536
```

Expect two lists in `frames`, four `requests`, two `matched` positions
and zero `unrepresented` IDs. Compare the repeated positions and hashes
with the successful replies. This check opens no writer. It needs the
agent's write capability because it checks confidential write inputs.

- Supply original `submit` or `submit_many` envelopes as UTF-8 JSON
  Lines. Use one frame per line with LF or CRLF. The final newline is
  optional. Set a positive total byte cap including line endings.
  Each frame can use 32,768 bytes excluding its line ending.
- Compact accepts 4 entries per frame and 512 attempts in this check.
  Standard accepts 12 and 2,048. Each retry counts again. A full store
  plus retries can exceed the inspection cap. The check refuses the
  journal as a whole. Do not silently discard attempts or claim that
  separate comparisons share one snapshot.
- Each inner list follows the original entry order. Interpret each state
  using the [single-frame table](#inspect-a-missing-write-reply).
  `matched` counts distinct matching positions, including pending ones.
  `unrepresented` counts stored IDs absent from the input. A conflicting
  attempt can name a stored ID without matching it.
- Exit zero requires every occurrence published and the entire current
  log represented by exact matches. On `attention` inspect every row
  and the publication position. `denied` and `unavailable` disclose no
  comparison. Quiesce writers and preserve the originals before any
  separate recovery decision. Never resubmit based on this report alone.

### Start, status and stop

Run the following after both standalone processes exit. The foreground
server writes one startup line on stdout. It binds only IPv4 loopback on
an OS-assigned port. Read the port directly from the process you started.
This example waits at most ten seconds for the readiness line.

```bash
"${ctl[@]}" start --home "$root" > "$lab/ready" &
owner_pid=$!
cleanup_demo_owner() {
  if kill -0 "$owner_pid" 2>/dev/null; then
    kill "$owner_pid" 2>/dev/null || true
  fi
  wait "$owner_pid" 2>/dev/null || true
}
trap cleanup_demo_owner EXIT
for attempt in $(seq 1 100); do
  if grep -q '"port"' "$lab/ready"; then break; fi
  sleep 0.1
done
port=$("$py" -IB -c 'import json, sys; print(json.load(sys.stdin)["port"])' < "$lab/ready")
operator=("--port" "$port" "--key-file" "$root/keys/operator.key")
"${ctl[@]}" status "${operator[@]}"
"${ctl[@]}" call --port "$port" --key-file "$root/keys/read-observer.key" < "$lab/query" > "$lab/http"
cmp "$lab/first" "$lab/http"
"${ctl[@]}" stop "${operator[@]}"
wait "$owner_pid"
trap - EXIT
```

A successful status indicates a responding supervisor. `validate` checks
the descriptor, key inventory and layout. `verify` performs the independent
store audit. Check its `pending` and `unchecked` arrays even when `ok` is
true. Use `call` while the HTTP owner is active. Standalone service and
offline maintenance require exclusive home ownership. Never delete a lock
file to force a restart.

### Backup, restore and investigate interruption

```bash
"${ctl[@]}" backup --home "$root" --agent observer --name weekly > "$lab/backup-receipt"
expected=$("$py" -IBS -c 'import json,sys;print(json.load(sys.stdin)["sha256"])' < "$lab/backup-receipt")
"$py" -IBS scripts/local_recovery.py check-backup --home "$root" --agent observer \
  --name weekly --max-db-bytes 67108864 --expected-sha256 "$expected" > "$lab/backup-check"
"$py" -IBS - "$lab/backup-check" <<'PY'
from pathlib import Path
import json, sys
report = json.loads(Path(sys.argv[1]).read_bytes())
assert report['status'] == 'ok' and report['expected_sha256_checked']
assert report['tip'] == report['published'] == 2 and not report['stale']
print('Named copy verified at position 2')
PY
restored="$lab/recovered"
"$py" -IBS scripts/local_recovery.py restore-backup --home "$root" --agent observer \
  --name weekly --max-db-bytes 67108864 --expected-sha256 "$expected" --destination "$restored"
"$py" -IBS scripts/local_check.py --home "$restored" \
  --compare-key "$restored/keys/write-observer.key" --max-receipt-bytes 1048576 \
  < "$lab/receipts"
"${ctl[@]}" recover --home "$restored" --agent observer
"${ctl[@]}" verify --home "$restored" --agent observer > "$lab/audit"
"${ctl[@]}" stdio --home "$restored" --key-file "$restored/keys/read-observer.key" < "$lab/query" > "$lab/second"
cmp "$lab/first" "$lab/second"
"$py" -IB - "$lab/audit" "$lab/receipts" "$lab/second" <<'PY'
import json, sys
from pathlib import Path
audit, receipt, result = [json.loads(Path(p).read_bytes()) for p in sys.argv[1:]]
assert audit['audit']['ok'] and not audit['audit']['pending']
assert result['complete'] and not result['stale'] and result['position'] == 2
event = receipt['receipts'][1]['committed']
assert json.loads(result['context'])['support'][0]['event_hash'] == event['event_hash']
print('Recovered the original reading and verified its event hash')
PY
```

Stop on any failure above. [Compare the saved replies](RECOVERY.md#compare-replies-across-sessions)
using the restored writer key. This example uses a 1 MiB total receipt
allowance and expects two matches with nothing pending. The 64 MiB cap applies to the
database file. See [checking a named backup](RECOVERY.md#check-a-named-backup)
for scratch space, independent custody, pending events and interruption.
Preserve any partial copy. A second backup requires a new name. The [digest-bound restore](RECOVERY.md#restore-the-checked-image)
rechecks the expected SHA-256 as part of creating the destination. The
older `local_memory.py restore` command cannot enforce a saved digest.

A backup is a per-agent SQLite snapshot, identity manifest and checksum
under `archives/agent-NAME/copy-LABEL`. Both names are prevalidated.
Restore requires the original home layout with its descriptor, `keys/`
and `archives/` directories, and the selected archive. The destination
is a **new single-agent home** with new keys. Never overwrite a failed
destination. The archive excludes other agents, credentials and application
receipts. It is local to the same failure domain. Protect an independent
offline copy of the deployment descriptor and archive, with authenticated
custody, before depending on any backup. A checksum cannot prove freshness
or authenticity. This home-relative procedure requires the original layout. The portable
exercise covers loss of the source home for one synthetic agent. Neither
procedure makes a synchronized multi-agent snapshot.

After a crash, stop new submissions. Preserve the affected directory and
the caller's retained requests. On restart, read the published position
and check pending work. An exact retry with the same agent, session,
event ID, reference, occurrence time, entity references and payload can recover a committed receipt without
advancing publication. A first new write can reconcile pending work.
For a pending but verifiable store, back up first and run `recover` only
on a disposable restored copy. Compare all event IDs, hashes, recording
cutoffs and ending events. Publication can advance after recovery.
For corruption, isolate the original and restore an independently trusted
archive. A damaged discovery index can make a new backup impossible.
Explicit reconciliation can rebuild derived rows on a working copy.
It cannot replace lost Layer A evidence. Reconcile any missing acknowledged
or uncertain writes separately before adopting a copy.

## Process and HTTP protocol

Both transports accept a single JSON object per request with exactly
`agent`, `session` and `request`. Use UTF-8 without a BOM. Agent, session
and archive labels match `[a-z][a-z0-9-]{0,31}`. Session identity persists
in the source of committed events. Read-only sessions leave no log entry.
Pipes take one object per line and emit one response per line. A failed
request makes the process exit nonzero at EOF. Oversized input ends the
stream. Check every response independently.

The HTTP protocol accepts one `POST /v1/memory HTTP/1.1` per connection
with `Host: 127.0.0.1:PORT`, `Content-Type: application/json`, one
`Content-Length` and `Authorization: Bearer TOKEN`. Keep tokens out of
arguments, URLs, logs and model messages. There is no browser origin,
streaming, compression, chunked transfer or redirect support. The operator
uses a separate unwrapped body, either `{"op":"status"}` or `{"op":"stop"}`.

| Key file | Permission |
| --- | --- |
| `read-NAME.key` | Recall, batch, sessions, event, candidate and trace for NAME |
| `write-NAME.key` | The same reads plus submit and submit_many for NAME |
| `operator.key` | Status and graceful shutdown only |

See the [record and query examples](../AGENT_MEMORY.md) for exact nested
fields. Use the same supported ordinary observations, explicit corrections,
replacements and expiry. Preserve disagreement and inspect supporting event
IDs and hashes. Projector 3 takes object payloads. Projector 4 also accepts
original strict payload text. Do not change the profile of an existing home.

* `batch` takes an array of `queries` containing recall fields without `op`,
  with one optional top-level recording-time `as_of`. One full audit and
  the same SQLite snapshot cover all items. Follow item-level truncation
  and the shared freshness fields.
* `submit_many` takes complete `submit` entries. It checks shapes and
  capacity first. Commits occur in order, one event at a time. A failure
  can return earlier `receipts` and a zero-based `uncertain_index`. A
  committed append may survive missing publication. Do not assume rollback.
  Reuse the retained calls unchanged and verify before adding new events.
* The HTTP codes are 200 for `ok`, 400 for `error`, 403 for `denied`,
  413 for `limit` and 503 for `unavailable`. A missing, truncated or
  malformed transport receipt leaves write status uncertain. Do not infer
  absence from an error. A successful read can still be stale or incomplete.
  Check `position`, `tip`, `published`, `source`, `as_of`, `complete`,
  `stale` and the audit disclosures. Historical answers are complete only
  for their requested inclusive recording-time prefix.

## Local inference and development agents

The [Python adapters](../../scripts/local_inference.py) live outside the
server. The application controls the local endpoint and when to send data.
The eight JSON examples are templates. Replace the placeholder model
identifier and confirm the actual listener before any separate live use.

| Provider | Example route | 16 GB Steam Deck starting point | 32 GB Windows starting point |
| --- | --- | --- | --- |
| LM Studio | `/v1/chat/completions` | [compact](deck-lm-studio.json) | [standard](workstation-lm-studio.json) |
| Ollama | `/api/chat` | [compact](deck-ollama.json) | [standard](workstation-ollama.json) |
| llama.cpp | `/v1/chat/completions` | [compact](deck-llama.cpp.json) | [standard](workstation-llama.cpp.json) |
| OpenAI-compatible | `/v1/chat/completions` | [compact](deck-openai.json) | [standard](workstation-openai.json) |

Example for a trusted Python parent running from the checkout with the
service active. The operator supplies the current `port` and absolute
`reader_key_path`. This constructs the local chat body without sending it.

```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd()))  # Run only at the trusted checkout root, including under -I.
from scripts import local_inference as adapter, local_memory as service
from scripts import agent_memory as memory, local_demo

reader = adapter.Agent(port, service.keyfile(Path(reader_key_path)), 'observer', 'evening')
evidence = reader.request(local_demo.QUERY)
cfg = adapter.configuration(memory.parse(Path('examples/local/deck-ollama.json').read_text()))
message_bytes = adapter.body(cfg, evidence, 'Which readings remain active?')
```

`adapter.ask` sends the body to the selected loopback endpoint. The demo
only calls it against temporary mocks. The adapter declines stale, empty,
incomplete and over-budget evidence. It keeps retrieved text in structured
user data and rejects incomplete replies, tool calls and unexpected message
fields. Only nonstreaming, length-delimited JSON replies with plain assistant
text are supported. Check the server's actual response format. Generated
text remains untrusted. No reply is executed, written back or promoted to a
verified observation. Validate citations against source events independently.

For example, use [one bound read-only call](AGENT.md) to prepare a
local answer before formatting it. The low-level formatter by itself
trusts the supplied reply and does not authenticate a copied answer.

For Codex or another development agent, use a trusted local parent with
a read key and a narrowly allowed request shape. Return cited evidence and
disclosures to the agent. Keep keys, process launching, store paths, write
approval and command execution in the parent. A remote agent can consume
a caller-selected evidence packet through its application's existing trusted
channel. No network relay, remote login or native agent plug-in is included.
Never expose or forward the memory listener.

## Resource and security envelope

| Bound | Compact | Standard |
| --- | ---: | ---: |
| New event ceiling per agent | 512 | 2048 |
| Requests per batch | 4 | 12 |
| Maximum items per recall | 8 | 32 |
| Aggregate context bytes per read request | 8192 | 32768 |
| Encoded inference body bytes | 8192 | 32768 |
| Requested generation tokens | 128 | 512 |
| Inference reply bytes | 16384 | 65536 |

The wire limits are 32 KiB per request and 512 KiB per encoded reply.
HTTP headers have a 4096-byte bound and the request read deadline is
three seconds. A serialized worker limits concurrency and introduces
head-of-line waiting. Client HTTP timeouts do not cancel a committed write.
Context bytes cover complete decoded evidence lines. They do not bound the
cost of enumerating matches, verifying all historical commitments, decoding
data or tokenizing a prompt. Use external process and storage limits,
supervise timeouts, leave room for WAL and recovery copies and start with
one small read. Budget the entire model separately. The profiles are
starting points for measurement, without device capacity guarantees.

### Keep a long audit away from a latency-sensitive agent

For new disposable agents that need separate workers, run the initialization
and start commands once per distinct home with one agent per home. Retain
the two startup receipts separately. Bind each client to its own worker's
current port and read or write capability. Stop each process with its own
operator key. Keep backups and trusted restore pins separate. Never run a
second writer against the same path. This is a trial layout for new stores
only. There is no automatic agent migration or shared history.

Run `python -IB scripts/probe_local_contention.py --projector-version 3`
from the development checkout and repeat with `4` for a disposable
comparison against the single worker. See [costs and limits](../../design/assignment-010/README.md).

The local operator must protect the home, ancestors, keys and temporary
directory using OS permissions. The generated bearer keys are random, with
digests in `nyx-local.json`. They are plaintext capabilities on disk. Local
filesystem owners can bypass the API. Paths and key files come from the
operator. No request can specify a database path. Path checks reject links
and unexpected store entries under a stable filesystem. They cannot prevent
a hostile owner racing file operations. A local socket does not authenticate
the server or encrypt traffic. Trust the current startup receipt and never
send a key to a stale or untrusted port. Browser and public network access,
hostile multi-user tenancy and unattended live data remain out of scope.

[Measurements](../../design/assignment-004/evaluation.md) ·
[Release checklist and decisions](../../design/assignment-004/README.md)
