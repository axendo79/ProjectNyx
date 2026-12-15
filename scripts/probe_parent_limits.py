"""Measure four separate budgets with disposable inputs. No listener or model."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_demo, agent_memory as memory, context_packet as display
from scripts import local_inference as adapter, local_memory as local, local_transport as wire

STAMP = '2026-11-02T12:00:00+00:00'


def check(condition):
    if not condition:
        raise RuntimeError('unexpected coverage, attribution or budget result')


def fixtures(items, room):
    for i in range(items + 1):
        yield 'wide', f'w{i:02}', 'Harbor', [str(i)]
    yield 'dense', 'd', 'Pier', [str(i) for i in range(items + 1)]
    half = '🛟' * (room // 8)
    yield 'oversize', 'o', 'Light' + half, [half]
    yield 'unicode', 'u', 'Buoy', [half]


def populate(app, key, version, limits):
    entries, cases, widths = [], {}, []

    def add(sid, kind, payload):
        eid = kind + '-' + sid
        entries.append(dict(op='submit', event_id=eid, event_type=kind, occurred_at=STAMP,
                            entity_refs=[sid], reference='trial/' + eid,
                            payload=payload if version == '3' else memory.encode(payload)))
        return len(entries)

    split = None
    for shape, sid, text, values in fixtures(limits['items'], limits['context']):
        if shape == 'oversize':
            split = len(entries)
        add(sid, 'entity_mention_recorded', dict(subject_id=sid, mention_id=sid, text=text,
                                                link_state='constitutive'))
        claims = [dict(belief_id='b-' + sid, subject_id=sid, mention_id=sid, property_id='depth',
                       claim_candidate_id=f'{sid}-{i:02}', value=value, verifiability='externally_checkable')
                  for i, value in enumerate(values)]
        pos = add(sid, 'observation_recorded', dict(claims=claims))
        cases.setdefault(shape, []).extend((pos, text, c) for c in claims)

    receipts = []
    # Keep the two large components in different admitted frames.
    groups = [entries[i:min(i+limits['batch'], split)] for i in range(0, split, limits['batch'])]
    groups.extend([entry] for entry in entries[split:])
    for group in groups:
        raw = memory.encode(dict(agent='survey', session='morning',
                                 request=dict(op='submit_many', entries=group))).encode()
        widths.append(len(raw))
        reply = app.dispatch(key, raw)
        check(reply['status'] == 'ok' and len(reply['receipts']) == len(group))
        receipts.extend(reply['receipts'])

    def row(pos, text, c):
        event = entries[pos-1]
        receipt = receipts[pos-1]['committed']
        check(receipt['event_id'] == event['event_id'] and receipt['recorded_at'] == STAMP)
        source = dict(event_id=event['event_id'], event_hash=receipt['event_hash'], position=pos,
                      recorded_at=STAMP, session='morning', source=event['reference'])
        return dict(belief_id=c['belief_id'], candidate_id=c['claim_candidate_id'], text=text,
                    subject_id=c['subject_id'], mention_id=c['mention_id'], property_id='depth',
                    verification='verified', value=c['value'], support=[source], live_status='live', ending=None)

    return {name: [row(*r) for r in rows] for name, rows in cases.items()}, max(widths)


def refuses(call, message):
    try:
        call()
    except ValueError as exc:
        if message in str(exc):
            return
        raise
    raise RuntimeError('unexpected acceptance')


def measure(home, version, profile):
    config = local.initialize(home, {'survey': version}, profile)
    app = local.Supervisor(home, config)
    limits = app.limits
    with patch.object(memory.writer, 'clock_now', return_value=STAMP), local.exclusive(home), app.serving():
        cases, width = populate(app, local.keyfile(home / 'keys/write-survey.key'), version, limits)
    key = home / 'keys/read-survey.key'
    result = dict(projector_version=version, profile=profile, max_submit_bytes=width)
    db = local.store(home, 'survey') / memory.DB
    before = memory.checksum(db)

    def parent(query, budget=wire.OUTPUT, pin=None):
        return adapter.read_context(home, key, agent='survey', session='night', projector_version=version,
                                    query=query, max_output_bytes=budget, expected_prefix=pin)

    for shape, rows in cases.items():
        query = dict(mode='exact', text=rows[0]['text'], property_id='depth', scope='live',
                     max_items=limits['items'], max_bytes=limits['context'])
        raw = memory.encode(dict(agent='survey', session='night', request=dict(query, op='recall'))).encode()
        service = app.dispatch(local.keyfile(key), raw)
        lines = [memory.encode(r) + '\n' for r in rows]
        total = len(''.join(lines).encode())
        answer = parent(query)
        if shape == 'unicode':
            check(answer['context'] == service['context'] == lines[0] and answer['complete'] is True
                  and answer['utf8_bytes'] == total)
            size = len(wire.encode(answer)) + 1
            check(parent(query, size) == answer and parent(query, size-1) == wire.refusal('limit'))
            refused = []
            for provider in sorted(adapter.ROUTES):
                model = dict(model='trial', profile=profile, port=1, provider=provider)
                refuses(lambda: adapter.body(model, answer, 'What depth?'), 'encoded prompt exceeds')
                refused.append(provider)
            result[shape] = dict(utf8_bytes=total, frame_bytes=size, adapters_refused=refused)
            continue

        count = 0 if shape == 'oversize' else limits['items']
        check(service['status'] == 'ok' and service['truncated'] is True and service['complete'] is False
              and service['returned'] == count and service['omitted'] == 1
              and service['context'] == ''.join(lines[:count]))
        check(answer == dict(status='incomplete', complete=False))
        refuses(lambda: agent_demo.chat_request(service, model='trial', protocol='openai', question='Depth?'),
                'abstain')
        refuses(lambda: display.review_page(answer, max_items=1, max_bytes=wire.OUTPUT), 'incomplete')
        check(parent(dict(query, max_items=limits['items'] + 1)) == wire.refusal('limit'))
        # This selector comes from the input manifest, never from the truncated answer.
        selected = dict(query, subject_id=rows[-1]['subject_id'])
        scoped = parent(selected)
        if shape == 'wide':
            check(scoped['context'] == lines[-1] and scoped['query'] == dict(selected, op='recall')
                  and scoped['complete'] is True and scoped['prefix_hash'] == service['prefix_hash'])
            check(parent(selected, pin=scoped['prefix_hash']) == scoped)
        else:
            if shape == 'oversize':
                check(parent(dict(selected, mode='prefix', text='Light')) == wire.refusal('incomplete'))
            check(scoped == wire.refusal('incomplete'))
        result[shape] = dict(returned=count, omitted=1, total_bytes=total,
                             parent=answer['status'], subject=scoped['status'])
    check(before == memory.checksum(db))
    return result


def sample(version, profile):
    with TemporaryDirectory(prefix='nyx-limits-') as tmp:
        return measure(Path(tmp) / 'trial', version, profile)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--profile', choices=sorted(local.PROFILES), required=True)
    args = parser.parse_args()
    print(memory.encode(sample(args.projector_version, args.profile)))
