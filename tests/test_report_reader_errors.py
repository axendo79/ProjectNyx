"""ADR 0031 section 8(g): named report corruption has a stable error type.

Entirely synthetic history; no source acquisition or policy-admission claim.
"""
from contextlib import closing
import json

import pytest

from nyx import events, hashing, integrity, reports, storage


def _layer_a(conn):
    return (storage.read_all_events(conn),
            conn.execute('SELECT rowid, * FROM events ORDER BY rowid').fetchall(),
            conn.execute('SELECT rowid, * FROM payloads ORDER BY rowid').fetchall())


def _populate_report(conn, projector_version):
    scope = 'repo-path:' + hashing.canonical_json(['urn:nyx:synthetic', 'synthetic.md'])
    source = {'actor_id': 'synthetic-author', 'config': {
        'report_vocabulary': {'identity': 'synthetic-vocabulary', 'version': '1',
            'digest_algorithm': 'sha256', 'canonicalization_profile': 'nyx.canonical-json/1',
            'definition_digest': 'c' * 64},
        'report_artifact': {'kind': 'adr-path', 'repository': 'urn:nyx:synthetic',
            'path': 'synthetic.md', 'revision': '1' * 40, 'blob': 'b' * 40,
            'subject_scope': scope},
        'extractor': 'nyx.adr-literal/1',
        'report_locations': {'candidate': {'start_line': 1, 'end_line': 1,
                                         'start_byte': 0, 'end_byte': 8}},
    }}
    entries = [
        (events.ENTITY_MENTION_RECORDED,
         {'mention_id': 'mention', 'subject_id': 'subject', 'text': scope,
          'link_state': 'constitutive'}),
        (events.OBSERVATION_RECORDED,
         {'claims': [{'claim_candidate_id': 'candidate', 'belief_id': 'belief',
             'mention_id': 'mention', 'subject_id': 'subject',
             'property_id': 'adr.status.literal', 'value': 'Accepted',
             'verifiability': 'externally_checkable'}]}),
    ]
    for position, (kind, payload) in enumerate(entries, 1):
        stamp = f'2026-10-28T11:00:{position:02d}+00:00'
        pair = events.build_event(event_type=kind, origin_type='observed', source=source,
            source_class='synthetic', occurred_at=stamp, recorded_at=stamp,
            payload=payload, prev_event_hash=storage.last_event_hash(conn),
            entity_refs=['subject'], event_id=f'event-{position}')
        storage.safe_append_event(conn, *pair, projector_version=projector_version)
        storage.materialize_pending(conn, '2026-10-28T12:00:00+00:00', projector_version)


@pytest.mark.parametrize('projector_version', ['1', '2'])
@pytest.mark.parametrize('caller_transaction', [False, True])
def test_candidate_storage_corruption_uses_report_integrity_error(
        tmp_path, projector_version, caller_transaction):
    # ADR 0031 section 8(g): corrupt provenance differs from an absent named ID.
    with closing(storage.init_db(tmp_path / 'synthetic.db', create=True, indexed_projectors=set())) as conn:
        _populate_report(conn, projector_version)
        read = lambda names: reports.read_report_details(
            conn, names, projector_version=projector_version)
        assert read(['candidate'])['reports'][0]['value'] == 'Accepted'
        with pytest.raises(KeyError):
            read(['absent'])
        with pytest.raises(ValueError) as invalid:
            read([])
        assert type(invalid.value) is ValueError
        with pytest.raises(ValueError) as unsupported:
            reports.read_report_details(conn, ['candidate'], projector_version='0')
        assert type(unsupported.value) is ValueError
        log = _layer_a(conn)

        with conn:
            if projector_version == '1':
                table, column = storage._RECORD_TABLES['claim_candidates']
                conn.execute(f'UPDATE {table} SET content=? WHERE projector_version=? AND {column}=?',
                             ('{', projector_version, 'candidate'))
                expected_cause = json.JSONDecodeError
            else:
                root = conn.execute(
                    "SELECT root_hash FROM committed_roots WHERE projector_version=? AND kind='claim_candidates'",
                    (projector_version,)).fetchone()[0]
                conn.execute('DELETE FROM committed_nodes WHERE projector_version=? AND node_hash=?',
                             (projector_version, root))
                expected_cause = ValueError
        if caller_transaction:
            conn.execute('BEGIN')
            conn.execute('SAVEPOINT caller')
        with pytest.raises(integrity.IntegrityError, match='inconsistent report provenance') as failure:
            read(['candidate'])
        assert type(failure.value.__cause__) is expected_cause
        if caller_transaction:
            conn.execute('ROLLBACK TO caller')
            conn.execute('RELEASE caller')
        assert conn.in_transaction is caller_transaction
        assert _layer_a(conn) == log
        conn.rollback()


@pytest.mark.parametrize('projector_version', ['1', '2'])
@pytest.mark.parametrize('caller_transaction', [False, True])
def test_typed_integrity_error_keeps_identity_and_cause(
        tmp_path, monkeypatch, projector_version, caller_transaction):
    cause = ValueError('invalid stored content')
    error = integrity.IntegrityError('candidate failed validation')

    def corrupt_candidate(conn, identifier, version):
        assert conn.in_transaction
        assert (identifier, version) == ('candidate', projector_version)
        raise error from cause

    with closing(storage.init_db(tmp_path / 'typed.db', create=True, indexed_projectors=set())) as conn:
        _populate_report(conn, projector_version)
        log = _layer_a(conn)
        monkeypatch.setattr(storage, 'read_claim_candidate', corrupt_candidate)
        if caller_transaction:
            conn.execute('BEGIN')
            conn.execute('SAVEPOINT caller')
        with pytest.raises(integrity.IntegrityError) as failure:
            reports.read_report_details(conn, ['candidate'], projector_version=projector_version)
        assert failure.value is error
        assert failure.value.__cause__ is cause
        if caller_transaction:
            conn.execute('ROLLBACK TO caller')
            conn.execute('RELEASE caller')
        assert conn.in_transaction is caller_transaction
        assert _layer_a(conn) == log
        conn.rollback()


def _store_null_candidate(conn, version):
    """A present, decodable JSON null, including a correctly hashed version-2 leaf."""
    from nyx import merkle

    with conn:
        if version == '1':
            assert conn.execute(
                "UPDATE projected_claim_candidates SET content='null' "
                "WHERE projector_version='1' AND claim_candidate_id='candidate'").rowcount == 1
        else:
            leaf = merkle.put(None, 'candidate', None)
            conn.execute('INSERT INTO committed_nodes VALUES (?, ?, ?)', (version, leaf.digest, leaf.raw))
            assert conn.execute(
                "UPDATE committed_roots SET root_hash=? "
                "WHERE projector_version='2' AND kind='claim_candidates'", (leaf.digest,)).rowcount == 1


@pytest.mark.parametrize('projector_version', ['1', '2'])
@pytest.mark.parametrize('caller_transaction', [False, True])
def test_stored_null_is_not_a_missing_name(tmp_path, projector_version, caller_transaction):
    path = tmp_path / 'null.db'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as writer:
        _populate_report(writer, projector_version)
        before = _layer_a(writer)
        _store_null_candidate(writer, projector_version)
        with closing(storage.open_readonly(path)) as reader:
            reader.autocommit = True
            if caller_transaction:
                reader.execute('SAVEPOINT caller')
            with pytest.raises(integrity.IntegrityError, match='inconsistent report provenance'):
                reports.read_report_details(reader, ['candidate'], projector_version=projector_version)
            assert reader.in_transaction is caller_transaction
            with pytest.raises(KeyError) as missing:
                reports.read_report_details(reader, ['absent'], projector_version=projector_version)
            assert type(missing.value) is KeyError and missing.value.args == ('absent',)
            assert reader.in_transaction is caller_transaction
            if caller_transaction:
                reader.execute('ROLLBACK TO caller')
                reader.execute('RELEASE caller')
            assert not reader.in_transaction and reader.total_changes == 0
        assert _layer_a(writer) == before


@pytest.mark.parametrize('projector_version', ['1', '2'])
@pytest.mark.parametrize('caller_transaction', [False, True])
def test_autocommit_reader_snapshot_across_publication(tmp_path, projector_version, caller_transaction):
    path = tmp_path / 'advance.db'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as writer:
        _populate_report(writer, projector_version)
        with closing(storage.open_readonly(path)) as reader:
            reader.autocommit = True

            def read(name='candidate'):
                return reports.read_report_details(reader, [name], projector_version=projector_version)

            if caller_transaction:
                reader.execute('SAVEPOINT caller')
            before = read()
            assert before['publication'] == {'log_position': 2, 'stale': False}
            stamp = '2026-10-28T11:00:03+00:00'
            pair = events.build_event(
                event_type=events.ENTITY_MENTION_RECORDED, origin_type='observed',
                source={'actor_id': 'synthetic-author'}, source_class='synthetic',
                occurred_at=stamp, recorded_at=stamp, event_id='event-3',
                entity_refs=['other'], prev_event_hash=storage.last_event_hash(writer),
                payload={'mention_id': 'other-mention', 'subject_id': 'other',
                         'text': 'another subject', 'link_state': 'constitutive'})
            storage.safe_append_event(writer, *pair, projector_version)
            assert storage.materialize_pending(writer, stamp, projector_version) == 1
            log = _layer_a(writer)
            if caller_transaction:
                assert read() == before
                reader.execute('ROLLBACK TO caller')
                reader.execute('RELEASE caller')
            after = read()
            assert after['publication'] == {'log_position': 3, 'stale': False}
            assert after['reports'] == before['reports']
            assert not reader.in_transaction
            with pytest.raises(KeyError):
                read('absent')
            assert not reader.in_transaction and reader.total_changes == 0
            assert _layer_a(writer) == log
