"""Experimental CLI restricted to disposable public fixtures. No private stores."""
import argparse
from contextlib import closing
from dataclasses import asdict
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]

from nyx import discovery, discovery_index, events, hashing, projection, storage, strict_payload, writer
from scripts.verify_store import verify_discovery


TAG = 'nyx-synthetic-memory/1 projector=3\n'


def mark(directory):
    (directory / '.nyx-lab').write_bytes(TAG.encode('ascii'))


def require_lab(directory, *, archive=False):
    files = {'.nyx-lab', 'memory.sqlite', 'memory.sqlite-wal', 'memory.sqlite-shm',
             'memory.sqlite-journal', 'memory.sqlite.lock'}
    if archive:
        files = {'.nyx-lab', 'backup.sqlite', 'backup.sha256'}
    required = 'backup.sqlite' if archive else 'memory.sqlite'
    if (directory.is_symlink() or any(p.name not in files or p.is_symlink() or not p.is_file()
                                      or p.stat().st_nlink != 1 for p in directory.iterdir())
            or not (directory / '.nyx-lab').is_file()
            or (directory / '.nyx-lab').read_bytes() != TAG.encode('ascii')
            or not (directory / required).is_file()):
        raise ValueError('expected a dedicated synthetic lab created with init or restore')


def audited(path, projector_version):
    report = verify_discovery(path, projector_version=projector_version)
    if not report['ok']:
        raise ValueError(report['failures'])
    return report


def checksum(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def copy_lab(source, destination, projector_version, *, restoring):
    """Quiescent lab only. Keep the original archive closed even in WAL mode."""
    if destination.is_symlink():
        raise FileExistsError(destination)
    destination = destination.resolve()
    if destination.is_relative_to(source.parent.resolve()):
        raise ValueError('choose a fresh destination outside the source directory')
    if destination.exists():
        raise FileExistsError(destination)
    with TemporaryDirectory(prefix='nyx-check-') as directory:
        image = Path(directory) / 'checked.sqlite'
        if restoring:
            shutil.copyfile(source, image)
            if checksum(image) != source.with_suffix('.sha256').read_text(encoding='ascii'):
                raise ValueError('backup checksum mismatch')
        else:
            with closing(storage.open_readonly(source)) as db, closing(sqlite3.connect(image)) as copy:
                db.backup(copy)
        audited(image, projector_version)
        destination.mkdir()
        target = destination / ('memory.sqlite' if restoring else 'backup.sqlite')
        # Capture the verified database with SQLite rather than copying open files.
        with closing(storage.open_readonly(image)) as db, closing(sqlite3.connect(target)) as copy:
            db.backup(copy)
        if restoring:
            audited(target, projector_version)
        else:
            target.with_suffix('.sha256').write_text(checksum(target), encoding='ascii')
        mark(destination)
    return {'directory': str(destination), 'projector_version': projector_version, 'sha256': checksum(target)}


def request(catalog, event_id):
    raw = catalog.read_text(encoding='utf-8')
    strict_payload.check_keys(raw)
    entry = json.loads(raw)[event_id]
    if not isinstance(entry, dict) or not isinstance(entry['source'], dict):
        raise ValueError('expected an event object with a source')
    if entry['event_type'] not in (events.ENTITY_MENTION_RECORDED, events.OBSERVATION_RECORDED,
                                    events.CORRECTION_APPENDED, events.CANDIDATE_REPLACED,
                                    events.CANDIDATE_EXPIRED):
        raise ValueError('lab supports only ordinary mentions, observations and transitions')
    if not isinstance(entry['payload'], dict) or not isinstance(entry['source'].get('config'), dict):
        raise ValueError('expected payload and source.config objects')
    if 'report_vocabulary' in entry['source']['config']:
        raise ValueError('use the dedicated trusted report deployment')
    return writer.prepare_event(event_id=event_id, **entry)


def run(args):
    projector_version = args.projector_version
    cmd = args.command
    path = args.lab / 'memory.sqlite'
    if cmd == 'init':
        args.lab.mkdir()
        with closing(storage.init_db(path, create=True, indexed_projectors={projector_version})) as db:
            discovery_index.reconcile(db, as_of=writer.clock_now())
        report = audited(path, projector_version)
        mark(args.lab)
        return report
    if cmd == 'restore':
        require_lab(args.lab, archive=True)
        return copy_lab(args.lab / 'backup.sqlite', args.destination, projector_version, restoring=True)
    require_lab(args.lab)
    if cmd == 'backup':
        return copy_lab(path, args.destination, projector_version, restoring=False)
    if cmd == 'verify':
        return verify_discovery(path, projector_version=projector_version)

    if cmd in ('submit', 'recover'):
        with closing(storage.init_db(path, indexed_projectors={projector_version})) as db:
            log = storage.read_all_events(db)
            cutoff = log[-1][0].recorded_at if log else writer.clock_now()
            if cmd == 'submit':
                pair = request(args.catalog, args.event_id)
                data = writer.validate_request(pair)
                key = hashing.idempotency_key(json.loads(pair[0].source)['actor_id'],
                                              pair[0].occurred_at, data)
                # Detect possible retries before restart reconciliation. The
                # writer alone decides exact equality and rejects collisions.
                retained = any(env.event_id == args.event_id or env.idempotency_key == key
                               for env, _ in log)
                if not retained:
                    audited(path, projector_version)
                    discovery_index.reconcile(db, as_of=cutoff)
                envelope, payload = storage.append_submission(db, pair, projector_version)
                if not retained:
                    storage.materialize_pending(db, envelope.recorded_at, projector_version)
                return {'committed': asdict(envelope), 'payload': asdict(payload),
                        'status': storage.read_projection_status(db, projector_version)}
            discovery_index.reconcile(db, as_of=cutoff)
        return audited(path, projector_version)

    with closing(storage.open_readonly(path)) as db:
        db.execute('BEGIN')
        if cmd == 'find':
            return discovery.find_mention(db, text=args.text, mode=args.mode, projector_version=projector_version,
                                          page_size=args.limit, cursor=args.cursor)
        if cmd == 'belief':
            if args.as_of is not None:
                snapshot = projection.project_snapshot(storage.read_all_events(db), args.as_of, projector_version)
                return dict(source='replay', as_of=args.as_of, position=snapshot.log_position,
                            belief=snapshot.belief(args.id), candidates=snapshot.candidate_sets(args.id))
            return dict(source='published', **storage.read_belief_status(db, args.id, projector_version),
                        candidates=storage.read_candidate_sets(db, args.id, projector_version))
        return discovery.list_beliefs(db, projector_version=projector_version, subject_id=args.subject,
                                      page_size=args.limit, cursor=args.cursor)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--lab', type=Path, required=True, help='dedicated synthetic directory')
    parser.add_argument('--projector-version', choices=['3'], required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    for cmd in ('init', 'recover', 'verify'):
        commands.add_parser(cmd)
    submit = commands.add_parser('submit')
    submit.add_argument('event_id')
    submit.add_argument('--catalog', type=Path, default=ROOT / 'examples/memory.json')
    find = commands.add_parser('find')
    find.add_argument('text')
    find.add_argument('--mode', choices=['exact', 'prefix'], required=True)
    listing = commands.add_parser('list')
    listing.add_argument('subject')
    for action in (find, listing):
        action.add_argument('--limit', type=int, default=100)
        action.add_argument('--cursor')
    belief = commands.add_parser('belief')
    belief.add_argument('id')
    belief.add_argument('--as-of')
    for cmd in ('backup', 'restore'):
        commands.add_parser(cmd).add_argument('destination', type=Path)
    args = parser.parse_args(argv)
    try:
        result = run(args)
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, OverflowError, RuntimeError) as exc:
        print(json.dumps({'error': type(exc).__name__, 'message': str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    if args.command in ('find', 'list'):
        return int(result['status'] != 'ok')
    return int(result.get('ok') is False)


if __name__ == '__main__':
    sys.exit(main())
