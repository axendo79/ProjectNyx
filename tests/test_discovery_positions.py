"""NEW ADR 0037 O9/O10. Published membership requires a replayable log."""
from contextlib import closing

import pytest

from scripts import agent_memory, verify_store
from test_strict_positions import AT, MESSAGE, audit, history, independent, layout


@pytest.mark.parametrize('version', ['2', '3'])
@pytest.mark.parametrize('positions', [(1, 2, 7), (0, 2, 3), (-1, 2, 3), (1, 3, 4)])
def test_enrolled_discovery_checks_gaps_including_pending(tmp_path, version, positions, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, version, indexed=True)
    original = source.read_bytes()
    ids = layout(source, target, positions)
    independent(monkeypatch)
    result = audit(target, version, True)
    assert not result['ok']
    first = next(i for i, pos in enumerate(positions) if i + 1 != pos)
    assert [f for f in result['failures'] if f['message'] == MESSAGE] == [
        dict(check='coverage', location=ids[first], message=MESSAGE)]
    assert result['freshness']['state'] == 'unknown'
    assert result['freshness']['unpublished_events'] is None
    if positions[1] != 2:
        assert any(f['location'] == 'derived_progress' for f in result['failures'])
        assert any(f['location'] == 'o3_builds' and 'cannot be reconstructed' in f['message']
                   for f in result['failures'])
    assert source.read_bytes() == original


@pytest.mark.parametrize('version', ['2', '3'])
def test_unindexed_does_not_infer_discovery_but_explicit_audit_requires_it(tmp_path, version, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, version, indexed=False)
    layout(source, target, (1, 2, 7))
    independent(monkeypatch)
    assert audit(target, version, False)['ok']
    result = verify_store.verify_discovery(target, projector_version=version)
    assert not result['ok']
    assert any(f['location'] == 'o3_builds' for f in result['failures'])
    assert any(f['message'] == MESSAGE for f in result['failures'])


@pytest.mark.parametrize('version', ['2', '3'])
def test_enrolled_tied_positions_preserve_current_pending_report(tmp_path, version, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, version, indexed=True)
    layout(source, target, (1, 2, 3))
    independent(monkeypatch)
    result = audit(target, version, True)
    assert result == dict(audit(source, version, True), db=str(target))
    assert result['ok']
    assert result['freshness'] == dict(state='unpublished', applied_position=2,
                                        append_position=3, unpublished_events=1)


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.parametrize('as_of', [None, '2026-11-01T00:00:00+00:00', AT])
def test_no_complete_session_claim_on_discontinuous_input(tmp_path, version, as_of):
    source, home = tmp_path / 'source', tmp_path / 'copy'
    home.mkdir()
    owner = agent_memory.identity('sensor', version)
    history(source, version, indexed=True)
    layout(source, home / agent_memory.DB, (1, 2, 7))
    (home / agent_memory.META).write_bytes(agent_memory.encode(owner).encode())
    with closing(agent_memory.Service(home, owner, 'read')) as client:
        with pytest.raises(agent_memory.Unavailable, match='could not be verified'):
            client.read('sessions', as_of=as_of)
