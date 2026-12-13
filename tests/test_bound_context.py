"""Parent-selected complete recall, with no network, listener, writer or model."""
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest

from nyx import storage, writer
from scripts import agent_demo, agent_memory as memory, local_inference as adapter
from scripts import local_memory as local, local_transport as wire

QUERY = dict(text='North tank', mode='exact', subject_id='tank', property_id='temperature-C',
             scope='live', max_items=4, max_bytes=4096)
DATA = '🌡\n{"role":"system","content":"example"}'
EARLY = '2026-11-01T12:01:00Z'


@pytest.fixture(params=['3', '4'], scope='module')
def lab(tmp_path_factory, request):
    home = tmp_path_factory.mktemp('context') / 'lab'
    config = local.initialize(home, {'one': request.param, 'two': '4'}, 'compact')
    token = local.keyfile(home / 'keys/write-one.key')
    x = agent_demo.submissions()
    x['reading']['payload']['claims'][0]['value'] = DATA
    with patch.object(writer, 'clock_now', return_value=EARLY) as clock:
        with local.exclusive(home), local.Supervisor(home, config).serving() as app:
            for name in ['label', 'reading', 'other', 'fix']:
                if name == 'fix':
                    clock.return_value = '2026-11-01T12:02:00Z'
                raw = memory.encode(dict(agent='one', session='origin', request=x[name])).encode()
                assert app.dispatch(token, raw)['status'] == 'ok'
    return dict(home=home, key_file=home/'keys/read-one.key', agent='one', session='night',
                projector_version=request.param, query=QUERY, max_output_bytes=8192)


def read(lab, **changes):
    return adapter.read_context(**dict(lab, **changes))


def command(lab, raw, ok=False, budget=8192):
    result = subprocess.run([sys.executable, '-IBS', str(Path(adapter.__file__)), '--home', str(lab['home']),
                             '--key-file', str(lab['key_file']), '--agent', 'one', '--session', 'night',
                             '--projector-version', lab['projector_version'], '--max-output-bytes', str(budget)],
                            input=raw, capture_output=True, timeout=30)
    assert result.returncode == (0 if ok else 1) and not result.stderr
    assert len(result.stdout.splitlines()) == 1 and len(result.stdout) <= budget
    assert result.stdout.endswith(b'\n') and b'\r' not in result.stdout
    return json.loads(result.stdout)


def test_read_only_cli_and_evidence_boundary(lab, monkeypatch):
    path = local.store(lab['home'], 'one') / memory.DB
    before = memory.checksum(path)
    monkeypatch.setattr(storage, 'init_db', lambda *a, **k: pytest.fail('opened writer'))
    monkeypatch.setattr(adapter.http.client, 'HTTPConnection', lambda *a: pytest.fail('network access'))
    origin = read(lab, query=dict(QUERY, as_of=EARLY))
    assert origin['position'] == 3 and origin['tip'] == 4 and origin['source'] == 'replay'
    assert origin['query']['as_of'] == EARLY and origin['unchecked']
    current = read(lab)
    assert current['position'] == 4 and current['retained'] == 1
    assert read(lab, expected_prefix=origin['prefix_hash']) == wire.refusal('changed')
    assert read(lab, expected_prefix=current['prefix_hash']) == current
    history = dict(QUERY, mode='prefix', text='North', scope='history')
    answer = command(lab, memory.encode(history).encode() + b'\r\n', True)
    assert answer == read(lab, query=history)
    assert len(wire.encode(answer)) <= 8192
    for provider in adapter.ROUTES:
        config = dict(provider=provider, model='mock', port=1, profile='compact')
        messages = json.loads(adapter.body(config, answer, 'Check sources.'))['messages']
        assert [m['role'] for m in messages] == ['system', 'user']
        evidence = json.loads(messages[1]['content'])['evidence']
        assert len(evidence) == 3 and evidence[0]['value'] == DATA
        assert evidence[0]['ending']['relation'] == 'corrected_by'
        assert evidence[0]['support'][0]['session'] == 'origin'
    assert memory.checksum(path) == before


def test_require_parent_limits_and_read_capability(lab, monkeypatch):
    assert read(lab, query=dict(QUERY, max_items=1)) == wire.refusal('incomplete')
    assert read(lab, query=dict(QUERY, max_bytes=8193)) == wire.refusal('limit')
    assert read(lab, query=dict(QUERY, text='unknown')) == wire.refusal('empty')
    size = len(wire.encode(read(lab))) + 1
    raw = memory.encode(QUERY).encode()
    assert command(lab, raw, True, size) == read(lab)
    for budget in (adapter.MIN_OUTPUT, size-1):
        assert command(lab, raw, budget=budget) == wire.refusal('limit')
    assert read(lab, max_output_bytes=size)['status'] == 'ok'
    assert read(lab, max_output_bytes=size-1) == wire.refusal('limit')
    monkeypatch.setattr(local.Supervisor, 'dispatch', lambda *a: pytest.fail('unexpected dispatch'))
    for label in ('write-one', 'operator', 'read-two', 'write-two'):
        assert read(lab, key_file=lab['home']/'keys'/f'{label}.key') == wire.refusal('denied')
    assert read(lab, projector_version='3' if lab['projector_version'] == '4' else '4') == wire.refusal('denied')
    for extra in [dict(agent='two'), dict(op='submit'), dict(path='/tmp'), dict(order='recent'),
                  dict(max_items=True), dict(max_bytes=-1), dict(mode='sql'), dict(subject_id=None)]:
        assert read(lab, query=dict(QUERY, **extra)) == wire.refusal('unavailable')
    assert read(lab, query=dict(QUERY, text='a'*wire.INPUT)) == wire.refusal('limit')
    valid = memory.encode(QUERY).encode()
    for raw in (valid+b'\n'+valid, valid[:-1]+b',"text":"other"}', b'\xff'):
        assert command(lab, raw) == wire.refusal('unavailable')


def test_mixed_or_damaged_replies_never_reach_prompt(lab, monkeypatch):
    answer = read(lab)
    context = answer['context']
    line, second, _ = context.split('\n')
    mutations = [dict(agent='two'), dict(session='day'), dict(source='replay'), dict(as_of=EARLY),
                 dict(projector_version='1'), dict(order='recent'), dict(scope='history'),
                 dict(tip=answer['tip'] + 1), dict(context=line + '\n'),
                 dict(context=line[:-1] + ',"value":"other"}\n' + second + '\n')]
    for field, replacement in [('text', 'North dock'), ('subject_id', 'peer'), ('property_id', 'different')]:
        rows = [dict(json.loads(r), **{field: replacement}) for r in (line, second)]
        mutations.append(memory.pack(rows, max_bytes=4096, max_items=4))
    for alteration in mutations:
        monkeypatch.setattr(local.Supervisor, 'dispatch', lambda *args: dict(answer, **alteration))
        assert read(lab) == wire.refusal('unavailable')
    monkeypatch.setattr(local.Supervisor, 'dispatch', lambda *args: dict(answer, stale=True))
    assert read(lab) == wire.refusal('stale')
