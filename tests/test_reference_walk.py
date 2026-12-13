"""Preserve reference order, multiplicity and bad IDs while dropping empty scalar scans."""
import pytest

from scripts import verify_store as audit


def test_no_empty_recursion_and_all_structural_ids(monkeypatch):
    walk, visits = audit.references, []

    def track(record):
        visits.append(record)
        yield from walk(record)

    monkeypatch.setattr(audit, 'references', track)
    record = {
        'unknown': [None, False, 1, -0.0, 'x', {'nested': [{'event_id': 'a'}]}],
        'supporting_events': ['a', 'b', 'a'],
        'metadata': {'other': 3, 'label': 'x', 'event_id': 'c'},
    }
    assert list(track(record)) == ['a', 'a', 'b', 'a', 'c']
    assert len(visits) == 6 and all(isinstance(item, (dict, list)) for item in visits)


@pytest.mark.parametrize('key', ['event_ids', 'supporting_events', 'opposing_events', 'superseding_events'])
def test_special_reference_fields_keep_malformed_values(key):
    values = [None, 0, True, -0.0, '', 'missing', 'missing', {'event_id': 'inside'}, ['inside']]
    found = list(audit.references({key: values}))
    assert len(found) == len(values) and all(x is y for x, y in zip(found, values))
    for member in values:
        result = list(audit.references({'event_id': member}))
        assert len(result) == 1 and result[0] is member
    # A non-list follows the ordinary structural traversal.
    assert list(audit.references({key: {'event_id': 'present'}})) == ['present']
    assert not list(audit.references({key: 'unstructured'}))


@pytest.mark.parametrize('field', ['value', 'current_value', 'payload', 'source', 'text'])
def test_untrusted_data_never_yields_references(field):
    nested = {'event_id': 'real'}
    for _ in range(50):
        nested = {'data': [0, False, None, nested, ''], field: {'event_ids': ['decoy']}}
    assert list(audit.references(nested)) == ['real']


def test_probe_counts_outer_yields_once():
    from scripts import probe_reference_walk as probe

    current = probe.sample('transitions', 5, 2)
    again = probe.sample('transitions', 5, 2)
    assert current.pop('cpu_ms') and again.pop('cpu_ms')
    assert current == again
    # One scalar belief ID is itself a top-level index record.
    assert current['scalar'] == 1 and current['calls'] > 0
    # Enumerated separately from the top-level verifier records in order,
    # including repeats in every historical header and nested list.
    assert current['references'] == 150
    assert current['references_sha256'] == '70725312e7fe35d96efba54fcccd5afea236cce36bc9e87b36d790ed367f9d96'
    with pytest.raises(ValueError):
        probe.sample('concentrated', 257, 2)
