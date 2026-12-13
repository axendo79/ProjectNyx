"""Hold only the graph while still rebuilding every requested collection from all members."""
from contextlib import closing
import json
import sqlite3

import pytest

from nyx import merkle, hashing
from scripts import verify_store as audit


def retained(nodes):
    report = audit.Report('synthetic', '2')
    with closing(sqlite3.connect(':memory:')) as conn:
        conn.execute('CREATE TABLE committed_nodes(projector_version, node_hash, content)')
        conn.executemany('INSERT INTO committed_nodes VALUES (?,?,?)',
                         [('2', key, raw) for key, raw in nodes.items()])
        trees = audit.Trees(conn, report)
    return trees, report


def histories(n):
    tree, nodes, roots, expected = None, {}, [], {}
    for i in range(n):
        key = ['🌊', 'é', 'e\u0301'][i % 3] + str(i)
        value = [False, 0, -0.0, 0.0, None, {'x': 'Ω'}][i % 6]
        tree = merkle.put(tree, key, value, nodes)
        expected[key] = value
        roots.append((merkle.digest(tree), expected.copy()))
    return nodes, roots


def test_branch_storage_does_not_retain_expanded_maps(monkeypatch):
    nodes, roots = histories(96)
    trees, report = retained(nodes)
    assert len(trees.memo) == len(nodes)
    # This counts dictionary entries in the member cache, independent of allocator and timing.
    assert sum(len(v) for v in trees.memo.values() if isinstance(v, dict)) <= 96
    rebuild = audit._full_root
    seen = []

    def watch(members, **kwargs):
        seen.append(len(members))
        return rebuild(members, **kwargs)

    monkeypatch.setattr(audit, '_full_root', watch)
    for root, expected in roots:
        for get in (lambda: trees.members(root, set()), lambda: trees.root(root, 'history')):
            assert hashing.canonical_json(get()) == hashing.canonical_json(expected)
    assert not any(isinstance(v, dict) and len(v) > 1 for v in trees.root_cache.values())
    for root, expected in reversed(roots):
        actual = trees.root(root, 'repeated')
        assert hashing.canonical_json(actual) == hashing.canonical_json(expected)
    assert seen == list(range(1, 97))
    assert report.result()['ok'] and report.data['merkle_inventory']['distinct_roots_rebuilt'] == 96


@pytest.mark.parametrize('case', ['subset', 'same', 'swapped', 'empty', 'missing', 'prefix'])
def test_unreferenced_damage_is_audited_even_without_declaring_a_root(case):
    nodes, roots = histories(8)
    branch = json.loads(nodes[roots[-1][0]])
    if case == 'subset':
        # Different child digests, one key in both descendants.
        branch['left'], branch['right'] = roots[3][0], roots[5][0]
    elif case == 'same':
        branch['left'] = branch['right']
    elif case == 'swapped':
        branch['left'], branch['right'] = branch['right'], branch['left']
    elif case == 'empty':
        branch['left'] = merkle.EMPTY
    elif case == 'missing':
        branch['left'] = 'e' * 64
    else:
        branch['prefix'] = 'f' * 64
    raw = hashing.canonical_json(branch)
    damaged = hashing._sha256_hex(raw)
    nodes[damaged] = raw
    trees, report = retained(nodes)
    assert not report.result()['ok']
    assert trees.members(damaged, set()) is None
    assert trees.root(damaged, 'unreferenced') is None
    assert trees.root(roots[-1][0], 'healthy') == roots[-1][1]
    assert report.data['merkle_inventory']['retained_nodes'] == len(nodes)
