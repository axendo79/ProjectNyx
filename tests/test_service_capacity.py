"""Synthetic profiling contracts. No assertions on relative speed or device support."""
import pytest

from scripts import probe_service_capacity as study


@pytest.mark.parametrize('profile,version', [('compact', '3'), ('standard', '4')])
def test_checks_at_quota_and_measured_context(tmp_path, monkeypatch, profile, version):
    # Exercise both admission paths cheaply. The standalone probes use unmodified profiles.
    monkeypatch.setitem(study.local.PROFILES[profile], 'events', 10)
    result = study.exercise(tmp_path / 'new', profile, version, 10)
    assert result['events'] == 10 and result['at_capacity']
    assert result['projector_version'] == version
    assert result['four_calls']['audits'] == 4
    assert result['batch']['audits'] == result['early']['audits'] == 1
    assert result['db_bytes'] > 0 and result['batch_python_peak_bytes'] > 0
    assert result['context_bytes'] == [1223, 818, 2228, 0]
    assert result['early_context_bytes'] == 1231
    for op in ('four_calls', 'batch', 'early', 'retry', 'build'):
        assert result[op]['cpu_ms'] >= 0 and result[op]['wall_ms'] >= 0
    for method in ('dictionary', 'sqlite', 'fts5', 'chronological'):
        data = result['controls'][method]
        assert data['exact'] is (method in ('dictionary', 'sqlite'))


@pytest.mark.parametrize('issue', ['origin', 'counts', 'history', 'retry'])
def test_shared_wrong_answers_cannot_pass_by_agreement(tmp_path, monkeypatch, issue):
    dispatch = study.local.Supervisor.dispatch

    def altered(app, token, raw):
        response = dispatch(app, token, raw)
        if response.get('source') == 'published':
            if issue == 'origin':
                response.update(prefix_hash='0' * 64, session='another')
            if issue == 'counts':
                for item in response.get('items', [response]):
                    item.update(utf8_bytes=0, omitted=10, returned=0)
        if issue == 'history' and response.get('source') == 'replay':
            response.update(as_of=None)
        if issue == 'retry' and 'retry' in response:
            response.update(payload={})
        return response

    monkeypatch.setattr(study.local.Supervisor, 'dispatch', altered)
    with pytest.raises(RuntimeError, match='incorrect evidence metadata|original receipt lost'):
        study.exercise(tmp_path / 'new', 'compact', '4', 10)


@pytest.mark.parametrize('size', [8, 11, 514, 10.0])
def test_refuse_out_of_profile_before_setup(size, tmp_path):
    with pytest.raises(ValueError):
        study.exercise(tmp_path / 'trial', 'compact', '3', size)
    assert not (tmp_path / 'trial').exists()
