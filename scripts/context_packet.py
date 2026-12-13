"""Experimental pure display of one complete verified local recall. No writes or model calls."""
from collections import defaultdict
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_memory as memory

FORMAT = 'nyx-context-trial/1'
# Both formats pay for all the labels needed to interpret their columns.
FIELDS = ('candidate_id', 'belief_id', 'subject_id', 'mention_id', 'text', 'property_id',
          'value', 'verification', 'live_status', 'ending', 'support')
SOURCE = ('event_id', 'event_hash', 'position', 'recorded_at', 'session', 'source')
ORIGIN = ('agent', 'projector_version', 'source', 'as_of', 'position', 'prefix_hash', 'tip',
          'published', 'scope', 'order', 'unchecked', 'mentions', 'beliefs', 'live', 'retained')
LIMIT = 524288


def require(condition):
    if not condition:
        raise ValueError('incomplete or inconsistent evidence')


def size(text):
    return len(text.encode('utf-8'))


def valid_digest(value):
    return isinstance(value, str) and len(value) == 64 and set(value) <= set('0123456789abcdef')


def normalize(answer):
    """Accept a full response from the trusted reader, never a mixture of pages."""
    require(isinstance(answer, dict) and answer.get('format') == memory.FORMAT
            and answer.get('status') == 'ok' and answer.get('complete') is True
            and answer.get('stale') is False and answer.get('truncated') is False
            and answer.get('omitted') == 0 and set(ORIGIN) <= answer.keys())
    require(type(answer['omitted']) is int and type(answer.get('returned')) is int
            and type(answer.get('utf8_bytes')) is int)
    origin = {key: answer[key] for key in ORIGIN}
    context = answer.get('context')
    require(isinstance(context, str) and size(context) == answer.get('utf8_bytes') <= LIMIT)
    require(origin['scope'] in ('live', 'history') and origin['projector_version'] in ('3', '4'))
    require(all(type(origin[k]) is int and origin[k] >= 0
                for k in ('position', 'published', 'tip', 'live', 'retained', 'mentions', 'beliefs')))
    require(origin['position'] <= origin['tip'] and origin['published'] <= origin['tip'])
    memory.attribution_label(origin['agent'])
    require(origin['order'] in ('index', 'preferred', 'recent') and isinstance(origin['unchecked'], list))
    require(valid_digest(origin['prefix_hash']) if origin['position'] else origin['prefix_hash'] is None)
    if origin['source'] == 'published':
        require(origin['position'] == origin['published'] == origin['tip'] and origin['as_of'] is None)
    else:
        require(origin['source'] == 'replay' and isinstance(origin['as_of'], str))
    require(context.count('\n') <= 256)
    rows = [memory.parse(line) for line in context.split('\n') if line]
    require(len(rows) == answer.get('returned') and len(rows) <= 256)
    require(''.join(memory.encode(r) + '\n' for r in rows) == context)
    records, events, ended = {}, {}, 0
    for row in rows:
        require(set(row) == set(FIELDS))
        for key in ('candidate_id', 'belief_id', 'subject_id', 'mention_id', 'property_id', 'text'):
            memory.label(row[key])
        scope = row['subject_id'], row['property_id']
        require(records.setdefault(row['belief_id'], scope) == scope)
        require(isinstance(row['support'], list) and row['support'])
        for event in row['support']:
            require(isinstance(event, dict) and set(event) == set(SOURCE))
            require(type(event['position']) is int and 0 < event['position'] <= origin['position'])
            eid = memory.label(event['event_id'])
            for key in ('source', 'session', 'recorded_at'):
                memory.attribution_label(event[key])
            require(valid_digest(event['event_hash']))
            require(events.setdefault(eid, memory.encode(event)) == memory.encode(event))
        memory.identifiers([event['event_id'] for event in row['support']])
        memory.label(row['verification'])
        end = row['ending']
        if end is not None:
            ended += 1
            require(origin['scope'] == 'history' and isinstance(end, dict)
                    and end.get('target_candidate_id') == row['candidate_id']
                    and type(end.get('log_position')) is int
                    and 0 < end['log_position'] <= origin['position']
                    and memory.label(end.get('event_id'))
                    and (row['live_status'], end.get('relation')) in {
                        ('expired', 'expired_at'), ('replaced', 'replaced_by'), ('corrected', 'corrected_by')})
        require((row['live_status'] == 'live') == (end is None))
    memory.identifiers([r['candidate_id'] for r in rows])
    require(len(records) <= origin['beliefs'] <= origin['mentions'])
    if origin['scope'] == 'history':
        require(len(records) == origin['beliefs'])
    require(len(rows) - ended == origin['live'])
    require(ended == (origin['retained'] if origin['scope'] == 'history' else 0))
    return origin, rows


def columns(rows):
    ids, events, entries = {}, [], []
    for row in rows:
        refs = []
        for event in row['support']:
            key = event['event_id']
            if key not in ids:
                ids[key] = len(events)
                events.append([event[k] for k in SOURCE])
            refs.append(ids[key])
        entries.append([row[k] for k in FIELDS[:-1]] + [refs])
    return dict(fields=FIELDS, rows=entries, event_fields=SOURCE, events=events)


def expand(packet):
    """Decode display data only. Decoding cannot authenticate a claim."""
    require(isinstance(packet, str) and size(packet) <= LIMIT)
    doc = memory.parse(packet)
    require(set(doc) == {'format', 'encoding', 'selection', 'origin', 'input_sha256',
                         'complete', 'omitted', 'data'})
    require(doc['format'] == FORMAT and doc['encoding'] in ('plain', 'columns')
            and doc['selection'] in ('prefix', 'belief') and type(doc['omitted']) is int
            and 0 <= doc['omitted'] <= 256 and doc['complete'] is (doc['omitted'] == 0))
    table = doc['data']
    if doc['encoding'] == 'plain':
        require(isinstance(table, list) and len(table) <= 256
                and all(isinstance(r, dict) and set(r) == set(FIELDS) for r in table))
        return table
    require(isinstance(table, dict) and set(table) == {'fields', 'rows', 'event_fields', 'events'}
            and table['fields'] == list(FIELDS) and table['event_fields'] == list(SOURCE))
    require(isinstance(table['rows'], list) and len(table['rows']) <= 256
            and isinstance(table['events'], list))
    events, sizes = [], []
    for values in table['events']:
        require(isinstance(values, list))
        event = dict(zip(SOURCE, values, strict=True))
        memory.label(event['event_id'])
        events.append(event)
        sizes.append(size(memory.encode(event)))
    rows, remaining = [], LIMIT
    for values in table['rows']:
        require(isinstance(values, list))
        row = dict(zip(FIELDS, values, strict=True))
        refs = row['support']
        require(isinstance(refs, list) and refs
                and all(type(i) is int and 0 <= i < len(events) for i in refs)
                and len(set(refs)) == len(refs))
        require(sum(sizes[i] for i in refs) <= remaining)
        row['support'] = [events[i].copy() for i in refs]
        remaining -= size(memory.encode(row)) + 1
        require(remaining >= 0)
        rows.append(row)
    require(memory.encode(columns(rows)) == memory.encode(table))
    return rows


def render(answer, *, encoding, selection, max_items, max_bytes, prefer=None):
    """Greedy presentation under a full serialized packet limit. No inferred priorities."""
    require(encoding in ('plain', 'columns') and selection in ('prefix', 'belief'))
    require(type(max_items) is int and 0 <= max_items <= 256 and type(max_bytes) is int
            and 0 <= max_bytes <= LIMIT)
    priority = set(memory.identifiers([] if prefer is None else prefer))
    origin, rows = normalize(answer)
    groups = defaultdict(list)
    for row in rows:
        groups[row['belief_id']].append(row)
    units = [[r] for r in rows] if selection == 'prefix' else list(groups.values())
    units.sort(key=lambda unit: not any(r['candidate_id'] in priority for r in unit))
    binding = hashlib.sha256(memory.encode([origin, rows]).encode()).hexdigest()

    def packet(chosen):
        return memory.encode(dict(format=FORMAT, encoding=encoding, selection=selection, origin=origin,
            input_sha256=binding, complete=len(chosen) == len(rows), omitted=len(rows) - len(chosen),
            data=columns(chosen) if encoding == 'columns' else chosen))

    selected = []
    result = packet(selected)
    for unit in units:
        if len(selected) + len(unit) <= max_items:
            proposed = packet(selected + unit)
            if size(proposed) <= max_bytes:
                selected.extend(unit)
                result = proposed
                continue
        if selection == 'prefix':
            break
    if size(result) > max_bytes:
        result = ''
    shown = {r['candidate_id'] for r in selected}
    omitted = [r['candidate_id'] for r in rows if r['candidate_id'] not in shown]
    split = [bid for bid, group in groups.items()
             if 0 < sum(row['candidate_id'] in shown for row in group) < len(group)]
    if result:
        require(memory.encode(expand(result)) == memory.encode(selected))
    return dict(packet=result, utf8_bytes=size(result), complete=bool(result) and not omitted,
                omitted_ids=omitted, split_beliefs=split, unshown_preferences=sorted(priority - shown))


def recheck(packet, fresh, *, encoding, selection, max_items, max_bytes, prefer=None):
    """Recreate the exact display with a fresh response and the caller's own options."""
    require(isinstance(packet, str) and packet and size(packet) <= LIMIT)
    expected = render(fresh, encoding=encoding, selection=selection, max_items=max_items,
                      max_bytes=max_bytes, prefer=prefer)
    require(packet == expected['packet'])
    return expand(packet)


def sources(rows, families):
    """External labels for review. Neither event count nor a label proves independence."""
    supports = [event for row in rows for event in row['support']]
    ids = {event['event_id'] for event in supports}
    return dict(links=len(supports), events=len(ids), references=len({e['source'] for e in supports}),
                declared_families=len({memory.label(families[k]) for k in ids if k in families}),
                unclassified_events=sorted(ids - set(families)))


def review_page(answer, *, max_bytes, max_items, previous=None):
    """Inspect consecutive rows of one trusted, complete read_context answer.

    Keep the last exact frame in the parent. Reconstruct it from fresh evidence
    before advancing. A reader session can change. Supporting sessions cannot.
    """
    require(type(max_items) is int and 1 <= max_items <= 256)
    require(type(max_bytes) is int and 1 <= max_bytes <= LIMIT)
    require(previous is None or isinstance(previous, str) and 0 < size(previous) <= max_bytes)
    origin, rows = normalize(answer)
    query = answer.get('query')
    require(rows and isinstance(query, dict) and query.get('op') == 'recall'
            and query.get('scope') == origin['scope'] and query.get('as_of') == origin['as_of'])
    binding = hashlib.sha256(memory.encode([origin, query, rows]).encode()).hexdigest()
    total = len(rows)

    def frame(start, stop):
        return memory.encode(dict(format='nyx-review-trial/1', origin=origin, query=query,
                                  input_sha256=binding, max_items=max_items, max_bytes=max_bytes,
                                  before=start, after=total-stop, complete=stop-start == total,
                                  rows=rows[start:stop]))

    # Partition the entire answer before releasing a page. A row that cannot
    # fit anywhere must not become an invisible hole later in the sequence.
    frames = []
    start = 0
    while start < total:
        chosen = None
        for stop in range(start + 1, min(total, start + max_items) + 1):
            attempt = frame(start, stop)
            if size(attempt) > max_bytes:
                break
            chosen, end = attempt, stop
        if chosen is None:
            raise ValueError('review budget cannot preserve every whole row')
        frames.append(chosen)
        start = end
    if previous is None:
        return frames[0]
    require(previous in frames)
    index = frames.index(previous) + 1
    return frames[index] if index < len(frames) else None
