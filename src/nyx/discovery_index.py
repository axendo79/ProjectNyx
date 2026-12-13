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
    if projector_version in ('2', '3'):
        for comparison in ('<', '>'):
            if conn.execute(f"SELECT 1 FROM events WHERE schema_version {comparison} '0' LIMIT 1").fetchone():
                raise Unavailable('unsupported_log_profile')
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
