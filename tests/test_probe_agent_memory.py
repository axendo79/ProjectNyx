"""Offline public fixtures. No quality or timing thresholds."""
import pytest

from scripts import probe_agent_memory as probe


@pytest.mark.parametrize('projector_version', ['3', '4'])
@pytest.mark.parametrize('late,first', [(False, False), (True, False), (False, True)])
def test_retrieval_controls_and_context_pressure(tmp_path, projector_version, late, first):
    sample = probe.run(tmp_path / 'sample', projector_version=projector_version, count=2,
                       repeat=1, late=late, first=first, budgets=[0, 520, 840, 2048])
    assert sample['events'] == 14 and sample['checkpoint_bytes'] > 0
    assert sample['peak_read_python_bytes'] > 0
    assert sample['recovery'] == dict(candidates=8, events=14, cutoff=10 if late else 2, equal=True)
    scores = sample['methods']
    assert set(scores) == {'dictionary', 'sqlite', 'fts5', 'chronological', 'nyx'}
    for method, result in scores.items():
        assert result['endings_match']
        assert result['live']['correct'] == 3
        assert result['live']['exact'] == (method in ('dictionary', 'sqlite', 'nyx'))
        contexts = result['contexts']
        assert contexts['natural/0']['returned'] == 0
        assert contexts['preferred/520']['target']
        assert not contexts['reversed/520']['target']
        assert contexts['preferred/520']['truncated']
        for label, score in contexts.items():
            assert 0 <= score['utf8_bytes'] <= int(label.split('/')[1])
        if method == 'chronological':
            assert contexts['natural/520']['first'] == ('fix' if late else 'c1')
            assert contexts['natural/840']['target'] == late
        elif method == 'fts5':
            assert result['live']['returned'] == 4
        else:
            assert contexts['natural/520']['first'] == ('fix' if first else 'alt')
            assert contexts['natural/840']['target'] == first
            assert contexts['recent/840']['target'] == late
            assert contexts['natural/2048']['exact']
            assert not contexts['natural/2048']['truncated']


@pytest.mark.parametrize('projector_version', ['3', '4'])
def test_full_history_digest_trial_preserves_failure_reports(tmp_path, projector_version):
    original = probe.audit.digest
    sample = probe.historical(tmp_path / 'trial', projector_version=projector_version, count=6, repeat=2)
    assert probe.audit.digest is original
    assert sample['inventory']['lineage_headers'] == 6
    assert sample['cache']['hits'] > 0
    assert sample['cache']['currsize'] <= 256
    assert 'lineage' in sample['corruption']['missing_old_header']
    assert 'coverage' in sample['corruption']['altered_index']


def test_score_requires_whole_evidence_and_retained_multiplicity(tmp_path):
    from contextlib import closing
    from copy import deepcopy
    from unittest.mock import patch
    from scripts import agent_memory as client

    root = tmp_path / 'sample'
    owner = client.identity('agent', '3')
    client.administer(root, owner, 'init')
    clock = [None]
    with closing(client.Service(root, owner, 'survey', writable=True)) as svc, patch.object(
            probe.writer, 'clock_now', lambda: clock[0]):
        rows, _ = probe.populate(svc, 1, False, False, clock)
    gold = [r for r in rows if r['text'] == 'Harbor']

    def scores(changed):
        methods = {'dictionary': lambda: gold, 'nyx': lambda: changed}
        return probe.compare(methods, 1, [520])['nyx']

    by_id = {r['candidate_id']: r for r in deepcopy(gold)}
    old, bad = by_id['old'], by_id['bad']
    assert scores(gold)['endings_match']
    assert not scores(gold + [bad])['endings_match']
    for key, value in [('target_candidate_id', 'temp'), ('log_position', 2)]:
        changed = dict(bad, ending=dict(bad['ending'], **{key: value}))
        assert not scores([changed if r['candidate_id'] == 'bad' else r for r in gold])['endings_match']
    bad['live_status'] = 'live'
    assert not scores(list(by_id.values()))['endings_match']
    for changed in (dict(old, value='0m'), dict(old, support=[dict(old['support'][0], source='wrong')])):
        result = scores([changed if r['candidate_id'] == 'old' else r for r in gold])
        assert not result['contexts']['preferred/520']['target']
