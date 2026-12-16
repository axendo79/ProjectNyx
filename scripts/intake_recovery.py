"""Pinned intake snapshots for disposable offline recovery. Always use a fresh destination."""
import argparse
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import intake
from scripts.intake import DB, local, memory, require


MARKER = b'nyx-intake-backup/1\n'
PENDING = intake.PENDING_DB


def _pins(expected):
    require(type(expected) is dict and expected)
    for name, pin in expected.items():
        local.name(name)
        require(type(pin) is str and local.TOKEN.fullmatch(pin))
    return expected.copy()


def _verify(db, expected):
    db.execute('PRAGMA trusted_schema=OFF')
    schema = db.execute('SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY name')
    require(tuple(sql for sql, in schema) == intake.SCHEMA)
    require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)])
    require(intake._audit(db)==expected)


def _entries(folder, allowed):
    intake._parents(folder)
    require(stat.S_ISDIR(intake._stat(folder).st_mode))
    found = set()
    with os.scandir(folder) as entries:
        for entry in entries:
            require(entry.name in allowed)
            intake._plain(folder / entry.name)
            found.add(entry.name)
    require(found == allowed)


def _snapshot(folder, sha256):
    require(type(sha256) is str and local.TOKEN.fullmatch(sha256))
    _entries(folder,{DB,'ARCHIVE'})
    require(intake._read(folder/'ARCHIVE',len(MARKER))==MARKER)
    path = folder/DB
    # Even a read-only SQLite open can create WAL sidecars. Reject
    # incompatible read/write versions before SQLite sees the file.
    with path.open('rb') as stream:
        header = stream.read(100)
    require(len(header)==100 and header[:16]==b'SQLite format 3\0' and header[18:20]==b'\1\1')
    require(memory.checksum(path)==sha256)
    return path


@contextmanager
def _archive(folder, expected, sha256):
    # Only finished, quiescent rollback-journal snapshots have this shape.
    # Authenticate the exact supplied bytes before opening them as SQLite.
    path = _snapshot(folder,sha256)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('BEGIN')
        require(db.execute('PRAGMA journal_mode').fetchone()==('delete',))
        pages = db.execute('PRAGMA page_count').fetchone()[0]
        size = db.execute('PRAGMA page_size').fetchone()[0]
        require(path.stat().st_size == pages * size)
        _verify(db,expected)
        yield db
    _snapshot(folder,sha256)


def inspect(archive, *, expected, sha256):
    pins = _pins(expected)
    with _archive(archive,pins,sha256):
        pass
    return dict(status='ok', receipts=pins, sha256=sha256)


def _copy(db, destination, pins, *, archive):
    """Read the already-pinned snapshot, including any visible WAL frames."""
    intake._parents(destination)
    destination.mkdir(mode=0o700)
    pending = destination/PENDING
    # Guard interrupted destinations against recursive capture from the
    # first write. The final DB name continues that protection on rename.
    pending.touch(mode=0o600,exist_ok=False)
    if archive:
        with (destination/'ARCHIVE').open('xb') as out:
            out.write(MARKER)

    def progress(status, remaining, total):
        require(status in (sqlite3.SQLITE_OK,sqlite3.SQLITE_DONE))

    with closing(sqlite3.connect(pending.as_uri()+'?mode=rw',uri=True)) as copy:
        copy.execute('PRAGMA trusted_schema=OFF')
        db.backup(copy,pages=128,progress=progress)
        if archive:
            require(copy.execute('PRAGMA journal_mode=DELETE').fetchone()==('delete',))
        else:
            require(copy.execute('PRAGMA journal_mode=WAL').fetchone()==('wal',))
        _verify(copy,pins)
    _entries(destination,{PENDING,'ARCHIVE'} if archive else {PENDING})
    return memory.checksum(pending)


def _publish(destination):
    # The operator reserves stable ancestors and exclusive use of this
    # new directory. SQLite handles have closed before publication.
    (destination/PENDING).rename(destination/DB)


def backup(home, destination, *, expected):
    pins = _pins(expected)
    with intake._catalog(home) as db:
        _verify(db,pins)
        digest = _copy(db,destination,pins,archive=True)
    _publish(destination)
    return inspect(destination,expected=pins,sha256=digest)


def restore(archive, destination, *, expected, sha256):
    pins = _pins(expected)
    with _archive(archive,pins,sha256) as db:
        _copy(db,destination,pins,archive=False)
    _publish(destination)
    return intake.verify(destination,expected=pins)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('action',choices=['backup','inspect','restore'])
    parser.add_argument('source',type=Path)
    parser.add_argument('destination',type=Path,nargs='?')
    parser.add_argument('--expected',action='append',default=[],metavar='COLLECTION=RECEIPT')
    parser.add_argument('--sha256',action='append',default=[])
    args = parser.parse_args()
    try:
        pins = {}
        for item in args.expected:
            name, sep, pin = item.partition('=')
            require(sep and name not in pins)
            pins[name] = pin
        require((args.destination is None)==(args.action=='inspect'))
        require(len(args.sha256)==int(args.action!='backup'))
        if args.action=='backup':
            result = backup(args.source,args.destination,expected=pins)
        elif args.action=='inspect':
            result = inspect(args.source,expected=pins,sha256=args.sha256[0])
        else:
            result = restore(args.source,args.destination,expected=pins,sha256=args.sha256[0])
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable'))
        return 1
    memory.emit(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
