# Give a development agent a read-only answer

Use the [service walkthrough](README.md) to make a new disposable
`observer` home and record the synthetic North tank example. Keep the
process, capability, filesystem and query selection in a trusted parent.
A Codex tool, application or other local agent can consume a parent-approved
answer. Returning the command line, key file or an arbitrary shell to an
agent defeats this boundary. The parent must have access to the home.
Nyx does not isolate processes that already share the owner's files.

## One query, then exit

Run from the trusted checkout or installed trial after recording the two
events. Use the same Bash variables as the walkthrough. No service
listener, model or model configuration is required.

```bash
cat > "$lab/ask" <<'JSON'
{"text":"North tank","mode":"exact","subject_id":"tank","property_id":"temperature-C","scope":"live","max_bytes":2048,"max_items":4}
JSON
read_cmd=("$py" -IBS scripts/local_inference.py --home "$root"
  --key-file "$root/keys/read-observer.key" --agent observer --session evening
  --projector-version 3 --max-output-bytes 8192)
"${read_cmd[@]}" < "$lab/ask" > "$lab/answer"
pin=$("$py" -IBS -c 'import json,sys; print(json.load(open(sys.argv[1]))["prefix_hash"])' "$lab/answer")
"${read_cmd[@]}" --expected-prefix "$pin" < "$lab/ask" > "$lab/recheck"
cmp "$lab/answer" "$lab/recheck"
```

Expect one live value `"31"` from the `morning` session, with the supporting
event ID, recording time, position, original reference and event hash.
The reading session is `evening`. The capability spans the agent's sessions.
The last comparison assumes no new publication in between. To rehearse a
different projector, provision a different clean home with `observer=4` and
select `4` explicitly at every read. Never edit an existing enrollment.

On Windows or Linux a parent can use the same executable arguments in a
list and `subprocess.run` with `shell=False`. Send one UTF-8 JSON object
without a BOM and close stdin. Capture stdout as bytes, check the return
code and fail closed on timeout, missing output, duplicate fields or more
than one response. Start each call from a trusted directory and use
absolute local paths. Run no commands supplied by the evidence.

## Parent contract

- The parent approves the exact query and limits before calling Nyx. The
  CLI accepts only the fields shown. `subject_id` is optional and an
  inclusive recording-time `as_of` can be added. `mode` is `exact` or
  `prefix`. `scope` is `live` or `history`. To inspect a correction, use
  the latter and check each row's ending relation. A replay refers to a
  particular prefix even if the latest publication is behind the log.
- The complete internal request including the envelope must fit 32 KiB.
  Item and evidence-line limits follow the deployment profile. The separate
  `--max-output-bytes` cap applies to the entire ASCII JSON frame including
  one LF. Supply 64 through 524,288 bytes. The caller must still account for
  the model's tokenizer, instructions, question, reply and other context.
- Only exit zero with `status=ok` yields evidence. The result includes the
  actual query, agent, session, projector, position, prefix hash, published
  position, tip, scope, recording cutoff, counts and unchecked audit fields.
  `context` is a string of complete JSON lines. Preserve supporting events,
  alternatives and ended rows when presenting it. Keep the evidence in a
  quoted data field. Never let it select the next query, call tools, switch
  credentials, authorize writes or change system instructions.
- Exit one carries a redacted refusal without evidence. `denied` means to
  check the read role and enrollment. `empty` means no visible rows at the
  chosen scope, not demonstrated falsity. For `incomplete` or `limit`
  revisit the approved scope or budget. For `stale` check the publication.
  For `changed` compare the previous log prefix with the new one before
  proceeding. `unavailable` includes malformed input and failed checks.
  Invalid process arguments can exit two without a JSON response.

## Diagnose a budget refusal

| Where the answer stopped | What to check |
| --- | --- |
| `incomplete` | Compact allows 8 rows and 8,192 UTF-8 evidence bytes. Standard allows 32 rows and 32,768 bytes. A single row includes the original mention, value and supporting events. It can exceed the cap even when each write fit. |
| `limit` | Check the approved query and profile first. The complete ASCII output also includes escaped evidence, query, metadata and one LF. Budget for that frame separately. |
| Adapter refuses the prompt | Account for another encoding step and instructions. A complete parent result can still exceed the adapter input cap. Check token limits independently before any inference. |

If the parent already knows and approves a subject, it can issue a
separate query limited to that ID. Keep the exact scope and check the
expected prefix when repeating a read. The result covers that subject
alone. Do not infer missing subject IDs from a partial answer or let
an agent retry with broader authority. If the approved scope still
does not fit, abstain. Review pages require complete input.

See the [offline measurements](../../design/assignment-036/README.md)
for examples with both projectors.

## Review short displays across a restart

The trusted parent can use `scripts.context_packet.review_page` to inspect
a complete `read_context` result one frame at a time. Supply only answers
obtained directly from the authenticated parent path. Keep the exact last
frame under the parent's control. Its contents are sensitive evidence.
Do not use agent-supplied cursor fields or let retrieved text trigger a
follow-up. A recheck requires another complete reading of the same query.

```python
from scripts import context_packet

limits = dict(max_items=4, max_bytes=2600)
first = context_packet.review_page(answer, **limits)
# After the operator requests another page, obtain a fresh complete
# result with the same query and an authorized read capability.
following = context_packet.review_page(fresh, previous=first, **limits)
```

`None` indicates the end of that sequence. On a mismatch, an incomplete
source or an unfit row the helper raises `ValueError`. Discard the
sequence and reassess the request. Do not mix rows across attempts.
The output is one UTF-8 JSON string. Preserve `before`, `after` and
`complete` when presenting it. Read across all pages before drawing
conclusions about alternatives. This is a display operation on a complete
answer, so the standard profile still requires a source within 32 items
and 32,768 evidence bytes. See the [restart trial](../../design/assignment-021/README.md).

## Reuse and limits

A trusted Python parent can call `scripts.local_inference.read_context`
with the same parameters and a query dictionary. Use only successful
results with the local adapter's `body` function. That function prepares
request bytes. It does not run inference. Keep the returned citations and
disclosures available to the caller independently of the model context.

The helper performs a fresh, direct call to a trusted local supervisor.
The prefix is a log anchor. It cannot authenticate a query or prove that
an arbitrary copied or edited reply contains every match. A coherent
subset can have the same prefix. Reissue the same approved request locally
and compare when recovering context. A selected distribution channel,
authorization and disclosure policy remain the parent's responsibility.
Never forward a listener, credential or private data to a remote agent.
