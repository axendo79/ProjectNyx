"""Local JSON Lines memory client. One trusted agent per disposable synthetic store."""
import argparse
from collections import defaultdict, deque
from contextlib import ExitStack, closing, contextmanager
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

from nyx import discovery, discovery_index, events, hashing, projection
from nyx import storage, strict_payload, writer
from scripts import verify_store

FORMAT = 'nyx-agent-fixture/1'
DB = 'agent.sqlite'
META = 'identity.json'
ORDINARY = (events.ENTITY_MENTION_RECORDED, events.OBSERVATION_RECORDED,
            events.CORRECTION_APPENDED, events.CANDIDATE_REPLACED, events.CANDIDATE_EXPIRED)


class Unavailable(ValueError):
    """There is no verified answer to this request."""


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def parse(text):
    strict_payload.check_keys(text)
    value = json.loads(text)
    encode(value).encode('utf-8')
    if not isinstance(value, dict):
        raise ValueError('object required')
    return value


def label(value):
    if not isinstance(value, str) or not value:
        raise ValueError('expected nonempty text')
    value.encode('utf-8')
    return value


def attribution_label(value):
    if not label(value).strip():
        raise ValueError('blank attribution')
    return value


def identifiers(values):
    if not isinstance(values, list):
        raise ValueError('expected a list of IDs')
    ids = [label(value) for value in values]
    if len(set(ids)) != len(ids):
        raise ValueError('repeated ID')
    return ids


def checksum(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def identity(agent, projector_version):
    if projector_version not in ('3', '4'):
        raise ValueError('select projector 3 or 4')
    return dict(format=FORMAT, agent=attribution_label(agent), projector_version=projector_version)


def layout(root, owner, *, archive=False):
    allowed = {META, DB, 'sha256'} if archive else {META, DB, *(DB + s for s in
                                                           ('-wal', '-shm', '-journal', '.lock'))}
    if (root.is_symlink() or not root.is_dir()
            or any(p.name not in allowed or p.is_symlink() or not p.is_file() or p.stat().st_nlink != 1
                   for p in root.iterdir())
            or not (root / DB).is_file() or not (root / META).is_file()
            or (root / META).read_bytes() != encode(owner).encode()):
        raise Unavailable('expected a dedicated directory for this agent and projector')
    return root / DB


def attribution(conn, owner):
    """Reject other clients' stores before any reconciliation, including after a manifest mixup."""
    if conn.execute('SELECT version FROM schema_meta').fetchone() != (6,):
        raise Unavailable('schema 6 required')
    profile = {'3': '0', '4': '1'}[owner['projector_version']]
    result = {}
    for pos, eid, schema, kind, source, digest, recorded in conn.execute(
            'SELECT rowid,event_id,schema_version,event_type,source,event_hash,recorded_at '
            'FROM events ORDER BY rowid'):
        meta = parse(source)
        config = meta.get('config')
        if (schema != profile or kind not in ORDINARY or meta.get('actor_id') != owner['agent']
                or not isinstance(config, dict) or set(config) != {'session', 'reference'}):
            raise Unavailable('unexpected event profile or source')
        result[eid] = dict(position=pos, session=attribution_label(config['session']), source=attribution_label(config['reference']),
                           event_id=eid, event_hash=digest, recorded_at=recorded)
    return result


@contextmanager
def checked(path, owner):
    # verify_connection begins its own snapshot. Keep precisely that snapshot
    # until the response is built, then close even when validation failed.
    with closing(storage.open_readonly(path)) as conn:
        report = verify_store.Report(DB, owner['projector_version'])
        report.require_discovery = True
        try:
            verify_store.verify_connection(conn, owner['projector_version'], report)
            conn.row_factory = None
            if not conn.in_transaction or not report.result()['ok']:
                raise Unavailable('independent verification failed')
            sources = attribution(conn, owner)
        except (sqlite3.Error, TypeError, LookupError, AttributeError, ValueError, RuntimeError) as exc:
            raise Unavailable('store, history or published index could not be verified') from exc
        yield conn, report.result(), sources


def administer(root, owner, command, destination=None):
    projector_version = owner['projector_version']
    if command == 'init':
        root.mkdir()
        with closing(storage.init_db(root / DB, create=True, indexed_projectors={projector_version})) as db:
            discovery_index.reconcile(db, as_of=writer.clock_now())
        (root / META).write_bytes(encode(owner).encode())
    restoring = command == 'restore'
    path = layout(root, owner, archive=restoring)
    if command in ('restore', 'backup'):
        if destination.exists() or destination.is_symlink() or destination.resolve().is_relative_to(root.resolve()):
            raise ValueError('choose a fresh sibling directory')
        with TemporaryDirectory(prefix='nyx-agent-') as tmp:
            copy = Path(tmp) / DB
            if restoring:
                shutil.copyfile(path, copy)
                if checksum(copy) != (root / 'sha256').read_text(encoding='ascii'):
                    raise Unavailable('checksum mismatch')
            else:
                with closing(storage.open_readonly(path)) as src, closing(sqlite3.connect(copy)) as out:
                    src.backup(out)
            with checked(copy, owner) as (src, report, _):
                destination.mkdir()
                target = destination / DB
                with closing(sqlite3.connect(target)) as out:
                    src.backup(out)
            if restoring:
                with checked(target, owner) as (_, restored, _):
                    if restored != report:
                        raise Unavailable('restored verification differs')
            else:
                (destination / 'sha256').write_text(checksum(target), encoding='ascii')
            (destination / META).write_bytes(encode(owner).encode())
            return dict(status='ok', sha256=checksum(target), audit=report)
    if command == 'recover':
        with closing(storage.init_db(path, indexed_projectors={projector_version})) as db:
            sources = attribution(db, owner)
            cutoff = next(reversed(sources.values()))['recorded_at'] if sources else writer.clock_now()
            discovery_index.reconcile(db, as_of=cutoff)
    elif command not in ('init', 'verify'):
        raise ValueError('unknown command')
    with checked(path, owner) as (_, report, _):
        return dict(status='ok', audit=report)


def prepare(owner, session, *, event_id, event_type, occurred_at, entity_refs, payload, reference):
    if event_type not in ORDINARY:
        raise ValueError('ordinary mentions, observations and forward transitions only')
    source = dict(actor_id=owner['agent'], config=dict(session=attribution_label(session), reference=attribution_label(reference)))
    args = dict(event_id=label(event_id), event_type=event_type, occurred_at=occurred_at,
                entity_refs=identifiers(entity_refs), source=source, source_class='direct_observation',
                origin_type='observed', payload=payload)
    if owner['projector_version'] == '4':
        pair = writer.prepare_strict_event(projector_version='4', **args)
    else:
        if not isinstance(payload, dict):
            raise ValueError('projector 3 expects a payload object')
        pair = writer.prepare_event(**args)
    # Require a finite, UTF-8 JSON response domain even for raw strict text.
    # This test never changes the bytes submitted to Nyx.
    encode(writer.validate_request(pair)).encode('utf-8')
    return pair


def pack(rows, *, max_bytes, max_items):
    """Only the evidence string is budgeted. Stop at the first whole row that cannot fit."""
    if any(type(n) is not int or n < 0 for n in (max_items, max_bytes)):
        raise ValueError('nonnegative integer limits required')
    lines, used = [], 0
    for row in rows:
        if len(lines) == max_items or used == max_bytes:
            break
        line = encode(row) + '\n'
        size = len(line.encode('utf-8'))
        if used + size > max_bytes:
            break
        used += size
        lines.append(line)
    return dict(context=''.join(lines), utf8_bytes=used, returned=len(lines),
                omitted=len(rows) - len(lines), truncated=len(lines) < len(rows))


def pages(db, operation, **args):
    cursor = None
    while True:
        page = operation(db, cursor=cursor, **args)
        if page['status'] != 'ok':
            raise Unavailable(page.get('reason', page['status']))
        yield from page['items']
        if page['end']:
            return
        cursor = page['next_cursor']


class View:
    """One verified request. Reuse details only inside this transaction and cutoff."""

    def __init__(self, db, report, sources, projector_version, as_of=None):
        self.db, self.sources = db, sources
        self.projector_version = projector_version
        self.snapshot = None
        self._endings = None
        self._mentions = None
        self._batching = False
        self._trace_snapshot = None
        self.details = {}
        self.named = {}
        self.matches = {}
        published, _, _ = discovery_index.anchor(db, projector_version=projector_version)
        position = published
        if as_of is not None:
            label(as_of)
            if projector_version == '4':
                self.snapshot = storage._strict_snapshot(db, as_of=as_of, projector_version='4')
            else:
                self.snapshot = projection.project_snapshot(storage.read_all_events(db), as_of, '3')
            position = self.snapshot.log_position
        self.position = position
        self.stale = self.snapshot is None and position != len(sources)
        self.metadata = dict(source='published' if self.snapshot is None else 'replay', as_of=as_of,
                             position=position, tip=len(sources), stale=self.stale,
                             published=published,
                             prefix_hash=list(sources.values())[position - 1]['event_hash'] if position else None,
                             unchecked=report['unchecked'])

    def batch(self, queries):
        # A single search should never retain unrelated historical text.
        self._batching = len(queries) > 1
        try:
            return [self.recall(**query) for query in queries]
        finally:
            self._mentions = None
            self._batching = False

    def lookup(self, text, mode, property_id, subject_id):
        if self.snapshot is not None:
            if subject_id is not None and self.snapshot.record('entities', subject_id) is None:
                raise Unavailable('unknown_scope')
            # A historical batch can change selectors but never its replay.
            # Publish only a complete ordering, even for the empty prefix.
            mentions = self._mentions
            if mentions is None:
                mentions = sorted(self.snapshot.records('mentions').values(),
                                  key=lambda r: (r['text'], r['mention_id']))
                if self._batching:
                    self._mentions = mentions
            for mention in mentions:
                if subject_id is not None and mention['subject_id'] != subject_id:
                    continue
                if (mention['text'] == text if mode == 'exact' else mention['text'].startswith(text)):
                    header = self.snapshot.current_header(mention['subject_id'], property_id)
                    # Each lookup previously returned fresh mention dictionaries.
                    yield (mention.copy() if self._batching else mention), header
            return
        selected = dict(projector_version=self.projector_version)
        for mention in pages(self.db, discovery.find_mention, text=text, mode=mode,
                             subject_id=subject_id, **selected):
            matches = list(pages(self.db, discovery.list_beliefs, subject_id=mention['subject_id'],
                                 property_id=property_id, **selected))
            if not matches:
                yield mention, None
            for match in matches:
                yield mention, match

    def _replay_relations(self):
        # The immutable replay and its verified input belong to just this view.
        # Assign only after a complete walk, including when no claims ended.
        if self._endings is None:
            self._endings = self.snapshot.relations()
        return self._endings

    def candidates(self, match):
        bid = match['belief_id']
        if bid not in self.details:
            if self.snapshot is not None:
                detail = self.snapshot._candidate_sets(bid, self._replay_relations)
            else:
                detail = discovery.read_details(self.db, handle=match['handle'],
                                                projector_version=self.projector_version)
                if detail['status'] != 'ok' or detail['prefix']['log_position'] != self.position:
                    raise Unavailable('publication changed')
            self.details[bid] = detail
        return self.details[bid]

    def candidate(self, candidate_id):
        label(candidate_id)
        if candidate_id not in self.named:
            if self._trace_snapshot is not None:
                entry = storage._candidate_details(self.db, self._trace_snapshot, candidate_id,
                                                   self.projector_version)
            elif self.snapshot is None:
                entry = storage.read_claim_candidate_details(self.db, candidate_id, self.projector_version)
            else:
                record = self.snapshot.record('claim_candidates', candidate_id)
                entry = None
                if record is not None:
                    ending = self._replay_relations().get(candidate_id)
                    entry = dict(candidate=record, ending_relation=None if ending is None else ending.copy())
            self.named[candidate_id] = entry
        entry = self.named[candidate_id]
        if entry is None:
            raise Unavailable('candidate missing from the selected prefix')
        return entry

    def recall(self, *, text, mode, property_id, max_bytes, max_items, scope, subject_id=None,
               order='index', prefer=None):
        label(text)
        label(property_id)
        if subject_id is not None:
            label(subject_id)
        if mode not in ('exact', 'prefix') or scope not in ('live', 'history'):
            raise ValueError('invalid matching mode or scope')
        priority = set(identifiers([] if prefer is None else prefer))
        if order not in ('index', 'recent', 'preferred') or (priority and order != 'preferred'):
            raise ValueError('invalid display ordering')
        rows, mentions, seen = [], set(), set()
        live = retained = 0
        key = text, mode, property_id, subject_id
        if key not in self.matches:
            self.matches[key] = list(self.lookup(*key))
        for mention, match in self.matches[key]:
            mentions.add(mention['mention_id'])
            if match is None or match['belief_id'] in seen:
                continue
            seen.add(match['belief_id'])
            detail = self.candidates(match)
            live += len(detail['live'])
            retained += len(detail['retained'])
            entries = [(c, None) for c in detail['live']]
            if scope == 'history':
                entries += [(e['candidate'], e['ending_relation']) for e in detail['retained']]
            for candidate, ending in sorted(entries, key=lambda e: e[0]['claim_candidate_id']):
                support = [self.sources[eid] for eid in candidate['supporting_events']]
                rows.append(dict(candidate_id=candidate['claim_candidate_id'], belief_id=match['belief_id'],
                                 subject_id=candidate['subject_id'], mention_id=candidate['mention_id'],
                                 text=mention['text'], property_id=property_id, value=candidate['value'],
                                 verification=candidate['verification_state'], support=support,
                                 live_status=candidate['live_status'], ending=ending))
        if order == 'recent':
            rows.sort(key=lambda row: -max(item['position'] for item in row['support']))
        elif order == 'preferred':
            rows.sort(key=lambda row: row['candidate_id'] not in priority)
        result = pack(rows, max_bytes=max_bytes, max_items=max_items)
        return dict(**result, mentions=len(mentions), beliefs=len(seen), live=live, retained=retained,
                    scope=scope, order=order, complete=not (self.stale or result['truncated']))

    def _trace_candidate(self, node):
        try:
            return self.candidate(node)
        except Unavailable:
            return None

    def trace(self, *, dependencies, signals=None, include_sources=False):
        """Caller-owned hypotheses. Edges point from a dependent to its possible support."""
        if type(include_sources) is not bool:
            raise ValueError('expected boolean include_sources')
        if not isinstance(dependencies, dict) or (signals is not None and not isinstance(signals, dict)):
            raise ValueError('trace expects mappings')
        signals = {} if signals is None else signals
        if any(v not in ('weakened', 'withdrawn') for v in signals.values()):
            raise ValueError('unknown external signal')
        reverse = defaultdict(list)
        for claim, supports in dependencies.items():
            for source in identifiers(supports):
                reverse[source].append(claim)
        nodes = sorted(set(dependencies) | set(reverse) | set(signals))
        missing, paths, evidence = [], {}, {}
        # Reuse only the root inventory and validated nodes of this pinned
        # publication. Each ID still checks membership and its ending relation.
        with ExitStack() as scope:
            for node in nodes:
                if (self._trace_snapshot is None and self.snapshot is None and node not in self.named
                        and self.projector_version in ('3', '4') and self.db.in_transaction):
                    label(node)
                    scope.callback(setattr, self, '_trace_snapshot', None)
                    self._trace_snapshot = storage._read_snapshot(self.db, self.projector_version, scope=scope)
                item = self._trace_candidate(node)
                if item is None:
                    missing.append(node)
                    continue
                evidence[node] = item
                if node in signals or item['ending_relation']:
                    paths[node] = [node]
        queue = deque(paths)
        while queue:
            node = queue.popleft()
            for claim in sorted(reverse[node]):
                if claim in evidence and claim not in paths:
                    paths[claim] = paths[node] + [claim]
                    queue.append(claim)
        result = dict(review_paths=paths, supplied_signals=signals, evidence=evidence,
                      missing=missing, complete=not (self.stale or missing),
                      interpretation='Possible loss of support. Falsity is undetermined.')
        if include_sources:
            result['sources'] = self._trace_sources(evidence)
        return result

    def _trace_sources(self, evidence):
        # Attribution covers the whole audited log, including unpublished
        # and later events. Expose only direct references in this view.
        sources = {}

        def include(eid):
            record = self.sources.get(eid)
            if (record is None or record['event_id'] != eid
                    or not 1 <= record['position'] <= self.position):
                raise Unavailable('trace source outside selected prefix')
            sources[eid] = record
            return record['position']

        for node, item in evidence.items():
            for eid in item['candidate']['supporting_events']:
                include(eid)
            ending = item['ending_relation']
            if ending is not None:
                if (ending['target_candidate_id'] != node
                        or include(ending['event_id']) != ending['log_position']):
                    raise Unavailable('trace ending does not match attribution')
        return sources


class Service:
    """Request-local readers and an optional sole writer for one process lifetime."""

    def __init__(self, root, owner, session, *, writable=False):
        self.root, self.owner, self.session = root, owner, attribution_label(session)
        self.writable = writable
        self.db = None

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None

    def submit(self, fields):
        if not self.writable:
            raise ValueError('reader cannot submit')
        pair = prepare(self.owner, self.session, **fields)
        projector_version = self.owner['projector_version']
        path = layout(self.root, self.owner)
        if self.db is None:
            self.db = storage.init_db(path, indexed_projectors={projector_version})
        db = self.db
        if not db.reconciled:
            attribution(db, self.owner)
        if projector_version == '4':
            retry = storage.retrieve_submission(db, pair, projector_version='4') is not None
        else:
            request = pair[0]
            key = hashing.idempotency_key(self.owner['agent'], request.occurred_at,
                                          writer.validate_request(pair))
            retry = db.execute('SELECT 1 FROM events WHERE event_id=? OR idempotency_key=?',
                               (request.event_id, key)).fetchone() is not None
        # append_submission checks every semantic field. Never reconcile or
        # advance pending publication for a matching ID or key, even on restart.
        if not retry and not db.reconciled:
            with checked(path, self.owner) as (_, _, sources):
                cutoff = next(reversed(sources.values()))['recorded_at'] if sources else writer.clock_now()
            discovery_index.reconcile(db, as_of=cutoff)
        envelope, payload = storage.append_submission(db, pair, projector_version)
        if not retry:
            try:
                storage.materialize_pending(db, envelope.recorded_at, projector_version)
            except Exception:
                self.close()
                raise
        return dict(committed=asdict(envelope), payload=asdict(payload), retry=retry,
                    publication=storage.read_projection_status(db, projector_version))

    def read(self, op, *, as_of=None, **fields):
        path = layout(self.root, self.owner)
        with checked(path, self.owner) as (db, report, sources):
            view = View(db, report, sources, self.owner['projector_version'], as_of)
            if op == 'recall':
                result = view.recall(**fields)
            elif op == 'batch' and set(fields) == {'queries'}:
                queries = fields['queries']
                if not isinstance(queries, list) or not queries:
                    raise ValueError('nonempty queries list required')
                items = view.batch(queries)
                result = dict(items=items, complete=all(item['complete'] for item in items))
            elif op == 'candidate':
                result = dict(detail=view.candidate(**fields), complete=not view.stale)
            elif op == 'event' and set(fields) == {'event_id'}:
                eid = label(fields['event_id'])
                if eid not in sources or sources[eid]['position'] > view.position:
                    raise Unavailable('event missing from the selected prefix')
                if self.owner['projector_version'] == '4':
                    raw = storage.read_raw_events(db, projector_version='4')
                    envelope, payload = raw[sources[eid]['position'] - 1]
                else:
                    key, = db.execute('SELECT idempotency_key FROM events WHERE event_id=?', (eid,)).fetchone()
                    envelope, payload = storage.find_recorded_event(db, key)
                result = dict(envelope=asdict(envelope), payload=asdict(payload), complete=not view.stale)
            elif op == 'trace':
                result = view.trace(**fields)
            elif op == 'sessions' and not fields:
                by_session = defaultdict(list)
                for source in sources.values():
                    if source['position'] <= view.position:
                        by_session[source['session']].append(source['event_id'])
                result = dict(sessions=by_session, complete=not view.stale)
            else:
                raise ValueError('unknown request or unexpected fields')
            return dict(**view.metadata, **result)

    def handle(self, text):
        request = parse(text)
        op = request.pop('op')
        result = self.submit(request) if op == 'submit' else self.read(op, **request)
        return dict(status='ok', **self.owner, session=self.session, **result)


def failure(error):
    return dict(status='unavailable' if isinstance(error, (Unavailable, sqlite3.Error, OSError))
                else 'error', complete=False, error=type(error).__name__, message=str(error))


def emit(value):
    # Keep stdout machine-readable even on narrow terminal encodings.
    print(json.dumps(value, allow_nan=False, separators=(',', ':')), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--store', type=Path, required=True)
    parser.add_argument('--agent', required=True)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('init', 'verify', 'recover'):
        commands.add_parser(command)
    for command in ('backup', 'restore'):
        commands.add_parser(command).add_argument('destination', type=Path)
    serve = commands.add_parser('serve', allow_abbrev=False)
    serve.add_argument('--session', required=True)
    serve.add_argument('--write', action='store_true')
    args = parser.parse_args()
    try:
        owner = identity(args.agent, args.projector_version)
        if args.command != 'serve':
            emit(administer(args.store, owner, args.command, getattr(args, 'destination', None)))
            return 0
        with closing(Service(args.store, owner, args.session, writable=args.write)) as client:
            for line in sys.stdin.buffer:
                try:
                    emit(client.handle(line.decode('utf-8')))
                except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, RuntimeError, ArithmeticError) as exc:
                    emit(failure(exc))
        return 0
    except (ValueError, TypeError, KeyError, OSError, sqlite3.Error, RuntimeError, ArithmeticError) as exc:
        emit(failure(exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
