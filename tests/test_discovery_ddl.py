"""NEW Assignment 001 cases for ADR 0037 O8/A10, before writer activation."""
from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_exact_discovery_additions():
    accepted = (ROOT / 'decisions/0037-o3-mention-discovery.md').read_text(encoding='utf-8')
    ddl = accepted.split('### O8.', 1)[1].split('```sql\n', 1)[1].split('```', 1)[0]
    assert (ROOT / 'src/nyx/discovery.sql').read_text(encoding='utf-8') == ddl


@pytest.fixture
def db():
    with closing(sqlite3.connect(':memory:')) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        conn.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))
        conn.executescript((ROOT / 'src/nyx/discovery.sql').read_text(encoding='utf-8'))
        yield conn


def test_o8_access_paths_and_empty_build(db):
    indexes = {name: tuple(row[2] for row in db.execute(f'PRAGMA index_info({name})'))
               for name, in db.execute("SELECT name FROM sqlite_schema WHERE type='index' AND name GLOB 'idx_o3_*'")}
    assert indexes == {
        'idx_o3_mentions_text': ('projector_version', 'text_bytes', 'mention_key'),
        'idx_o3_mentions_subject': ('projector_version', 'subject_id', 'mention_key'),
        'idx_o3_subjects_lifecycle': ('projector_version', 'lifecycle_status', 'subject_key'),
        'idx_o3_beliefs_subject': ('projector_version', 'subject_id', 'lifecycle_status', 'belief_key'),
        'idx_o3_beliefs_property': ('projector_version', 'property_key', 'lifecycle_status', 'belief_key'),
        'idx_o3_beliefs_subject_property': ('projector_version', 'subject_id', 'property_key',
                                           'lifecycle_status', 'belief_key'),
        'idx_o3_event_profile': ('schema_version',),
    }
    assert not db.execute('SELECT * FROM o3_builds').fetchall()
    for version in ('2', '3', '4'):
        db.execute("INSERT INTO o3_builds VALUES (?, 'nyx-o3-index/1', 0, NULL, NULL)", (version,))
    assert not db.execute('SELECT * FROM derived_progress').fetchall()


@pytest.mark.parametrize('table, values', [
    ('builds', ('1', 'nyx-o3-index/1', 0, None, None)),
    ('builds', ('2', 'other', 0, None, None)),
    ('builds', ('2', 'nyx-o3-index/1', 1, None, None)),
    ('builds', ('2', 'nyx-o3-index/1', 0, 'e', 'hash')),
    ('builds', ('2', 'nyx-o3-index/1', -1, 'e', 'hash')),
    ('builds', ('2', 'nyx-o3-index/1', 1.5, 'e', 'hash')),
    ('subjects', ('2', 'x', 'x', 'current', 'm', 'e')),
    ('subjects', ('2', 'x', b'x', 'expired', 'm', 'e')),
    ('subjects', ('2', 'x', b's', 'current', 'm', 'e')),
    ('mentions', ('3', 'm', b'm', 's', b'text', 'e')),
    ('mentions', ('2', 'm', b'm', 's', 'text', 'e')),
    ('mentions', ('2', 'm', 'm', 's', b'text', 'e')),
    ('beliefs', ('3', 'b', b'b', 's', 'p', b'p', 'current')),
    ('beliefs', ('2', 'b', b'b', 's', 'p', 'p', 'current')),
    ('beliefs', ('2', 'b', 'b', 's', 'p', b'p', 'current')),
    ('beliefs', ('2', 'b', b'b', 's', 'p', b'p', 'ended')),
])
def test_o8_constraints(db, table, values):
    db.execute("INSERT INTO o3_subjects VALUES ('2','s',?,'current','m','e')", (b's',))
    parameters = ','.join('?' for _ in values)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(f'INSERT INTO o3_{table} VALUES ({parameters})', values)
