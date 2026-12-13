# Assignment 009 — Portable source trial

[Build and install](../../examples/local/PACKAGE.md) · [Builder and checker](../../scripts/local_package.py)
· [Tests](../../tests/test_local_package.py) · [Open decisions](../development.md)

## Scope and proof

The complete application needs the root schema and sibling scripts. The
standalone kit selects those plus the discovery SQL, exact imported
modules, mocks and example profiles by path from a full Git commit.
The generated manifest includes the commit ID. The deterministic ZIP and
the trusted checker travel separately. Keep both pins independently.

`inspect` checks the size ceiling and external digest before parsing the
archive. It verifies exact inventory, regular content, fixed representation
and the recomputed manifest. Extraction writes only literal known paths to
a fresh directory. `check` compares the entire installed tree to the verified
archive. Extra or missing entries, modified bytes and linked files fail.
Successful installation requires matching inspection afterward. The
operator owns all ancestors throughout the operation. A digest does not
authenticate the person who supplied it or certify that code is safe.

## Implementation build

The Bash procedure produced two byte-identical 406,715-byte archives
from `06958bf3f7aedcd342f9955667f1ee09fbf7e8a6`. The 44-entry
installation matched the pinned archive before and after both projector
smoke tests with mocked providers. Use this implementation commit to
reproduce these exact bytes. Another commit changes the manifest.

- ZIP SHA-256 `5e7d41b18f0d2ed86dfd039a129325d88963c80e6f0d97fe7cbfaab51d70bf6d`
- Checker SHA-256 `1de65af0c67c74dfd5a033bb122bbb07f6182493b5f8c1682b692ed3fa4620f5`

## Independent review and regression

- A separate dependency walk found 42 necessary source and example files
  on the 006 pin. Its isolated copy passed agent demos, service pipes,
  all eight adapter configurations, verification, host diagnostics and
  offline recovery with the original deployment absent.
- Independent trial builds from that earlier commit each produced 406,527
  bytes. All source blobs matched Git. An independent ZIP reconstruction
  with fixed headers, offsets and CRCs matched every byte. An external
  copy of the checker ran with an empty executable search path and without
  a checkout. No data or credentials were included.
- Review caught a dangling marker link that a following existence check
  treated as absent. Six fresh regression cases failed for the installer
  and service. Both now examine each ancestor entry without following it
  and reject nesting deployments, agent directories and runtime installs.
  All six passed. Windows tests emulate a dangling marker without requiring
  symlink privileges. The Linux tests use actual dangling links.
- Tests refuse changed bytes under a fresh pin, unexpected or missing
  entries, traversal names, compressed input, link metadata, trailing
  data, existing destinations and partial installations. They run an
  installed tree from an unrelated working directory with a Unicode path,
  checking every file after mock service and provider trials. Only synthetic
  stores were created. No target device, live model or remote access claim.

## Validation and continuity

- `codex/assignment-009` in `/workspace/ProjectNyx-009` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 42](https://github.com/axendo79/ProjectNyx/pull/42)
  at `27d4583adb97df872b4071d9e6c6bdc9c271f702`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/06958bf3f7aedcd342f9955667f1ee09fbf7e8a6) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-009).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx009`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,780 tests in 682.92 seconds.
  The same nine skips as the 2,764-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. After the marker finding a fresh full run used the corrected source. The six differing files on the assembled branch were earlier documentation and measurements. Build tests use committed inputs, so the implementation build was checked again separately.
- The host, package, recovery, transport and selector run passed 285 tests.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
