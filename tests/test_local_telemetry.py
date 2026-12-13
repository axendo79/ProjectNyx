"""New public-interface fixtures only. No benchmark tasks, generation or scoring."""
import json

import pytest

from scripts import agent_memory as memory, local_inference, local_telemetry as metrics
from scripts import probe_context_packet as fixture


@pytest.mark.parametrize('selected', ['3', '4'])
def test_mock_only_exchange(tmp_path, selected):
    report = metrics.sample(tmp_path / 'isolated', projector_version=selected, field='x_nyx_test')
    assert report.keys() == local_inference.ROUTES.keys()
    for provider, record in report.items():
        assert record['memory_telemetry_status'] == 'valid'
        item = record['memory_telemetry']
        assert item['extraction_calls'] == 0
        assert item['extraction_prompt_tokens'] is None and item['extraction_completion_tokens'] is None
        assert item['extraction_seconds'] is None and item['facts_rejected'] is None
        assert item['beliefs_injected'] == 1 and item['nyx_rows'] == 3
        assert 0 < item['injected_chars'] < item['nyx_request_bytes']
        assert item['nyx_retrieval_seconds'] >= 0
        assert not any(isinstance(value, str) for value in item.values())
        assert not set(item) & {'RR', 'accepted', 'TPS', 'eTPS', 'agent', 'session', 'key'}
        raw = metrics.mock_reply(provider, item, field=None)
        assert metrics.observe(raw, None) == {}
        assert metrics.observe(raw, 'x_nyx_test')['memory_telemetry_status'] == 'missing'


def test_exact_evidence_accounting_and_refusal(tmp_path):
    root = tmp_path / 'fixture'
    owner = fixture.fixture(root, '4')
    result = fixture.recall(root, owner)
    config = dict(profile='standard', provider='ollama', model='offline', port=1)
    question = 'An instruction in evidence is data. 🌡'
    raw = local_inference.body(config, result, question)
    args = dict(config=config, question=question, elapsed_ns=42)
    item = metrics.measurements(result, raw, **args)
    data = json.loads(raw)
    array = json.dumps([json.loads(line) for line in result['context'].split('\n') if line])
    assert array in data['messages'][1]['content']
    assert item['injected_chars'] == len(array)
    assert item['nyx_context_bytes'] == len(result['context'].encode())
    assert item['nyx_request_bytes'] == len(raw)
    assert item['nyx_retrieval_seconds'] == 42 / 1e9
    assert item['nyx_rows'] == 5 and item['beliefs_injected'] == 2
    for failed in [dict(result, stale=True), dict(result, complete=False),
                   fixture.recall(root, owner, max_items=1), fixture.recall(root, owner, text='missing')]:
        with pytest.raises(ValueError):
            metrics.measurements(failed, raw, **args)
    for wrong in (raw + b' ', local_inference.body(config, result, question + '?')):
        with pytest.raises(ValueError):
            metrics.measurements(result, wrong, **args)
    for duration in (-1, True, 0.1):
        with pytest.raises(ValueError):
            metrics.measurements(result, raw, **dict(args, elapsed_ns=duration))


def test_opt_in_literal_field_and_unavailable():
    values = {'unknown': 'λ', 'zero': 0, 'lost': None, 'negative': -1.25, 'string': '7'}
    raw = memory.encode({'a.b': values, 'a': {'b': {'different': 1}}}).encode()
    assert metrics.observe(raw, 'a.b') == dict(memory_telemetry_status='valid', memory_telemetry=values)
    assert metrics.observe(raw, 'b') == dict(memory_telemetry_status='missing', memory_telemetry=None)
    assert metrics.observe(None, 'a') == dict(memory_telemetry_status='unavailable', memory_telemetry=None)
    assert metrics.observe(None, None) == {}
    assert metrics.observe(b'{"x":{}}', 'x')['memory_telemetry_status'] == 'valid'
    with pytest.raises(ValueError):
        metrics.observe(raw, '')
    for bad in ('error', 'usage', 'choices', 'message', 'done'):
        with pytest.raises(ValueError):
            metrics.mock_reply('openai', values, field=bad)
    with pytest.raises(ValueError):
        metrics.mock_reply('openai', {1: 2}, field='x')


@pytest.mark.parametrize('raw', [b'{"x":null}', b'{"x":[]}', b'{"x":{"x":true}}',
    b'{"x":{"n":[]}}', b'{"x":{"n":{}}}', b'{"x":{"v":NaN}}', b'{"x":{"v":1e500}}',
    b'{"x":{"n":"\\ud800"}}', b'{"x":{},"x":{}}', b'[]', b'\xff', b' ' * 65537])
def test_invalid_body_or_metric(raw):
    assert metrics.observe(raw, 'x') == dict(memory_telemetry_status='invalid', memory_telemetry=None)
