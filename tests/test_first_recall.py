"""Independent input rows, verified snapshots, and work counters for first recall."""
import pytest

from scripts import agent_memory as memory, probe_first_recall as probe


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.parametrize('shape', ['wide', 'dense'])
def test_receipt_coverage_and_same_view_repeat(version, shape):
    observed = probe.sample(version, shape, 9, 1)
    assert observed['events'] == 18
    assert observed['beliefs'] == (9 if shape == 'wide' else 1)
    assert observed['returned'] == 8 and observed['omitted'] == 1
    assert observed['first_sql']['relations'] == 9
    assert observed['repeat_sql']['statements'] == 0
    for name in ('audit', 'first', 'warmed', 'dictionary', 'sqlite'):
        assert observed[name]['python_peak_bytes'] > 0
    assert len(observed['complete_sha256']) == 64


def test_equal_counts_and_identifiers_do_not_excuse_changed_provenance(monkeypatch):
    original = memory.View.recall

    def tamper(*args, **kwargs):
        result = original(*args, **kwargs)
        result['context'] = result['context'].replace('gauge/', 'wrong/')
        return result

    monkeypatch.setattr(memory.View, 'recall', tamper)
    with pytest.raises(RuntimeError, match='evidence changed'):
        probe.sample('4', 'dense', 2, 1)
