# Install the local trial from a pinned public commit

This is a reproducible source bundle for controlled, disposable trials.
The host supplies CPython 3.14 with SQLite. No model, package index, pip,
Git checkout on the test machine or system-wide installation is needed.
The builder uses Git. The [standalone checker](../../scripts/local_package.py)
uses the standard library. Keep a trusted copy of that script separate
from the archive. Verify its origin before running it.

## On a trusted build host

Start from the complete reviewed checkout. Verify the target commit against
the review record. Keep the archive and the extracted tree out of any home
or existing installation. The following Bash example uses a disposable
private directory. Do not reuse a path from an earlier trial.

```bash
set -euo pipefail
lab=$(mktemp -d)
py=python3.14
commit=$(git rev-parse --verify HEAD)
git show "$commit:scripts/local_package.py" > "$lab/checker.py"
"$py" -IBS scripts/local_package.py build --commit "$commit" --archive "$lab/runtime.zip" > "$lab/receipt.json"
cat "$lab/receipt.json"
"$py" -IBS -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$lab/checker.py"
```

Use the checker from the same pinned commit as the builder. Earlier
inventories omit the context validation module.
The builder reads 43 explicit Git blobs, including both SQL files, ten
scripts, 22 kernel modules and nine synthetic JSON inputs. A generated
empty `scripts/__init__.py` prevents installed packages called `scripts`
from taking precedence. A manifest records the commit and file digests.
No checkout glob, working edits, store files, deployment config, credentials
or test results are included. The ZIP uses fixed paths and metadata and
stored entries. Repeat the build to a second fresh filename and compare
the raw SHA-256 to check reproducibility.

Record the reviewed commit, checker hash and archive digest independently
of the files being moved. A checksum supplied with a substituted archive
cannot establish trust. Enforce operator-only access to all parent paths.
The installer assumes a stable local filesystem, without hostile writers.

## Offline check and install

For a single-host disposable rehearsal extract the pin from the build
receipt. On a separate host supply the independently held digest, absolute
paths and trusted checker. Never derive the expected pin from the incoming
archive. On Bash, continue in the same shell.

```bash
pin=$("$py" -IBS -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$lab/receipt.json")
args=(--archive "$lab/runtime.zip" --sha256 "$pin")
"$py" -IBS "$lab/checker.py" inspect "${args[@]}"
"$py" -IBS "$lab/checker.py" install "${args[@]}" --target "$lab/runtime"
"$py" -IBS "$lab/checker.py" check "${args[@]}" --target "$lab/runtime"
"$py" -IBS "$lab/runtime/scripts/local_check.py" --smoke
"$py" -IBS "$lab/checker.py" check "${args[@]}" --target "$lab/runtime"
```

In PowerShell 7, set `$lab` to the full path of a private directory
containing the checker and archive, and `$pin` to the verified SHA-256.
Use local NTFS and keep paths short. Run this only on an approved test host.

```powershell
$checker = Join-Path $lab 'checker.py'
$archive = Join-Path $lab 'runtime.zip'
$target = Join-Path $lab 'runtime'
py -3.14 -IBS $checker inspect --archive $archive --sha256 $pin
if ($LASTEXITCODE -ne 0) { throw 'inspection failed' }
foreach ($action in @('install','check')) {
    py -3.14 -IBS $checker $action --archive $archive --sha256 $pin --target $target
    if ($LASTEXITCODE -ne 0) { throw 'installation failed' }
}
py -3.14 -IBS (Join-Path $target 'scripts/local_check.py') --smoke
if ($LASTEXITCODE -ne 0) { throw 'smoke failed' }
py -3.14 -IBS $checker check --archive $archive --sha256 $pin --target $target
if ($LASTEXITCODE -ne 0) { throw 'installed tree changed' }
```

Expect 45 entries, matching commit and archive digest, successful checks
before and after smoke and true results for both projectors. The smoke
exercise launches temporary loopback services and mock providers. It uses
only disposable state. FTS5 is needed for the separate comparison tools.
Use `-IBS` and the installed script paths for routine tests. Keep bytecode
off because an extra file causes a tree check to fail.

## Recovery, replacement and removal

Use the [operator guide](README.md) from the reviewed source for session,
profile, status and stop commands. Run from the extracted root and place
the synthetic home beside it. The [recovery procedure](RECOVERY.md)
uses an independent digest for each agent archive. The runtime package
does not contain any user data or restore an agent.

If installation was interrupted, run `check`. Quarantine incomplete trees
without executing them and choose a fresh destination. Never overwrite an
existing tree or unpack using paths supplied by the archive. Before
replacement, stop the old supervisor, retain the old runtime and verify a
fresh backup independently. Test the replacement against a disposable
restored copy. Preserve the original store unchanged. For removal stop
the test process, verify the exact runtime location and remove only that
disposable installation. Keep sibling homes, receipts and archives.

This exercise does not authorize deployment, remote listeners, package
signing, migrations or model runs. Profile names do not certify hardware.
Review [the evidence and open checks](../../design/assignment-009/README.md).
