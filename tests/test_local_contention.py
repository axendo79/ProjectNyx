"""Measure ordering and correctness without thresholds on hardware-dependent timing."""
import pytest

from scripts import probe_local_contention as probe


@pytest.mark.parametrize('selected', ['3', '4'])
def test_real_process_order_and_response_equivalence(selected):
    shared, separate = probe.compare(projector_version=selected, count=1, repeat=1)
    assert not shared['separate'] and separate['separate']
    for group in (shared, separate):
        assert group['projector_version'] == selected
        assert (group['large_events'], group['small_events']) == (12, 10)
        assert [row['op'] for row in group['pairs']] == ['status', 'recall']
        assert min(group['large_bytes'], group['small_bytes']) > 0
        for row in group['pairs']:
            assert row['follower']['answer_sha256'] == row['alone']['answer_sha256']
            for key in ('alone', 'leader', 'follower'):
                sample = row[key]
                assert 0 <= sample['before_dispatch_ms'] <= sample['wall_ms']
                assert 0 <= sample['dispatch_ms'] <= sample['wall_ms']
                assert sample['cpu_ms'] >= 0
            if not group['separate']:
                assert not row['entered_during'] and not row['finished_during']
            if row['finished_during']:
                assert row['entered_during'] and row['sent_during']
    for left, right in zip(shared['pairs'], separate['pairs'], strict=True):
        for key in ('leader', 'follower'):
            assert left[key]['answer_sha256'] == right[key]['answer_sha256']


@pytest.mark.parametrize('count,repeat', [(-1, 1), (251, 1), (1, 0), (0, 11)])
def test_probe_ceiling(tmp_path, count, repeat):
    with pytest.raises(ValueError):
        probe.sample(tmp_path, projector_version='3', count=count, repeat=repeat, separate=False)
    assert not list(tmp_path.iterdir())
