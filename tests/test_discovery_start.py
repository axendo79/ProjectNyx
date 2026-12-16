"""NEW ADR 0037 O7/O8. Live anchors must distinguish empty from corrupt."""
from contextlib import closing
import sqlite3

import pytest

from nyx import discovery, discovery_index, storage
from scripts import agent_demo, agent_memory
from test_strict_positions import AT, history, layout


REFUSAL = dict(status='unavailable', reason='invalid_anchor')


def pending(path, version):
    with closing(storage.init_db(path, create=True, indexed_projectors={version}, clock=lambda: AT)) as db:
        discovery_index.reconcile(db, as_of=AT)
        with closing(storage.open_readonly(path)) as reader:
            page = discovery.list_subjects(reader, projector_version=version)
            assert page['status'] == 'ok' and page['items'] == [] and not page['stale']
            assert page['prefix']['log_position'] == page['tip']['log_position'] == 0
        fields = agent_demo.submissions()['label'].copy()
        del fields['op']
        owner = agent_memory.identity('sensor', '4' if version == '4' else '3')
        storage.append_submission(db, agent_memory.prepare(owner, 'probe', **fields), version)


@pytest.mark.parametrize('version', ['2', '3', '4'])
@pytest.mark.parametrize('start', [0, -1, 7, 2**63-1])
def test_genesis_does_not_hide_invalid_first_event(tmp_path, version, start):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    pending(source, version)
    layout(source, target, (start,))
    with closing(storage.open_readonly(source)) as reader:
        page = discovery.list_subjects(reader, projector_version=version)
        assert page['status'] == 'ok' and page['stale'] and page['items'] == []
        assert page['tip']['log_position'] == 1
    before = target.read_bytes()
    with closing(storage.open_readonly(target)) as reader:
        for fn in (discovery.list_subjects, discovery.list_mentions, discovery.list_beliefs,
                   discovery.list_properties):
            assert fn(reader, projector_version=version) == REFUSAL
        assert discovery.find_mention(reader, text='x', mode='prefix', projector_version=version) == REFUSAL
        assert discovery.list_subjects(reader, projector_version=version, cursor='?') == dict(status='invalid_cursor')
        assert not reader.in_transaction and reader.total_changes == 0
    assert target.read_bytes() == before


@pytest.mark.parametrize('version', ['2', '3', '4'])
def test_matched_publication_and_detail_handle_cannot_hide_bad_start(tmp_path, version):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, version, indexed=True)
    layout(source, target, (0, 2, 3))
    with closing(storage.open_readonly(source)) as reader:
        item = discovery.list_beliefs(reader, projector_version=version)['items'][0]
        handle = item['handle']
        assert discovery.read_details(reader, handle=handle, projector_version=version)['status'] == 'ok'
    with closing(storage.open_readonly(target)) as reader:
        reader.execute('BEGIN')
        reader.execute('SAVEPOINT caller')
        assert discovery.read_details(reader, handle=handle, projector_version=version) == REFUSAL
        assert discovery.list_beliefs(reader, projector_version=version) == REFUSAL
        with pytest.raises(discovery_index.Unavailable, match='invalid_anchor'):
            discovery_index.anchor(reader, projector_version=version)
        reader.execute('RELEASE caller')
        assert reader.in_transaction and reader.total_changes == 0


def test_profile_and_readiness_refusals_stay_specific(tmp_path):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    pending(source, '4')
    layout(source, target, (0,))
    with closing(storage.open_readonly(target)) as reader:
        for version in ('2', '3'):
            assert discovery.list_subjects(reader, projector_version=version) == dict(
                status='unavailable', reason='unsupported_log_profile')
    old, broken = tmp_path / 'old', tmp_path / 'broken'
    history(old, '3', indexed=False)
    layout(old, broken, (0, 2, 3))
    with closing(storage.open_readonly(broken)) as reader:
        assert discovery.list_subjects(reader, projector_version='3') == dict(
            status='unavailable', reason='index_not_ready')


@pytest.mark.parametrize('version', ['2', '3', '4'])
@pytest.mark.parametrize('position', [1, 2])
@pytest.mark.parametrize('raw', ["CAST(X'80' AS TEXT)", "X'80'", "'short'", "'" + 'A'*64 + "'"])
def test_invalid_hash_cannot_become_cursor_material_or_escape_detail(tmp_path, version, position, raw):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, version, indexed=True)
    with closing(storage.open_readonly(source)) as reader:
        handle = discovery.list_beliefs(reader, projector_version=version)['items'][0]['handle']
    # Change selected hash in a newly constructed copy. At position two,
    # keep the other copy in the build row equal so equality alone passes.
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src, \
            closing(sqlite3.connect(target, autocommit=True)) as db:
        digest, = src.execute('SELECT event_hash FROM events WHERE rowid=?', (position,)).fetchone()
        row = 0
        for line in src.iterdump():
            event = line.startswith('INSERT INTO "events"')
            row += int(event)
            if (event and row == position) or line.startswith('INSERT INTO "o3_builds"'):
                line = line.replace(repr(digest), raw)
            db.execute(line)
        db.execute('PRAGMA journal_mode=WAL')
    before = target.read_bytes()
    with closing(storage.open_readonly(target)) as reader:
        details = discovery.read_details(reader, handle=handle, projector_version=version)
        page = discovery.list_subjects(reader, projector_version=version, page_size=1)
        assert details == page == (dict(status='unavailable', reason='invalid_index')
                                   if raw.startswith('CAST') else REFUSAL)
        assert not reader.in_transaction and reader.total_changes == 0
    assert target.read_bytes() == before
