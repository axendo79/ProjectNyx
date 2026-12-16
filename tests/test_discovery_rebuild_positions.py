"""NEW ADR 0037 O9. An empty selected prefix must not mask missing positions."""
from contextlib import closing
from dataclasses import asdict

import pytest

from nyx import discovery_index, integrity, storage
from scripts import agent_demo, agent_memory, verify_store
from test_strict_positions import AT, MESSAGE, layout


EARLY = '2026-11-02T00:00:00+00:00'


def published(source, version):
    stamp = EARLY
    with closing(storage.init_db(source, create=True, indexed_projectors={version},
                                 clock=lambda: stamp)) as db:
        discovery_index.reconcile(db, as_of=AT)
        owner = agent_memory.identity('sensor', '3')
        for index, fields in enumerate(list(agent_demo.submissions().values())[:3]):
            stamp = AT if index == 2 else EARLY
            args = fields.copy()
            del args['op']
            pair = agent_memory.prepare(owner, 'probe', **args)
            receipt = storage.append_submission(db, pair, version)
            assert storage.materialize_pending(db, AT, version) == 1
        return args, receipt


def inventory(db):
    return tuple(db.iterdump()), db.execute('SELECT rowid,* FROM events ORDER BY rowid').fetchall()


@pytest.mark.parametrize('version', ['2', '3'])
@pytest.mark.parametrize('reconcile', [False, True])
@pytest.mark.parametrize('positions', [(-2, -1, 0), (-3, -2, -1), (1, 2, 7), (1, 2, 2**63-1), (0, 2, 4)])
@pytest.mark.parametrize('cutoff', [EARLY, AT])
def test_malformed_full_input_cannot_replace_publication(tmp_path, version, reconcile, positions, cutoff):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    published(source, version)
    before = source.read_bytes()
    layout(source, target, positions)
    with closing(storage.init_db(target, indexed_projectors={version})) as db:
        original = inventory(db)
        with pytest.raises(integrity.IntegrityError, match=MESSAGE):
            if reconcile:
                discovery_index.reconcile(db, as_of=cutoff)
            else:
                storage.rebuild_projection(db, cutoff, version)
        assert not db.reconciled and not db.in_transaction
        assert inventory(db) == original
    assert source.read_bytes() == before


@pytest.mark.parametrize('version', ['2', '3'])
def test_derived_only_damage_can_still_be_repaired_at_a_tied_cutoff(tmp_path, version):
    path = tmp_path / 'db'
    published(path, version)
    with closing(storage.init_db(path, indexed_projectors={version})) as db:
        raw = inventory(db)[1]
        with db:
            assert db.execute('DELETE FROM o3_mentions').rowcount
        assert not verify_store.verify_discovery(path, projector_version=version)['ok']
        discovery_index.reconcile(db, as_of=EARLY)
        assert db.reconciled
        for pos in (2, 3):
            if pos == 3:
                storage.rebuild_projection(db, AT, version)
            result = verify_store.verify_discovery(path, projector_version=version)
            assert result['ok'] and result['freshness']['applied_position'] == pos
            assert inventory(db)[1] == raw


def test_failed_client_recovery_preserves_receipt_and_previous_publication(tmp_path):
    source, home = tmp_path / 'source', tmp_path / 'copy'
    home.mkdir()
    path = home / agent_memory.DB
    args, (event, payload) = published(source, '3')
    layout(source, path, (-2, -1, 0))
    owner = agent_memory.identity('sensor', '3')
    (home / agent_memory.META).write_bytes(agent_memory.encode(owner).encode())
    before = path.read_bytes()
    with pytest.raises(integrity.IntegrityError, match=MESSAGE):
        agent_memory.administer(home, owner, 'recover')
    with closing(agent_memory.Service(home, owner, 'probe', writable=True)) as client:
        reply = client.submit(args)
        assert reply['retry']
        assert reply['committed'] == asdict(event) and reply['payload'] == asdict(payload)
        with pytest.raises(agent_memory.Unavailable):
            client.read('sessions')
    assert path.read_bytes() == before
