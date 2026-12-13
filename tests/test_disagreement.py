"""Check the invented history independently of the experimental display order."""
import pytest

from scripts import probe_disagreement as study
from scripts.agent_memory import encode
from scripts.context_packet import normalize, sources


@pytest.fixture(scope='module', params=['3', '4'])
def views(tmp_path_factory, request):
    root = tmp_path_factory.mktemp('pairs') / 'history'
    return dict(study.answers(root, request.param, 1, False))


def test_tied_replay_exact_provenance_and_endings(views):
    expected = {'a-old': ('east', 'station'), 'a-copy': ('east', 'station'),
                'a-error': ('west', 'survey'), 'a-revised': ('north', 'survey'),
                'b-flag': (False, 'unknown'), 'b-zero': (0, 'team-b'),
                'b-temp': ('unknown', 'notice'), 'site-0': ('north', 'repeat')}
    for view, answer in views.items():
        origin, rows = normalize(answer)
        assert (origin['mentions'], origin['beliefs']) == (4, 3)
        assert origin['position'] == (13 if view == 'early' else 15)
        excluded = {'live': {'a-error', 'b-temp'}, 'history': set(), 'early': {'a-revised'}}
        assert {r['candidate_id'] for r in rows} == expected.keys() - excluded[view]
        for row in rows:
            cid = row['candidate_id']
            value, source = expected[cid]
            assert encode(row['value']) == encode(value)
            event, = row['support']
            assert (event['event_id'], event['source'], event['session']) == ('e-' + cid, source, 'recording')
            assert event['recorded_at'] == (study.LATE if cid == 'a-revised' else study.EARLY)
            if view == 'history' and cid in ('b-temp', 'a-error'):
                end = row['ending']
                assert (end['event_id'], end['relation'], end['log_position']) == (
                    ('e-expire', 'expired_at', 15) if cid == 'b-temp' else ('e-a-revised', 'corrected_by', 14))
            else:
                assert row['ending'] is None
    groups = sources(normalize(views['history'])[1], study.FAMILIES)
    assert groups['declared_families'] == 3 and groups['events'] == 8
    assert groups['unclassified_events'] == ['e-b-flag', 'e-b-temp', 'e-site-0']


def test_selection_is_blind_to_grading_and_sources(views, monkeypatch):
    history = views['history']
    for method in ['ranked', 'review']:
        baseline = study.render(history, method, 2048, ['a-old'])
        with monkeypatch.context() as m:
            for label in ('LATE_PAIRS', 'EARLY_PAIRS', 'FAMILIES'):
                m.delattr(study, label)
            assert study.render(history, method, 2048, ['a-old']) == baseline
    assert 'a-old' == study.render(history, 'ranked', 1024, ['a-old'])[0][0]['candidate_id']
    synthetic = [dict(belief_id='γ', ending=None, value=v, candidate_id=str(i))
                 for i, v in enumerate((False, False, 0))]
    assert study.review_ids(synthetic, []) == ['0', '2']
    synthetic[2]['ending'] = {'reason': 'ended'}
    assert study.review_ids(synthetic, []) == []


@pytest.mark.parametrize('method', ['jsonl', 'recent', 'ranked', 'prefix', 'belief', 'review'])
def test_visible_hidden_and_exact_pair_are_distinct(views, method):
    for view, answer in views.items():
        for budget in [0, 1024, 2048, 8192]:
            result = study.grade(view, answer, method, budget, [])
            assert result['bytes'] <= budget
            assert result['visible_pairs'] + result['partial_pairs'] + result['hidden_pairs'] == 2
            assert result['different'] + result['one_value'] + result['unseen'] == 2
            assert result['visible_pairs'] <= result['different']
            if not budget:
                assert result['unseen'] == result['hidden_pairs'] == 2
            if budget == 8192:
                assert result['visible_pairs'] == 2 and result['omitted'] == 0
            if method == 'belief':
                assert result['partial_pairs'] == result['one_value'] == 0
    with pytest.raises(ValueError):
        study.render(dict(views['live'], stale=True), method, 4096, [])


def test_duplicate_is_not_the_designated_source_pair(views):
    result = study.grade('history', views['history'], 'review', 2048, [])
    assert result['different'] == 2 and result['visible_pairs'] == 1
    assert not result['old_visible'] and result['omitted'] > 0
