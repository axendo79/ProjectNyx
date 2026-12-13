"""NEW ADR 0036 V6/V7 regression cases from independent Cloud review of 0934fdd."""
from contextlib import closing
import sqlite3

import pytest

from nyx import joint_schema, storage
from test_committed_schema_amendment import schema_four


def copy_to(source, dest):
    with closing(storage.open_readonly(source)) as db, closing(sqlite3.connect(dest)) as copy:
        db.backup(copy)


def historical(path, version):
    schema_four(path)
    if version == 5:
        base = path.with_suffix('.base')
        copy_to(path, base)
        storage.migrate_working_copy(base, path)


@pytest.mark.parametrize('version', [4, 5])
@pytest.mark.parametrize('table, column', [('committed_nodes', 'content'), ('committed_roots', 'root_hash')])
def test_same_named_trigger_cannot_mask_lost_index(tmp_path, table, column, version):
    source, copy = tmp_path / 'original', tmp_path / 'working'
    historical(source, version)
    with closing(sqlite3.connect(source)) as db, db:
        db.execute(f'CREATE INDEX audit ON {table}({column})')
        db.execute('CREATE TRIGGER audit AFTER INSERT ON payloads BEGIN SELECT 1; END')
    copy_to(source, copy)
    before = source.read_bytes(), copy.read_bytes()
    with pytest.raises(storage.SchemaCompatibilityError, match='dependent'):
        joint_schema.migrate_copy(source, copy)
    assert (source.read_bytes(), copy.read_bytes()) == before
    for path in (source, copy):
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("SELECT type, tbl_name FROM sqlite_schema WHERE name='audit' ORDER BY type").fetchall() == [
                ('index', table), ('trigger', 'payloads')]


@pytest.mark.parametrize('version, bad', [(4, '3'), (4, '4'), (5, '4')])
@pytest.mark.parametrize('table', ['committed_nodes', 'committed_roots'])
def test_old_row_constraints_checked_before_widening(tmp_path, version, bad, table):
    source, copy = tmp_path / 'original', tmp_path / 'working'
    historical(source, version)
    with closing(sqlite3.connect(source)) as db, db:
        db.execute('PRAGMA ignore_check_constraints=ON')
        db.execute(f'INSERT INTO {table} VALUES (?, ?, ?)', (bad, 'foreign', 'invalid'))
    copy_to(source, copy)
    before = source.read_bytes(), copy.read_bytes()
    with pytest.raises(storage.SchemaCompatibilityError, match='source row'):
        joint_schema.migrate_copy(source, copy)
    assert (source.read_bytes(), copy.read_bytes()) == before
