"""Experimental pure displays of complete verified local recall and trace results. No writes or model calls."""
from collections import defaultdict
import hashlib
import json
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

    def frame(start, stop, entries):
        return memory.encode(dict(format='nyx-review-trial/1', origin=origin, query=query,
                                  input_sha256=binding, max_items=max_items, max_bytes=max_bytes,
                                  before=start, after=total-stop, complete=stop-start == total,
                                  rows=entries))

    # normalize proved the source lines are the exact compact encodings of
    # these rows. Inside a JSON array they need commas instead of final LFs.
    widths = [size(line) for line in answer['context'].split('\n') if line]
    overhead = {}
    spans = {}
    start = 0
    while start < total:
        payload = 0
        for stop in range(start + 1, min(total, start + max_items) + 1):
            payload += widths[stop - 1] + (stop > start + 1)
            # Within this answer, only decimal widths and the completeness
            # boolean affect the size of the empty frame.
            shape = len(str(start)), len(str(total-stop)), stop-start == total
            if shape not in overhead:
                overhead[shape] = size(frame(start, stop, []))
            needed = overhead[shape] + payload
            if needed > max_bytes:
                break
            spans[start] = stop, needed
        if start not in spans:
            raise ValueError('review budget cannot preserve every whole row')
        start = spans[start][0]

    def render_span(offset):
        end, expected = spans[offset]
        result = frame(offset, end, rows[offset:end])
        require(size(result) == expected)
        return result

    # Check the entire partition before releasing evidence. A supplied
    # offset is only a hint for reconstructing the exact preceding frame.
    if previous is None:
        return render_span(0)
    try:
        decoded = json.loads(previous)
        require(isinstance(decoded, dict))
        offset = decoded.get('before')
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError('invalid previous frame') from exc
    require(type(offset) is int and offset in spans and previous == render_span(offset))
    following = spans[offset][0]
    return render_span(following) if following < total else None


def review_overlap(answer, *, targets, max_bytes):
    """Show common events on selected paths in one trusted, source-enriched service trace."""
    require(type(max_bytes) is int and 1 <= max_bytes <= LIMIT)
    require(isinstance(targets, list) and 2 <= len(targets) <= 64)
    selected = memory.identifiers(targets)
    require(isinstance(answer, dict) and answer.get('format') == memory.FORMAT
            and answer.get('status') == 'ok' and answer.get('complete') is True
            and answer.get('stale') is False and answer.get('missing') == []
            and size(memory.encode(answer)) <= LIMIT)
    origin = {k: answer.get(k) for k in ('agent', 'projector_version', 'source', 'as_of', 'position',
                                        'prefix_hash', 'tip', 'published', 'unchecked')}
    memory.attribution_label(origin['agent'])
    require(origin['projector_version'] in ('3', '4') and isinstance(origin['unchecked'], list)
            and all(k in answer and type(answer[k]) is int and 0 <= answer[k]
                    for k in ('tip', 'published', 'position'))
            and 0 < origin['position'] <= origin['tip'] and origin['published'] <= origin['tip']
            and valid_digest(origin['prefix_hash']) and 'as_of' in answer)
    if origin['source'] == 'published':
        require(origin['position'] == origin['published'] == origin['tip'] and origin['as_of'] is None)
    else:
        require(origin['source'] == 'replay' and memory.label(origin['as_of']))

    paths, evidence, signals, sources = (answer.get(k) for k in (
        'review_paths', 'evidence', 'supplied_signals', 'sources'))
    require(all(isinstance(obj, dict) for obj in (paths, evidence, signals, sources)))
    require(set(signals) <= evidence.keys() and set(paths) <= evidence.keys() and len(evidence) <= 64)
    require(all(s in ('withdrawn', 'weakened') for s in signals.values()))
    # Index only the single review route returned for each requested target.
    # Multiple paths through a candidate must not duplicate its direct links.
    chosen, membership = [], defaultdict(set)
    for index, target in enumerate(selected):
        path = memory.identifiers(paths.get(target))
        require(path and path[-1] == target)
        for i, node in enumerate(path):
            require(paths.get(node) == path[:i+1])
            membership[node].add(index)
        chosen.append(path)

    events, positions = {}, set()
    room = max_bytes
    for cid in sorted(membership):
        item = evidence[cid]
        require(isinstance(item, dict) and 'ending_relation' in item)
        candidate, ending = item.get('candidate'), item['ending_relation']
        require(isinstance(candidate, dict) and candidate.get('claim_candidate_id') == cid)
        support = memory.identifiers(candidate.get('supporting_events'))
        require(support)
        if ending is not None:
            require(isinstance(ending, dict) and ending.get('target_candidate_id') == cid
                    and type(ending.get('log_position')) is int
                    and memory.label(ending.get('event_id'))
                    and (candidate.get('live_status'), ending.get('relation')) in {
                        ('expired', 'expired_at'), ('replaced', 'replaced_by'), ('corrected', 'corrected_by')})
        else:
            require(candidate.get('live_status') == 'live')
        require(candidate.get('superseding_events') == ([ending['event_id']] if ending else []))
        require((paths[cid] == [cid]) == (ending is not None or cid in signals))
        # Every direct role includes this candidate ID. Refuse amplified
        # labels before building the corresponding lists and encoding them.
        room -= size(memory.encode(cid)) * (len(support) + (ending is not None))
        if room < 0:
            raise ValueError('review budget cannot preserve the selected paths')
        for eid in support + ([ending['event_id']] if ending else []):
            event = sources.get(eid)
            if eid not in events:
                require(isinstance(event, dict) and set(event) == set(SOURCE) and event['event_id'] == eid
                        and type(event['position']) is int and 0 < event['position'] <= origin['position']
                        and event['position'] not in positions and valid_digest(event['event_hash']))
                if event['position'] == origin['position']:
                    require(event['event_hash'] == origin['prefix_hash'])
                for field in ('session', 'source', 'recorded_at'):
                    memory.attribution_label(event[field])
                positions.add(event['position'])
                events[eid] = dict(event=event, supports=[], ends=[])
            if ending and eid == ending['event_id']:
                require(eid not in support and event['position'] == ending['log_position'])
                require(events[eid].setdefault('relation', ending['relation']) == ending['relation'])
                events[eid]['ends'].append(cid)
            else:
                require(not ending or event['position'] < ending['log_position'])
                events[eid]['supports'].append(cid)

    ordered = sorted(events.values(), key=lambda item: item['event']['position'])
    for item in ordered:
        for role, field in (('supports', 'support_paths'), ('ends', 'ending_paths')):
            item[field] = sorted({i for node in item[role] for i in membership[node]})
    packet = memory.encode(dict(format='nyx-overlap-trial/1', origin=origin, paths=chosen,
                                signals={k: signals[k] for k in membership if k in signals},
                                candidates=len(membership), events=ordered, independence='undetermined',
                                support_events=sum(bool(event['supports']) for event in ordered)))
    if size(packet) > max_bytes:
        raise ValueError('review budget cannot preserve the selected paths')
    return packet
