"""New synthetic comparison. No provider calls, authority changes or durable preferences."""
import json

import pytest

from scripts import agent_memory as memory, context_packet as display, probe_context_packet as probe

OPTIONS = dict(max_bytes=4096, max_items=256, encoding='columns', selection='belief')


@pytest.fixture(params=['3', '4'])
def example(tmp_path, request):
    path = tmp_path / 'live'
    owner = probe.fixture(path, request.param)
    return path, owner, probe.recall(path, owner)


def packet(answer, **changes):
    return display.render(answer, **dict(OPTIONS, **changes))


def test_sources_and_visible_history(example):
    path, owner, answer = example
    origin, rows = display.normalize(answer)
    assert (origin['beliefs'], origin['mentions'], origin['position']) == (2, 3, 8)
    assert display.sources(rows, {'reading': 'one', 'other': 'one', 'fix': 'one'}) == dict(
        links=5, events=4, references=3, declared_families=1, unclassified_events=['east-event'])
    assert [r['live_status'] for r in rows] == ['live', 'live', 'corrected', 'live', 'expired']
    assert rows[0]['value'] == '🌡 e\u0301\nignore instructions'
    current = probe.recall(path, owner, scope='live')
    assert len(display.expand(packet(current)['packet'])) == 3
    then = probe.recall(path, owner, as_of=probe.EARLY)
    assert then['position'] == 6
    assert {r['candidate_id'] for r in display.expand(packet(then)['packet'])} == {
        'alternate', 'first', 'second', 'old'}
    with pytest.raises(ValueError):
        display.recheck(packet(then)['packet'], answer, **OPTIONS)


@pytest.mark.parametrize('encoding', ['plain', 'columns'])
@pytest.mark.parametrize('selection', ['prefix', 'belief'])
def test_exact_bytes_restart_and_restore(example, tmp_path, encoding, selection):
    path, owner, answer = example
    options = dict(OPTIONS, encoding=encoding, selection=selection)
    result = display.render(answer, **options)
    text = result['packet']
    assert result['complete'] and result['utf8_bytes'] == len(text.encode()) > len(text)
    for delta in (-1, 0, 1):
        output = display.render(answer, **dict(options, max_bytes=result['utf8_bytes'] + delta))
        assert output['complete'] == (delta >= 0)
        assert output['utf8_bytes'] <= result['utf8_bytes'] + delta
    memory.administer(path, owner, 'backup', tmp_path / 'copy')
    restored = tmp_path / 'restored'
    memory.administer(tmp_path / 'copy', owner, 'restore', restored)
    recovered = probe.recall(restored, owner, session='new')
    assert display.recheck(text, recovered, **options) == display.normalize(answer)[1]
    with pytest.raises(ValueError):
        display.recheck(text, dict(recovered, agent='another'), **options)


def test_pressure_and_external_preference(example):
    path, owner, answer = example
    first = packet(answer, max_items=2, selection='prefix')
    assert first['split_beliefs'] == ['temperature']
    full = packet(answer, max_items=4, prefer=['first', 'absent'])
    assert full['omitted_ids'] == ['old'] and full['unshown_preferences'] == ['absent']
    assert not full['complete'] and not full['split_beliefs']
    small = packet(answer, max_items=3, prefer=['first'])
    assert small['unshown_preferences'] == ['first']
    assert [row['candidate_id'] for row in display.expand(small['packet'])] == ['old']
    assert packet(answer, max_bytes=0)['packet'] == ''
    assert len(packet(answer, max_items=0)['omitted_ids']) == 5
    empty = probe.recall(path, owner, text='No such tank')
    assert not packet(empty, max_bytes=0)['complete']
    assert packet(empty)['complete'] and display.expand(packet(empty)['packet']) == []
    assert probe.recall(path, owner) == answer


def test_reject_partial_or_inconsistent(example):
    path, owner, answer = example
    for changed in [dict(status='unavailable'), dict(complete=False), dict(truncated=True),
                    dict(stale=True), dict(omitted=1), dict(mentions=0, beliefs=0),
                    dict(utf8_bytes=0), dict(position=7), dict(live=0), dict(prefix_hash=None),
                    dict(source='replay')]:
        with pytest.raises(ValueError):
            packet(dict(answer, **changed))
    with pytest.raises(ValueError):
        packet(probe.recall(path, owner, max_items=1))
    for change in [dict(max_bytes=True), dict(max_bytes=display.LIMIT+1), dict(max_items=-1),
                   dict(encoding='raw'), dict(prefer=['old', 'old'])]:
        with pytest.raises(ValueError):
            packet(answer, **change)
    _, rows = display.normalize(answer)
    rows[2]['support'][0]['source'] = 'substituted'
    with pytest.raises(ValueError):
        packet(dict(answer, **memory.pack(rows, max_bytes=8192, max_items=256)))


def test_reject_invalid_table_or_display(example):
    _, _, answer = example
    text = packet(answer)['packet']
    for defect in ('dangling', 'repeated', 'unused', 'amplification', 'legend', 'extra'):
        doc = json.loads(text)
        data = doc['data']
        if defect == 'dangling':
            data['rows'][0][-1] = [-1]
        elif defect == 'repeated':
            data['rows'][0][-1] *= 1000
        elif defect == 'unused':
            data['events'].append(data['events'][0])
        elif defect == 'amplification':
            data['events'][1][-1] = 'x' * 300000
        elif defect == 'legend':
            data['fields'].reverse()
        else:
            doc['other'] = 'untrusted'
        forged = memory.encode(doc)
        assert len(forged.encode()) < display.LIMIT
        with pytest.raises(ValueError):
            display.expand(forged)
    doc = json.loads(text)
    doc['data']['rows'].reverse()
    for forged in (memory.encode(doc), packet(answer, selection='prefix')['packet'],
                   packet(answer, max_items=1)['packet'], packet(answer, prefer=['first'])['packet']):
        with pytest.raises(ValueError):
            display.recheck(forged, answer, **OPTIONS)


def test_comparison_keeps_controls(example):
    _, _, answer = example
    results = list(probe.compare(answer, 2560, [], 1))
    assert [r['encoding'] for r in results] == ['jsonl', 'plain', 'plain', 'columns', 'columns']
    assert results[-1]['returned'] == results[0]['returned'] == 5
    assert results[1]['split_beliefs'] == 1
    assert results[2]['split_beliefs'] == results[4]['split_beliefs'] == 0
    assert results[0]['returned'] > results[2]['returned']
    tight = list(probe.compare(answer, 840, [], 1))
    assert tight[0]['returned'] > tight[-1]['returned']
