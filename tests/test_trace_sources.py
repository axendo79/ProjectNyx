"""Review supporting and ending events in the selected verified prefix."""
from unittest.mock import patch

import pytest

from nyx import storage, writer
from scripts import agent_demo, agent_memory as memory, local_memory as local, local_transport as wire


TIMES = ['2026-11-10T03:00:00Z', '2026-11-10T04:00:00Z', '2026-11-10T05:00:00Z']
TRACE = dict(op='trace', dependencies={'revised': ['first'], 'second': ['revised'], 'first': ['second']})


def call(app, req, session='visit', key='read-one'):
    token = local.keyfile(app.home / 'keys' / (key + '.key'))
    return app.dispatch(token, memory.encode(dict(agent='one', session=session, request=req)).encode())


@pytest.fixture(params=['3', '4'])
def lab(tmp_path, request):
    home = tmp_path / 'lab'
    config = local.initialize(home, {'one': request.param, 'two': '4'}, 'compact')
    inputs = agent_demo.submissions()
    receipts = {}
    with patch.object(writer, 'clock_now', return_value=TIMES[0]) as clock:
        with local.exclusive(home), local.Supervisor(home, config).serving() as app:
            for position, eid in enumerate(('label', 'reading', 'other', 'fix', 'expire'), 1):
                i = max(0, position-3)
                clock.return_value = TIMES[i]
                session = ('am', 'pm', 'night')[i]
                answer = call(app, inputs[eid], session, 'write-one')
                event = answer['committed']
                assert event['recorded_at'] == TIMES[i]
                receipts[eid] = dict(event_id=eid, event_hash=event['event_hash'], position=position,
                                     session=session, source=inputs[eid]['reference'], recorded_at=TIMES[i])
    return local.Supervisor(home, local.load(home)), receipts


def test_prefix_bound_sources_after_restart(lab):
    app, receipts = lab
    for i, expected in enumerate([['reading', 'other'], ['reading', 'other', 'fix'],
                                  ['reading', 'other', 'fix', 'expire']]):
        query = dict(TRACE, as_of=TIMES[i])
        original = call(app, query)
        assert original['status'] == 'ok' and 'sources' not in original
        assert wire.encode(call(app, dict(query, include_sources=False))) == wire.encode(original)
        enriched = call(app, dict(query, include_sources=True))
        assert enriched.pop('sources') == {eid: receipts[eid] for eid in expected}
        assert wire.encode(enriched) == wire.encode(original)
        assert enriched['position'] == i+3 and enriched['tip'] == 5
        assert enriched['missing'] == (['revised'] if not i else [])
        if i == 1:
            assert enriched['review_paths']['second'] == ['first', 'revised', 'second']
    live = call(app, dict(TRACE, include_sources=True))
    assert live['complete'] and live['sources'] == {eid: receipts[eid] for eid in expected}
    assert live['evidence']['second']['ending_relation']['event_id'] == 'expire'
    assert live['interpretation'] == 'Possible loss of support. Falsity is undetermined.'


def test_missing_middle_and_role_limits(lab):
    app, receipts = lab
    for signal in ('weakened', 'withdrawn'):
        req = dict(TRACE, include_sources=True, as_of=TIMES[0], signals={'first': signal})
        result = call(app, req)
        assert result['review_paths'] == {'first': ['first']}
        assert not result['complete'] and result['missing'] == ['revised']
        assert result['sources'] == {eid: receipts[eid] for eid in ('reading', 'other')}
    for key in ('read-two', 'write-two', 'operator'):
        assert call(app, req, key=key) == wire.refusal('denied')
    for bad in (None, 1, 'true', [], {}):
        assert call(app, dict(TRACE, include_sources=bad)) == wire.refusal('error')
    assert call(app, dict(req, dependencies={str(i): [] for i in range(65)})) == wire.refusal('limit')
    limited = len(wire.encode(call(app, TRACE)))
    with patch.object(wire, 'OUTPUT', limited):
        assert wire.response(call(app, TRACE))[0] == 200
        code, body = wire.response(call(app, dict(TRACE, include_sources=True)))
        assert code == 413 and b'sources' not in body and b'fixture' not in body


def test_unpublished_ending_and_explicit_replay(tmp_path):
    home = tmp_path / 'lab'
    for version in ('3', '4'):
        root = home.with_name(version)
        config = local.initialize(root, {'one': version}, 'compact')
        data = agent_demo.submissions()
        with local.exclusive(root), local.Supervisor(root, config).serving() as app:
            for eid in ('label', 'reading'):
                assert call(app, data[eid], key='write-one')['status'] == 'ok'
            with patch.object(storage, 'materialize_pending', side_effect=RuntimeError):
                assert call(app, data['fix'], key='write-one')['uncertain_index'] == 0
            assert app.stopping
        with local.exclusive(root), local.Supervisor(root, local.load(root)).serving() as app:
            retry = call(app, data['fix'], key='write-one')
            assert retry.get('retry'), retry
            query = dict(op='trace', dependencies={'revised': ['first']}, include_sources=True)
            published = call(app, query)
            assert published['stale'] and not published['complete']
            assert published['missing'] == ['revised'] and set(published['sources']) == {'reading'}
            replay = call(app, dict(query, as_of=retry['committed']['recorded_at']))
            assert replay['complete'] and replay['position'] == 3 and replay['published'] == 2
            assert replay['sources']['fix']['event_hash'] == retry['committed']['event_hash']
            assert call(app, query) == published


def test_inconsistent_attribution_fails_closed(lab, monkeypatch):
    app, _ = lab
    query = dict(TRACE, as_of=TIMES[1], include_sources=True)
    real = memory.attribution
    for mutation in (None, dict(event_id='other'), dict(position=5), dict(position=3)):
        def substitute(db, owner):
            sources = real(db, owner)
            if mutation is None:
                del sources['fix']
            else:
                sources['fix'].update(mutation)
            return sources
        monkeypatch.setattr(memory, 'attribution', substitute)
        assert call(app, query) == wire.refusal('unavailable')


def test_ending_must_name_this_candidate(lab, monkeypatch):
    app, _ = lab
    original = memory.View.candidate

    def altered(view, node):
        entry = original(view, node)
        if node == 'first':
            entry['ending_relation']['target_candidate_id'] = 'second'
        return entry

    monkeypatch.setattr(memory.View, 'candidate', altered)
    assert call(app, dict(TRACE, include_sources=True)) == wire.refusal('unavailable')
