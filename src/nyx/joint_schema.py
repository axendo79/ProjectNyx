"""ADR 0036 V6. Schema construction within the owner's transaction."""
from contextlib import closing
import sqlite3
from pathlib import Path

from . import storage
from .contract_versions import JOINT_SCHEMA

_DISCOVERY = Path(__file__).with_name('discovery.sql')
_COMMITTED = ('committed_nodes', 'committed_roots')


def _base_statements():
    """Preserve the frozen schema-5 source for legacy migration."""
    seen = set()
    for statement in storage._schema_statements(storage._SCHEMA_PATH.read_text(encoding='utf-8')):
        for table in _COMMITTED:
            if f'CREATE TABLE {table} (' in statement:
                old = "CHECK (projector_version IN ('2', '3'))"
                if statement.count(old) != 1 or table in seen:
                    raise RuntimeError(f'unexpected schema-5 definition for {table}')
                statement = statement.replace(old, "CHECK (projector_version IN ('2','3','4'))")
                seen.add(table)
        yield statement
    if seen != set(_COMMITTED):
        raise RuntimeError('missing schema-5 committed tables')


def _add_discovery(conn):
    for statement in storage._schema_statements(_DISCOVERY.read_text(encoding='utf-8')):
        conn.execute(statement)


def create_layout(conn):
    """Install the complete empty layout. Caller owns commit and rollback."""
    if not conn.in_transaction:
        raise RuntimeError('schema creation requires a transaction')
    if conn.execute(
        "SELECT 1 FROM sqlite_schema WHERE type IN ('table','index','view','trigger') "
        "AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' LIMIT 1"
    ).fetchone():
        raise storage.SchemaCompatibilityError('nonempty_database', 'fresh initialization requires an empty database')
    for statement in _base_statements():
        conn.execute(statement)
    _add_discovery(conn)
    conn.execute('INSERT INTO schema_meta (id, version, created_at, created_by) VALUES (1, ?, ?, ?)',
                 (JOINT_SCHEMA, storage._now_iso(), storage.CREATED_BY))
    validate_layout(conn)


def _definitions(conn):
    # Trigger names use a separate SQLite namespace from tables and indexes.
    return {(kind, name): sql for kind, name, sql in conn.execute(
        "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL")}


def _validate_source(reference, version):
    """Reject mislabeled or widened source tables before rebuilding either."""
    actual = _definitions(reference)
    with closing(sqlite3.connect(':memory:')) as expected:
        expected.executescript(storage._SCHEMA_PATH.read_text(encoding='utf-8'))
        for name in _COMMITTED:
            key = ('table', name)
            ddl = _definitions(expected)[key]
            if version == 4:
                ddl = ddl.replace("projector_version IN ('2', '3')", "projector_version = '2'")
            sql = actual.get(key, '').replace(f'CREATE TABLE "{name}"', f'CREATE TABLE {name}', 1)
            if sql != ddl:
                raise storage.SchemaCompatibilityError('malformed_layout', f'unexpected source {name}')
            # A wider destination CHECK cannot validate the old domain. Reject
            # malformed source rows before opening the working copy for writing.
            allowed = ('2',) if version == 4 else ('2', '3')
            marks = ','.join('?' for _ in allowed)
            if reference.execute(
                f"SELECT 1 FROM {name} WHERE typeof(projector_version) != 'text' "
                f"OR projector_version NOT IN ({marks}) LIMIT 1", allowed
            ).fetchone():
                raise storage.SchemaCompatibilityError('malformed_layout', f'invalid source row in {name}')
            # DROP TABLE would also drop attached triggers and indexes. Recreating
            # non-contract objects is outside the narrow migration.
            if reference.execute(
                "SELECT 1 FROM sqlite_schema WHERE tbl_name=? AND type IN ('trigger','index') "
                "AND sql IS NOT NULL LIMIT 1", (name,)
            ).fetchone():
                raise storage.SchemaCompatibilityError('malformed_layout', f'dependent DDL on {name}')


def validate_layout(conn):
    """Check the exact V6 layout during construction, independently of readiness."""
    storage._validate_metadata(conn, (JOINT_SCHEMA,))
    with closing(sqlite3.connect(':memory:')) as expected:
        for statement in _base_statements():
            expected.execute(statement)
        _add_discovery(expected)
        actual = _definitions(conn)
        for (kind, name), ddl in _definitions(expected).items():
            # SQLite quotes a renamed table even when the input name is bare.
            sql = actual.get((kind, name), '')
            if kind == 'table' and name in _COMMITTED:
                sql = sql.replace(f'CREATE TABLE "{name}"', f'CREATE TABLE {name}', 1)
            if sql != ddl:
                raise storage.SchemaCompatibilityError('malformed_layout', f'unexpected definition for {name}')


def _rows(conn, name):
    quoted = name.replace('"', '""')
    return conn.execute(f'SELECT rowid, * FROM "{quoted}" ORDER BY rowid')


def _verify_rows(reference, conn):
    for name, in reference.execute("SELECT name FROM sqlite_schema WHERE type='table'"):
        if name == 'schema_meta':
            continue
        if any(a != b for a, b in zip(_rows(reference, name), _rows(conn, name), strict=True)):
            raise ValueError(f'working copy rows differ in {name}')


def _rebuild_committed(conn, version):
    statements = (storage._schema_statements(storage._SCHEMA_PATH.read_text(encoding='utf-8'))
                  if version == 5 else _base_statements())
    for statement in statements:
        for table in _COMMITTED:
            marker = f'CREATE TABLE {table} ('
            if marker not in statement:
                continue
            temp = f'{table}_v{version}'
            conn.execute(statement.replace(marker, f'CREATE TABLE {temp} (', 1))
            columns = ', '.join(row[1] for row in conn.execute(f'PRAGMA table_info({temp})'))
            conn.execute(f'INSERT INTO {temp}(rowid, {columns}) SELECT rowid, {columns} FROM {table}')
            if any(a != b for a, b in zip(_rows(conn, table), _rows(conn, temp), strict=True)):
                raise ValueError(f'committed migration mismatch in {table}')
            conn.execute(f'DROP TABLE {table}')
            conn.execute(f'ALTER TABLE {temp} RENAME TO {table}')


def migrate_copy(source_path, working_path):
    """V7 step 2 only. Operate on a distinct pre-copied store, without backfill."""
    source, working = Path(source_path).resolve(), Path(working_path).resolve()
    if source == working or source.samefile(working):
        raise ValueError('migration requires a distinct working copy')
    with closing(sqlite3.connect(':memory:')) as reference:
        with closing(storage.open_readonly(source)) as original:
            original.backup(reference)
        storage._validate_metadata(reference, (4, 5))
        metadata = reference.execute('SELECT * FROM schema_meta').fetchone()
        _validate_source(reference, metadata[1])
        before = _definitions(reference)
        with closing(storage.init_db(working)) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            if _definitions(conn) != before or conn.execute('SELECT * FROM schema_meta').fetchone() != metadata:
                raise ValueError('working path must be an exact copy')
            _verify_rows(reference, conn)
            if metadata[1] == 4:
                _rebuild_committed(conn, 5)
                conn.execute(storage._RELATION_DDL)
                conn.execute('UPDATE schema_meta SET version=5 WHERE id=1')
                storage.require_projector_schema(conn, '3')
            _rebuild_committed(conn, JOINT_SCHEMA)
            _add_discovery(conn)
            conn.execute('UPDATE schema_meta SET version=? WHERE id=1', (JOINT_SCHEMA,))
            validate_layout(conn)
            if conn.execute('SELECT * FROM schema_meta').fetchone() != (1, JOINT_SCHEMA, *metadata[2:]):
                raise ValueError('migration changed metadata beyond version')
            after = _definitions(conn)
            if any(after.get(k) != v for k, v in before.items() if not (k[0] == 'table' and k[1] in _COMMITTED)):
                raise ValueError('unrelated schema changed during migration')
            _verify_rows(reference, conn)
