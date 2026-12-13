"""Smoke checks for the standalone generated retrieval comparison."""

import pytest

from scripts import probe_retrieval as probe


def test_probe_measures_literal_and_token_failures_and_context_limits():
    report = probe.run(projector_version='3', distractors=1, repeat=2, budget=512)
    assert report['read_only_checked'] and report['events'] == 25
    by_task = {case['task']: case['methods'] for case in report['cases']}
    for methods in by_task.values():
        for phase in ('all_rows', 'context'):
            assert methods['literal'][phase] == methods['nyx'][phase]
        for result in methods.values():
            assert result['context']['utf8_bytes'] <= 512
            assert result['vm_callbacks'] > 0 and len(result['samples_ns']) == 2
    assert by_task['homonyms']['nyx']['all_rows']['candidate_ids'] == ['c0000-0', 'c0000-2', 'c0001-0']
    assert by_task['homonyms']['nyx']['context']['correct'] == 2
    assert by_task['property']['nyx']['all_rows']['candidate_ids'] == ['c0000-1', 'c0001-1']
    assert by_task['absent']['nyx']['all_rows']['complete']
    summary = report['summary']
    assert summary['nyx']['all_rows']['failed_tasks'] == ['interior_token', 'case_variant']
    assert summary['fts5']['all_rows']['failed_tasks'] == ['unicode', 'punctuation']
    assert summary['nyx']['context']['recall'] < summary['nyx']['all_rows']['recall']


def test_utf8_budget_and_evidence_scoring():
    row = {'claim_candidate_id': 'test', 'value': '🏔'}
    full = probe.lines([row])
    assert probe.pack(full, len(full[0])) == full
    assert probe.pack(full, len(full[0]) - 1) == ()
    assert not probe.score(full * 2, full)['complete']
    assert not probe.score(probe.lines([dict(row, value='old')]), full)['correct']


def test_probe_requires_explicit_selection_and_freshness():
    with pytest.raises(TypeError):
        probe.run()
    with pytest.raises(ValueError):
        probe.run(projector_version='1')
    with pytest.raises(RuntimeError):
        probe.fresh({'status': 'ok', 'stale': True})
    with pytest.raises(RuntimeError):
        probe.fresh({'status': 'unavailable'})


def test_early_matching_record_on_later_pages(tmp_path):
    from contextlib import closing
    from nyx import discovery, storage

    # Independently choose the first record and put its mention last in UTF-8 order.
    rows = [dict(r, text='Identical', mention_id='z' if i == 0 else r['mention_id'])
            for i, r in enumerate(r for r in probe.fixture(5) if r['event_id'].endswith('-0'))]
    path = tmp_path / 'later.sqlite'
    probe.populate(path, rows, '3')
    with closing(storage.open_readonly(path)) as db:
        for size in (1, 5, 12):
            hits = list(probe.pages(db, discovery.find_mention, mode='exact', text='Identical',
                                    projector_version='3', page_size=size))
            assert [hit['mention_id'] for hit in hits] == sorted(r['mention_id'] for r in rows)
            assert hits[-1]['subject_id'] == rows[0]['subject_id']
        assert probe.lines(probe.nyx_rows(db, '3', 'exact', 'Identical', 'reading')) == probe.lines(rows)
        assert not db.in_transaction and not db.total_changes
