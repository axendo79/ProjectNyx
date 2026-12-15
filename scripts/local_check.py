"""Offline host checks, read-only service health and optional disposable smoke test."""
import argparse
from contextlib import closing
from dataclasses import fields
import hashlib
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import discovery_index, events, hashing, integrity, storage, writer
from scripts import agent_memory as memory, local_memory as local, local_transport as wire


def runtime():
    with closing(sqlite3.connect(':memory:')) as db:
        try:
            db.execute('CREATE VIRTUAL TABLE test USING fts5(text)')
            fts = True
        except sqlite3.Error:
            fts = False
    return dict(python=sys.version.split()[0], platform=sys.platform, sqlite=sqlite3.sqlite_version,
                python_supported=sys.version_info >= (3, 14), comparison_fts5=fts)


def deployment(home):
    """One verified read transaction per agent. No event text, key or exception details."""
    try:
        config = local.load(home)
    except local.POSSIBLE:
        return dict(status='unavailable', issue='layout_or_configuration')
    try:
        local.validate_keys(home, config)
    except local.POSSIBLE:
        return dict(status='unavailable', issue='key_inventory')
    stats = {}
    for name, spec in config['agents'].items():
        projector_version = spec['projector_version']
        owner = memory.identity(name, projector_version)
        try:
            db = local.directory(local.store(home, name), owner)
            with memory.checked(db, owner) as (conn, report, sources):
                applied, _, _ = discovery_index.anchor(conn, projector_version=projector_version)
                stats[name] = dict(status='ok' if applied == len(sources) else 'pending',
                                   projector_version=projector_version, published=applied,
                                   events=len(sources), unchecked=len(report['unchecked']))
        except local.POSSIBLE:
            stats[name] = dict(status='unavailable', projector_version=projector_version)
    states = {item['status'] for item in stats.values()}
    worst = next(label for label in ('unavailable', 'pending', 'ok') if label in states)
    return dict(status=worst, profile=config['profile'], agents=stats)


def retained(db, pair, owner, sources, applied):
    """Compare only the retained semantics. Never assign positions or reconcile."""
    requested = pair[0]
    if owner['projector_version'] == '4':
        try:
            found = storage.retrieve_submission(db, pair, projector_version='4')
        except integrity.IntegrityError:
            return dict(state='unmatched')
    else:
        key = hashing.idempotency_key(owner['agent'], requested.occurred_at, writer.validate_request(pair))
        found = storage.find_recorded_event(db, key)
    if found is None:
        return dict(state='unmatched' if requested.event_id in sources else 'absent_at_tip')
    if writer.semantic_contents(*found) != writer.semantic_contents(*pair):
        return dict(state='unmatched')
    position = sources[found[0].event_id]['position']
    return dict(state='published' if position <= applied else 'pending',
                position=position, event_hash=found[0].event_hash)


def _request_pairs(raw, owner, limits):
    local.require(isinstance(raw, bytes) and len(raw) <= wire.INPUT)
    envelope = memory.parse(raw.decode('utf-8'))
    local.exact(envelope, 'agent', 'session', 'request')
    if envelope['agent'] != owner['agent']:
        return None
    session, request = local.name(envelope['session']), envelope['request']
    local.require(isinstance(request, dict))
    if request.get('op') == 'submit_many':
        local.exact(request, 'op', 'entries')
        entries = request['entries']
    else:
        entries = [request]
    local.require(isinstance(entries, list) and 1 <= len(entries) <= limits['batch'])
    pairs = []
    for entry in entries:
        local.require(isinstance(entry, dict) and entry.get('op') == 'submit')
        pairs.append(memory.prepare(owner, session, **{k: v for k, v in entry.items() if k != 'op'}))
    return pairs


def receipts(home, token, raw):
    """Inspect one saved wire frame on a single verified snapshot using the writer's capability."""
    config = local.load(home)
    agent, role = local.Supervisor(home, config).authorize(token)
    if role != 'write':
        return dict(status='denied')
    local.validate_keys(home, config)
    limits = local.PROFILES[config['profile']]
    owner = memory.identity(agent, config['agents'][agent]['projector_version'])
    pairs = _request_pairs(raw, owner, limits)
    if pairs is None:
        return dict(status='denied')
    db = local.directory(local.store(home, agent), owner)
    with memory.checked(db, owner) as (conn, report, sources):
        applied, _, _ = discovery_index.anchor(conn, projector_version=owner['projector_version'])
        entries = [retained(conn, pair, owner, sources, applied) for pair in pairs]
        stale = applied != len(sources)
        ok = not stale and all(row['state'] == 'published' for row in entries)
        return dict(status='ok' if ok else 'attention', entries=entries,
                    projector_version=owner['projector_version'], tip=len(sources), published=applied,
                    stale=stale, unchecked=len(report['unchecked']))


def compare_requests(home, token, stream, *, max_bytes):
    """Inspect saved attempts in caller order. Matching an event cannot identify the committing attempt."""
    config = local.load(home)
    agent, role = local.Supervisor(home, config).authorize(token)
    if role != 'write':
        return dict(status='denied')
    local.validate_keys(home, config)
    limits = local.PROFILES[config['profile']]
    owner = memory.identity(agent, config['agents'][agent]['projector_version'])
    local.require(type(max_bytes) is int and max_bytes > 0)
    # Finish consuming the bounded journal before pinning a database read.
    frames, requested, count = [], set(), 0
    remaining = max_bytes
    while raw := stream.readline(min(remaining + 1, wire.INPUT + 3)):
        remaining -= len(raw)
        line = raw.removesuffix(b'\r\n') if raw.endswith(b'\r\n') else raw.removesuffix(b'\n')
        local.require(remaining >= 0 and b'\r' not in line and b'\n' not in line)
        pairs = _request_pairs(line, owner, limits)
        if pairs is None:
            return dict(status='denied')
        count += len(pairs)
        local.require(count <= limits['events'])
        frames.append(pairs)
        requested.update(pair[0].event_id for pair in pairs)
    local.require(frames)
    path = local.directory(local.store(home, agent), owner)
    with memory.checked(path, owner) as (db, report, sources):
        applied, _, _ = discovery_index.anchor(db, projector_version=owner['projector_version'])
        if len(requested) == count:
            rows = [[retained(db, pair, owner, sources, applied) for pair in frame] for frame in frames]
        else:
            # Cache only inside this snapshot. The frozen pair includes source,
            # session and payload spelling. An ID or idempotency key alone cannot suffice.
            seen = {}

            def inspect(pair):
                if pair in seen:
                    return seen[pair].copy()
                row = retained(db, pair, owner, sources, applied)
                seen[pair] = row
                return row

            rows = [[inspect(pair) for pair in frame] for frame in frames]
        matches = {row['position'] for frame in rows for row in frame if 'position' in row}
        ok = (applied == len(sources) == len(matches)
              and all(row['state'] == 'published' for frame in rows for row in frame))
        result = dict(status='ok' if ok else 'attention', projector_version=owner['projector_version'],
                      frames=rows, requests=count, matched=len(matches),
                      unrepresented=len(sources.keys() - requested), tip=len(sources), published=applied,
                      stale=applied != len(sources), unchecked=len(report['unchecked']))
    local.require(len(wire.encode(result)) + 1 <= wire.OUTPUT)
    return result


def _receipt_set(stream, owner, limits, max_bytes):
    """Consume complete, successful service replies before opening a read transaction."""
    local.require(type(max_bytes) is int and max_bytes > 0)
    remaining, duplicates, expected = max_bytes, 0, {}
    while raw := stream.readline(min(remaining + 1, wire.OUTPUT + 3)):
        remaining -= len(raw)
        line = raw.removesuffix(b'\n').removesuffix(b'\r')
        local.require(remaining >= 0 and len(line) <= wire.OUTPUT and b'\r' not in line)
        frame = memory.parse(line.decode())
        local.require(frame.get('status') == 'ok')
        if 'receipts' in frame:
            local.exact(frame, 'status', 'receipts')
            replies = frame['receipts']
            local.require(isinstance(replies, list) and 1 <= len(replies) <= limits['batch'])
        else:
            replies = [frame]
        for reply in replies:
            local.exact(reply, 'status', 'format', 'agent', 'projector_version', 'session',
                        'committed', 'payload', 'retry', 'publication')
            if reply['agent'] != owner['agent']:
                raise PermissionError()
            local.require(reply['status'] == 'ok' and reply['format'] == owner['format']
                          and reply['projector_version'] == owner['projector_version']
                          and type(reply['retry']) is bool and isinstance(reply['publication'], dict))
            envelope, payload = reply['committed'], reply['payload']
            local.exact(envelope, *(field.name for field in fields(events.Envelope)))
            local.exact(payload, *(field.name for field in fields(events.Payload)))
            eid = memory.label(envelope['event_id'])
            flag = payload['redacted']
            local.require(payload['event_id'] == eid and type(flag) in (bool, int) and not flag
                          and isinstance(payload['ciphertext'], str))
            # SQLite returns integer zero for the false flag on retained retries.
            # Keep the original string fields, including raw JSON whitespace.
            pair = (local.name(reply['session']), _fingerprint(envelope),
                    _fingerprint(dict(payload, redacted=0)))
            if eid in expected:
                local.require(expected[eid] == pair)
                duplicates += 1
            else:
                local.require(len(expected) < limits['events'])
                expected[eid] = pair
    local.require(expected)
    return expected, duplicates


def _fingerprint(record):
    return hashlib.sha256(memory.encode(record).encode()).digest()


def compare_receipts(home, token, stream, *, max_bytes):
    """Compare external write receipts to one audited log. No publication or resubmission."""
    config = local.load(home)
    agent, role = local.Supervisor(home, config).authorize(token)
    if role != 'write':
        return dict(status='denied')
    local.validate_keys(home, config)
    owner = memory.identity(agent, config['agents'][agent]['projector_version'])
    try:
        expected, duplicates = _receipt_set(stream, owner, local.PROFILES[config['profile']], max_bytes)
    except PermissionError:
        return dict(status='denied')
    path = local.directory(local.store(home, agent), owner)
    with memory.checked(path, owner) as (db, report, sources):
        applied, _, _ = discovery_index.anchor(db, projector_version=owner['projector_version'])
        present = sources.keys() & expected.keys()
        matches = {eid for eid in present if expected[eid][0] == sources[eid]['session']}
        with closing(db.cursor()) as cursor:
            cursor.row_factory = sqlite3.Row
            for field, query in enumerate(('SELECT * FROM events', 'SELECT * FROM payloads'), 1):
                matches &= {row['event_id'] for row in cursor.execute(query)
                            if row['event_id'] in matches and
                            _fingerprint(dict(row)) == expected[row['event_id']][field]}
        pending = sum(sources[eid]['position'] > applied for eid in matches)
        ok = len(matches) == len(expected) == len(sources) == applied
        return dict(status='ok' if ok else 'attention', projector_version=owner['projector_version'],
                    tip=len(sources), published=applied, stale=len(sources) != applied,
                    unchecked=len(report['unchecked']), distinct=len(expected), duplicates=duplicates,
                    matched=len(matches), pending=pending, unmatched=len(present)-len(matches),
                    absent_at_tip=len(expected)-len(present), unrepresented=len(sources)-len(present))


def smoke():
    from scripts import local_demo

    results = {}
    for selected in ('3', '4'):
        try:
            with TemporaryDirectory(prefix='nyx-smoke-') as folder:
                trial = local_demo.demonstrate(Path(folder) / 'disposable', selected)
                results[selected] = bool(trial['restart_equal'] and trial['evidence']['complete']
                                         and len(trial['mock_replies']) == 4)
        except Exception:
            results[selected] = False
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--home', type=Path)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--receipt-key', type=Path, help='agent write key, one original frame on stdin')
    parser.add_argument('--compare-key', type=Path, help='writer key for comparing retained replies on stdin')
    parser.add_argument('--max-receipt-bytes', type=int)
    parser.add_argument('--journal-key', type=Path, help='writer key for comparing saved requests on stdin')
    parser.add_argument('--max-journal-bytes', type=int)
    args = parser.parse_args()
    if args.journal_key is not None or args.max_journal_bytes is not None:
        if (args.home is None or args.smoke or args.receipt_key is not None or args.compare_key is not None
                or args.max_receipt_bytes is not None or args.journal_key is None or args.max_journal_bytes is None):
            parser.error('journal check requires --home, --journal-key and --max-journal-bytes alone')
        try:
            result = compare_requests(args.home, local.keyfile(args.journal_key), sys.stdin.buffer,
                                      max_bytes=args.max_journal_bytes)
        except local.POSSIBLE:
            result = dict(status='unavailable')
        memory.emit(result)
        return int(result['status'] != 'ok')
    if args.compare_key is not None or args.max_receipt_bytes is not None:
        if (args.home is None or args.smoke or args.receipt_key is not None
                or args.compare_key is None or args.max_receipt_bytes is None):
            parser.error('comparison requires --home, --compare-key and --max-receipt-bytes alone')
        try:
            result = compare_receipts(args.home, local.keyfile(args.compare_key), sys.stdin.buffer,
                                      max_bytes=args.max_receipt_bytes)
        except local.POSSIBLE:
            result = dict(status='unavailable')
        memory.emit(result)
        return int(result['status'] != 'ok')
    if args.receipt_key is not None:
        if args.home is None or args.smoke:
            parser.error('receipt inspection requires --home and excludes --smoke')
        try:
            frame = sys.stdin.buffer.read(wire.INPUT + 3)
            frame = frame.removesuffix(b'\n').removesuffix(b'\r')
            local.require(b'\n' not in frame and b'\r' not in frame)
            result = receipts(args.home, local.keyfile(args.receipt_key), frame)
        except local.POSSIBLE:
            result = dict(status='unavailable')
        memory.emit(result)
        return int(result['status'] != 'ok')
    info = runtime()
    ok = info['python_supported']
    result = dict(runtime=info)
    if args.home is not None:
        result['deployment'] = deployment(args.home)
        ok = ok and result['deployment']['status'] == 'ok'
    if args.smoke:
        result['smoke'] = smoke()
        ok = ok and all(result['smoke'].values())
    memory.emit(dict(status='ok' if ok else 'attention', **result))
    return int(not ok)


if __name__ == '__main__':
    sys.exit(main())
