"""Offline comparisons on disposable agent fixtures. One worker process per size."""
import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import hashing, storage, writer
from scripts import agent_memory as client, probe_deep_history, verify_store as audit

CUE, PROP = 'Harbor', 'depth'
QUERY = dict(text=CUE, mode='exact', property_id=PROP, scope='live',
             max_items=10000, max_bytes=10_000_000)
# Labels are fixed independently of the input-side control and all lookup outputs.
LIVE = {'old': ('pier', '5m', 'read-old'), 'fix': ('pier', '7m', 'repair'),
        'alt': ('dock', '3m', 'read-alt')}
ENDED = {'bad': ('corrected_by', 'repair'), 'temp': ('expired_at', 'retire')}


def inputs(count, late, first):
    primary, other = ('a', 'z') if first else ('z', 'a')
    def pier():
        yield 'mention', 'pier', primary, CUE
        yield 'observe', 'pier', 'old', '5m'
        yield 'observe', 'pier', 'bad', '50m'
        yield 'observe', 'pier', 'temp', '2m'
        yield 'correct', 'pier', 'fix', '7m'
        yield 'expire', 'pier', 'temp', None
    if not late:
        yield from pier()
    yield 'mention', 'dock', other, CUE
    yield 'observe', 'dock', 'alt', '3m'
    yield 'mention', 'annex', 'annex', 'Harbor Annex'
    yield 'observe', 'annex', 'near', '9m'
    for n in range(count):
        sid = f'device-{n:04}'
        yield 'mention', sid, sid, f'Beacon {n} 🛟'
        yield 'observe', sid, f'c{n}', str(n)
    if late:
        yield from pier()


def populate(service, count, late, first, clock):
    mentions, rows, endings = {}, {}, {}
    start = datetime(2026, 10, 12, tzinfo=timezone.utc)
    for pos, (kind, sid, key, value) in enumerate(inputs(count, late, first), 1):
        stamp = (start + timedelta(seconds=pos)).isoformat()
        clock[0] = stamp
        bid = 'b-' + sid
        if kind == 'mention':
            eid, tag = 'mention-' + sid, 'entity_mention_recorded'
            mentions[sid] = key, value
            payload = dict(subject_id=sid, mention_id=key, text=value, link_state='constitutive')
        elif kind == 'expire':
            eid, tag = 'retire', 'candidate_expired'
            payload = dict(belief_id=bid, targets=[key], basis=dict(kind='stated', statement='trial ended'))
            endings[key] = 'expired_at', eid, pos
        else:
            mid, text = mentions[sid]
            claim = dict(subject_id=sid, mention_id=mid, property_id=PROP, belief_id=bid,
                         claim_candidate_id=key, value=value, verifiability='externally_checkable')
            if kind == 'correct':
                eid, tag = 'repair', 'correction_appended'
                payload = dict(claim=claim, targets=['bad'],
                               basis=dict(kind='stated_error', statement='transcription mistake'))
                endings['bad'] = 'corrected_by', eid, pos
            else:
                eid, tag = 'read-' + key, 'observation_recorded'
                payload = dict(claims=[claim])
        # Deterministic writer test seam, used only by this generated workload.
        request = dict(event_id=eid, event_type=tag, occurred_at=stamp,
                       entity_refs=[sid], payload=payload, reference='gauge/' + eid)
        receipt = service.submit(request)['committed']
        if receipt['recorded_at'] != stamp:
            raise RuntimeError('unexpected clock')
        if kind in ('observe', 'correct'):
            # Controls receive the same event provenance. No Nyx read supplies their memberships.
            support = dict(position=pos, session='survey', source=request['reference'], event_id=eid,
                           event_hash=receipt['event_hash'], recorded_at=stamp)
            rows[key] = dict(candidate_id=key, belief_id=bid, subject_id=sid, mention_id=mid,
                             text=text, property_id=PROP, value=value, verification='verified',
                             support=[support], live_status='live', ending=None)
    for key, (relation, eid, position) in endings.items():
        rows[key].update(live_status='expired' if relation == 'expired_at' else 'corrected',
                         ending=dict(target_candidate_id=key, event_id=eid, relation=relation,
                                     log_position=position))
    return list(rows.values()), pos


def controls(db, rows):
    lookup = defaultdict(list)
    db.execute('CREATE TABLE evidence(text,property_id,document)')
    db.execute('CREATE INDEX literal ON evidence(text,property_id)')
    db.execute("CREATE VIRTUAL TABLE terms USING fts5(text, tokenize='unicode61')")
    for row in rows:
        lookup[row['text'], row['property_id']].append(row)
        db.execute('INSERT INTO evidence VALUES (?,?,?)',
                   (row['text'], row['property_id'], client.encode(row)))
    db.execute('INSERT INTO terms(rowid,text) SELECT rowid,text FROM evidence')
    db.commit()
    db.execute('PRAGMA query_only=ON')

    def sql(fts):
        if fts:
            found = db.execute('SELECT document FROM terms JOIN evidence e ON terms.rowid=e.rowid '
                               'WHERE terms MATCH ? AND property_id=?', ('"Harbor"', PROP))
        else:
            found = db.execute('SELECT document FROM evidence WHERE text=? AND property_id=?', (CUE, PROP))
        return [json.loads(item) for item, in found]

    return {'dictionary': lambda: lookup[CUE, PROP], 'sqlite': lambda: sql(False),
            'fts5': lambda: sql(True), 'chronological': lambda: list(rows)}


def unpack(result):
    return [json.loads(line) for line in result['context'].split('\n') if line]


def signature(row):
    return row['subject_id'], row['value'], row['support'][0]['event_id']


def measure(lookup, repeat):
    expected = lookup()
    samples = []
    for _ in range(repeat):
        start = perf_counter_ns()
        observed = lookup()
        samples.append(perf_counter_ns() - start)
        if observed != expected:
            raise RuntimeError('repeat changed response')
    return expected, median(samples) / 1e6


def score(rows, expected):
    ids = [r['candidate_id'] for r in rows]
    correct = len({r['candidate_id'] for r in rows if expected.get(r['candidate_id']) == r})
    return dict(correct=correct, returned=len(ids), exact=correct == len(expected) == len(ids),
                target=any(r == expected.get('old') for r in rows), first=ids[0] if ids else None)


def compare(methods, repeat, budgets):
    reference = methods['dictionary']()
    gold = {r['candidate_id']: r for r in reference if r['ending'] is None}
    retained = [r for r in reference if r['ending'] is not None]
    if len(retained) != len(ENDED) or {
            r['candidate_id']: (r['ending']['relation'], r['ending']['event_id'])
            for r in retained} != ENDED:
        raise RuntimeError('endings diverged from fixed labels')
    if {key: signature(row) for key, row in gold.items()} != LIVE:
        raise RuntimeError('input stream diverged from fixed labels')
    result = {}
    for method, lookup in methods.items():
        def retrieve():
            matches = lookup()
            if method == 'chronological':
                return sorted(matches, key=lambda r: -r['support'][0]['position'])
            return sorted(matches, key=lambda r: (r['mention_id'], r['candidate_id']))
        history, elapsed = measure(retrieve, repeat)
        ordered = [r for r in history if r['ending'] is None]
        ends = [r for r in history if r['ending'] is not None]
        record = dict(lookup_ms=elapsed, live=score(ordered, gold), contexts={},
                      endings_match=sorted(map(client.encode, ends)) == sorted(map(client.encode, retained)))
        for name, priority in [('natural', None), ('recent', None), ('preferred', 'old'), ('reversed', 'alt')]:
            for budget in budgets:
                def render():
                    if name == 'recent':
                        display = sorted(ordered, key=lambda r: -r['support'][0]['position'])
                    else:
                        display = ordered if priority is None else sorted(
                            ordered, key=lambda r: r['candidate_id'] != priority)
                    return client.pack(display, max_items=10000, max_bytes=budget)
                packed, cost = measure(render, repeat)
                record['contexts'][f'{name}/{budget}'] = dict(**score(unpack(packed), gold),
                    utf8_bytes=packed['utf8_bytes'], truncated=packed['truncated'], assembly_ms=cost)
        result[method] = record
    return result


def restart(root, owner, rows, events):
    """Reopen from new processes. Compare every fixture candidate and receipt link."""
    cmd = [sys.executable, '-IB', str(ROOT / 'scripts/agent_memory.py'), '--agent', owner['agent'],
           '--projector-version', owner['projector_version']]

    def call(directory, *args, requests=()):
        data = ''.join(client.encode(q) + '\n' for q in requests).encode()
        result = subprocess.run([*cmd, '--store', str(directory), *map(str, args)],
                                input=data, capture_output=True, check=True)
        answers = [json.loads(line) for line in result.stdout.splitlines()]
        if len(answers) != (len(requests) or 1) or any(r['status'] != 'ok' for r in answers):
            raise RuntimeError('recovery command failed')
        return answers

    anchor = next(r for r in rows if r['candidate_id'] == 'old')['support'][0]
    tasks = [dict(QUERY, op='recall', mode='prefix', text=t, scope='history')
             for t in ('Harbor', 'Beacon')]
    tasks.extend([dict(QUERY, op='recall', as_of=anchor['recorded_at']), dict(op='sessions')])
    before = call(root, 'serve', '--session', 'reader', requests=tasks)
    observed = unpack(before[0]) + unpack(before[1])
    historical = unpack(before[2])
    if (any(not r['complete'] or r['tip'] != events for r in before)
            or sorted(map(client.encode, observed)) != sorted(map(client.encode, rows))
            or before[2]['position'] != anchor['position']
            or not any(r['candidate_id'] == 'old' and r['support'] == [anchor] for r in historical)
            or len(before[3]['sessions']['survey']) != events):
        raise RuntimeError('incomplete evidence after restart')
    archive, restored = root.parent / 'archive', root.parent / 'restored'
    call(root, 'backup', archive)
    call(archive, 'restore', restored)
    report = call(restored, 'recover')[0]['audit']
    after = call(restored, 'serve', '--session', 'reader', requests=tasks)
    if before != after or not report['ok'] or report['pending'] or report['event_count'] != events:
        raise RuntimeError('restoration changed evidence')
    return dict(candidates=len(observed), events=events, cutoff=anchor['position'], equal=True)


def run(root, *, projector_version, count, late, first, repeat, budgets):
    if type(count) is not int or not 0 <= count <= 1000 or repeat < 1:
        raise ValueError('expected 0..1000 distractors and positive repetitions')
    owner = client.identity('survey-bot', projector_version)
    client.administer(root, owner, 'init')
    # Reflect the current generated event position without changing production clock code.
    clock = [None]
    with closing(client.Service(root, owner, 'survey', writable=True)) as svc, patch.object(
            writer, 'clock_now', lambda: clock[0]):
        rows, events = populate(svc, count, late, first, clock)
    path = root / client.DB
    with closing(sqlite3.connect(path)) as db:
        if db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() != (0, 0, 0):
            raise RuntimeError('incomplete checkpoint')
    before = client.checksum(path)
    query = dict(QUERY, scope='history')
    with closing(client.Service(root, owner, 'reader')) as svc, closing(sqlite3.connect(':memory:')) as db:
        methods = controls(db, rows)
        def nyx():
            answer = svc.read('recall', **query)
            if not answer['complete'] or answer['tip'] != events:
                raise RuntimeError('incomplete query')
            return unpack(answer)
        methods['nyx'] = nyx
        scores = compare(methods, repeat, budgets)
        for preference, target in [('preferred', 'old'), ('reversed', 'alt')]:
            actual = svc.read('recall', **dict(QUERY, order='preferred', prefer=[target], max_items=1))
            if unpack(actual)[0]['candidate_id'] != target or actual['complete']:
                raise RuntimeError(preference)
        single, separate_ms = measure(lambda: [svc.read('recall', **QUERY) for _ in range(3)], repeat)
        batched, batch_ms = measure(lambda: svc.read('batch', queries=[QUERY] * 3), repeat)
        if any(item['context'] != task['context'] for item, task in zip(single, batched['items'], strict=True)):
            raise RuntimeError('batch changed evidence')
        tracemalloc.start()
        try:
            nyx()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    wal = Path(str(path) + '-wal')
    if client.checksum(path) != before or (wal.exists() and wal.stat().st_size):
        raise RuntimeError('reads changed database')
    rss = None
    if sys.platform == 'linux':
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    recovery = restart(root, owner, rows, events)
    return dict(recovery=recovery, projector_version=projector_version, sqlite=sqlite3.sqlite_version,
                python=sys.version.split()[0], distractors=count, events=events, late=late,
                first=first, repeat=repeat, checkpoint_bytes=path.stat().st_size,
                peak_read_python_bytes=peak, process_peak_rss_kib=rss, separate_ms=separate_ms,
                batch_ms=batch_ms, methods=scores)


def trial(path, projector_version):
    """Single-threaded probe only. A fresh cache of exact map preimages per audit."""
    plain = audit.digest

    @lru_cache(maxsize=256)
    def hashed(raw):
        return hashlib.sha256(raw).hexdigest()

    def digest(value):
        if (isinstance(value, dict) and value.get('format') == 'nyx-map/1'
                and value.get('kind') in ('leaf', 'branch')):
            raw = hashing.canonical_json(value).encode('utf-8')
            if len(raw) <= 4096:
                return hashed(raw)
            return hashlib.sha256(raw).hexdigest()
        return plain(value)

    with patch.object(audit, 'digest', digest):
        report = audit.verify_discovery(path, projector_version=projector_version)
    stats = hashed.cache_info()._asdict()
    hashed.cache_clear()
    return report, stats


def historical(root, *, projector_version, count, repeat):
    """Keep all reconstruction and all inventory checks in both arms."""
    if not 3 <= count <= 1000 or repeat < 1:
        raise ValueError('expected 3..1000 events and positive repetitions')
    owner = client.identity('history-bot', projector_version)
    client.administer(root, owner, 'init')
    clock = [None]
    with closing(client.Service(root, owner, 'chain', writable=True)) as svc, patch.object(
            writer, 'clock_now', lambda: clock[0]):
        for event, payload in probe_deep_history.history('transitions', count):
            clock[0] = event.recorded_at
            svc.submit(dict(event_id=event.event_id, event_type=event.event_type,
                            occurred_at=event.occurred_at, reference='chain/' + event.event_id,
                            entity_refs=json.loads(event.entity_refs), payload=json.loads(payload.ciphertext)))
    path = root / client.DB
    expected = audit.verify_discovery(path, projector_version=projector_version)
    initial, stats = trial(path, projector_version)
    if initial != expected or not expected['ok'] or expected['pending'] or expected['event_count'] != count:
        raise RuntimeError('invalid starting audit')
    samples = {'standard': [], 'prototype': []}
    for cycle in range(repeat):
        for arm in (list(samples) if cycle % 2 == 0 else list(reversed(samples))):
            start = process_time_ns()
            if arm == 'standard':
                result = audit.verify_discovery(path, projector_version=projector_version)
            else:
                result, observed = trial(path, projector_version)
                if observed != stats:
                    raise RuntimeError('inconsistent preimage counts')
            samples[arm].append((process_time_ns() - start) / 1e6)
            if result != expected:
                raise RuntimeError('audit changed')
    defects = {}
    mutations = {
        'missing_old_header': """DELETE FROM committed_nodes WHERE rowid=(
            SELECT rowid FROM committed_nodes WHERE json_extract(content,'$.value.view_version_hash')
            IS NOT NULL ORDER BY rowid LIMIT 1)""",
        'altered_index': "UPDATE o3_mentions SET text_bytes=x'00'",
    }
    for name, change in mutations.items():
        damaged = root / (name + '.sqlite')
        damaged.touch(exist_ok=False)
        with closing(storage.open_readonly(path)) as src, closing(sqlite3.connect(damaged)) as dest:
            src.backup(dest)
            if dest.execute(change).rowcount != 1:
                raise RuntimeError('mutation missed its target')
            dest.commit()
        ordinary = audit.verify_discovery(damaged, projector_version=projector_version)
        if ordinary['ok'] or trial(damaged, projector_version)[0] != ordinary:
            raise RuntimeError('corruption checks differ')
        defects[name] = sorted({issue['check'] for issue in ordinary['failures']})
    return dict(projector_version=projector_version, events=count, repeat=repeat,
                cpu_ms={arm: median(values) for arm, values in samples.items()},
                cache=stats, corruption=defects, inventory=expected['merkle_inventory'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--projector-version', required=True, choices=['3', '4'])
    sizes = parser.add_mutually_exclusive_group()
    sizes.add_argument('--distractors', type=int, nargs='+')
    sizes.add_argument('--audit', type=int, nargs='+', help='transition chain lengths')
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--budgets', type=int, nargs='+', default=[520, 840, 2048])
    parser.add_argument('--late', action='store_true', help='move the target group to the end')
    parser.add_argument('--first', action='store_true', help='reverse homonym mention order')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.audit and (args.first or args.late):
        parser.error('order controls apply to retrieval only')
    for size in args.audit or args.distractors or [0, 8, 32]:
        if not args.worker:
            command = [sys.executable, '-IB', str(Path(__file__).resolve()), '--worker',
                       '--projector-version', args.projector_version, '--repeat', str(args.repeat),
                       '--audit' if args.audit else '--distractors', str(size),
                       '--budgets', *map(str, args.budgets)]
            if args.late:
                command.append('--late')
            if args.first:
                command.append('--first')
            subprocess.run(command, check=True)
            continue
        with TemporaryDirectory(prefix='nyx-agent-probe-') as directory:
            root = Path(directory) / 'sample'
            common = dict(count=size, repeat=args.repeat, projector_version=args.projector_version)
            if args.audit:
                result = historical(root, **common)
            else:
                result = run(root, late=args.late, first=args.first, budgets=args.budgets, **common)
            print(client.encode(result), flush=True)


if __name__ == '__main__':
    main()
