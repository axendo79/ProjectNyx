"""Build physical historical layouts without deriving them from a fresh owner."""
from contextlib import closing
import sqlite3

from nyx import storage


def historical_store(path, version):
    assert version in (4, 5)
    ddl = storage._SCHEMA_PATH.read_text(encoding='utf-8')
    if version == 4:
        assert ddl.count("projector_version IN ('2', '3')") == 2
        assert ddl.count(storage._RELATION_DDL) == 1
        ddl = ddl.replace("projector_version IN ('2', '3')", "projector_version = '2'")
        ddl = ddl.replace(storage._RELATION_DDL, '')
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute('PRAGMA journal_mode=WAL')
        conn.executescript(ddl)
        conn.execute('INSERT INTO schema_meta VALUES (1, ?, ?, ?)', (version, storage._now_iso(), storage.CREATED_BY))
    return storage.init_db(path)


def schema_five(path):
    return historical_store(path, 5)
