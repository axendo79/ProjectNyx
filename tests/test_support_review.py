"""NEW independently labelled public dependency hypotheses, never kernel relationships."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from nyx import writer
from scripts import agent_memory as memory, context_packet, local_memory as local, support_review


F = json.loads(Path(__file__).with_name('support_routes.json').read_text(encoding='utf-8'))
TIMES = F['times']


def submissions():
    def claim(cid, value):
        return dict(subject_id='bore', mention_id='probe', property_id='load', belief_id='load-reading',
                    claim_candidate_id=cid, value=value, verifiability='externally_checkable')

    def event(eid, kind, data, phase=0):
        return dict(op='submit', event_id=eid, event_type=kind, entity_refs=['bore'], payload=data,
                    reference='public/' + eid, occurred_at=TIMES[phase])

    yield event('label', 'entity_mention_recorded', dict(subject_id='bore', mention_id='probe',
                                                        text='Test bore', link_state='constitutive'))
    for eid, values in F['observations'].items():
        yield event(eid, 'observation_recorded', dict(claims=[claim(k, v) for k, v in values.items()]))
    yield event('fix', 'correction_appended', dict(claim=claim('revised', '13'), targets=['first'],
                basis=dict(kind='stated_error', statement='Transposed digits in the fixture')), 1)
    yield event('expire', 'candidate_expired', dict(belief_id='load-reading', targets=['second'],
                basis=dict(kind='stated', statement='Second gauge retired in the fixture')), 2)


def prepare(home, version, inputs):
    config = local.initialize(home, {'tester': version}, 'compact')

    def send(request, key='read'):
        token = local.keyfile(home / 'keys' / (key + '-tester.key'))
        raw = memory.encode(dict(agent='tester', session='review', request=request)).encode()
        return app.dispatch(token, raw)

    with patch.object(writer, 'clock_now') as clock, local.exclusive(home), local.Supervisor(
            home, config).serving() as app:
        for req in inputs:
            if version == '4':
                req['payload'] = memory.encode(req['payload'])
            clock.return_value = req['occurred_at']
            result = send(req, 'write')
            assert result['status'] == 'ok' and not result['retry']
    app = local.Supervisor(home, local.load(home))
    send.version = version
    return send


@pytest.fixture(params=['3', '4'])
def reader(tmp_path, request):
    home = tmp_path / 'home'
    send = prepare(home, request.param, submissions())
    db = local.store(home, 'tester') / memory.DB
    original = sha256(db.read_bytes()).digest()
    yield send
    assert sha256(db.read_bytes()).digest() == original


def show(read, version, **changes):
    args = dict(agent='tester', session='review', projector_version=version,
                dependencies=deepcopy(F['query']['dependencies']), signals=dict(F['query']['signals']),
                targets=F['targets'][:], max_bytes=context_packet.LIMIT)
    args.update(changes)
    return support_review.review(read, **args)


def paths(packet, target, visited=()):
    if target in visited:
        return
    node = packet['nodes'][target]
    if node['signal'] or node['ending']:
        yield [target, *visited]
    for dep in node['dependencies']:
        yield from paths(packet, dep, (target, *visited))


def test_preserve_competing_support_event_roles_and_cycles(reader):
    calls = []
    def read(query):
        calls.append(deepcopy(query))
        return reader(query)
    raw = show(read, reader.version)
    assert calls == [F['query']]
    packet = json.loads(raw)
    assert sorted(packet['nodes']) == F['slice_nodes']
    assert packet['cycle_members'] == ['joint', 'loop'] and packet['edge_count'] == 13
    assert packet['targets'] == F['targets']
    assert packet['selected'] == {cid: F['selected_live'][cid] for cid in F['targets']}
    for cid in F['targets']:
        assert sorted(paths(packet, cid)) == sorted(F['simple_live'][cid])
    for cid, node in packet['nodes'].items():
        assert node['support'] == [F['support_event'][cid]]
        assert node['dependencies'] == F['query']['dependencies'].get(cid, [])
    assert packet['nodes']['safe']['signal'] is None and packet['nodes']['safe']['ending'] is None
    assert packet['nodes']['first']['ending']['event_id'] == 'fix'
    assert packet['nodes']['second']['ending']['event_id'] == 'expire'
    assert packet['events'] == reader(F['query'])['sources']
    assert set(F['omitted_events']) <= packet['events'].keys()
    assert packet['interpretation'] == 'Possible loss of support. Falsity is undetermined.'
    assert packet['independence'] == 'undetermined'


def test_same_selected_paths_can_hide_different_inputs(reader):
    alternate = deepcopy(F['query'])
    alternate['dependencies']['right'].remove('first')
    assert reader(F['query']) == reader(alternate)
    original = json.loads(show(reader, reader.version))
    other = json.loads(show(reader, reader.version, dependencies=alternate['dependencies']))
    assert original['binding'] != other['binding']
    assert original['selected'] == other['selected']
    assert sum(len(list(paths(other, target))) for target in other['targets']) == 9


def test_replay_and_exact_byte_coverage(reader):
    with pytest.raises(ValueError, match='incomplete'):
        show(reader, reader.version, as_of=TIMES[0])
    for i in (1, 2):
        raw = show(reader, reader.version, as_of=TIMES[i])
        packet = json.loads(raw)
        assert packet['origin']['position'] == i + 6
        assert ('expire' in packet['events']) == (i == 2)
        assert 'fix' in packet['events']
        size = len(raw.encode())
        assert show(reader, reader.version, as_of=TIMES[i], max_bytes=size) == raw
        with pytest.raises(ValueError, match='budget'):
            show(reader, reader.version, as_of=TIMES[i], max_bytes=size - 1)


@pytest.mark.parametrize('change', [dict(stale=True), dict(complete=False), dict(missing=['aux']),
                                    dict(supplied_signals={}), dict(review_paths={}), dict(sources={}),
                                    dict(position=True), dict(as_of=TIMES[0])])
def test_inconsistent_or_unavailable_trace_refuses(reader, change):
    with pytest.raises(ValueError):
        show(lambda req: reader(req) | change, reader.version)


@pytest.mark.parametrize('version', ['3', '4'])
def test_layered_control_keeps_edges_without_enumerating_paths(tmp_path, version):
    layers = [['root']] + [[f'level{i:02}-{s}' for s in 'ab'] for i in range(1, 11)] + [['target']]
    deps = {node: list(before) for before, after in zip(layers, layers[1:]) for node in after}
    label, record, *_ = submissions()
    one = record['payload']['claims'][0]
    record['payload']['claims'] = [dict(one, claim_candidate_id=cid, value='sample')
                                   for layer in layers for cid in layer]
    read = prepare(tmp_path / 'home', version, [label, record])
    packet = json.loads(show(read, version, targets=['target'], signals={'root': 'weakened'}, dependencies=deps))
    assert packet['edge_count'] == 40 and len(packet['nodes']) == 22
    assert list(packet['events']) == ['reading']
    assert len(list(paths(packet, 'target'))) == 1024


@pytest.mark.parametrize('bad', [dict(max_bytes=True), dict(max_bytes=524289), dict(targets=[]),
                                 dict(targets=['out', 'out']), dict(targets=['absent']),
                                 dict(signals={'first': 'false'}), dict(dependencies={'out': ['x', 'x']}),
                                 dict(dependencies={'out': [str(i) for i in range(64)]})])
def test_refuse_before_read(bad):
    with pytest.raises(ValueError):
        show(lambda query: pytest.fail('unexpected read'), '3', **bad)


def test_conflicting_attribution_and_role_refusal(reader):
    good = reader(F['query'])
    bad = []

    def edit(*path):
        answer = deepcopy(good)
        bad.append(answer)
        for k in path:
            answer = answer[k]
        return answer

    edit()['agent'] = 'another agent'
    edit()['session'] = 'another session'
    edit()['projector_version'] = '3' if reader.version == '4' else '4'
    edit()['unchecked'] = []
    edit()['interpretation'] = 'false'
    edit('sources', 'reading')['source'] = 'absent'
    edit('sources', 'reading')['position'] = 1
    edit('evidence', 'aux', 'candidate', 'provenance_paths', 0, 0)['event_id'] = 'other'
    edit('sources', 'expire')['recorded_at'] = TIMES[0]
    edit('evidence', 'aux', 'candidate')['supporting_events'] = ['other']
    edit('evidence', 'aux', 'candidate')['recorded_at'] = TIMES[2]
    edit('evidence', 'aux', 'candidate', 'source')['actor_id'] = 'someone'
    edit('evidence', 'aux', 'candidate', 'source', 'config')['session'] = 'another'
    edit('evidence', 'aux', 'candidate', 'verification_basis')['event_ids'] = ['other']
    edit('evidence', 'aux', 'candidate', 'provenance_paths', 0, 1)['event_id'] = 'other'
    conflict = edit('evidence', 'first')
    conflict['candidate']['superseding_events'] = ['expire']
    conflict['ending_relation'].update(event_id='expire', log_position=8)
    invalid = edit('evidence', 'first')
    invalid['candidate']['live_status'] = 'expired'
    invalid['ending_relation']['relation'] = 'expired_at'
    mismatch = edit('evidence', 'revised', 'candidate')
    mismatch['belief_id'] = mismatch['provenance_paths'][0][1]['belief_id'] = 'other'
    copied = edit('evidence', 'aux', 'candidate')
    successor = good['evidence']['revised']['candidate']
    for key in ('source', 'recorded_at', 'occurred_at', 'supporting_events', 'verification_basis'):
        copied[key] = deepcopy(successor[key])
    copied['provenance_paths'][0][1]['event_id'] = 'fix'
    for answer in bad:
        with pytest.raises(ValueError):
            show(lambda _: answer, reader.version)


@pytest.mark.parametrize('version', ['3', '4'])
def test_preserve_opaque_ids_and_unflagged_single_target(tmp_path, version):
    label, record, *_ = submissions()
    record['event_id'] = ' '
    read = prepare(tmp_path / 'home', version, [label, record])
    raw = show(read, version, targets=['aux'], signals={'first': 'withdrawn'},
               dependencies={'aux': []})
    packet = json.loads(raw)
    assert list(packet['events']) == [' '] and packet['selected'] == {'aux': None}
    assert list(packet['nodes']) == ['aux'] and packet['supplied_nodes'] == 2
    assert packet['origin']['unchecked'][0]['location'] == 'projected_as_of'
