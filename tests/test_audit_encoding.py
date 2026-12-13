"""The experiment observes each node. It cannot supply the audit's hash."""
import pytest

from nyx import hashing
from scripts import probe_audit_encoding as probe, probe_deep_history as fixture, verify_store as audit


@pytest.mark.parametrize('shape', fixture.SHAPES)
def test_original_digest_and_independent_report_still_required(shape, monkeypatch):
    baseline = fixture.sample(shape, 8)
    original, calls = audit.digest, []

    def record(value):
        calls.append(value.get('kind') if value.get('format') == 'nyx-map/1' else 'other')
        return original(value)

    monkeypatch.setattr(audit, 'digest', record)
    measured = probe.sample(shape, 8, 2)
    assert audit.digest is record
    assert measured['report_sha256'] == baseline['report_sha256']
    assert measured['tip'] == baseline['tip']
    for kind in ('leaf', 'branch'):
        part = measured['nodes'][kind]
        assert part['calls'] == calls.count(kind) > 0
        assert part['bytes'] > part['calls'] and len(part['sequence']) == 64
        assert all(len(part[name]) == 2 for name in ('canonical_ns', 'reuse_ns', 'hash_ns'))


def test_failing_control_restores_original_encoder_and_verifier(monkeypatch):
    original = hashing.canonical_json
    digest = audit.digest
    monkeypatch.setattr(probe, '_control', lambda: lambda value: '{}')
    with pytest.raises(RuntimeError, match='encoding mismatch'):
        probe.sample('concentrated', 4, 2)
    assert hashing.canonical_json is original and audit.digest is digest
    for n, repeat in ((2, 2), (257, 2), (5, 1), (5, 9)):
        with pytest.raises(ValueError):
            probe.sample('spread', n, repeat)
