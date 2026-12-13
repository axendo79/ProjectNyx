"""Offline export, inspection and fresh-home restore of one synthetic agent."""
import argparse
from contextlib import closing
import hashlib
import hmac
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import discovery_index, storage
from scripts import agent_memory as memory, local_memory as local

FORMAT = 'nyx-local-export/1'


def receipt(owner, profile, size, checksum):
    """The caller must keep this record independently of the archive."""
    local.require(profile in local.PROFILES and type(size) is int and size > 0)
    local.require(memory.identity(local.name(owner['agent']), owner['projector_version']) == owner)
    fields = dict(format=FORMAT, agent=owner['agent'], projector_version=owner['projector_version'],
                  profile=profile, db_bytes=size, database_sha256=checksum)
    return dict(**fields, pin=hashlib.sha256(memory.encode(fields).encode()).hexdigest())


def stage(source, owner, profile, size, pin, work):
    """Bind a private copy before any SQLite open. Never reopen the source DB as SQLite."""
    local.require(isinstance(pin, str) and local.TOKEN.fullmatch(pin))
    local.require(type(size) is int and size > 0)
    path = local.directory(source, owner, archive=True)
    local.require(path.stat().st_size == size)
    folder = work / 'archive'
    folder.mkdir(mode=0o700)
    target = folder / memory.DB
    with path.open('rb') as src, target.open('xb') as out:
        remaining = size
        while remaining:
            chunk = src.read(min(remaining, 1024 * 1024))
            local.require(chunk)
            out.write(chunk)
            remaining -= len(chunk)
        local.require(not src.read(1))
    actual = memory.checksum(target)
    local.require((source / 'sha256').read_bytes() == actual.encode())
    expected = receipt(owner, profile, size, actual)
    local.require(hmac.compare_digest(pin, expected['pin']))
    (folder / memory.META).write_bytes(memory.encode(owner).encode())
    (folder / 'sha256').write_bytes(actual.encode())
    return folder


def proof(folder, owner, work):
    """Use an isolated image for the independent audit and exact applied-prefix replay."""
    projector_version = owner['projector_version']
    path = work / 'trial.sqlite'
    shutil.copyfile(folder / memory.DB, path)
    local.require(memory.checksum(path) == (folder / 'sha256').read_text(encoding='ascii'))
    with memory.checked(path, owner) as (db, report, sources):
        position, eid, digest = discovery_index.anchor(db, projector_version=projector_version)
        tip = len(sources)
        last = next(reversed(sources.values())) if sources else {}
    with closing(storage.open_readonly(path)) as db:
        log = (storage.read_raw_events(db, projector_version='4') if projector_version == '4'
               else storage.read_all_events(db))
        # Reuse the existing O3 restore proof. It slices by applied position,
        # even if the pending suffix shares the publication's timestamp.
        discovery_index.check_report_restore(db, log)
    return dict(audit=report, tip=tip, tip_hash=last.get('event_hash'),
                published=position, published_event=eid, published_hash=digest,
                stale=position != tip)


def export(home, agent, destination):
    local.location(destination, fresh=True)
    with local.exclusive(home) as config:
        owner = memory.identity(agent, config['agents'][agent]['projector_version'])
        source = local.store(home, agent)
        local.directory(source, owner)
        saved = memory.administer(source, owner, 'backup', destination)
        size = (destination / memory.DB).stat().st_size
        record = receipt(owner, config['profile'], size, saved['sha256'])
        with TemporaryDirectory(prefix='nyx-export-') as tmp:
            work = Path(tmp)
            folder = stage(destination, owner, config['profile'], size, record['pin'], work)
            summary = proof(folder, owner, work)
            local.require(summary['audit'] == saved['audit'])
    return dict(status='ok', receipt=record, **summary)


def inspect(archive, *, agent, projector_version, profile, db_bytes, pin, destination=None):
    local.location(archive)
    owner = memory.identity(local.name(agent), projector_version)
    if destination is not None:
        local.location(destination, fresh=True)
        local.require(not destination.resolve().is_relative_to(archive.resolve()))
    with TemporaryDirectory(prefix='nyx-import-') as tmp:
        work = Path(tmp)
        frozen = stage(archive, owner, profile, db_bytes, pin, work)
        summary = proof(frozen, owner, work)
        if destination is not None:
            # The old home, its key files and the external archive are no
            # longer consulted. initialize reissues keys and checks the restore.
            config = local.initialize(destination, {agent: projector_version}, profile, archive=frozen)
            local.validate_keys(destination, config)
    return dict(status='ok', restored=destination is not None, **summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='action', required=True)
    for command in ('export', 'inspect', 'restore'):
        sub = commands.add_parser(command, allow_abbrev=False)
        sub.add_argument('--agent', required=True)
        sub.add_argument('--archive', required=True, type=Path)
        if command == 'export':
            sub.add_argument('--home', required=True, type=Path)
        else:
            sub.add_argument('--projector-version', required=True, choices=['3', '4'])
            sub.add_argument('--profile', required=True, choices=local.PROFILES)
            sub.add_argument('--db-bytes', required=True, type=int)
            sub.add_argument('--pin', required=True)
        if command == 'restore':
            sub.add_argument('--destination', required=True, type=Path)
    args = vars(parser.parse_args())
    try:
        if args.pop('action') == 'export':
            answer = export(args['home'], args['agent'], args['archive'])
        else:
            answer = inspect(**args)
        memory.emit(answer)
        return 0
    except local.POSSIBLE:
        memory.emit(local.failure('unavailable'))
        return 1


if __name__ == '__main__':
    sys.exit(main())
