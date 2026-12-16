# Assignment 055 — Search explicitly selected conversation bodies

[Reader](../../scripts/intake_chat.py) · [Tests](../../tests/test_intake_chat.py)
· [Invented exports](../../tests/chat_exports.json)

## Scope

The generic [field reader](../assignment-042/README.md) can find
titles, speaker labels and metadata. Whole-file declarations can group
a project and a claim from different sessions. Parent-linked exports
can have multiple sibling replies to the same question. Searching a
field does not explain which path the file identifies as current.

This separate view accepts one captured JSON file at one revision.
Supply its exact collection, revision, manifest path and trusted
receipt. It checks that revision and the selected blob digest.
It never uses the stored name as a filesystem path. It reports literal
matches only in explicitly supported bodies. No inference, model,
automatic correction, policy assignment or admission to Layer A occurs.
A role named system remains an untrusted string. A reported path is
a statement in the file. It gives no priority to an answer.

## Disposable offline example

Run in a trusted checkout with CPython 3.14. All input is synthetic.
The test suite also compares both historical snapshots after a restore.

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts import intake, intake_chat

examples = json.loads(Path('tests/chat_exports.json').read_bytes())
with TemporaryDirectory() as root:
    home = Path(root) / 'stage'
    source = Path(root) / 'export.json'
    intake.initialize(home)
    for revision, key in enumerate(('branches', 'swapped'), 1):
        source.write_bytes(json.dumps(examples[key]).encode())
        receipt = intake.scan(home, 'demo', source)['receipt']
        answer = intake_chat.search(home, 'demo', revision, source.name,
                                    expected=receipt, layout='mapping', term='rim')
        print(revision, answer['matches'], [h['branch'] for h in answer['hits']])
```

The same positional command in a separate process is

```bash
python -IBS scripts/intake_chat.py "$STAGE" demo 1 export.json "$RECEIPT" mapping rim
python -B -m pytest -q tests/test_intake_chat.py
```

Both revisions returned four hits. In the first, the two siblings
were alternative then reported. In the second the reported pointer
changed sides. All message bodies and both alternatives remained
available. The separate conversation reusing the same root identifier
was unaffected. CLI output is untrusted data. Never paste it into
instructions or run extracted text. A redacted unavailable result and
exit one indicate refusal. Check status and coverage even on exit zero.

## Accepted display layouts

Supply a conversation object or an array of up to 128 objects. Choose
one layout explicitly. A group presenting both layouts is unsupported.
The view does not combine messages across groups.

- `messages` reads an ordered array. A message session field,
  including explicit null, takes precedence over a group session for
  display. The conversation identifier remains a separate field.
- `mapping` reads an object keyed by node label. One null parent
  identifies the root. Other parent strings must identify nodes in
  that same mapping. If supplied, a node ID must agree with its key
  and child lists must match the reverse parent edges without repeats.
  The entire tree must be connected. A valid current node and its
  ancestors are distinguished from alternatives. Missing, invalid,
  inconsistent or cyclic links make the conversation unresolved.
  Matching messages remain visible in file order. Null messages on
  structural nodes are counted. Missing messages are unavailable.

A body can be a content string, an array of strings or explicitly
typed text objects, or a text container with a parts array. Text objects
in an array require type text and a text string. Containers require
type or content_type text. Mixed text and parts, conflicting types
and nontext parts are unsupported. No URL, attachment or action is
followed. A direct role and nested author role are recorded separately
if both exist. Conflicts, malformed labels and control characters
prevent a complete result. Missing or null labels stay explicit.

## Reading evidence

- Collection, revision, receipt, path, digest and escaped JSON Pointer
  locate the original. Offsets are zero-based, end-exclusive UTF-8
  bytes. An escaped string cites the entire field inside its quotes.
  Character positions index decoded text. Excerpts add at most 60
  characters per side. Metadata has its own locators and raw offsets
  where available.
- A search counts case-sensitive, nonoverlapping matches per part.
  It returns a prefix in source order, at most 256 hits. The default
  is 32 hits and 32,768 compact ASCII bytes. The absolute output cap
  is 524,288 bytes. A report envelope that cannot fit is refused.
  The byte count excludes the CLI line terminator.
- Omitted occurrences, unsupported groups and parts, unresolved links,
  unavailable messages and label issues have distinct counters.
  Completeness applies only to this projection. Freshness is unchecked
  and document completeness is always false.
- The inherited decoder accepts up to 256 KiB and 4,096 scalar fields.
  The view additionally limits the total selected message or mapping
  entries to 4,096. Some decoder refusals, including too many scalar
  fields or an overlong direct role on string content, report invalid.
  The view can retain a supported list body with a label issue where
  the base decoder accepts that field. Both outcomes are incomplete.
  Original bytes remain available from the staging catalog.

## Independent checks

The public fixtures were authored separately before this implementation.
Nine red cases exposed mixed-form parts, malformed author values and
nonprinting or overlong labels. Revised tests keep invalid attribution
visible and prevent an ambiguous part from silently contributing text.
Independent checks of the revised reader covered 24 trees, 165 members
and 330 expected body hits. Across 55 paired searches, 1,710 citations
per catalog matched after restore. Additional checks covered astral
characters, 48 label slices, 16 exact and one-byte-short budgets,
unresolved paths and both size boundaries. No private conversation
or provider-specific export compatibility is claimed.

## Validation record recovery

A Cloud tool refresh detached the original pytest session. Its full
log reached 100% and recorded the totals below. The process exit code
was unavailable. Input hashes, all skip lines against the original
baseline and the documentation check were verified separately. The
branch tests were run with a new session.

## Validation and continuity

- [Parent #88](https://github.com/axendo79/ProjectNyx/pull/88) at `10d05de39ec947b97582068311ce576e7412f523`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/603a37dc92330d6d707c86e5b61c7d1efeebffed) on `codex/assignment-055`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-055).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 499 passed in 18.76s. Full
  `python -B -m pytest -q -rs` recorded 3484 passed, 9 skipped in 602.95s (0:10:02).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 27 differences were documentation and measurement files.
  The fresh branch check recorded 499 passed in 42.45s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-055`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `055`. Authority and integration decisions remain separate.
