"""A complete local read can still exceed a transport or inference budget."""
import pytest

from scripts import local_inference as adapter, probe_parent_limits as probe


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.parametrize('profile,items,room', [('compact', 8, 8192), ('standard', 32, 32768)])
def test_parent_limits_are_distinct(profile, items, room, version, monkeypatch):
    monkeypatch.setattr(adapter.http.client, 'HTTPConnection', lambda *a: pytest.fail('network'))
    result = probe.sample(version, profile)
    assert result['projector_version'] == version and result['profile'] == profile
    for key in ('wide', 'dense'):
        assert result[key]['returned'] == items
        assert result[key]['omitted'] == 1 and result[key]['total_bytes'] < room
        assert result[key]['parent'] == 'incomplete'
    assert result['wide']['subject'] == 'ok'
    assert result['dense']['subject'] == 'incomplete'
    assert result['oversize']['returned'] == 0 and result['oversize']['omitted'] == 1
    assert result['oversize']['subject'] == 'incomplete'
    assert result['oversize']['total_bytes'] > room
    assert result['unicode']['utf8_bytes'] < room < result['unicode']['frame_bytes']
    assert result['unicode']['adapters_refused'] == sorted(adapter.ROUTES)
    assert result['max_submit_bytes'] < 32768


def test_refusal_must_withhold_partial_evidence(monkeypatch):
    read = adapter.read_context

    def leak(*args, **kwargs):
        answer = read(*args, **kwargs)
        if answer['status'] == 'incomplete':
            answer['context'] = 'partial'
        return answer

    monkeypatch.setattr(adapter, 'read_context', leak)
    with pytest.raises(RuntimeError, match='unexpected coverage'):
        probe.sample('4', 'compact')
