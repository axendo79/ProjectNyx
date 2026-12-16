# Assignment 043 — Inspect selected document bodies

[Reader](../../scripts/intake_documents.py) · [Independent fixtures](../../tests/document_cases.py)
· [Regressions](../../tests/test_intake_documents.py) · [Use](../../examples/local/INTAKE.md)

## Boundaries

The optional, read-only `document-body/1` projection works on one
selected path in a verified manifest. It checks that original blob and
closes the catalog transaction before decoding. A separate full
`intake.py verify` checks other blobs and histories. Compare the receipt
with a separately trusted copy. The application stores no extracted
index or evaluation of the author's claims.

The result includes the original SHA-256. For Office archives it also
names and hashes the decoded XML member. `find` gives a one-based
paragraph or page number, the SHA-256 of that rendered UTF-8 unit and
a half-open byte interval within it. No offset into a ZIP file or PDF
stream is implied. A search across units is unsupported. A match
overflow raises an error. Every response reports
`document_complete=false`. A successful body read does not establish
whole-format validity, visibility, layout, reading order or authorship.

### DOCX and ODT

Use only the selected Word main body or OpenDocument text body.
Paragraphs can contain multiple runs, Unicode, escapes and explicit
breaks. The reader checks package declarations, selected local
headers, central metadata, decompressed sizes and CRCs. No member is
written to disk. The reader rejects duplicate names, unsafe paths,
irregular types and selected revision or field markup. It does not
follow references or fetch resources. Only selected entries are
decoded. Unselected entries have no content verification. There is no
style engine, OCR, or guarantee that visually hidden text is absent.
Treat every recovered character as untrusted.

The input ceiling is 1 MiB. Allow at most 128 stored or deflated entries,
2 MiB each and 8 MiB declared total. Check selected compression output
independently. Limit normal declaration XML to 256 KiB, with a tighter
limit for the ODT MIME string. Require UTF-8 XML without DTDs or entity
declarations. Bound body depth at 64 elements, element count at 50,000
and paragraphs at 2,048. Render at most 256 KiB of UTF-8 text.

### PDF

PDF decoding is optional, Linux only. Supply a pre-reviewed local
`pypdf-7.4.0-py3-none-any.whl` with SHA-256
`3a424a03c8eb7fee05a7224b74db97f117b2fadb1627bfdee0cf5b27561492e9`.
There is no automatic install, global dependency or fallback reader.
The parent checks the bytes and the short-lived worker rechecks its
private copy before importing the decoder. It runs with isolated Python,
an empty supplied environment, a temporary working directory, limits
of 384 MiB address space and six CPU seconds, and a ten-second parent
timeout. These limits do not isolate filesystem or network access like
an OS sandbox. Restrict this experiment to disposable synthetic sources.

The worker uses strict parsing, up to 64 pages and the same text bound.
A missing or mismatched decoder, unavailable platform, encrypted
document, page without extracted text or failed worker yields no page
prefix. A page with some text can still omit images or other evidence.
Retain the original and report uncertainty.

## Repeat the checks

Run `python -B -m pytest -q tests/test_intake_documents.py` in the
development environment. The default suite requires no third-party PDF
dependency. On Linux, set `WHEEL` to the absolute path of the approved
wheel and run this additional offline check from a trusted checkout.

```bash
python -IBS - "$WHEEL" <<'PY'
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path[:0] = [str(Path.cwd()), str(Path.cwd()/'tests')]
import document_cases as cases
from scripts import intake, intake_documents as docs
wheel = Path(sys.argv[1])
with TemporaryDirectory() as tmp:
    stage, source = Path(tmp)/'stage', Path(tmp)/'source'
    source.mkdir()
    intake.initialize(stage)
    for ext in ('docx', 'odt', 'pdf'):
        (source/('sample.'+ext)).write_bytes(getattr(cases, ext)())
    pin = intake.scan(stage, 'demo', source)['receipt']
    for ext in ('docx', 'odt', 'pdf'):
        name = 'sample.'+ext
        doc = docs.read(stage, 'demo', 1, name, expected=pin, pdf_wheel=wheel)
        assert doc['status'] == 'ok' and not doc['document_complete']
        assert doc['source_sha256'] == sha256((source/name).read_bytes()).hexdigest()
        assert doc['units'] == list(getattr(cases, ext.upper()))
        hits = docs.find(doc, cases.TOPIC)
        assert [h['number'] for h in hits] == [1, 2]
        for unit, hit in zip(doc['units'], hits, strict=True):
            data = unit.encode()
            assert sha256(data).hexdigest() == hit['rendered_sha256']
            assert data[hit['rendered_start']:hit['rendered_end']] == cases.TOPIC.encode()
        print(ext, len(hits))
    intake.verify(stage, expected={'demo':pin})
PY
```

Independent checks recovered all six expected spans and identical
CLI readings. They retained the old revision after the current files
became unreadable. Review found encoding and declaration failures,
including a leaked exception for unknown XML encodings. Follow-up review
exposed disagreement between local and central ZIP flags, CRC and sizes.
New cases require refusal without partial text. Additional boundary probes
accepted 1 and 64 PDF pages, refused 65, and checked 262,144 versus
262,145 rendered bytes. These checks cover constructed documents only.

## Validation and continuity

- [Parent #76](https://github.com/axendo79/ProjectNyx/pull/76) at `42085773b17858f12e4518692aae39ca5bc1e4b7`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/873d95f41d76ad3bd906da662f30580ab7df063b) on `codex/assignment-043`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-043).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 82 passed in 2.24s. Full
  `python -B -m pytest -q -rs` recorded 3149 passed, 9 skipped in 514.91s (0:08:34).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [040](https://github.com/axendo79/ProjectNyx/pull/74) plus
  the ordered implementation patches had identical source and tests.
  Its 7 differences were documentation and measurement files.
  The fresh branch check recorded 165 passed in 8.30s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-043`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `043`. Authority and integration decisions remain separate.
