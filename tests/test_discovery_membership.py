"""NEW from ADR 0037 O8/A1–A2/A7. Build only from replayed synthetic records."""
from contextlib import closing
import sqlite3

import pytest

from nyx import events, joint_schema, projection, raw_projection
from test_reducer_boundary import T2, claim, decoded, event, mention


def history():
    log = []
    for i in ('first', 'second'):
        data = mention(i, i)
        data['text'] = 'e\u0301_%😀'
        log.append(event(events.ENTITY_MENTION_RECORDED, data, len(log)+1, log[-1] if log else None))
    for i in ('first', 'second'):
        data = {'claims': [claim(i, i, i, i), claim('more-' + i, i, i, i)]}
        log.append(event(events.OBSERVATION_RECORDED, data, len(log)+1, log[-1]))
    return log


@pytest.mark.parametrize('version', ['2', '3', '4'])
def test_complete_membership_at_every_prefix(version):
    from nyx import discovery_index as index
    log = history()
    for end in range(5):
        snapshot = (raw_projection.project_snapshot(log[:end], as_of=T2, projector_version=version)
                    if version == '4' else projection.project_snapshot(decoded(log[:end]), T2, version))
        rows = index.membership(snapshot, projector_version=version)
        subjects = ('first', 'second')[:end]
        assert rows['subjects'] == [(version, i, i.encode(), 'current', i, f'e-{n}')
                                    for n, i in enumerate(subjects, 1)]
        assert rows['mentions'] == [(version, i, i.encode(), i, 'e\u0301_%😀'.encode(), f'e-{n}')
                                    for n, i in enumerate(subjects, 1)]
        assert rows['beliefs'] == [(version, i, i.encode(), i, 'RAM', b'RAM', 'current')
                                   for i in ('first', 'second')[:max(0, end-2)]]


@pytest.fixture
def db():
    with closing(sqlite3.connect(':memory:')) as conn:
        conn.execute('BEGIN IMMEDIATE')
        joint_schema.create_layout(conn)
        yield conn


@pytest.mark.parametrize('version', ['2', '3', '4'])
def test_ready_genesis_and_unbuilt_are_distinct(db, version):
    from nyx import discovery_index as index
    with pytest.raises(index.Unavailable, match='index_not_ready'):
        index.anchor(db, projector_version=version)
    db.execute("INSERT INTO o3_builds VALUES (?, 'nyx-o3-index/1', 0, NULL, NULL)", (version,))
    assert index.anchor(db, projector_version=version) == (0, None, None)
    db.execute("INSERT INTO o3_subjects VALUES (?, 's', ?, 'current','m','e')", (version, b's'))
    with pytest.raises(index.Unavailable, match='genesis'):
        index.anchor(db, projector_version=version)


@pytest.mark.parametrize('version', ['2', '3'])
def test_mixed_log_unavailable_before_readiness(db, version):
    from nyx import discovery_index as index
    db.execute("INSERT INTO events VALUES ('e','k','1','kind','time','time','{}','class','observed','h',NULL,NULL,'hash')")
    with pytest.raises(index.Unavailable, match='unsupported_log_profile'):
        index.anchor(db, projector_version=version)


def test_schema_and_anchor_failures(db):
    from nyx import discovery_index as index
    db.execute("INSERT INTO o3_builds VALUES ('3','nyx-o3-index/1',1,'absent','hash')")
    with pytest.raises(index.Unavailable, match='anchor'):
        index.anchor(db, projector_version='3')
    db.execute('DROP TABLE o3_mentions')
    with pytest.raises(index.Unavailable, match='index_missing'):
        index.anchor(db, projector_version='3')
    db.execute('UPDATE schema_meta SET version=5')
    with pytest.raises(index.Unavailable, match='schema_requires_migration'):
        index.anchor(db, projector_version='3')
