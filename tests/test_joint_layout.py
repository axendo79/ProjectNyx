"""NEW ADR 0036 V6 layout tests. No writer configuration or backfill."""
from contextlib import closing
import sqlite3

import pytest

from nyx import storage
from schema_fixtures import schema_five


def definitions(db):
    return dict(db.execute("SELECT name, sql FROM sqlite_schema WHERE sql IS NOT NULL"))


def test_fresh_joint_layout():
    from nyx import joint_schema

    with closing(sqlite3.connect(':memory:')) as old, closing(sqlite3.connect(':memory:')) as new:
        old.executescript(storage._SCHEMA_PATH.read_text(encoding='utf-8'))
        with new:
            new.execute('BEGIN IMMEDIATE')
            joint_schema.create_layout(new)
            assert new.in_transaction
        before, after = definitions(old), definitions(new)
        assert {name for name in before if before[name] != after[name]} == {
            'committed_nodes', 'committed_roots'}
        assert after.keys() - before.keys() == {
            'o3_builds', 'o3_subjects', 'o3_mentions', 'o3_beliefs',
            'idx_o3_mentions_text', 'idx_o3_mentions_subject', 'idx_o3_subjects_lifecycle',
            'idx_o3_beliefs_subject', 'idx_o3_beliefs_property',
            'idx_o3_beliefs_subject_property', 'idx_o3_event_profile'}
        assert new.execute('SELECT id, version FROM schema_meta').fetchall() == [(1, 6)]
        for table in ('events', 'payloads', 'derived_progress', 'o3_builds'):
            assert new.execute(f'SELECT * FROM {table}').fetchall() == []
        for table in ('committed_nodes', 'committed_roots'):
            for version in ('2', '3', '4'):
                new.execute(f'INSERT INTO {table} VALUES (?, ?, ?)', (version, 'key', 'value'))
            for version in ('0', '1', '5', 'unknown'):
                with pytest.raises(sqlite3.IntegrityError):
                    new.execute(f'INSERT INTO {table} VALUES (?, ?, ?)', (version, 'key', 'value'))


def test_layout_requires_transaction_and_empty_database():
    from nyx import joint_schema

    with closing(sqlite3.connect(':memory:')) as db:
        with pytest.raises(RuntimeError):
            joint_schema.create_layout(db)
        db.execute('CREATE TABLE existing(x)')
        with pytest.raises(storage.SchemaCompatibilityError), db:
            db.execute('BEGIN IMMEDIATE')
            joint_schema.create_layout(db)
        assert set(definitions(db)) == {'existing'}


@pytest.mark.parametrize('name', ['committed_nodes', 'o3_builds', 'idx_o3_event_profile'])
def test_create_layout_rollback(name):
    from nyx import joint_schema

    with closing(sqlite3.connect(':memory:')) as db:
        denied = []
        def deny(action, arg, *rest):
            if action in (sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX) and arg == name:
                denied.append(name)
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(deny)
        with pytest.raises(sqlite3.DatabaseError), db:
            db.execute('BEGIN IMMEDIATE')
            joint_schema.create_layout(db)
        assert denied == [name]
        assert definitions(db) == {}


@pytest.mark.parametrize('version', [4, 5])
def test_distinct_copy_to_six_preserves_rows_and_unrelated_ddl(tmp_path, version):
    from nyx import joint_schema
    from test_committed_schema_amendment import schema_four

    source, copy = tmp_path / 'original', tmp_path / 'working'
    schema_four(source)
    if version == 5:
        base = tmp_path / 'base'
        with closing(storage.open_readonly(source)) as db, closing(sqlite3.connect(base)) as dest:
            db.backup(dest)
        storage.migrate_working_copy(base, source)
    with closing(storage.open_readonly(source)) as db, closing(sqlite3.connect(copy)) as dest:
        db.backup(dest)
        ddl = definitions(db)
        rows = {name: db.execute(f'SELECT rowid,* FROM "{name}" ORDER BY rowid').fetchall()
                for name, in db.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name != 'schema_meta'")}
    before = source.read_bytes()
    with pytest.raises(ValueError, match='distinct'):
        joint_schema.migrate_copy(source, source)
    joint_schema.migrate_copy(source, copy)
    assert source.read_bytes() == before
    with closing(sqlite3.connect(copy)) as db:
        joint_schema.validate_layout(db)
        assert db.execute('SELECT version FROM schema_meta').fetchall() == [(6,)]
        assert db.execute('SELECT * FROM o3_builds').fetchall() == []
        for name, expected in rows.items():
            assert db.execute(f'SELECT rowid,* FROM "{name}" ORDER BY rowid').fetchall() == expected
        for name, sql in ddl.items():
            if name not in ('committed_nodes', 'committed_roots'):
                assert definitions(db)[name] == sql
        db.execute('DROP INDEX idx_o3_mentions_text')
        with pytest.raises(storage.SchemaCompatibilityError):
            joint_schema.validate_layout(db)


@pytest.mark.parametrize('target', ['committed_nodes_v6', 'committed_roots_v6', 'o3_subjects',
                                    'idx_o3_event_profile', 'schema_meta'])
def test_copy_rolls_back_each_group(tmp_path, monkeypatch, target):
    from nyx import joint_schema

    source, copy = tmp_path / 'original', tmp_path / 'working'
    with closing(schema_five(source)) as db, closing(sqlite3.connect(copy)) as dest:
        db.backup(dest)
    before = source.read_bytes(), copy.read_bytes()
    original = storage.init_db
    denied = []

    def open_copy(*args, **kwargs):
        db = original(*args, **kwargs)
        def deny(action, name, *rest):
            if name == target and action in (sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX,
                                             sqlite3.SQLITE_UPDATE):
                denied.append(target)
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(deny)
        return db

    monkeypatch.setattr(storage, 'init_db', open_copy)
    with pytest.raises(sqlite3.DatabaseError):
        joint_schema.migrate_copy(source, copy)
    assert denied == [target]
    assert (source.read_bytes(), copy.read_bytes()) == before


def test_changed_copy_refuses_before_schema_write(tmp_path):
    from nyx import joint_schema

    source, copy = tmp_path / 'original', tmp_path / 'working'
    with closing(schema_five(source)) as db, closing(sqlite3.connect(copy)) as dest:
        db.backup(dest)
        with dest:
            dest.execute("UPDATE schema_meta SET created_by='changed'")
    before = copy.read_bytes()
    with pytest.raises(ValueError, match='copy'):
        joint_schema.migrate_copy(source, copy)
    assert copy.read_bytes() == before


def test_four_to_six_late_failure_restores_four(tmp_path, monkeypatch):
    from nyx import joint_schema
    from test_committed_schema_amendment import schema_four

    source, copy = tmp_path / 'original', tmp_path / 'working'
    schema_four(source)
    with closing(storage.open_readonly(source)) as db, closing(sqlite3.connect(copy)) as dest:
        db.backup(dest)
    before = source.read_bytes(), copy.read_bytes()
    validate = joint_schema.validate_layout
    checked = []

    def fail(db):
        validate(db)
        checked.append(db.execute('SELECT version FROM schema_meta').fetchone())
        raise RuntimeError('late failure')

    monkeypatch.setattr(joint_schema, 'validate_layout', fail)
    with pytest.raises(RuntimeError, match='late failure'):
        joint_schema.migrate_copy(source, copy)
    assert checked == [(6,)]
    assert (source.read_bytes(), copy.read_bytes()) == before
    with closing(storage.open_readonly(copy)) as db:
        assert db.execute('SELECT version FROM schema_meta').fetchone() == (4,)
        assert 'candidate_relations' not in definitions(db)
