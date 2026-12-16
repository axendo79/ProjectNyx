"""Offline, untrusted document staging. No submission, inference or network client."""
import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_memory as memory, local_memory as local, local_transport as wire
from scripts.local_memory import require

DB = 'nyx-intake.sqlite'
PENDING_DB = 'nyx-intake.pending.sqlite'
FORMAT = 'nyx-intake/1'
WINDOWS = os.name == 'nt'
MAX_ENTRIES = 512
MAX_FILE = 1024 * 1024
MAX_TOTAL = 16 * MAX_FILE
MARKERS = ('nyx-local.json', memory.META, 'nyx-runtime.json', DB, PENDING_DB)
SCHEMA = (
    'CREATE TABLE blobs (sha TEXT PRIMARY KEY, data BLOB NOT NULL) STRICT',
    'CREATE TABLE scans (collection TEXT, revision INTEGER, body TEXT NOT NULL, '
    'receipt TEXT NOT NULL, PRIMARY KEY(collection, revision)) STRICT',
)


def _safe(path):
    local.local_path(path)
    require(not any(part.casefold() in ('.git', '.ssh', '.aws', '.env') for part in path.parts))
    if os.name == 'nt':
        require(all(not os.path.isreserved(part) for part in path.parts[1:]))


def _stat(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode)
            and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    return info


def _plain(path):
    current = _stat(path)
    require(stat.S_ISREG(current.st_mode) and current.st_nlink == 1)
    return current


def _outside_installations(folder):
    require(stat.S_ISDIR(_stat(folder).st_mode))
    for marker in MARKERS:
        try:
            (folder / marker).lstat()
        except FileNotFoundError:
            continue
        raise ValueError('protected directory')


def _parents(path):
    _safe(path)
    for parent in reversed(path.parents):
        _outside_installations(parent)


def initialize(home):
    """The operator supplies a new dedicated directory with stable ancestors."""
    _parents(home)
    home.mkdir(mode=0o700)
    path = home / DB
    with closing(sqlite3.connect(path)) as db:
        require(db.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',))
        db.execute('BEGIN IMMEDIATE')
        for sql in SCHEMA:
            db.execute(sql)
        db.commit()
    return dict(status='ok', format=FORMAT)


@contextmanager
def _catalog(home, *, writing=False):
    _parents(home)
    require(stat.S_ISDIR(_stat(home).st_mode))
    with os.scandir(home) as children:
        for child in children:
            require(child.name in (DB, DB+'-wal', DB+'-shm'))
            _plain(home / child.name)
    path = home / DB
    _plain(path)
    mode = 'rw' if writing else 'ro'
    with closing(sqlite3.connect(path.as_uri() + '?mode=' + mode, uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        if not writing:
            db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN IMMEDIATE' if writing else 'BEGIN')
        schema = db.execute('SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY name')
        require(tuple(sql for sql, in schema) == SCHEMA)
        yield db
        if writing:
            db.commit()


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _match_open(before, opened, *, windows):
    # Compare identities across views and retain each view's full stamp
    # separately. Windows creation/change time can depend on the stat API.
    require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1)
    require(not getattr(opened, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    require(opened.st_ino != 0 and os.path.samestat(before, opened))
    require(opened.st_size == before.st_size)
    require(opened.st_mtime_ns == before.st_mtime_ns)
    require(windows or opened.st_ctime_ns == before.st_ctime_ns)


def _read(path, remaining):
    before = _plain(path)
    require(before.st_size <= min(MAX_FILE, remaining))
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        opened = os.fstat(stream.fileno())
        _match_open(before, opened, windows=WINDOWS)
        require(_stamp(_plain(path)) == _stamp(before))
        data = stream.read(before.st_size + 1)
        finished = os.fstat(stream.fileno())
        _match_open(before, finished, windows=WINDOWS)
        require(len(data) == before.st_size and _stamp(finished) == _stamp(opened))
    require(_stamp(_plain(path)) == _stamp(before))
    return data


def _inventory(source):
    """Fail the scan as a whole on an unsafe path, changed entry or traversal limit."""
    count = 0

    def walk(path, depth):
        nonlocal count
        _safe(path)
        require(depth <= 12 and len(path.name.encode('utf-8')) <= 255)
        before = _stat(path)
        if stat.S_ISDIR(before.st_mode):
            _outside_installations(path)
            children = []
            with os.scandir(path) as entries:
                for entry in entries:
                    count += 1
                    require(count <= MAX_ENTRIES)
                    children.append(path / entry.name)
            for child in sorted(children, key=lambda p: p.name):
                yield from walk(child, depth+1)
            require(_stamp(_stat(path)) == _stamp(before))
        else:
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1)
            rel = path.relative_to(source).as_posix() if depth else path.name
            require(len(rel.encode('utf-8')) <= 1024)
            yield rel, path, _stamp(before)
    return sorted(walk(source, 0))


def identify(name, data):
    """Literal UTF-8 only. Keep the raw bytes even when rendering refuses."""
    kind = {'.txt':'text', '.md':'markdown', '.markdown':'markdown'}.get(Path(name).suffix.lower())
    if kind is None:
        return 'unknown', 'unsupported'
    try:
        data.decode('utf-8')
    except UnicodeDecodeError:
        return kind, 'invalid'
    return kind, 'invalid' if b'\0' in data else 'literal'


def _digest(data):
    return sha256(data).hexdigest()


def _blob(db, key):
    row = db.execute('SELECT data FROM blobs WHERE sha=?', (key,)).fetchone()
    require(row is not None and _digest(row[0]) == key)
    return row[0]


def _history(db, name):
    local.name(name)
    rows = db.execute('SELECT revision, body, receipt FROM scans WHERE collection=? ORDER BY revision',
                      (name,))
    previous = None
    for expected, (number, body, receipt) in enumerate(rows, 1):
        require(number == expected and _digest(body.encode()) == receipt)
        doc = memory.parse(body)
        require(doc['format'] == FORMAT and doc['collection'] == name and doc['revision'] == number
                and doc['previous'] == previous)
        previous = receipt
        yield dict(doc, receipt=receipt)


def _manifest(db, name, revision=None, *, missing_ok=False):
    require(revision is None or type(revision) is int and revision > 0)
    selected = None
    for doc in _history(db, name):
        if revision is None or revision == doc['revision']:
            selected = doc
    if missing_ok and selected is None:
        return None
    require(selected is not None)
    return selected


def _checked(db, doc):
    for item in doc['files']:
        data = _blob(db, item['sha256'])
        require(len(data) == item['bytes'])
        yield item, data


def _audit(db):
    # Check prior references before inserting anything, including bytes that
    # might otherwise be inadvertently restored from another collection.
    seen = {}
    latest = {}
    for name, in db.execute('SELECT DISTINCT collection FROM scans ORDER BY collection'):
        for doc in _history(db, name):
            for item in doc['files']:
                key = item['sha256']
                if key not in seen:
                    seen[key] = len(_blob(db, key))
                require(seen[key] == item['bytes'])
            latest[name] = doc['receipt']
    require(len(seen) == db.execute('SELECT COUNT(*) FROM blobs').fetchone()[0])
    return latest


def verify(home, *, expected=None):
    with _catalog(home) as db:
        latest = _audit(db)
        require(expected is None or expected == latest)
        return dict(status='ok', receipts=latest, pinned=expected is not None)


def manifest(home, collection, revision=None):
    with _catalog(home) as db:
        doc = _manifest(db, collection, revision)
        for _ in _checked(db, doc):
            pass
        return doc


def original(home, collection, revision, path):
    """Return the selected captured bytes. The supplied name is never a filesystem path."""
    with _catalog(home) as db:
        doc = _manifest(db, collection, revision)
        for item in doc['files']:
            if item['path'] == path:
                return _blob(db, item['sha256'])
        raise ValueError('missing source')


def _publish(db, doc):
    body = memory.encode(doc)
    receipt = _digest(body.encode())
    db.execute('INSERT INTO scans VALUES (?,?,?,?)', (doc['collection'], doc['revision'], body, receipt))
    return receipt


def scan(home, collection, source):
    """One collection binds one operator-selected path. Each publication is atomic."""
    local.name(collection)
    _parents(source)
    require(not source.is_relative_to(home) and not home.is_relative_to(source))
    binding = _digest(source.as_posix().encode())
    with _catalog(home, writing=True) as db:
        _audit(db)
        prior = _manifest(db, collection, missing_ok=True)
        previous = {}
        if prior:
            require(prior['binding'] == binding)
            previous = {item['path']: item for item in prior['files']}
        files, seen, total, new = [], set(), 0, 0
        inventory = _inventory(source)
        for name, path, stamp in inventory:
            data = _read(path, MAX_TOTAL-total)
            require(_stamp(_plain(path)) == stamp)
            total += len(data)
            digest = _digest(data)
            added = db.execute('INSERT OR IGNORE INTO blobs VALUES (?,?)', (digest, data)).rowcount
            if not added:
                require(_blob(db, digest) == data)
            new += added
            seen.add(digest)
            if name in previous and previous[name]['sha256'] == digest:
                files.append(previous[name])
            else:
                kind, status = identify(name, data)
                files.append(dict(path=name, sha256=digest, bytes=len(data), kind=kind, status=status))
        require(_inventory(source) == inventory)
        changed = not prior or files != prior['files']
        removed = []
        if changed:
            removed = sorted({f['path'] for f in prior['files']} - {f['path'] for f in files}) if prior else []
            doc = dict(format=FORMAT, collection=collection, binding=binding,
                       revision=prior['revision']+1 if prior else 1,
                       previous=prior['receipt'] if prior else None, files=files)
            receipt = _publish(db, doc)
        else:
            doc, receipt = prior, prior['receipt']
        return dict(status='ok', collection=collection, revision=doc['revision'], receipt=receipt,
                    changed=changed, files=len(files), bytes=total, new_blobs=new, removed=removed,
                    duplicates=len(files)-len(seen), complete=all(f['status']=='literal' for f in files))


def search(home, selections, text, *, limit=32, max_bytes=32768, expected=None):
    """Non-overlapping literal matches, in collection, path and byte order."""
    require(type(selections) is dict and 1 <= len(selections) <= 16)
    require(type(text) is str and 0 < len(text.encode()) <= 1024)
    require(type(limit) is int and 1 <= limit <= 256 and type(max_bytes) is int and 1 <= max_bytes <= 524288)
    require(expected is None or type(expected) is dict and expected.keys() == selections.keys())
    needle = text.encode()
    hits, scopes, matches, used, skipped = [], [], 0, 0, 0
    full = False
    with _catalog(home) as db:
        for collection in sorted(selections):
            doc = _manifest(db, collection, selections[collection])
            require(expected is None or expected[collection] == doc['receipt'])
            scopes.append(dict(collection=collection, revision=doc['revision'], receipt=doc['receipt']))
            for item, data in _checked(db, doc):
                if item['status'] != 'literal':
                    skipped += 1
                    continue
                matches += data.count(needle)
                offset = 0
                while not full and (start := data.find(needle, offset)) != -1:
                    offset = start + len(needle)
                    lo = max(0, start-80)
                    hi = min(len(data), offset+80)
                    while lo and data[lo] & 192 == 128:
                        lo -= 1
                    while hi < len(data) and data[hi] & 192 == 128:
                        hi += 1
                    hit = dict(collection=collection, revision=doc['revision'], path=item['path'],
                               sha256=item['sha256'], start=start, end=offset,
                               excerpt_start=lo, excerpt_end=hi, excerpt=data[lo:hi].decode())
                    size = len(wire.encode(hit)) + 1
                    if len(hits) == limit or used + size > max_bytes:
                        full = True
                        break
                    hits.append(hit)
                    used += size
    return dict(status='ok', untrusted=True, freshness='unchecked', scopes=scopes, matches=matches, hits=hits,
                hit_bytes=used, skipped_files=skipped, complete=not skipped and matches==len(hits))


def review(stage, selections, text, *, home, key_file, agent, session, projector_version, query,
           max_output_bytes, expected_prefix=None, expected=None, limit=32, max_bytes=32768):
    """Parent-only side-by-side results. No source field can supply a request."""
    from scripts import local_inference

    nyx = local_inference.read_context(home, key_file, agent=agent, session=session,
                                       projector_version=projector_version, query=query,
                                       max_output_bytes=max_output_bytes, expected_prefix=expected_prefix)
    if nyx['status'] != 'ok':
        return nyx
    try:
        documents = search(stage, selections, text, limit=limit, max_bytes=max_bytes, expected=expected)
    except local.POSSIBLE:
        return wire.refusal('unavailable')
    result = dict(status='ok', documents=documents, nyx=nyx, independence='unknown',
                  complete=documents['complete'])
    if len(wire.encode(result)) + 1 > max_output_bytes:
        return wire.refusal('limit')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('init', 'scan', 'manifest', 'search', 'verify'):
        cmd = commands.add_parser(action, allow_abbrev=False)
        cmd.add_argument('home', type=Path)
        if action in ('scan', 'manifest'):
            cmd.add_argument('collection')
        if action == 'scan':
            cmd.add_argument('source', type=Path)
        elif action == 'manifest':
            cmd.add_argument('--revision', type=int)
        elif action == 'search':
            cmd.add_argument('text')
            cmd.add_argument('scopes', nargs='+', metavar='collection[@revision]')
            cmd.add_argument('--limit', type=int, default=32)
            cmd.add_argument('--max-bytes', type=int, default=32768)
    args = parser.parse_args()
    try:
        if args.action == 'init':
            result = initialize(args.home)
        elif args.action == 'verify':
            result = verify(args.home)
        elif args.action == 'scan':
            result = scan(args.home, args.collection, args.source)
        elif args.action == 'manifest':
            result = manifest(args.home, args.collection, args.revision)
        else:
            selections = {}
            for scope in args.scopes:
                name, sep, revision = scope.partition('@')
                require(name not in selections)
                selections[name] = int(revision) if sep else None
            result = search(args.home, selections, args.text, limit=args.limit, max_bytes=args.max_bytes)
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable', complete=False))
        return 1
    memory.emit(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
