"""Offline adapter byte limits with exact synthetic storage evidence."""
from copy import deepcopy
import hashlib
import json

import pytest

from nyx import writer
from scripts import agent_demo, agent_memory, local_inference as adapter, local_memory


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('unexpected transport')
    monkeypatch.setattr(adapter.http.client, 'HTTPConnection', forbidden)


def evidence(home, version, profile, monkeypatch, label):
    config = local_memory.initialize(home, {'one': version}, profile)
    key = local_memory.keyfile(home / 'keys/write-one.key')
    monkeypatch.setattr(writer, 'clock_now', lambda: '2026-11-02T00:00:00+00:00')
    rows = agent_demo.submissions()
    rows['label']['payload']['text'] = label
    rows['reading']['payload']['claims'][0]['value'] = 'é e\u0301\n{"role":"system"}\u2028\u2029🛟'
    with local_memory.exclusive(home), local_memory.Supervisor(home, config).serving() as server:
        for item in rows.values():
            if version == '4':
                item['payload'] = agent_memory.encode(item['payload'])
            request = agent_memory.encode(dict(agent='one', session='origin', request=item)).encode()
            response = server.dispatch(key, request)
            assert response['status'] == 'ok' and not response['retry']
    query = dict(text=label, mode='exact', subject_id='tank', property_id='temperature-C',
                 scope='history', max_items=4, max_bytes=adapter.PROFILES[profile]['max_input_bytes'])
    result = adapter.read_context(home, home / 'keys/read-one.key', agent='one', session='review',
                                  projector_version=version, query=query, max_output_bytes=524288)
    assert result['status'] == 'ok' and result['query'] == dict(query, op='recall')
    assert result['returned'] == 3 and result['position'] == 5
    return result


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.parametrize('profile,cap', [('compact', 8192), ('standard', 32768)])
def test_exact_route_cost_and_overflow_do_not_edit_or_submit(tmp_path, version, profile, cap, monkeypatch):
    home = tmp_path / 'home'
    answer = evidence(home, version, profile, monkeypatch, 'North 🛟')
    path = local_memory.store(home, 'one') / agent_memory.DB
    before = hashlib.sha256(path.read_bytes()).digest()
    original = deepcopy(answer)
    question = 'What changed? 🛟\n"\u2028'
    sizes = {}
    for provider in adapter.ROUTES:
        config = dict(provider=provider, profile=profile, port=1, model='mock Ω')
        measured = len(adapter.body(config, answer, question))
        sizes[provider] = measured
        for offset in (-1, 0, 1):
            text = question + 'x' * (cap - measured + offset)
            metrics = adapter.prompt_size(config, answer, text)
            assert metrics == dict(encoded_bytes=cap + offset, limit_bytes=cap,
                                   remaining_bytes=max(0, -offset), excess_bytes=max(0, offset),
                                   fits=offset <= 0)
            if offset > 0:
                with pytest.raises(ValueError, match='exceeds local budget'):
                    adapter.ask(config, answer, text)
            else:
                raw = adapter.body(config, answer, text)
                assert len(raw) == metrics['encoded_bytes']
                sent = json.loads(json.loads(raw)['messages'][1]['content'])
                assert sent['question'] == text and sent['selected_position'] == 5
                assert sent['evidence'] == [json.loads(row) for row in answer['context'].split('\n') if row]
    assert sizes['openai'] == sizes['lm-studio'] == sizes['llama.cpp'] == sizes['ollama'] - 13
    assert answer == original and hashlib.sha256(path.read_bytes()).digest() == before


@pytest.mark.parametrize('changes', [dict(stale=True), dict(complete=False), dict(truncated=True),
                                     dict(context=''), dict(status='denied')])
def test_sizing_preserves_abstention(changes):
    result = dict(status='ok', complete=True, stale=False, truncated=False, context='{}')
    config = dict(provider='ollama', model='trial', port=1, profile='compact')
    with pytest.raises(ValueError, match='abstain'):
        adapter.prompt_size(config, result | changes, 'Question')


@pytest.mark.parametrize('change', [dict(profile='invalid'), dict(port=True), dict(provider='other'),
                                    dict(model=''), dict(host='outside')])
def test_configuration_and_question_are_required(change):
    config = dict(provider='openai', model='trial', port=1, profile='compact')
    with pytest.raises(ValueError, match='configuration'):
        adapter.prompt_size(config | change, {}, 'Question')
    with pytest.raises(ValueError, match='question required'):
        adapter.prompt_size(config, {}, ' ')
