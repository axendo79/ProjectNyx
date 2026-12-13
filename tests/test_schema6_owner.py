"""NEW from ADR 0036 V3/V6. Require explicit schema-6 owner configuration."""
from contextlib import closing

import pytest

from nyx import storage


def test_fresh_owner_and_restart(tmp_path):
    path = tmp_path / 'store'
    with pytest.raises(ValueError, match='indexed_projectors'):
        storage.init_db(path, create=True)
    assert not path.exists()
    desired = set()
    with closing(storage.init_db(path, create=True, indexed_projectors=desired)) as conn:
        desired.add('2')
        assert conn.indexed_projectors == frozenset()
        assert conn.execute('SELECT version FROM schema_meta').fetchone() == (6,)
    before = path.read_bytes()
    with pytest.raises(ValueError, match='indexed_projectors'):
        storage.init_db(path)
    with closing(storage.init_db(path, indexed_projectors={'2'})) as conn:
        assert conn.indexed_projectors == frozenset({'2'})
        assert conn.execute('SELECT * FROM o3_builds').fetchall() == []
    assert path.read_bytes() == before


@pytest.mark.parametrize('bad', [None, False, [], '2', {2}, {'0'}, {'1'}, {'5'}])
def test_invalid_configuration_before_creation(tmp_path, bad):
    with pytest.raises(ValueError, match='indexed_projectors'):
        storage.init_db(tmp_path / 'store', create=True, indexed_projectors=bad)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('fixture', ['legacy', 'schema_four', 'schema_five'])
def test_physical_frozen_layouts(tmp_path, fixture):
    import sqlite3
    from schema_fixtures import schema_five
    from test_committed_schema_amendment import schema_four
    from test_forward_schema import legacy

    path = tmp_path / 'old'
    if fixture == 'schema_five':
        schema_five(path).close()
        version = 5
    else:
        (legacy if fixture == 'legacy' else schema_four)(path)
        version = 4
    before = path.read_bytes()
    with closing(storage.init_db(path)) as db:
        assert db.execute('SELECT version FROM schema_meta').fetchone() == (version,)
        objects = dict(db.execute('SELECT name,sql FROM sqlite_schema'))
        assert ('candidate_relations' in objects) == (version == 5)
        assert not any('o3_' in name for name in objects)
        for table in ('committed_nodes', 'committed_roots'):
            expected = "projector_version = '2'" if version == 4 else "projector_version IN ('2', '3')"
            assert expected in objects[table]
            for value in ('2', '3', '4'):
                sql = f"INSERT INTO {table} VALUES (?, 'unused', 'synthetic')"
                if value == '2' or (value == '3' and version == 5):
                    db.execute(sql, (value,))
                else:
                    with pytest.raises(sqlite3.IntegrityError):
                        db.execute(sql, (value,))
                db.rollback()
    assert path.read_bytes() == before


def test_missing_enrollment_blocks_new_work(tmp_path):
    from test_event_integrity import entries
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors={'2'})) as db:
        before = tuple(db.iterdump())
        with pytest.raises(RuntimeError, match='reconciliation'):
            storage.safe_append_event(db, *entries('2')[0], '2')
        assert tuple(db.iterdump()) == before
