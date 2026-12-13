"""ADR 0037 O8. Derived membership and transaction-local publication anchors."""
from .contract_versions import INDEX_FORMAT, JOINT_SCHEMA, require_discovery_projector
from .integrity import IntegrityError


class Unavailable(ValueError):
    """A live page cannot establish a usable publication."""


def _key(text):
    if not isinstance(text, str) or not text:
        raise IntegrityError('invalid discovery key')
    return text.encode('utf-8')


def _lifecycle(record):
    status = record['lifecycle_status']
    if status not in ('current', 'historical'):
        raise IntegrityError('invalid discovery lifecycle')
    return status


def membership(snapshot, *, projector_version):
    """Enumerate the complete selected snapshot, including mention-only subjects."""
    require_discovery_projector(projector_version=projector_version)
    if snapshot.projector_version != projector_version:
        raise IntegrityError('discovery snapshot mismatch')
    rows = {'subjects': [], 'mentions': [], 'beliefs': []}
    subjects = snapshot.records('entities')
    mentions = snapshot.records('mentions')
    for sid, subject in sorted(subjects.items()):
        mid = subject['constituting_mention_id']
        _key(mid)
        if (sid != subject['subject_id'] or mid not in mentions or mentions[mid]['subject_id'] != sid
                or mentions[mid]['event_id'] != subject['event_id']):
            raise IntegrityError('invalid constituting mention')
        rows['subjects'].append((projector_version, sid, _key(sid), _lifecycle(subject),
                                 mid, subject['event_id']))
    for mid, mention in sorted(mentions.items()):
        sid, eid = mention['subject_id'], mention['event_id']
        _key(eid)
        link = snapshot.record('entity_links', mid)
        event = snapshot.record('events', eid)
        if (mid != mention['mention_id'] or sid not in subjects or not link or not event
                or (link['mention_id'], link['subject_id'], link['event_id']) != (mid, sid, eid)
                or event['event_id'] != eid or event['payload']['mention_id'] != mid
                or event['payload']['subject_id'] != sid or event['payload']['text'] != mention['text']):
            raise IntegrityError('invalid recorded mention association')
        rows['mentions'].append((projector_version, mid, _key(mid), sid, _key(mention['text']), eid))
    current = set()
    for bid, belief in sorted(snapshot.beliefs().items()):
        sid, prop = belief['subject_id'], belief['property_id']
        if bid != belief['belief_id'] or sid not in subjects:
            raise IntegrityError('invalid belief association')
        status = _lifecycle(belief)
        if status == 'current':
            if (sid, prop) in current:
                raise IntegrityError('duplicate current belief scope')
            current.add((sid, prop))
        rows['beliefs'].append((projector_version, bid, _key(bid), sid, prop, _key(prop), status))
    return rows


def anchor(conn, *, projector_version):
    """Validate readiness association, without claiming exhaustive row coverage."""
    require_discovery_projector(projector_version=projector_version)
    if not conn.in_transaction:
        raise RuntimeError('discovery requires a consistent read transaction')
    if conn.execute('SELECT version FROM schema_meta').fetchone() != (JOINT_SCHEMA,):
        raise Unavailable('schema_requires_migration')
    if conn.execute("SELECT count(*) FROM sqlite_schema WHERE type='table' AND name IN "
                    "('o3_subjects','o3_mentions','o3_beliefs','o3_builds')").fetchone() != (4,):
        raise Unavailable('index_missing')
    if conn.execute("SELECT count(*) FROM sqlite_schema WHERE type='index' AND name IN "
                    "('idx_o3_mentions_text','idx_o3_mentions_subject','idx_o3_subjects_lifecycle',"
                    "'idx_o3_beliefs_subject','idx_o3_beliefs_property','idx_o3_beliefs_subject_property',"
                    "'idx_o3_event_profile')").fetchone() != (7,):
        raise Unavailable('index_missing')
    # Separate range probes keep the profile check on the metadata index.
    for predicate in ("schema_version < '0'", "schema_version > '1'",
                      "schema_version > '0' AND schema_version < '1'"):
        if conn.execute(f"SELECT 1 FROM events WHERE {predicate} LIMIT 1").fetchone():
            raise Unavailable('unknown_log_profile')
    if projector_version in ('2', '3') and conn.execute(
            "SELECT 1 FROM events WHERE schema_version='1' LIMIT 1").fetchone():
        raise Unavailable('unsupported_log_profile')
    return _publication(conn, projector_version)


def _publication(conn, projector_version):
    """Check the retained prefix even when a strict suffix prevents serving it."""
    selected = (projector_version,)
    build = conn.execute('SELECT index_format, log_position, event_id, event_hash FROM o3_builds '
                         'WHERE projector_version=?', selected).fetchone()
    if build is None:
        raise Unavailable('index_not_ready')
    if build[0] != INDEX_FORMAT:
        raise Unavailable('invalid_index_format')
    progress = conn.execute('SELECT log_position, event_id FROM derived_progress WHERE projector_version=?',
                            selected).fetchone()
    position, eid, digest = build[1:]
    if type(position) is not int or position < 0:
        raise Unavailable('invalid_anchor')
    if position == 0:
        if progress is not None or eid is not None or digest is not None:
            raise Unavailable('invalid_genesis')
        for table in ('o3_subjects', 'o3_mentions', 'o3_beliefs', 'committed_nodes', 'committed_roots',
                      'candidate_relations', 'projected_beliefs', 'projected_entities', 'projected_mentions',
                      'projected_claim_candidates', 'projected_events', 'projected_entity_links'):
            if conn.execute(f'SELECT 1 FROM {table} WHERE projector_version=? LIMIT 1', selected).fetchone():
                raise Unavailable('nonempty_genesis')
    elif (progress != (position, eid) or not eid or not digest
          or conn.execute('SELECT event_id,event_hash FROM events WHERE rowid=?',
                          (position,)).fetchone() != (eid, digest)):
        raise Unavailable('invalid_anchor')
    return position, eid, digest


def _clear(conn, projector_version):
    for table in ('o3_builds', 'o3_mentions', 'o3_beliefs', 'o3_subjects'):
        conn.execute(f'DELETE FROM {table} WHERE projector_version=?', (projector_version,))


def _genesis(conn, projector_version):
    conn.execute('INSERT INTO o3_builds VALUES (?, ?, 0, NULL, NULL)', (projector_version, INDEX_FORMAT))


def publish_delta(conn, delta, position, *, projector_version):
    """Write changed associations in the projection transaction, never append."""
    require_discovery_projector(projector_version=projector_version)
    if not conn.in_transaction:
        raise RuntimeError('joint publication requires a transaction')
    for sid, subject in delta.entities.items():
        conn.execute('INSERT INTO o3_subjects VALUES (?,?,?,?,?,?)',
                     (projector_version, sid, _key(sid), _lifecycle(subject),
                      subject['constituting_mention_id'], subject['event_id']))
    for mid, mention in delta.mentions.items():
        conn.execute('INSERT INTO o3_mentions VALUES (?,?,?,?,?,?)',
                     (projector_version, mid, _key(mid), mention['subject_id'],
                      _key(mention['text']), mention['event_id']))
    for bid, belief in delta.beliefs.items():
        prop = belief['property_id']
        # Ordinary candidate additions and endings do not change the container.
        row = (projector_version, bid, _key(bid), belief['subject_id'], prop,
               _key(prop), _lifecycle(belief))
        prior = conn.execute('SELECT * FROM o3_beliefs WHERE projector_version=? AND belief_id=?',
                             (projector_version, bid)).fetchone()
        if prior is None:
            conn.execute('INSERT INTO o3_beliefs VALUES (?,?,?,?,?,?,?)', row)
        elif prior != row:
            raise IntegrityError('inconsistent discovery belief association')
    result = conn.execute(
        'UPDATE o3_builds SET log_position=?, event_id=?, event_hash='
        '(SELECT event_hash FROM events WHERE rowid=? AND event_id=?) '
        'WHERE projector_version=? AND index_format=? AND log_position=?',
        (position, delta.event_id, position, delta.event_id, projector_version, INDEX_FORMAT, position-1))
    if result.rowcount != 1:
        raise Unavailable('missing or inconsistent build anchor')


def reconcile(conn, *, as_of):
    """Explicitly rebuild requested pairs and disable removed versions atomically."""
    from . import storage, writer

    if not isinstance(conn, writer.WriterConnection) or conn.owner_lock is None or conn.indexed_projectors is None:
        raise ValueError('schema 6 owner required')
    if conn.in_transaction:
        raise RuntimeError('reconciliation requires its own transaction')
    with conn.append_lock, storage._write_transaction(conn):
        conn.reconciled = False
        mixed = conn.execute("SELECT 1 FROM events WHERE schema_version='1' LIMIT 1").fetchone()
        for selected in ('2', '3', '4'):
            if selected in conn.indexed_projectors:
                if mixed and selected in ('2', '3'):
                    # V4 preserves pre-strict derivatives. Never replay a strict
                    # suffix through a frozen projector or invent lost readiness.
                    position, _, _ = _publication(conn, selected)
                    if conn.execute("SELECT 1 FROM events WHERE schema_version='1' AND rowid<=? LIMIT 1",
                                    (position,)).fetchone():
                        raise Unavailable('invalid_anchor')
                    continue
                storage._rebuild_locked(conn, as_of, selected)
            else:
                _clear(conn, selected)
    conn.reconciled = True


def check_report_restore(conn, log):
    """Validate every captured public report index against its exact applied prefix."""
    from . import projection, raw_projection, storage

    if conn.execute('SELECT version FROM schema_meta').fetchone() != (JOINT_SCHEMA,):
        return
    conn.execute('BEGIN')
    try:
        for selected in ('2', '3', '4'):
            present = any(conn.execute(f'SELECT 1 FROM o3_{table} WHERE projector_version=? LIMIT 1',
                                       (selected,)).fetchone() for table in
                          ('builds', 'subjects', 'mentions', 'beliefs'))
            if not present:
                continue
            position, _, _ = anchor(conn, projector_version=selected)
            # No index field depends on evaluation time. Use the recorded prefix
            # tip and slice by position first so a tied pending suffix stays out.
            at = log[position-1][0].recorded_at if position else conn.execute(
                'SELECT created_at FROM schema_meta').fetchone()[0]
            if selected == '4':
                raw = storage.read_raw_events(conn, projector_version=selected)
                snapshot = raw_projection.project_snapshot(raw[:position], as_of=at, projector_version=selected)
            else:
                snapshot = projection.project_snapshot(log[:position], at, selected)
            for table, expected in membership(snapshot, projector_version=selected).items():
                actual = conn.execute(f'SELECT * FROM o3_{table} WHERE projector_version=? ORDER BY 3',
                                      (selected,)).fetchall()
                if actual != expected:
                    raise IntegrityError(f'discovery restore mismatch in {table}')
    except Unavailable as exc:
        raise IntegrityError(f'discovery restore unavailable: {exc}') from exc
    finally:
        conn.execute('ROLLBACK')
