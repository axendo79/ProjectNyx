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
    monkeypatch.setattr(audit, '_full_root', lambda values, **unused: merkle.digest(merkle.rebuild(values.items())))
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


@pytest.mark.parametrize('shape', ['concentrated', 'transitions'])
def test_repeated_verification_hashes_every_member_with_fresh_routes(shape, monkeypatch):
    routes, nodes = [], []
    route, digest = merkle.route, audit.digest

    def trace(key):
        routes.append(key)
        return route(key)

    def count(value):
        if value.get('format') == 'nyx-map/1':
            nodes.append(value['kind'])
        return digest(value)

    monkeypatch.setattr(merkle, 'route', trace)
    monkeypatch.setattr(audit, 'digest', count)
    # Exclude production insertion paths from this count.
    original = probe.verify_store
    def verify(path, version):
        routes.clear()
        nodes.clear()
        return original(path, version)
    monkeypatch.setattr(probe, 'verify_store', verify)
    result = probe.sample(shape, 16)
    after = (routes.copy(), nodes.copy())
    assert after[0] and after[1]
    assert len(routes) <= 2 * len(set(routes))
    assert result['report_sha256'] == probe.sample(shape, 16)['report_sha256']
    assert (routes, nodes) == after

    builder = audit._full_root
    def uncached(members, **unused):
        return builder(members)
    monkeypatch.setattr(audit, '_full_root', uncached)
    before = probe.sample(shape, 16)
    assert result['report_sha256'] == before['report_sha256'] and result['inventory'] == before['inventory']
    assert nodes == after[1] and len(routes) > len(after[0])


def test_route_reuse_never_caches_members_or_invalid_keys(monkeypatch):
    cached = audit.Replay('3', None).route
    values = {'λ': 1, 'é': True, 'e\u0301': -0.0, '😀': None, 'nul\x00': 'x'}
    original = audit._full_root(values, route=cached)
    values['λ'] = 2
    assert audit._full_root(values, route=cached) == audit._full_root(values) != original
    assert cached.cache_info().hits == len(values)
    assert audit.Replay('3', None).route.cache_info().currsize == 0
    for i in range(530):
        assert cached(str(i)) == merkle.route(str(i))
    assert cached.cache_info().currsize == 512
    info = cached.cache_info()
    long = {'😀' * 513: 1}
    assert audit._full_root(long, route=cached) == audit._full_root(long)
    for invalid in ('', 1, None):
        with pytest.raises(ValueError, match='nonempty strings'):
            audit._full_root({invalid: True}, route=cached)
    assert cached.cache_info().currsize == info.currsize
    monkeypatch.setattr(merkle, 'route', lambda key: 0)
    with pytest.raises(ValueError, match='routing hash collision'):
        audit._full_root({'x': 1, 'y': 2}, route=audit.Replay('3', None).route)


def test_full_audit_probe_counts(tmp_path):
    from scripts import probe_audit_routes
    result = probe_audit_routes.sample(tmp_path / 'store', 'transitions', 8, 2)
    assert result['report_sha256'] == probe.sample('transitions', 8)['report_sha256']
    direct, reuse = (result['counts'][method] for method in ('direct', 'reuse'))
    assert direct['leaf'] == reuse['leaf'] > 0
    assert direct['branch'] == reuse['branch'] > 0
    assert direct['routes'] > reuse['routes'] > 0
