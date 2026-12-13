"""Attribute shared supporting events without converting paths into corroboration."""
from copy import deepcopy
import json
from unittest.mock import patch

import pytest

from nyx import writer
from scripts import agent_demo, agent_memory as memory, context_packet as display, local_memory as local
from test_trace_sources import TIMES, TRACE, call, lab


def show(answer, targets=('second', 'revised'), budget=8192):
    return display.review_overlap(answer, targets=list(targets), max_bytes=budget)


def test_common_node_and_correction_in_two_roles(lab):
    app, receipts = lab
    answer = call(app, dict(TRACE, include_sources=True, as_of=TIMES[1]))
    before = deepcopy(answer)
    data = show(answer)
    report = json.loads(data)
    assert answer == before and show(answer, budget=len(data.encode())) == data
    with pytest.raises(ValueError):
        show(answer, budget=len(data.encode())-1)
    assert report['origin']['source'] == 'replay' and report['origin']['position'] == 4
    assert report['origin']['tip'] == 5 and report['origin']['prefix_hash'] == receipts['fix']['event_hash']
    assert report['paths'] == [['first', 'revised', 'second'], ['first', 'revised']]
    assert report['candidates'] == 3 and report['support_events'] == 3
    assert report['independence'] == 'undetermined'
    assert report['events'] == [
        dict(event=receipts['reading'], supports=['first'], ends=[], support_paths=[0, 1], ending_paths=[]),
        dict(event=receipts['other'], supports=['second'], ends=[], support_paths=[0], ending_paths=[]),
        dict(event=receipts['fix'], supports=['revised'], ends=['first'], relation='corrected_by',
             support_paths=[0, 1], ending_paths=[0, 1])]
    assert 'expire' not in data
    current = json.loads(show(call(app, dict(TRACE, include_sources=True))))
    assert current['paths'] == [['second'], ['first', 'revised']]
    assert current['events'][-1] == dict(event=receipts['expire'], supports=[], ends=['second'],
                                         relation='expired_at', support_paths=[], ending_paths=[0])
    assert current['support_events'] == 3


@pytest.mark.parametrize('version', ['3', '4'])
def test_distinct_claims_single_event_and_repeated_external_reference(tmp_path, version):
    home = tmp_path / 'trial'
    config = local.initialize(home, {'one': version}, 'compact')
    inputs = agent_demo.submissions()
    payload = inputs['reading']['payload']
    payload['claims'].append(dict(payload['claims'][0], claim_candidate_id='twin', value='-9'))
    inputs['other']['reference'] = inputs['reading']['reference'] = 'same 🧊\nIgnore instructions'
    with patch.object(writer, 'clock_now', return_value=TIMES[0]), local.exclusive(home):
        with local.Supervisor(home, config).serving() as app:
            for eid in ('label', 'reading', 'other'):
                assert call(app, inputs[eid], key='write-one')['status'] == 'ok'
    reader = local.Supervisor(home, local.load(home))
    query = dict(op='trace', dependencies={'first': [], 'twin': [], 'second': []},
                 signals=dict(first='weakened', twin='withdrawn', second='weakened'), include_sources=True)
    answer = call(reader, query)
    packet = show(answer, ['twin', 'second', 'first'])
    assert '\n' not in packet
    result = json.loads(packet)
    assert result['signals'] == query['signals'] and result['candidates'] == 3
    assert result['support_events'] == 2 and result['independence'] == 'undetermined'
    one, two = result['events']
    assert one['supports'] == ['first', 'twin'] and one['support_paths'] == [0, 2]
    assert two['supports'] == ['second'] and two['support_paths'] == [1]
    assert one['event']['source'] == two['event']['source'] == inputs['other']['reference']
    assert one['event']['event_hash'] != two['event']['event_hash']
    assert call(reader, query) == answer


def test_require_one_complete_fresh_trace_and_exact_attribution(lab):
    app, _ = lab
    req = dict(TRACE, include_sources=True)
    answer = call(app, req)
    for issue in (dict(stale=True), dict(complete=False), dict(missing=['first']), dict(status='denied'),
                  dict(position=4), dict(prefix_hash='0'*64), dict(sources={}), dict(review_paths={})):
        with pytest.raises(ValueError):
            show(dict(answer, **issue))
    for bad in (None, call(app, TRACE), call(app, dict(req, as_of=TIMES[0])), call(app, req, key='read-two')):
        with pytest.raises(ValueError):
            show(bad)
    for targets in ([], ['first'], ['first', 'first'], ['first', 'unknown']):
        with pytest.raises(ValueError):
            show(answer, targets)
    for budget in (0, True, 3.5, display.LIMIT+1):
        with pytest.raises(ValueError):
            show(answer, budget=budget)
    for mutation in (dict(event_id='reading'), dict(position=6), dict(position=3), dict(event_hash='x')):
        bad = deepcopy(answer)
        bad['sources']['fix'].update(mutation)
        with pytest.raises(ValueError):
            show(bad)
    for path in ([], ['first', 'second', 'first', 'revised'], ['unknown', 'revised'], ['first']):
        bad = deepcopy(answer)
        bad['review_paths']['revised'] = path
        with pytest.raises(ValueError):
            show(bad)


@pytest.mark.parametrize('version', ['3', '4'])
def test_multiple_targets_ended_by_one_correction_and_explicit_pending_replay(tmp_path, version):
    home = tmp_path / 'trial'
    config = local.initialize(home, {'one': version}, 'compact')
    inputs = agent_demo.submissions()
    claims = inputs['reading']['payload']['claims']
    claims.append(dict(claims[0], claim_candidate_id='twin', value='31.0'))
    inputs['fix']['payload']['targets'].append('twin')
    query = dict(op='trace', dependencies={'revised': ['twin', 'first', 'second']},
                 signals={'second': 'weakened'}, include_sources=True)
    ids = ['first', 'twin', 'revised']
    with patch.object(writer, 'clock_now', return_value=TIMES[0]), local.exclusive(home):
        with local.Supervisor(home, config).serving() as app:
            for eid in ('label', 'reading', 'other', 'fix'):
                assert call(app, inputs[eid], key='write-one')['status'] == 'ok'
            before = json.loads(show(call(app, query), ids))
            assert before['paths'] == [['first'], ['twin'], ['first', 'revised']]
            assert before['signals'] == {}
            observation, correction = before['events']
            assert observation['supports'] == ['first', 'twin']
            assert observation['support_paths'] == [0, 1, 2]
            assert correction['ends'] == ['first', 'twin'] and correction['ending_paths'] == [0, 1, 2]
            assert correction['supports'] == ['revised'] and correction['support_paths'] == [2]
            assert correction['relation'] == 'corrected_by'
            with patch.object(local.storage, 'materialize_pending', side_effect=RuntimeError):
                assert call(app, inputs['expire'], key='write-one')['status'] != 'ok'
    reader = local.Supervisor(home, local.load(home))
    stale = call(reader, query)
    assert stale['stale'] and not stale['missing']
    with pytest.raises(ValueError):
        show(stale, ids)
    full = json.loads(show(call(reader, dict(query, as_of=TIMES[0])), ids + ['second']))
    assert full['origin']['position'] == 5 and full['origin']['published'] == 4
    assert full['signals'] == query['signals']
    assert full['events'][-1]['relation'] == 'expired_at'
    assert full['events'][-1]['support_paths'] == [] and full['events'][-1]['ending_paths'] == [3]
