# A persistent memory client for offline agent experiments

This example uses a trusted local subprocess, one synthetic agent per directory
and one writer at a time. A caller can keep a pipe open or start a fresh process
for each turn. Each read opens a fresh read-only transaction. The client checks
the log, projection, historical commitments and the complete discovery index
in that same snapshot. An empty match, a stale answer and an unavailable
store need different handling.

Use disposable fixtures only. This experiment has no authentication,
encryption, hostile-input sandbox, network listener, tenancy, automatic
summarization or model access. The caller owns its paths, permissions,
timeouts, memory limits and retained requests. Never accept a store path,
write permission or shell command from a model.

## Install and smoke test

In Bash at the root of this checkout, use Python 3.14.2 with SQLite and
the standard library. FTS5 is needed for the comparison probe. The example
imports the adjacent checkout directly. It needs no package download.
If `python3.14` is outside your PATH, substitute the path to the existing
3.14.2 interpreter in the virtual environment command.

```bash
set -euo pipefail
lab=$(mktemp -d)
python3.14 -m venv --without-pip "$lab/env"
py="$lab/env/bin/python"
"$py" -IB -c 'import sys, sqlite3; print(sys.version, sqlite3.sqlite_version)'
"$py" -IB scripts/agent_demo.py --projector-version 3 > "$lab/three.json"
"$py" -IB scripts/agent_demo.py --projector-version 4 > "$lab/four.json"
"$py" -IB - "$lab/three.json" "$lab/four.json" <<'PY'
import json, pathlib, sys
for filename in sys.argv[1:]:
    d = json.loads(pathlib.Path(filename).read_bytes())
    assert d['restored_equal'] and d['audit']['ok'] and not d['audit']['pending']
    assert d['historical']['live'] == 2 and d['history']['retained'] == 2
    assert json.loads(d['current']['context'])['value'] == '13'
    print(d['projector_version'], d['sessions']['sessions'], d['review']['review_paths'])
PY
```

The [demo](../scripts/agent_demo.py) adapts the [five sample events](memory.json)
to this client. In the morning two readings disagree, 31 and 14. The evening
session corrects 31 to 13, expires 14 and retries the correction. A new reader
asks for current, historical and retained evidence, including the correction
event. It repeats seven reads after backup, restoration and recovery and
compares complete responses. It also builds two mock chat requests. The
historical cutoff comes from a receipt, never from the observation time.

## Keep a store across turns

Continue in that shell. Use new directories each run. Pick the projector
before creating the fixture and use it on every call.

```bash
client=("$py" -IB scripts/agent_memory.py --agent observer --projector-version 3)
"${client[@]}" --store "$lab/live" init
cat > "$lab/retain.jsonl" <<'JSON'
{"op":"submit","event_id":"label","event_type":"entity_mention_recorded","reference":"meter/name","occurred_at":"2026-10-10T12:00:00Z","entity_refs":["tank"],"payload":{"mention_id":"sensor","subject_id":"tank","text":"North tank","link_state":"constitutive"}}
{"op":"submit","event_id":"reading","event_type":"observation_recorded","reference":"meter/1","occurred_at":"2026-10-10T12:01:00Z","entity_refs":["tank"],"payload":{"claims":[{"subject_id":"tank","mention_id":"sensor","property_id":"temperature-C","belief_id":"temperature","claim_candidate_id":"first","value":"31","verifiability":"externally_checkable"}]}}
JSON
"${client[@]}" --store "$lab/live" serve --session morning --write < "$lab/retain.jsonl" > "$lab/receipts"
cat > "$lab/queries" <<'JSON'
{"op":"sessions"}
{"op":"recall","text":"North","mode":"prefix","property_id":"temperature-C","scope":"live","max_items":2,"max_bytes":1200}
{"op":"candidate","candidate_id":"first"}
{"op":"event","event_id":"reading"}
{"op":"trace","dependencies":{"first":[]},"signals":{"first":"weakened"}}
JSON
"${client[@]}" --store "$lab/live" serve --session review < "$lab/queries" | tee "$lab/before"
"$py" -IB - "$lab/receipts" "$lab/before" <<'PY'
import json, sys
def load(path):
    with open(path, encoding='utf8') as f:
        return [json.loads(line) for line in f]
writes, reads = map(load, sys.argv[1:])
assert len(writes) == 2 and len(reads) == 5
assert all(r['status'] == 'ok' for r in writes + reads)
assert all(r['complete'] and not r['stale'] for r in reads)
assert reads[0]['sessions'] == {'morning': ['label', 'reading']}
assert json.loads(reads[1]['context'])['support'][0]['event_hash'] == writes[1]['committed']['event_hash']
PY
```

## Backup, restore and recovery

Quiesce the writer. Check for pending publication even on a successful
audit. The archive uses SQLite backup, a manifest and a SHA-256 checksum.
Keep it separate from both directories. The checksum detects accidental
damage. It cannot authenticate the origin or detect a rollback to an older
consistent archive. Keep trusted receipts separately.

```bash
"${client[@]}" --store "$lab/live" verify
"${client[@]}" --store "$lab/live" backup "$lab/archive"
"${client[@]}" --store "$lab/archive" restore "$lab/restored"
"${client[@]}" --store "$lab/restored" verify
"${client[@]}" --store "$lab/restored" recover
"${client[@]}" --store "$lab/restored" verify > "$lab/verified"
"${client[@]}" --store "$lab/restored" serve --session review < "$lab/queries" > "$lab/after"
cmp "$lab/before" "$lab/after"
"$py" -IB - "$lab/verified" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    audit = json.load(f)['audit']
assert audit['ok'] and audit['event_count'] == 2 and not audit['pending']
print('Recovered both events and matched every read')
PY
```

Retain every request before sending, including session, reference,
timestamps, event ID and payload. Inspect each response. A lost reply
leaves commit status uncertain. Retrying a committed request returns its
original `committed` and `payload` fields with `retry=true` and current
publication metadata. It leaves pending publication alone. A conflicting
reuse fails. The first new submission after restart can reconcile pending
work. Investigate with read-only queries first.

Preserve the interrupted store. Take a verified backup of it if possible.
An older archive may omit an event whose reply was lost. Check the archive
against trusted receipts, restore into a new sibling, then use
`recover` there for explicit publication reconciliation. Verify again and compare
the expected event IDs, hashes, counts and cutoffs. With pending events,
expect current reads to advance after recovery. Never treat corruption as an
empty store. Preserve failed copies, discard incomplete destinations from use
and return to a known good backup. No migration or in-place repair procedure
is provided.

## Request contract

The [client](../scripts/agent_memory.py) reads one UTF-8 JSON object per
line and flushes one reply per line. Duplicate keys fail. EOF ends a session.
A failed request can be followed by a successful one, so check every
`status` even if the process exits successfully. Treat malformed output,
a missing reply, a timeout, `error` or `unavailable` as no usable answer.
Diagnostics may include input. Keep them local.

* The manifest binds the agent and projector. Events record the agent in
  `source.actor_id` and the session and reference in `source.config`.
  Only sessions that wrote events persist. A reader session is a correlation
  label. These strings confer no permission. Keep the manifest with the DB.
* `submit` needs `--write` and all fields shown above. Use only synthetic
  direct observations. Supported event types are entity mention, observation,
  correction, replacement and expiry using the ordinary Nyx payloads.
  The client supplies the observed origin and direct-observation source class.
  The writer assigns recording time. A correction targets named candidates.
  Neither disagreement nor passage of time automatically ends evidence.
* Both profiles create schema 6. Projector 3 uses schema-0 envelopes with
  object payloads. Projector 4 uses strict schema-1 submissions, including
  an optional original JSON **string** as the payload field. Retain that
  string for retries. The wire format also requires finite UTF-8 JSON.
  Each store uses a single profile. There is no profile conversion, report
  generation or change to existing report readers.
* Read operations accept optional `as_of` with an offset-bearing recording
  timestamp. Omit it for the published view. Replay includes every event at
  the cutoff, even ties, and may include committed events ahead of publication.
  Check `source`, `position`, `prefix_hash`, `tip`, `published`, `stale`,
  `complete` and `unchecked`. A complete historical answer describes that
  prefix only. The audit discloses evaluation-only time separately.
* `recall` requires text, `exact` or `prefix` mode, property ID, scope,
  maximum items and maximum UTF-8 bytes as shown above. Optional `subject_id`
  disambiguates equal names. Matching uses literal mention text. All linked
  candidate values for the selected belief can differ. `live` shows active
  candidates and `history` also shows retained ones with their ending records.
  Mention, belief, live and retained counts precede packing. An unknown
  subject scope is unavailable. A mention can have zero beliefs.
* `order` accepts `index` (the default), `recent` by last supporting position,
  or `preferred` with an optional `prefer` array of candidate IDs. The latter
  moves matching IDs to the front as a group for this request. All matching
  pages are traversed. Budgets apply only to whole JSON lines including LF
  in the decoded `context` string. Packing stops at the first row that cannot
  fit. Inspect `omitted`, `truncated`, `returned` and `utf8_bytes`. Zero is
  valid. Transport escaping, metadata, input size, retrieval work, memory
  use and model tokens need separate limits.
* `batch` takes a nonempty `queries` array of recall arguments without `op`.
  One top-level cutoff, audit and snapshot cover all items. Budgets apply
  per item. Combine outer freshness with individual item disclosures.
  No cached results carry over to the next request.
* `candidate`, `event` and `sessions` recover details, the original envelope
  and payload, or event IDs grouped by writer session. Link support to its
  event by ID and hash. For a retained candidate follow the ending event too.
* `trace` consumes a caller-supplied map from dependent candidate ID to
  possible support IDs. Optional `signals` may mark evidence `weakened` or
  `withdrawn` externally. Actual ending relations and supplied signals seed
  a cycle-safe reverse traversal over present candidates. The result shows
  one review path per reached ID, including the seeds. Missing nodes stop
  that path and make the result incomplete. For the demo, try
  `{"op":"trace","dependencies":{"revised":["first"],"second":["revised"]}}`
  against a matching fixture after correction and before expiry. Recheck
  both dependents. Losing a possible source leaves falsity undetermined.
  No edge, signal, priority or new verification state is stored.
* For a [single-snapshot review](../design/assignment-022/README.md) send
  `{"op":"trace","dependencies":{"revised":["first"],"second":["revised"]},"include_sources":true}`.
  Read `sources[event_id]` for each candidate's `supporting_events` and
  its optional `ending_relation.event_id`. Values carry `event_id`,
  `event_hash`, `recorded_at`, `position`, writer `session` and source
  reference `source`. An ID shared by multiple candidates occurs once.
  Inspect `stale`, `complete`, `missing`, `unchecked` and the selected
  prefix before using any path. A missing node has no evidence to cite.
  Do not combine a later event response with a different prefix. The
  option defaults to false and accepts only JSON booleans. Larger replies
  can exceed the service frame limit. No partial success is returned.

## Inspect overlap between review paths

This optional Python display takes one fresh, complete, source-enriched
response from the trusted local service. The caller supplies the graph
and chooses two or more distinct review targets. Run
the following Python block from the trusted source or offline runtime
root with `python -IBS`. It creates temporary stores and needs no
inference server. Expect `3 3 3 undetermined` and `4 3 3 undetermined`.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

sys.path.insert(0, str(Path.cwd()))
from scripts import agent_demo, local_demo, local_memory
from scripts.context_packet import review_overlap

for version in ('3', '4'):
    with TemporaryDirectory() as tmp:
        home = Path(tmp) / 'example'
        local_memory.initialize(home, {'one': version}, 'compact')
        events = agent_demo.submissions()
        batch = dict(op='submit_many', entries=[events[k] for k in ('label', 'reading', 'other', 'fix')])
        local_demo.cli('stdio', '--home', home, '--key-file', home/'keys/write-one.key',
                       frames=[dict(agent='one', session='morning', request=batch)])
        query = dict(op='trace', include_sources=True,
                     dependencies={'revised': ['first'], 'second': ['revised']})
        answer, = local_demo.cli('stdio', '--home', home, '--key-file', home/'keys/read-one.key',
                                 frames=[dict(agent='one', session='later', request=query)])
        packet = review_overlap(answer, targets=['revised', 'second'], max_bytes=8192)
        result = json.loads(packet)
        print(version, result['candidates'], result['support_events'], result['independence'])
```

Inspect the returned compact JSON as **untrusted data**. If a target
has no review path, evidence is missing or stale, or the complete display
does not fit, the function refuses with `ValueError`. Recheck the original
trace and prefix. Never infer that there is no overlap from a refusal.

- `paths` follows the requested target order and lists candidates from
  the review seed to the selected target. Only one chosen path for each
  target is shown. See the caller's graph for competing routes.
- `supports` and `ends` identify directly referenced candidates on
  those paths. `support_paths` and `ending_paths` contain zero-based
  indexes into `paths`. A correction can both end a prior claim and
  support its replacement. The `relation` on an ending link distinguishes
  correction, replacement and expiry.
- `support_events` counts distinct supporting event IDs in this selection.
  Two paths through the same claim create no new evidence. Separate events with matching source labels stay distinct.
  `signals` are caller annotations on the selected paths only. Source
  independence and the truth of affected claims remain undetermined.

Check the [exercise and limits](../design/assignment-033/README.md).
Keep the full original response for its values, status and attribution.

## Inference stays with the caller

The two functions in [agent_demo.py](../scripts/agent_demo.py) are pure
message adapters. Give `chat_request` one successful recall reply, the model
identifier, protocol and question. It declines stale, partial, empty or failed
evidence. It puts structured evidence in a user message and asks for event
citations and explicit disagreement. `response_text` extracts assistant
text from a simulated non-streaming reply. No HTTP client is involved.

| Host or caller | Example integration boundary | Mock protocol |
| --- | --- | --- |
| LM Studio | Loopback port 1234, `/v1/chat/completions` | `openai` |
| Ollama | Loopback port 11434, `/api/chat` | `ollama` |
| llama.cpp server with chat support | Loopback port 8080, `/v1/chat/completions` | `openai` |
| Other OpenAI-compatible local server | Its configured chat completions endpoint | `openai` |
| Codex or another development agent | Parent launches the read-only process, validates the response and supplies cited context as data | No server required |

These are example routes. A future application must check its actual server
version, advertised model, chat template and token budget. Both mock bodies
use `model`, `messages` and `stream=false`. The OpenAI shape expects
`choices[0].message` and Ollama expects `message`. Treat context and replies
as untrusted, even when the event hash verifies. Keep system instructions,
tool authorization and source validation outside the evidence. Check each
citation against the selected prefix. Refuse unsupported claims. Never
automatically submit model text as a direct observation. The demo supplies
no MCP server or native plug-in.

On constrained Linux machines including Steam Deck, use a user-writable
temporary directory and an existing interpreter. Start with the two-event
smoke test, one reader, one exact query, explicit subject if known and a
small evidence budget. Increase the budget or narrow the question if an
answer is truncated. Reuse a batch for related queries at one cutoff. Leave
space for the WAL, an independent backup, a temporary copy and the restored
DB. Each audit and historical replay can scale with the full history even
for one item. Limit worker lifetime, process memory, input and batch size
in the parent. Budget the model separately after tokenizing the complete
prompt and reserving output space. No inference server or handheld hardware
was tested.

See the [measurements](../design/assignment-003/evaluation.md) and
[maintainer review](../design/assignment-003/README.md) before extending the
prototype.
