"""Build or check a pinned local trial using only CPython. No pip or model access."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 2 * 1024 * 1024
MODULES = ('__init__ committed committed_storage contract_versions discovery discovery_index events '
           'forward hashing ids integrity joint_schema merkle projection raw_projection reducer '
           'report_policy storage strict_payload timestamps transition_dependencies writer').split()
COMMANDS = ('agent_demo agent_memory context_packet local_check local_demo local_inference local_memory '
            'local_recovery local_transport verify_store').split()
FILES = sorted(['schema.sql', 'src/nyx/discovery.sql', 'examples/memory.json']
               + [f'src/nyx/{name}.py' for name in MODULES]
               + [f'scripts/{name}.py' for name in COMMANDS]
               + [f'examples/local/{machine}-{provider}.json'
                  for machine in ('deck', 'workstation')
                  for provider in ('llama.cpp', 'lm-studio', 'ollama', 'openai')])
INIT = 'scripts/__init__.py'
MANIFEST = 'nyx-runtime.json'
NAMES = sorted([*FILES, INIT, MANIFEST])


def require(ok):
    if not ok:
        raise ValueError('invalid source, package, location or digest')


def location(path, *, fresh=False):
    """Operator-controlled, local paths with stable parents. Never adopt an existing target."""
    require(path.is_absolute() and '..' not in path.parts and path != path.parent
            and not path.as_posix().startswith('//'))
    if os.name == 'nt':
        require(re.fullmatch('[A-Za-z]:', path.drive)
                and all(not os.path.isreserved(s) for s in path.parts[1:]))
    for parent in reversed(path.parents):
        require(not parent.is_symlink() and not parent.is_junction() and parent.is_dir())
        for marker in ('nyx-local.json', 'identity.json', MANIFEST):
            try:
                (parent / marker).lstat()
            except FileNotFoundError:
                continue
            raise ValueError('nested installation or data directory')
    require(not path.is_symlink() and not path.is_junction())
    if fresh:
        require(not path.exists())
    return path


def source(commit):
    """Read only the listed regular blobs from the exact commit, excluding checkout edits."""
    require(re.fullmatch('[0-9a-f]{40}', commit))

    def git(*args, data=None):
        return subprocess.run(['git', '--no-replace-objects', '-C', str(ROOT), *args], input=data,
                              capture_output=True, check=True).stdout

    require(git('cat-file', '-t', commit) == b'commit\n')
    listing = git('ls-tree', '-rlz', commit, '--', *FILES)
    refs, total = {}, 0
    for item in listing.rstrip(b'\0').split(b'\0'):
        head, name = item.decode('ascii').split('\t')
        mode, kind, oid, size = head.split()
        require(mode in ('100644', '100755') and kind == 'blob' and name in FILES)
        total += int(size)
        require(total <= LIMIT)
        refs[name] = (oid, int(size))
    require(sorted(refs) == FILES)
    stream = io.BytesIO(git('cat-file', '--batch', data=b''.join(
        (refs[name][0] + '\n').encode() for name in FILES)))
    entries = {}
    for name in FILES:
        oid, size = refs[name]
        require(stream.readline() == f'{oid} blob {size}\n'.encode())
        entries[name] = stream.read(size)
        require(len(entries[name]) == size and stream.read(1) == b'\n')
    require(stream.read() == b'')
    return entries


def package(entries, commit):
    """Canonical stored ZIP. A generated initializer pins the local scripts namespace."""
    require(sorted(entries) == FILES and isinstance(commit, str) and re.fullmatch('[0-9a-f]{40}', commit))
    files = dict(entries)
    files[INIT] = b''
    receipt = dict(format='nyx-local-source/1', commit=commit,
                   sha256={name: sha256(raw).hexdigest() for name, raw in files.items()})
    files[MANIFEST] = (json.dumps(receipt, sort_keys=True, separators=(',', ':')) + '\n').encode()
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w', allowZip64=False) as archive:
        for name in NAMES:
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            archive.writestr(info, files[name])
    require(buffer.tell() <= LIMIT)
    return buffer.getvalue()


def read(path):
    require(not path.is_symlink() and not path.is_junction() and path.is_file()
            and path.stat().st_nlink == 1 and path.stat().st_size <= LIMIT)
    with path.open('rb') as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT)
    return data


def verify(data, digest):
    # Check the independent pin before reading the archive directory or parsing a manifest.
    require(len(data) <= LIMIT and sha256(data).hexdigest() == digest)
    with ZipFile(io.BytesIO(data)) as archive:
        require(archive.namelist() == NAMES)
        info = archive.infolist()
        require(sum(item.file_size for item in info) <= LIMIT)
        require(all(item.compress_type == 0 and item.file_size == item.compress_size
                    and item.flag_bits == 0 for item in info))
        files = {name: archive.read(name) for name in NAMES}
    receipt = json.loads(files[MANIFEST])
    require(isinstance(receipt, dict))
    require(package({name: files[name] for name in FILES}, receipt.get('commit')) == data)
    return files


def installed(root, files):
    """Compare the complete installed tree without following links or importing its code."""
    def visit(folder, prefix):
        require(not folder.is_symlink() and not folder.is_junction() and folder.is_dir())
        children = {key[len(prefix):].split('/')[0] for key in files if key.startswith(prefix)}
        for child in folder.iterdir():
            require(child.name in children)
            children.remove(child.name)
            name = prefix + child.name
            if name in files:
                require(read(child) == files[name])
            else:
                visit(child, name + '/')
        require(not children)

    visit(location(root), '')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_subparsers(dest='action', required=True)
    build = modes.add_parser('build', allow_abbrev=False)
    build.add_argument('--commit', required=True)
    build.add_argument('--archive', type=Path, required=True)
    for action in ('inspect', 'install', 'check'):
        sub = modes.add_parser(action, allow_abbrev=False)
        sub.add_argument('--archive', type=Path, required=True)
        sub.add_argument('--sha256', required=True)
        if action != 'inspect':
            sub.add_argument('--target', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == 'build':
            data = package(source(args.commit), args.commit)
            digest = sha256(data).hexdigest()
            files = verify(data, digest)
            with location(args.archive, fresh=True).open('xb') as out:
                out.write(data)
        else:
            digest = args.sha256
            data = read(location(args.archive))
            files = verify(data, digest)
            if args.action == 'install':
                # Only trusted constant paths. An interrupted tree must fail check.
                root = location(args.target, fresh=True)
                root.mkdir(mode=0o700)
                for key in [*FILES, INIT, MANIFEST]:
                    path = root / key
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open('xb') as out:
                        out.write(files[key])
            if args.action in ('install', 'check'):
                installed(args.target, files)
        print(json.dumps(dict(status='ok', commit=json.loads(files[MANIFEST])['commit'],
                              sha256=digest, bytes=len(data), files=len(files))))
        return 0
    except (OSError, ValueError, BadZipFile, subprocess.SubprocessError, RecursionError, RuntimeError):
        print(json.dumps(dict(status='unavailable')))
        return 1


if __name__ == '__main__':
    sys.exit(main())
