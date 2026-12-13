"""ADR 0025 §2 and §6. Full verifier reconstruction from logical records."""
import random

import pytest

from nyx import merkle
from scripts import probe_deep_history as probe, verify_store as audit


@pytest.mark.parametrize('seed', [0, 17, 902467])
def test_all_prefixes_and_replacements_match_persistent_tree(seed):
    rng = random.Random(seed)
    values = {}
    tree = None
    assert audit._full_root(values) == merkle.EMPTY
    for i in range(96):
        key = rng.choice(['λ', 'é', 'e\u0301', '😀', 'nul\x00']) if i % 3 == 0 else str(i)
        value = {'seq': [i, None, True, -0.0], 'mark': key}
        values[key] = value
        tree = merkle.put(tree, key, value)
        assert audit._full_root(values) == tree.digest
        assert audit._full_root(dict(reversed(values.items()))) == tree.digest
    values[key]['seq'][0] = 999
    assert audit._full_root(values) != tree.digest


def test_route_collision_and_deep_final_bit(monkeypatch):
    values = {'a': 1, 'b': 2, 'c': 3}
    routes = {'a': 0, 'b': 1, 'c': 1 << 255}
    monkeypatch.setattr(merkle, 'route', routes.__getitem__)
    assert audit._full_root(values) == merkle.digest(merkle.rebuild(values.items()))
    routes['b'] = 0
    with pytest.raises(ValueError, match='routing hash collision'):
        audit._full_root(values)


def test_one_hash_per_final_node_and_no_intermediate_paths(monkeypatch):
    members = {str(i): {'key': i} for i in range(128)}
    expected = merkle.digest(merkle.rebuild(members.items()))
    calls = []
    digest = audit.digest

    def counted(record):
        calls.append(record['kind'])
        return digest(record)

    monkeypatch.setattr(audit, 'digest', counted)
    monkeypatch.setattr(merkle, 'put', lambda *a, **kw: pytest.fail('incremental insertion'))
    assert audit._full_root(members) == expected
    assert calls.count('leaf') == 128 and calls.count('branch') == 127


@pytest.mark.parametrize('shape', probe.SHAPES)
def test_whole_report_matches_full_insertion_reference(shape, monkeypatch):
    proposed = probe.sample(shape, 9)
    monkeypatch.setattr(audit, '_full_root', lambda values: merkle.digest(merkle.rebuild(values.items())))
    reference = probe.sample(shape, 9)
    for field in ('tip', 'inventory', 'report_sha256'):
        assert proposed[field] == reference[field]


def test_single_route_per_insertion_replacement_and_proof(monkeypatch):
    calls = []
    route = merkle.route

    def counted(key):
        calls.append(key)
        return route(key)

    monkeypatch.setattr(merkle, 'route', counted)
    tree = None
    for i in range(128):
        tree = merkle.put(tree, str(i), i)
    tree = merkle.put(tree, '0', 'changed')
    assert calls == [str(i) for i in range(128)] + ['0']
    proof = merkle.prove(tree, '0')
    calls.clear()
    assert merkle.verify(tree.digest, '0', 'changed', proof)
    assert calls == ['0']
