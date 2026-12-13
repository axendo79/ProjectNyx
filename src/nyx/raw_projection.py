"""ADR 0036 S6 and V2/V5. Raw projector 4 and offline adoption proof."""
from dataclasses import dataclass, field

from . import committed, events, forward, hashing, integrity, projection
from .contract_versions import STRICT_PROJECTOR
from .reducer import SUPPORTED_EVENTS


@dataclass(frozen=True)
class Snapshot(forward.Snapshot):
    projector_version: str = field(default=STRICT_PROJECTOR, init=False)


def _checked(raw_log, projector_version):
    if projector_version != STRICT_PROJECTOR:
        raise ValueError('raw projection requires projector_version 4')

    def decoded():
        for envelope, body in raw_log:
            if not isinstance(envelope, events.Envelope) or not isinstance(body, events.Payload):
                raise integrity.IntegrityError('raw envelope and payload required')
            yield envelope, integrity.decode_recorded(envelope, body, projector_version=projector_version)

    # Validate the suffix even if a reducer would refuse an earlier event.
    return list(integrity._verified_chain(decoded(), None, None))


def _delta(snapshot, envelope, data, as_of):
    if envelope.event_type in forward.TRANSITIONS:
        return forward._transition_delta(snapshot, envelope, data, as_of, STRICT_PROJECTOR)
    if envelope.event_type not in SUPPORTED_EVENTS:
        raise NotImplementedError(f'unsupported strict event {envelope.event_type!r}')
    return committed._ordinary_delta(snapshot, envelope, data, as_of, STRICT_PROJECTOR)


def project_snapshot(raw_log, *, as_of, projector_version):
    checked = _checked(raw_log, projector_version)
    cutoff = projection._instant(as_of, 'as_of')
    snapshot = Snapshot()
    for position, (envelope, data) in enumerate(checked, 1):
        if projection._instant(envelope.recorded_at, 'recorded_at') > cutoff:
            break
        snapshot = snapshot.apply(_delta(snapshot, envelope, data, as_of), position)
    return snapshot


def _verify_step(previous, current, envelope, changed):
    for identifier in changed:
        belief = current.belief(identifier)
        prior = previous.header(identifier)
        predecessors = [] if prior is None else [
            {'belief_id': identifier, 'view_version_hash': prior['view_version_hash']}]
        roots = committed.full_result_roots(belief)
        record = {
            'lineage_format': 'nyx-belief-lineage/' + current.projector_version,
            'projector_version': current.projector_version,
            'producing_event': {'event_id': envelope.event_id, 'event_hash': envelope.event_hash},
            'predecessors': predecessors,
            'result': {k: v for k, v in belief.items() if k not in (
                *committed.COLLECTIONS, 'view_version_hash', 'projected_as_of')},
            'collection_roots': roots, 'result_root': committed.result_root(roots),
        }
        if hashing._sha256_hex(hashing.canonical_json(record)) != belief['view_version_hash']:
            raise integrity.IntegrityError('adoption lineage mismatch')


def _semantics(snapshot):
    records = snapshot.complete()
    for belief in records['beliefs'].values():
        del belief['view_version_hash']
    return hashing.canonical_json([snapshot.log_position, snapshot.event_id, records, snapshot.relations()])


def prove_adoption(raw_log, *, as_of, projector_version):
    """Compare every original position to 3. Never filter the adoption source."""
    checked = _checked(raw_log, projector_version)
    cutoff = projection._instant(as_of, 'as_of')
    old, new = forward.Snapshot(), Snapshot()
    for position, (envelope, data) in enumerate(checked, 1):
        if envelope.schema_version != '0' or projection._instant(envelope.recorded_at, 'recorded_at') > cutoff:
            raise ValueError('adoption requires complete old-profile history')
        old_delta = forward.Projector().reduce(old, envelope, data, as_of)
        new_delta = _delta(new, envelope, data, as_of)
        old_next = old.apply(old_delta, position)
        new_next = new.apply(new_delta, position)
        _verify_step(old, old_next, envelope, old_delta.beliefs)
        _verify_step(new, new_next, envelope, new_delta.beliefs)
        if _semantics(old_next) != _semantics(new_next):
            raise integrity.IntegrityError(f'adoption mismatch at position {position}')
        old, new = old_next, new_next
