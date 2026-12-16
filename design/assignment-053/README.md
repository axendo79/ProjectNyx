# Assignment 053 — A portable offline validation kit

[Standalone launcher](../../scripts/offline_package.py) ·
[Tests](../../tests/test_offline_package.py) ·
[Case meanings](../assignment-051/README.md) ·
[Checkpoint and comparison rules](../assignment-052/README.md)

The kit runs the fixed synthetic checks. It never installs the memory
service, opens a network listener, contacts a model or reads operator
documents. The existing [local trial package](../../examples/local/PACKAGE.md)
and its inventory remain separate. CPython 3.14 with SQLite is required.
Only the build host needs Git. On the receiving host use two verified
files, a private workspace and an isolated interpreter. No pip, Git,
optional PDF wheel or project checkout is needed there.

## Trust and reproduction

Build from a trusted, complete ProjectNyx checkout. Review the source
commit and launcher independently. Never run an unknown launcher to
check its own origin. Never treat a digest supplied with a packet as
independent authorization to run code. Use protected, local, stable
directories with no concurrent writers, links, installations or stores
above them. Supply short absolute paths including the scratch directory.
The launcher prefers TMPDIR, then TEMP, then TMP. An invalid explicit
choice fails. It never accepts a fallback from a protected choice.

```bash
set -euo pipefail
lab=$(mktemp -d)
py=python3.14
commit=a9622f60443ce4041e1de451804487ceaa4f01ad
git show "$commit:scripts/offline_package.py" > "$lab/launcher.py"
cmp "$lab/launcher.py" scripts/offline_package.py
sha256sum "$lab/launcher.py"
"$py" -IBS scripts/offline_package.py build "$commit" "$lab/checks.json"
```

The build command must run with the launcher in the trusted checkout.
It reads 55 regular Git blobs from the explicit commit using an exact
list, verifies Git blob IDs and rejects missing files. It requests no
lazy fetch or transport. A canonical ASCII JSON packet holds the exact
UTF-8 source, including test fixtures, under a 2 MiB cap. Each build
uses a fresh output path. Packet and launcher hashes for this example
are recorded below. Do not infer the identity of a different build
from these values.

On Cloud Linux two builds from the implementation commit above
were byte identical. Two builds from the parent also agreed within
that pair. The packet records its source commit. All 55 blobs matched
Git individually and were identical across the two commits. Both
kits passed all six cases and separate verification of the final digest.

| Item | Value |
| --- | --- |
| Packet bytes | 605,320 |
| Packet SHA-256 | 52dd375e25fd827b094b6f0d758bf429f482fc1d3e7426808b563cdfa0a2da60 |
| Launcher SHA-256 | 0710b3ff08e48fc0bc1d712944361cf056ce38bd709d41679f6c2ab70ebe9a5a |
| Source list fingerprint | 9bcb3adbda7fbb07e7415808e88da6d8e220b096cb02b1e9a75a02ce682b7e2a |

## Receiver

Transfer the checked launcher and packet separately from the trusted
record. Verify both files with host tools before running the launcher.
Keep results in fresh directories outside the temporary extraction.
On Linux, including a future approved Steam Deck trial, use the same
Bash variables or set them to the local private directory and interpreter.

```bash
pin=52dd375e25fd827b094b6f0d758bf429f482fc1d3e7426808b563cdfa0a2da60
printf '%s  %s\n' 0710b3ff08e48fc0bc1d712944361cf056ce38bd709d41679f6c2ab70ebe9a5a "$lab/launcher.py" "$pin" "$lab/checks.json" | sha256sum -c -
"$py" -IBS "$lab/launcher.py" inspect "$lab/checks.json" "$pin"
"$py" -IBS "$lab/launcher.py" run "$lab/checks.json" "$pin" "$lab/first"
```

On an approved Windows test host, use PowerShell 7 with CPython 3.14
on a local volume. Set `$lab` to the absolute private folder path.
Stop on any unexpected exit code or mismatch. These commands are a
procedure for later testing.

```powershell
$launcher = Join-Path $lab 'launcher.py'
$packet = Join-Path $lab 'checks.json'
$pin = '52dd375e25fd827b094b6f0d758bf429f482fc1d3e7426808b563cdfa0a2da60'
if ((Get-FileHash $launcher -Algorithm SHA256).Hash -ne '0710b3ff08e48fc0bc1d712944361cf056ce38bd709d41679f6c2ab70ebe9a5a') { throw 'launcher mismatch' }
if ((Get-FileHash $packet -Algorithm SHA256).Hash -ne $pin) { throw 'packet mismatch' }
py -3.14 -IBS $launcher inspect $packet $pin
if ($LASTEXITCODE -ne 0) { throw 'inspect failed' }
py -3.14 -IBS $launcher run $packet $pin (Join-Path $lab 'first')
if ($LASTEXITCODE -ne 0) { throw 'inspect saved checkpoints and results' }
```

The launcher authenticates the packet before parsing it, checks
canonical bytes and writes only fixed file names under a fresh scratch
directory. It runs the isolated history command with no standard input
or inherited application settings. Keep checkpoint lines and final
digests independently. In Bash, set `final` from the independently
saved final result or `prefix` from the acknowledged checkpoint of the
interrupted run. The last two examples require separate earlier runs.

```bash
"$py" -IBS "$lab/launcher.py" verify "$lab/checks.json" "$pin" "$lab/first" "$final"
"$py" -IBS "$lab/launcher.py" recover "$lab/checks.json" "$pin" "$lab/partial" "$prefix" "$lab/fresh"
"$py" -IBS "$lab/launcher.py" compare "$lab/checks.json" "$pin" "$lab/first" "$final" "$lab/second" "$second_final" 25
```

Exit zero indicates successful completion, one indicates failures or
review requests, and two indicates unavailable evidence or invalid
usage. A caught keyboard interrupt yields 130. Missing final output
requires recovery review regardless of exit code. An uncatchable exit
may leave scratch material. Keep the original run unchanged. Do not
schedule tasks or infer a model or hardware result from this procedure.

## Checks and limits

Independent Linux review with a synthetic packet interrupted the
foreground process after two cases. The final launcher returned one
interruption line, exit 130, no diagnostics and no surviving scratch
files. Recovery kept both records and ran four remaining cases.
Recovery of a torn 15-byte seal preserved all six with zero cost deltas.

Initial probes caught same-size Git blob substitution, a reserved
destination created before refusal, unsafe scratch selection, a
temporary-file probe before checking an explicit directory and a
traceback on keyboard interruption. Regression checks reject these
inputs or handle the interruption. The final explicit-directory probe
recorded zero temporary creates in the protected folder. No claim is
made for hostile local writers, disk quotas, power loss, target hardware
or real inference.

## Validation and continuity

- [Parent #86](https://github.com/axendo79/ProjectNyx/pull/86) at `db6fb5637fb06c906dc0f92aec6f5995e33809f1`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/a9622f60443ce4041e1de451804487ceaa4f01ad) on `codex/assignment-053`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-053).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 263 passed in 13.41s. Full
  `python -B -m pytest -q -rs` recorded 3432 passed, 9 skipped in 561.62s (0:09:21).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 23 differences were documentation and measurement files.
  The fresh branch check recorded 447 passed in 43.08s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-053`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `053`. Authority and integration decisions remain separate.
