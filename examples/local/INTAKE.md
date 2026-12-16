# Keep a separate history of selected files

This experimental tool takes a source path from a trusted parent. It
stores exact bytes in a separate, plaintext SQLite catalog. It makes no
Nyx submission. A document can say anything, including instructions,
credentials or an assertion of authority. Treat its name, contents,
excerpts and labels as untrusted data. Never execute them or pass them
as routing, key, path or policy arguments.

Use only invented sources in a new private directory on a trusted host.
The source checkout requires CPython 3.14. No third-party package,
listener or model is needed. These scripts are outside the 45-entry
local service package.

## Try a revision and a restart

Run from a trusted source checkout. Every command starts a new process.

```bash
set -euo pipefail
lab=$(mktemp -d)
mkdir -p "$lab/drop/project"
printf 'Bracket clearance 0.22 mm\n' > "$lab/drop/project/fit.md"
cp "$lab/drop/project/fit.md" "$lab/drop/copy.txt"
run=(python -IBS scripts/intake.py)
"${run[@]}" init "$lab/stage"
"${run[@]}" scan "$lab/stage" lab "$lab/drop"
"${run[@]}" scan "$lab/stage" lab "$lab/drop"
printf 'Bracket clearance 0.26 mm\n' > "$lab/drop/project/fit.md"
"${run[@]}" scan "$lab/stage" lab "$lab/drop"
"${run[@]}" search "$lab/stage" '0.22 mm' lab@1
"${run[@]}" search "$lab/stage" '0.26 mm' lab
"${run[@]}" manifest "$lab/stage" lab --revision 1
"${run[@]}" verify "$lab/stage"
```

The first capture stores one distinct byte sequence and two paths.
The second has `changed=false`. The edit creates revision 2. Earlier
search returns both names. The later search finds one updated file.
The unmodified copy still contains the first value. The application
does not decide which document is correct.

For a file manager or drop target, pass a literal argument vector.
Use a preselected trusted interpreter, checkout, private catalog and
collection. Pass one approved absolute file or folder per collection.
An interface receiving several paths can offer the user one named
collection per selection. Never interpolate a dropped string in a
shell command. Keep the operator in control of source selection.

```python
subprocess.run([interpreter, '-IBS', checkout / 'scripts/intake.py',
                'scan', stage, collection, selected_path], check=True)
```

A collection name starts with a lowercase ASCII letter and contains at
most 32 lowercase letters, digits or hyphens. Its first absolute source
path binds the name by SHA-256. Use a new name for another path. The
catalog stores relative paths and the path digest. A path hash provides
no confidentiality. The application reads regular files without following
links. Use stable operator-controlled ancestors, separate roots, no
remounts or concurrent filesystem writers. Hidden files inside the
selection can be included. Review the entire selection first.

## Search selected fields

Continue the example above, using an invented conversation export.

```bash
printf '%s\n' '{"session":"first","role":"user","content":"fit 0.22 mm"}' \
  '{"session":"second","role":"assistant","content":"try 0.26 mm"}' > "$lab/demo.jsonl"
"${run[@]}" scan "$lab/stage" chat "$lab/demo.jsonl"
python -IBS scripts/intake_views.py "$lab/stage" '0.22 mm' lab@1
python -IBS scripts/intake_views.py "$lab/stage" '0.26 mm' lab@2 chat@1
```

Both searches find two matches. Inspect collection, revision, receipt,
source digest and half-open raw byte range. A quoted or escaped value
may cite its whole field. The decoded position is a character offset,
not a raw byte position. Use the original file and the
[profile description](../../design/assignment-042/README.md) to check
the result. Account for skipped files and result limits before relying
on coverage. The CLI selects revisions. The Python reader also accepts
a trusted `expected` receipt map for every requested collection.

## Inspect an Office or PDF body

After scanning a disposable synthetic collection, select its exact
revision and a literal relative path from the manifest. Supply the
receipt from your trusted capture record. For example, with a fixture
named `guide.docx` in collection `manuals` use

```bash
python -IBS scripts/intake_documents.py "$lab/stage" manuals 1 guide.docx --expected "$receipt"
```

The command returns JSON with selected paragraphs. For PDF supply
`--pdf-wheel "$WHEEL"` on Linux. The [offline example](../../design/assignment-043/README.md)
creates synthetic documents and checks every citation. Treat omissions
as unknown. The reader never establishes complete document coverage.

## Find a related record and revisit a disagreement

Continue in the same disposable lab. Keep the original chat and
folder. Add an invented project note with two different values.

```bash
printf '%s\n' 'project: mount' 'topic: fit' 'claim: gap = 0.22 mm' \
  'correction: gap = 0.26 mm' > "$lab/change.md"
"${run[@]}" scan "$lab/stage" notes "$lab/change.md"
python -IBS scripts/intake_review.py "$lab/stage" lab@2 chat@1 notes@1 \
  --topic 'fit=mm' --project 'mount=clearance' --term '0.26 mm'
```

Expect three literal hits and one comparison with two references.
The explicit project identifies only the note. The caller's rule can
suggest a connection to the folder. Neither determines which value
to use. Inspect the original citations and coverage before making any
decision. Supply repeated `--expected collection=receipt` for all scopes
to check trusted pins. See [review limits](../../design/assignment-044/README.md).

## Select context for a trusted parent

Continue the disagreement example. Choose one selector and pass an
explicit budget. All returned excerpts and values remain untrusted.

```bash
python -IBS scripts/intake_context.py "$lab/stage" lab@2 chat@1 notes@1 \
  --term '0.26 mm' --max-bytes 4096
python -IBS scripts/intake_context.py "$lab/stage" notes@1 \
  --project mount --key gap --max-bytes 4096
python -IBS scripts/intake_context.py "$lab/stage" notes@1 \
  --project mount --key gap --limit 1
```

Expect three excerpts, then two declarations, then zero displayed
declarations and two omissions. Check the source receipts, raw or
rendered citation type, excluded claims and coverage. The application
never chooses a winner. Review [context limits](../../design/assignment-047/README.md)
before handing any data to a separate application.

## Ask several questions at the same revision

A trusted Python parent can submit this list using a staging path
`stage` and trusted receipt `pin` from the notes example.

```python
from scripts.intake_context import batch
answers = batch(stage, {'notes': 1}, [
    {'term': 'gap', 'limit': 1},
    {'project': 'mount', 'key': 'gap', 'max_bytes': 4096},
], expected={'notes': pin}, max_bytes=8192)
```

Both see one selected snapshot. The literal has one omitted hit.
The comparison keeps both values. Check coverage for each answer.
A batch failure returns no list. See the [cache and output limits](../../design/assignment-049/README.md).

## Back up and restore a synthetic history

This independent example starts a new two-revision catalog. Use a
trusted checkout with CPython 3.14 and a private scratch location.
It records both capture receipts and the backup ticket outside the
catalog. For real custody these would require separate trusted storage.

```bash
set -euo pipefail
demo=$(mktemp -d)
stage=(python -IBS scripts/intake.py)
copy=(python -IBS scripts/intake_recovery.py)
"${stage[@]}" init "$demo/original"
for n in 1 2; do
  printf 'version %s\n' "$n" > "$demo/note.txt"
  "${stage[@]}" scan "$demo/original" lab "$demo/note.txt" > "$demo/scan-$n"
done
pin=$(python -IBS -c 'import json,sys; print(json.load(sys.stdin)["receipt"])' < "$demo/scan-2")
"${copy[@]}" backup "$demo/original" "$demo/saved" --expected "lab=$pin" > "$demo/ticket"
hash=$(python -IBS -c 'import json,sys; print(json.load(sys.stdin)["sha256"])' < "$demo/ticket")
"${copy[@]}" inspect "$demo/saved" --expected "lab=$pin" --sha256 "$hash"
"${copy[@]}" restore "$demo/saved" "$demo/new" --expected "lab=$pin" --sha256 "$hash"
"${stage[@]}" search "$demo/new" 'version 1' lab@1
"${stage[@]}" search "$demo/new" 'version 2' lab@2
```

Both searches should yield one hit. Provide one `--expected` per
collection when several are present. After an interrupted operation,
preserve the attempt, check the [recovery boundary](../../design/assignment-046/README.md)
and retry into a fresh directory. Keep all input and output under the
operator's exclusive control. The staging database and backup are
plaintext. Kernel backup procedures remain separate.

## Interpret the result

- A scan enumerates up to 512 descendants, 12 levels, 1 MiB per file
  and 16 MiB in total. Entries have UTF-8 names up to 255 bytes and
  relative paths up to 1,024 bytes. Absolute local paths must avoid
  parent traversal and protected directories. Symlinks, junctions,
  hard-linked files, special files and nested installations refuse.
  Inventory and file metadata are checked again before publication.
  These checks cannot turn a changing folder into a filesystem snapshot.
- Each scan rehashes the bytes. Equal content shares a blob, keeping
  every filename. Unchanged paths with identical content reuse their
  classification. A changed manifest appends a revision in one transaction.
  A missing path is absent from that selection. Earlier bytes remain.
  An unsafe or failed scan supplies no new observation. A lost reply can
  also follow a successful commit. Inspect the latest manifest and repeat
  with the same stable input. Verify before trusting any recovered copy.
- `search` matches literal UTF-8 substrings, case sensitive with no
  normalization. It supports TXT and Markdown. An empty text file is
  searchable. Invalid UTF-8, NULs and unsupported formats retain their
  captured bytes with explicit status. A result with skipped files or
  omitted hits is incomplete. Never interpret a miss as global absence.
- Pass up to 16 distinct named collections, for example `lab@1 archive`.
  The unqualified name selects the latest captured revision in the same
  catalog transaction. Revisions are collection-local. They say nothing
  about real-world time or the present state of a filesystem. Each hit
  gives a SHA-256 and zero-based half-open byte ranges for the match
  and excerpt. The order is exact collection name, full relative path
  and nonoverlapping occurrence. The item and byte limits apply to a
  prefix of hit records. Each costs its compact ASCII JSON bytes plus LF.
  The enclosing report has additional metadata.
- Keep the complete collection-to-receipt map on a separate trusted
  channel. `intake.verify(stage, expected=receipts)` checks every chain,
  every distinct blob and the external map. The CLI verifies internal
  consistency only. An internally consistent rollback or rewrite needs
  an external witness. Search accepts an optional `expected` mapping for
  exactly the requested collection revisions. `intake.original(stage,
  collection, revision, relative_path)` reads the captured bytes by exact
  name. It never opens that name on the filesystem.

## Compare with existing agent evidence

A trusted Python parent may call `scripts.intake.review` with the stage,
an explicit collection selection and literal search term, followed by
the keyword arguments of [read_context](AGENT.md). Keep the store home,
agent, read key, session, query, prefix and projector under parent control.
The Nyx response retains its query, provenance, prefix and disclosures.
A refused Nyx read returns its refusal before searching the catalog.
A successful result keeps `nyx` and `documents` distinct. Check their
individual coverage. They have separate transactions and no shared
clock. The combined output budget includes framing. No retrieved
text can supply another request or establish independent corroboration.

[Measurements and limitations](../../design/assignment-041/README.md)
