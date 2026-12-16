#!/usr/bin/env python3
"""Independently inspect log integrity, projection coverage and commitments.

Only storage.open_readonly is used from the storage API. No normal decoder,
integrity validator, snapshot reader, reducer or projector is called. Hashing
and routing use shared contract primitives. Full maps are rebuilt here. Reconstruction uses
the shipped legacy and stage-two contracts; it is not a world-truth audit.

Full-log accounting includes pending appends: events beyond validated stored
publication progress are reported as pending, without affecting exit status.
Missing applied events and references absent from the log fail coverage.
Materialized contents are compared at their published
prefix. Evaluation-only projected_as_of is excluded and reported unchecked.
"""

import argparse
from bisect import bisect_left
from collections import defaultdict
from contextlib import closing
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from nyx import SCHEMA_VERSION, events, hashing, merkle
from nyx.storage import open_readonly


FIELDS = ('event_id', 'idempotency_key', 'schema_version', 'event_type',
          'occurred_at', 'recorded_at', 'source', 'source_class', 'origin_type',
          'payload_hash', 'entity_refs', 'prev_event_hash', 'event_hash')
KINDS = ('beliefs', 'entities', 'mentions', 'entity_links', 'claim_candidates', 'events')
COLLECTIONS = ('claim_candidates', 'event_dependencies', 'identity_records')
CHECKS = ('envelope_hash', 'event_schema', 'chain', 'payload_hash', 'idempotency_key',
          'recorded_at', 'coverage', 'freshness', 'merkle', 'lineage', 'relations')
OBSERVATION = 'observation_recorded'
MENTION = 'entity_mention_recorded'
CORRECTION = 'correction_appended'
REPLACEMENT = 'candidate_replaced'
EXPIRY = 'candidate_expired'
ORIGINS = frozenset((events.ORIGIN_OBSERVED, events.ORIGIN_USER_STATED,
                    events.ORIGIN_VERIFIED_EXTERNAL, events.ORIGIN_DERIVED,
                    events.ORIGIN_PERSONAL))
TRANSITIONS = {CORRECTION: ('corrected', 'corrected_by'),
               REPLACEMENT: ('replaced', 'replaced_by'), EXPIRY: ('expired', 'expired_at')}


def digest(value):
    return hashing._sha256_hex(hashing.canonical_json(value))


def _full_root(members, *, route=None):
    """Reconstruct a complete ADR 0025 map without intermediate insertion paths.

    Each call reads every logical member anew. Sorted routes make both sides
    of a branch contiguous. Their first differing bit is the first difference
    between the two endpoints. No stored node or previous root is an input.
    """
    if not members:
        return merkle.EMPTY
    def bits(key):
        # Only the immutable key determines routing. Never memoize a leaf or its value.
        if route is not None and type(key) is str and len(key) <= 512:
            return route(key)
        return merkle.route(key)

    leaves = sorted((bits(key), digest(dict(format='nyx-map/1', kind='leaf', key=key, value=value)))
                    for key, value in members.items())

    def build(start, end):
        if end - start == 1:
            return leaves[start][1]
        first, last = leaves[start][0], leaves[end - 1][0]
        if first == last:
            raise ValueError('distinct Merkle keys have a routing hash collision')
        width = (first ^ last).bit_length()
        prefix = (first >> width) << width
        # The boundary is the first route with a one at this branch bit.
        split = bisect_left(leaves, (prefix | (1 << (width - 1)),), start, end)
        return digest(dict(format='nyx-map/1', kind='branch', bit=256 - width,
                           prefix=f'{prefix:064x}', left=build(start, split), right=build(split, end)))

    try:
        return build(0, len(leaves))
    finally:
        # Break the self-reference even on failed audits. Otherwise a full
        # leaf list per reconstruction can survive until cyclic collection.
        del build


def instant(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError('timestamp has no UTC offset')
    return parsed


class Report:
    def __init__(self, db, version):
        self.data = dict(db=str(db), projector=version,
                        checked=dict.fromkeys(CHECKS, 0), failures=[], unchecked=[], pending=[])

    def check(self, kind, where, condition, message):
        self.data['checked'][kind] += 1
        if not condition:
            self.data['failures'].append(dict(check=kind, location=str(where), message=message))
        return condition

    def skip(self, kind, where, message):
        item = dict(check=kind, location=str(where), message=message)
        if item not in self.data['unchecked']:
            self.data['unchecked'].append(item)

    def result(self):
        return dict(ok=not self.data['failures'], **self.data)


def _unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError('duplicate_payload_key')
        result[name] = value
    return result


def read_log(conn, report):
    rows = conn.execute('SELECT rowid AS log_position,* FROM events ORDER BY rowid').fetchall()
    payloads = defaultdict(list)
    for row in conn.execute('SELECT * FROM payloads'):
        payloads[row['event_id']].append(dict(row))
    entries, previous_hash, previous_time = [], None, None
    seen_ids, seen_keys = set(), set()
    for row in rows:
        envelope = {field: row[field] for field in FIELDS}
        eid = envelope['event_id']
        report.check('event_schema', eid, envelope['schema_version'] == SCHEMA_VERSION or
                     (report.data['projector'] == '4' and envelope['schema_version'] == '1'),
                     'unsupported event envelope schema version')
        report.check('event_schema', eid, envelope['origin_type'] in ORIGINS,
                     'unknown origin_type')
        report.check('event_schema', eid, eid not in seen_ids and envelope['idempotency_key'] not in seen_keys,
                     'duplicate event identity or idempotency key')
        seen_ids.add(eid)
        seen_keys.add(envelope['idempotency_key'])
        material = {k: v for k, v in envelope.items() if k not in ('event_hash', 'prev_event_hash')}
        try:
            actual = hashing.event_hash(material, envelope['prev_event_hash'])
            report.check('envelope_hash', eid, actual == envelope['event_hash'], 'envelope hash mismatch')
        except (TypeError, ValueError) as error:
            report.check('envelope_hash', eid, False, f'cannot hash envelope: {error}')
        report.check('chain', eid, envelope['prev_event_hash'] == previous_hash,
                     'predecessor mismatch (genesis requires NULL)' if not entries else 'predecessor does not match previous log row')
        previous_hash = envelope['event_hash']
        try:
            stamp = instant(envelope['recorded_at'])
            if entries and previous_time is None:
                report.skip('recorded_at', eid, 'previous timestamp is invalid; adjacent comparison unavailable')
            else:
                report.check('recorded_at', eid, previous_time is None or stamp >= previous_time,
                             'recorded_at precedes the previous log event')
            previous_time = stamp
        except (TypeError, ValueError) as error:
            report.check('recorded_at', eid, False, f'invalid recorded_at: {error}')
            previous_time = None
        data = None
        payload_available = False
        matching = payloads.pop(eid, [])
        if report.check('payload_hash', eid, len(matching) == 1, f'expected one payload row; found {len(matching)}'):
            payload = matching[0]
            try:
                if payload['redacted']:
                    report.skip('payload_hash', eid, 'redacted payload: no shipped redacted replay contract')
                else:
                    if envelope['schema_version'] == '1':
                        if report.data['projector'] != '4':
                            raise ValueError('unsupported strict profile')
                        # json.loads also accepts BLOBs. The recorded strict profile requires text.
                        if not isinstance(payload['ciphertext'], str):
                            raise ValueError('missing strict payload text')
                        # Preserve decoded member names before numeric conversion.
                        json.loads(payload['ciphertext'], object_pairs_hook=_unique_object,
                                   parse_int=str, parse_float=str)
                    data = json.loads(payload['ciphertext'])
                    payload_available = True
                    report.check('payload_hash', eid,
                                 digest(data) == envelope['payload_hash'] == payload['payload_hash'],
                                 'payload hash differs from envelope commitment or payload-row hash')
            except (TypeError, ValueError) as error:
                report.check('payload_hash', eid, False, f'missing or invalid payload content: {error}')
        if payload_available:
            try:
                source = json.loads(envelope['source'])
                # V0 section 1 / ADR 0003: independently assemble the formula
                # using only the verifier's shared serialization/hash primitives.
                actual_key = hashing._sha256_hex('\x1f'.join([
                    source['actor_id'], envelope['occurred_at'], hashing.canonical_json(data)]))
                report.check('idempotency_key', eid, actual_key == envelope['idempotency_key'],
                             'idempotency key does not match submitted contents')
            except (TypeError, ValueError, KeyError) as error:
                report.check('idempotency_key', eid, False, f'cannot compute idempotency key: {error}')
        else:
            report.skip('idempotency_key', eid, 'payload content unavailable; idempotency formula cannot be checked')
        entries.append((row['log_position'], envelope, data))
    for eid in payloads:
        report.check('payload_hash', eid, False, 'orphan payload has no event in the log')
    return entries


@dataclass(frozen=True, slots=True)
class _Branch:
    """Two validated children. Share descendants without copying their maps."""
    left: object
    right: object

    def items(self):
        stack = [self]
        while stack:
            part = stack.pop()
            if isinstance(part, _Branch):
                stack.extend((part.right, part.left))
            else:
                yield from part.items()

    def __iter__(self):
        return (key for key, _ in self.items())


class Trees:
    """Traverse raw node rows, then independently rebuild declared roots."""
    def __init__(self, conn, report):
        self.report, self.nodes, self.memo, self.root_cache = report, {}, {}, {}
        self.routes = {}
        self.route_bounds = {}
        self.hash_validity = {}
        report.data['merkle_inventory'] = dict(retained_nodes=0, distinct_roots_rebuilt=0, lineage_headers=0)
        for row in conn.execute("SELECT node_hash,content FROM committed_nodes WHERE projector_version=?",
                                (report.data['projector'],)):
            report.data['merkle_inventory']['retained_nodes'] += 1
            key, raw = row
            report.check('merkle', key, key not in self.nodes, 'duplicate stored node identity')
            try:
                node = json.loads(raw)
                valid = isinstance(node, dict) and node.get('format') == 'nyx-map/1'
                canonical = hashing.canonical_json(node) if valid else None
                report.check('merkle', key, valid and hashing._sha256_hex(canonical) == key and canonical == raw,
                             'stored node hash/encoding differs from canonical content')
                if valid:
                    self.nodes[key] = node
            except (TypeError, ValueError) as error:
                report.check('merkle', key, False, f'invalid node JSON: {error}')
        # Retained historical and unreachable nodes are part of the audit too.
        for key in self.nodes:
            self._visit(key, set())

    def _route(self, key):
        # Routing depends only on the immutable key, across all retained nodes.
        if key not in self.routes:
            self.routes[key] = merkle.route(key)
        return self.routes[key]

    def _matches_route(self, root, members, bit, prefix, side):
        if not members:
            return True
        # A prefix plus side denotes one contiguous routing interval. Every
        # descendant is in it iff both extrema are in it (ADR 0025 section 2).
        return all(merkle.prefix(bits, bit) == prefix and merkle.direction(bits, bit) == side
                   for bits in self.route_bounds[root])

    def _valid_hash(self, value):
        if not isinstance(value, str):
            return False
        if value not in self.hash_validity:
            self.hash_validity[value] = merkle.valid_hash(value)
        return self.hash_validity[value]

    def members(self, root, active):
        part = self._visit(root, active)
        return dict(part.items()) if part is not None else None

    def _visit(self, root, active):
        if root == merkle.EMPTY:
            return {}
        if not self._valid_hash(root):
            self.report.check('merkle', repr(root), False, 'invalid root/child digest')
            return None
        if root in self.memo:
            return self.memo[root]
        if root in active or len(active) > 256:
            self.report.check('merkle', root, False, 'cycle or excessive depth in node graph')
            return None
        node = self.nodes.get(root)
        if node is None:
            self.report.check('merkle', root, False, 'missing referenced node')
            self.memo[root] = None
            return None
        active = active | {root}
        result = None
        if node.get('kind') == 'leaf':
            valid = set(node) == {'format', 'kind', 'key', 'value'} and isinstance(node.get('key'), str) and bool(node['key'])
            if self.report.check('merkle', root, valid, 'invalid leaf fields/key'):
                result = {node['key']: node['value']}
                bits = self._route(node['key'])
                self.route_bounds[root] = (bits, bits)
        elif node.get('kind') == 'branch':
            valid = (set(node) == {'format', 'kind', 'bit', 'prefix', 'left', 'right'}
                     and type(node.get('bit')) is int and 0 <= node['bit'] < 256
                     and self._valid_hash(node.get('prefix')))
            if self.report.check('merkle', root, valid, 'invalid branch fields'):
                left = self._visit(node['left'], active)
                right = self._visit(node['right'], active)
                if left is not None and right is not None:
                    # A key has one route. Strictly disjoint route intervals
                    # exclude duplicate keys, including shared descendants.
                    # Check the exact canonical prefix and both sides as well.
                    valid = (bool(left) and bool(right)
                             and self.route_bounds[node['left']][1] < self.route_bounds[node['right']][0])
                    valid = valid and all(self._matches_route(child, group, node['bit'], int(node['prefix'], 16), side)
                                          for side, (child, group) in enumerate(((node['left'], left), (node['right'], right))))
                    if self.report.check('merkle', root, valid, 'noncanonical branching, duplicate key or wrong child routing'):
                        result = _Branch(left, right)
                        self.route_bounds[root] = (self.route_bounds[node['left']][0],
                                                   self.route_bounds[node['right']][1])
        else:
            self.report.check('merkle', root, False, 'invalid stored node kind (empty roots are implicit)')
        self.memo[root] = result
        return result

    def root(self, root, where):
        if isinstance(root, str) and root in self.root_cache:
            # The same root was already independently rebuilt in this audit.
            # Enumerate again on demand. Never retain all expanded prefixes.
            return self.members(root, set()) if self.root_cache[root] else None
        members = self.members(root, set())
        if members is not None:
            try:
                rebuilt = _full_root(members, route=self._route)
                self.report.data['merkle_inventory']['distinct_roots_rebuilt'] += 1
                self.report.check('merkle', where, rebuilt == root, 'root does not recompute from its leaves')
            except (TypeError, ValueError) as error:
                self.report.check('merkle', where, False, f'cannot reconstruct canonical root: {error}')
                members = None
        if isinstance(root, str):
            self.root_cache[root] = members is not None
        return members


def load_projection(conn, version, report):
    records = {kind: {} for kind in KINDS}
    headers, trees = [], None
    if version == '0':
        for row in conn.execute('SELECT * FROM resolved_beliefs'):
            record = dict(row)
            try:
                for field in ('supporting_events', 'opposing_events', 'superseding_events'):
                    record[field] = json.loads(record[field])
                report.check('coverage', record['belief_id'], record['belief_id'] not in records['beliefs'],
                             'duplicate materialized belief identity')
                records['beliefs'][record['belief_id']] = record
            except (TypeError, ValueError) as error:
                report.check('coverage', row['belief_id'], False, f'invalid legacy projection JSON: {error}')
    elif version == '1':
        for kind in KINDS:
            for row in conn.execute(f'SELECT * FROM projected_{kind} WHERE projector_version=?', (version,)):
                try:
                    record = json.loads(row['content'])
                    report.check('coverage', f'{kind}/{row[1]}', row[1] not in records[kind],
                                 'duplicate projected record identity')
                    if not isinstance(record, dict):
                        report.check('coverage', f'{kind}/{row[1]}', False,
                                     'projected record content is not an object')
                        continue
                    if kind == 'entity_links':
                        report.check('coverage', row[1], row['link_state'] == record.get('link_state') == 'constitutive'
                                     and row['entity_link_confidence'] is None
                                     and record.get('entity_link_confidence') is None,
                                     'typed link fields differ from constitutive/no-confidence content')
                    records[kind][row[1]] = record
                except (TypeError, ValueError) as error:
                    report.check('coverage', row[1], False, f'invalid projected record: {error}')
    elif version in ('2', '3', '4'):
        trees = Trees(conn, report)
        root_rows = conn.execute("SELECT kind,root_hash FROM committed_roots WHERE projector_version=?", (version,)).fetchall()
        roots = dict(root_rows)
        report.check('merkle', 'root inventory', len(root_rows) == len(roots), 'duplicate committed root kind')
        if roots:
            report.check('merkle', 'root inventory', set(roots) == {*KINDS, 'current_beliefs'}, 'incomplete or extra index roots')
        for kind, root in roots.items():
            members = trees.root(root, f'index/{kind}')
            if members is not None:
                records[kind] = members
        for key, node in trees.nodes.items():
            value = node.get('value')
            if node.get('kind') == 'leaf' and isinstance(value, dict) and 'collection_roots' in value:
                headers.append((f'node/{key}', value))
        cache = {}
        for bid, raw in conn.execute("SELECT belief_id,content FROM projected_beliefs WHERE projector_version=?", (version,)):
            try:
                report.check('coverage', bid, bid not in cache, 'duplicate cached header identity')
                cache[bid] = json.loads(raw)
                headers.append((f'header/{bid}', cache[bid]))
            except (TypeError, ValueError) as error:
                report.check('coverage', bid, False, f'invalid cached header JSON: {error}')
        compare_maps('header cache', records['beliefs'], cache, report)
    return records, headers, trees


def clean(record):
    return {k: v for k, v in record.items() if k != 'projected_as_of'} if isinstance(record, dict) else record


def compare_maps(kind, expected, stored, report):
    for key in sorted(expected.keys() | stored.keys()):
        report.check('coverage', f'{kind}/{key}', key in expected and key in stored and
                     hashing.canonical_json(clean(expected.get(key))) == hashing.canonical_json(clean(stored.get(key))),
                     'missing, extra or differing projected record relative to independent reconstruction')


def references(value, *, retained=None):
    """Only structural event-reference fields, never arbitrary claim/source data."""
    if isinstance(value, dict):
        seen = None
        if retained is not None:
            # Trees owns these decoded leaves during this check_headers call.
            # A key alone could name different records at different prefixes.
            hit = retained.get(id(value))
            if hit is not None and hit[0] is value:
                yield from hit[1]
                return
            if len(retained) < 512:
                seen = []
        for key, member in value.items():
            if key in ('value', 'current_value', 'payload', 'source', 'text'):
                continue
            if key == 'event_id':
                items = (member,)
            elif key in ('event_ids', 'supporting_events', 'opposing_events', 'superseding_events') and isinstance(member, list):
                items = member
            elif isinstance(member, (dict, list)):
                items = references(member)
            else:
                continue
            # Capture in this frame. Wrapping the walk in another generator
            # can put a deep but previously readable record over the stack limit.
            if seen is None:
                yield from items
            else:
                for ref in items:
                    yield ref
                    if seen is not None:
                        if type(ref) is str and len(ref) <= 256 and len(seen) < 8:
                            seen.append(ref)
                        else:
                            seen = None
        if seen is not None:
            retained[id(value)] = value, tuple(seen)
    elif isinstance(value, list):
        for member in value:
            if isinstance(member, (dict, list)):
                yield from references(member)


def lineage_record(version, envelope, prior_hash, belief):
    predecessors = [] if prior_hash is None else [{'belief_id': belief['belief_id'], 'view_version_hash': prior_hash}]
    if version == '1':
        return hashing.belief_lineage(version, envelope['event_id'], envelope['event_hash'], predecessors, belief)
    return dict(lineage_format='nyx-belief-lineage/' + version, projector_version=version,
                producing_event={'event_id': envelope['event_id'], 'event_hash': envelope['event_hash']},
                predecessors=hashing.canonical_set(predecessors),
                result={k: v for k, v in belief.items() if k not in
                        (*COLLECTIONS, 'view_version_hash', 'projected_as_of', 'collection_roots', 'result_root')},
                collection_roots=belief['collection_roots'], result_root=belief['result_root'])


class Replay:
    """Assemble records from recorded claims, not from stored derived inputs.

    Full collection reconstruction is deliberate here. Each belief's previous
    hash comes from this reconstruction, never the header being checked.
    """
    def __init__(self, version, conn):
        self.version, self.conn = version, conn
        # One replay only. This never consults the stored-tree traversal or its routes.
        self.route = lru_cache(maxsize=512)(merkle.route)
        self.records = {kind: {} for kind in KINDS}
        self.collections = {}
        self.history = {}
        self.belief_pairs = {}
        self.relations = {}

    def append(self, envelope, payload):
        if not isinstance(payload, dict):
            raise ValueError('payload unavailable or not an object')
        eid, event_type = envelope['event_id'], envelope['event_type']
        instant(envelope['occurred_at'])
        if self.version == '0':
            if event_type not in (OBSERVATION, CORRECTION):
                raise NotImplementedError(f'projector 0 has no {event_type} semantics')
            self.legacy(envelope, payload)
            return
        transition = self.version in ('3', '4') and event_type in TRANSITIONS
        if event_type not in (OBSERVATION, MENTION) and not transition:
            raise NotImplementedError(f'stage two has no {event_type} semantics')
        records = self.records
        target_belief, targets = self.transition_targets(envelope, payload) if transition else (None, [])
        if eid in records['events']:
            raise ValueError('duplicate event identity')
        dependency = dict(event_id=eid, event_hash=envelope['event_hash'], envelope=envelope, payload=payload)
        records['events'][eid] = dependency
        if event_type == MENTION:
            mid, sid = payload['mention_id'], payload['subject_id']
            if payload['link_state'] != 'constitutive' or mid in records['mentions'] or sid in records['entities']:
                raise ValueError('invalid bootstrap or reused identity')
            records['entities'][sid] = dict(subject_id=sid, lifecycle_status='current', constituting_mention_id=mid,
                                           event_id=eid, predecessors=[])
            records['mentions'][mid] = dict(mention_id=mid, subject_id=sid, text=payload['text'], event_id=eid)
            records['entity_links'][mid] = dict(mention_id=mid, subject_id=sid, link_state='constitutive',
                                              entity_link_confidence=None, event_id=eid)
            return
        if envelope['origin_type'] != 'observed' and not (transition and event_type == EXPIRY):
            raise NotImplementedError('non-observed origin-to-state semantics are unimplemented')
        source = json.loads(envelope['source'])
        touched = set()
        if transition:
            claims = [] if event_type == EXPIRY else [payload['claim']]
            touched.add(target_belief)
            groups = self.collections[target_belief]
            groups['event_dependencies'][eid] = dependency
            for cid in targets:
                candidate = deepcopy(records['claim_candidates'][cid])
                candidate.update(live_status=TRANSITIONS[event_type][0], superseding_events=[eid])
                records['claim_candidates'][cid] = groups['claim_candidates'][cid] = candidate
                self.relations[(cid, eid)] = TRANSITIONS[event_type][1]
        elif not isinstance(payload.get('claims'), list) or not payload['claims']:
            raise ValueError('observation has no claim collection')
        else:
            claims = payload['claims']
        for claim in claims:
            bid, cid, sid, mid = (claim[k] for k in ('belief_id', 'claim_candidate_id', 'subject_id', 'mention_id'))
            if cid in records['claim_candidates'] or records['mentions'][mid]['subject_id'] != sid:
                raise ValueError('candidate reused or mention/subject mismatch')
            entity, mention, link = records['entities'][sid], records['mentions'][mid], records['entity_links'][mid]
            pair = (sid, claim['property_id'])
            try:
                other_id = self.belief_pairs.get(pair)
            except TypeError:
                # Preserve the old comparison behavior for malformed, unhashable
                # properties; accepted properties are exact opaque strings.
                other_id = next((key for key, other in records['beliefs'].items()
                                 if (other['subject_id'], other['property_id']) == pair), None)
            if other_id is not None and other_id != bid:
                raise ValueError('duplicate subject/property belief')
            if bid in records['beliefs'] and (records['beliefs'][bid]['subject_id'], records['beliefs'][bid]['property_id']) != (sid, claim['property_id']):
                raise ValueError('belief changes subject/property')
            candidate = dict(claim, verification_state='verified',
                verification_basis={'kind': 'direct_observation', 'event_ids': [eid]},
                supporting_events=[eid], opposing_events=[], superseding_events=[], restrictions=[], predecessors=[],
                occurred_at=envelope['occurred_at'], recorded_at=envelope['recorded_at'], source=source,
                source_class=envelope['source_class'], origin_type=envelope['origin_type'],
                provenance_paths=[[{'event_id': link['event_id'], 'mention_id': mid, 'subject_id': sid},
                                   {'event_id': eid, 'belief_id': bid, 'claim_candidate_id': cid}]])
            if self.version in ('3', '4'):
                candidate['live_status'] = 'live'
            records['claim_candidates'][cid] = candidate
            groups = self.collections.setdefault(bid, {k: {} for k in COLLECTIONS})
            groups['claim_candidates'][cid] = candidate
            identity = dict(entity=entity, mention=mention, link=link)
            groups['identity_records'][hashing.canonical_json(identity)] = identity
            groups['event_dependencies'][eid] = dependency
            groups['event_dependencies'][link['event_id']] = records['events'][link['event_id']]
            records['beliefs'].setdefault(bid, dict(belief_id=bid, subject_id=sid, property_id=claim['property_id'],
                                                   lifecycle_status='current', predecessors=[], resolution_status='no_authoritative_head'))
            try:
                self.belief_pairs[pair] = bid
            except TypeError:
                pass  # Unhashable malformed properties use the comparison path.
            touched.add(bid)
        for bid in sorted(touched):
            belief = records['beliefs'][bid]
            prior = belief.get('view_version_hash')
            belief['updated_at'] = envelope['recorded_at']
            if self.version == '1':
                belief.update({k: hashing.canonical_set(list(v.values())) for k, v in self.collections[bid].items()})
            else:
                roots = {k: _full_root(v, route=self.route) for k, v in self.collections[bid].items()}
                belief.update(collection_roots=roots, result_root=digest({'format': 'nyx-result/1', 'collections': roots}))
            record = lineage_record(self.version, envelope, prior, belief)
            belief['view_version_hash'] = digest(record)
            self.history[(bid, eid)] = (prior, deepcopy(belief))

    def transition_targets(self, envelope, payload):
        """Closed ADR 0034/0035 validation independent of production handlers."""
        expiry = envelope['event_type'] == EXPIRY
        required = {'belief_id', 'targets', 'basis'} if expiry else {'claim', 'targets', 'basis'}
        if set(payload) != required:
            raise ValueError('invalid transition payload fields')
        basis = payload['basis']
        kind = 'stated_error' if envelope['event_type'] == CORRECTION else 'stated'
        if (not isinstance(basis, dict) or set(basis) != {'kind', 'statement'}
                or basis['kind'] != kind or not isinstance(basis['statement'], str) or not basis['statement']):
            raise ValueError('invalid transition basis')
        claim = None if expiry else payload['claim']
        if claim is not None:
            if (not isinstance(claim, dict) or set(claim) != {'mention_id', 'subject_id', 'property_id',
                    'belief_id', 'claim_candidate_id', 'value', 'verifiability'}
                    or any(not isinstance(claim[k], str) or not claim[k] for k in
                           ('mention_id', 'subject_id', 'property_id', 'belief_id', 'claim_candidate_id'))
                    or claim['verifiability'] not in ('externally_checkable', 'locally_checkable',
                        'subjective', 'structurally_unverifiable')
                    or claim['claim_candidate_id'] in self.records['claim_candidates']):
                raise ValueError('invalid or reused transition claim')
        bid = payload['belief_id'] if expiry else claim['belief_id']
        belief = self.records['beliefs'].get(bid)
        targets = payload['targets']
        if (not isinstance(targets, list) or not targets
                or any(not isinstance(cid, str) or not cid for cid in targets)
                or targets != hashing.canonical_set(targets) or belief is None
                or belief['lifecycle_status'] != 'current'):
            raise ValueError('invalid transition targets/belief')
        if claim is not None and (claim['subject_id'], claim['property_id']) != (
                belief['subject_id'], belief['property_id']):
            raise ValueError('fresh claim scope differs from target belief')
        if envelope['entity_refs'] is not None:
            refs = json.loads(envelope['entity_refs'])
            if (not isinstance(refs, list) or any(not isinstance(ref, str) for ref in refs)
                    or set(refs) != {belief['subject_id']}):
                raise ValueError('transition entity_refs differs from affected subject')
        for cid in targets:
            target = self.records['claim_candidates'][cid]
            if (target['live_status'] != 'live' or target['belief_id'] != bid
                    or (target['subject_id'], target['property_id']) != (belief['subject_id'], belief['property_id'])):
                raise ValueError('target is non-live or outside exact scope')
            if 'report_vocabulary' in target['source'].get('config', {}):
                raise ValueError('report-scoped transition is deferred under ADR 0035')
            if (target['verification_basis']['kind'] != 'direct_observation' or target['predecessors']
                    or target['restrictions'] or target['opposing_events']):
                raise ValueError('target dependency requires ADR 0015 section 5')
            if envelope['event_type'] == CORRECTION:
                recorded = self.records['events'][target['supporting_events'][0]]['envelope']
                if instant(envelope['occurred_at']) < instant(recorded['occurred_at']):
                    raise ValueError('backdated correction')
        for candidate in self.records['claim_candidates'].values():
            if any(cid in candidate[field] for cid in targets for field in ('predecessors', 'restrictions')):
                raise ValueError('reverse dependency requires ADR 0015 section 5')
        return bid, targets

    def legacy(self, envelope, payload):
        bid = payload['belief_id']
        belief = self.records['beliefs'].get(bid)
        older = belief is not None and instant(envelope['occurred_at']) < instant(belief['value_occurred_at'])
        if older and envelope['event_type'] == CORRECTION:
            raise ValueError('backdated correction has no accepted semantics')
        if belief is None:
            belief = dict(belief_id=bid, supporting_events=[], opposing_events=[], superseding_events=[], view_version_hash='')
        belief['supporting_events'].append(envelope['event_id'])
        if envelope['event_type'] == CORRECTION:
            belief['superseding_events'].append(envelope['event_id'])
        if not older:
            if envelope['origin_type'] != 'observed':
                raise NotImplementedError('non-observed origin-to-state semantics are unimplemented')
            value = payload['value']
            # SQLite TEXT affinity is part of the shipped legacy representation.
            if isinstance(value, (int, float)):
                value = self.conn.execute('SELECT CAST(? AS TEXT)', (value,)).fetchone()[0]
            belief.update(current_value=value, value_occurred_at=envelope['occurred_at'], verification_state='verified',
                          verifiability=payload['verifiability'], display_origin=envelope['origin_type'],
                          resolution_basis=('direct observation (world-oracle class, Inv. 4)' if envelope['event_type'] == OBSERVATION
                                            else 'correction supersedes prior value (Inv. 6 superseding event)'))
        belief['view_version_hash'] = hashing._sha256_hex(belief['view_version_hash'] + envelope['event_hash'])
        belief['updated_at'] = envelope['recorded_at']
        self.records['beliefs'][bid] = belief


def check_headers(headers, trees, replay, entries, report):
    retained = {}
    log = {envelope['event_id']: (position, envelope) for position, envelope, _ in entries}
    for where, header in headers:
        report.data['merkle_inventory']['lineage_headers'] += 1
        try:
            roots = header['collection_roots']
            if not report.check('merkle', where, isinstance(roots, dict) and set(roots) == set(COLLECTIONS), 'invalid collection-root inventory'):
                continue
            report.check('merkle', where, digest({'format': 'nyx-result/1', 'collections': roots}) == header['result_root'], 'result root does not bind collection roots')
            groups = {k: trees.root(v, f'{where}/{k}') for k, v in roots.items()}
            for kind, members in groups.items():
                if members is not None:
                    for key, member in members.items():
                        if not isinstance(member, dict):
                            report.check('merkle', f'{where}/{kind}/{key}', False, 'collection member is not a record')
                            continue
                        expected_key = (hashing.canonical_json(member) if kind == 'identity_records' else
                                        member.get('claim_candidate_id' if kind == 'claim_candidates' else 'event_id'))
                        report.check('merkle', f'{where}/{kind}/{key}', key == expected_key, 'incorrect collection member key')
                        for ref in references(member, retained=retained):
                            report.check('coverage', where, isinstance(ref, str) and ref in log, f'projected reference absent from log: {ref!r}')
            dependencies = groups['event_dependencies']
            if not dependencies or any(k not in log for k in dependencies):
                report.skip('lineage', where, 'cannot identify producing event from complete dependencies')
                continue
            eid = max(dependencies, key=lambda k: log[k][0])
            expected = replay.history.get((header['belief_id'], eid))
            if expected is None:
                report.skip('lineage', where, 'no independently reconstructible belief history for producing event')
                continue
            prior, expected_header = expected
            record = lineage_record(replay.version, log[eid][1], prior, header)
            report.check('lineage', where, digest(record) == header['view_version_hash'], 'lineage does not commit to result and independently reconstructed predecessor')
            report.check('lineage', where, clean(header) == expected_header, 'header/collections differ from independently reconstructed event result')
        except (KeyError, TypeError, ValueError) as error:
            report.check('lineage', where, False, f'malformed lineage-bearing header: {error}')


def check_freshness(conn, projector_version, entries, report):
    """ADR 0014 §8 / ADR 0025 §1: append indexes cover the full committed log.

    Reconstruct independently of publication progress, including pending events.
    The legacy operational updated_at is not an event-derived commitment.
    """
    subjects, associations, legacy = {}, {}, {}
    try:
        for _, envelope, payload in entries:
            if not isinstance(payload, dict):
                raise NotImplementedError('payload unavailable; index reconstruction unavailable')
            eid = envelope['event_id']
            if projector_version == '0':
                if envelope['event_type'] not in (OBSERVATION, CORRECTION):
                    raise NotImplementedError('unsupported legacy event for freshness reconstruction')
                legacy[payload['belief_id']] = (eid, envelope['event_hash'])
            elif envelope['event_type'] == MENTION:
                subjects[payload['subject_id']] = eid
            elif envelope['event_type'] == OBSERVATION:
                for claim in payload['claims']:
                    subjects[claim['subject_id']] = eid
                    associations[claim['belief_id']] = claim['subject_id']
            elif projector_version in ('3', '4') and envelope['event_type'] in TRANSITIONS:
                bid = payload['belief_id'] if envelope['event_type'] == EXPIRY else payload['claim']['belief_id']
                subjects[associations[bid]] = eid
            else:
                raise NotImplementedError('unsupported stage-two event for freshness reconstruction')
    except (KeyError, TypeError, NotImplementedError) as error:
        report.skip('freshness', 'append indexes', str(error))
        return
    if projector_version == '0':
        expected = {key: value for key, value in legacy.items()}
        rows = conn.execute('SELECT entity_id,latest_event_id,latest_event_hash FROM entity_event_index').fetchall()
        stored = {row[0]: (row[1], row[2]) for row in rows}
        inventories = [('entity_event_index', expected, stored, len(rows))]
        report.skip('freshness', 'entity_event_index.updated_at', 'operational clock diagnostic is not committed by Layer A')
    else:
        # Both compatible projector indexes are updated by every stage-two append.
        versions = ('1', '2')
        if projector_version == '3' or conn.execute(
                "SELECT 1 FROM identity_event_index WHERE projector_version='3' LIMIT 1").fetchone():
            versions += ('3',)
        if projector_version == '4' or conn.execute(
                "SELECT 1 FROM identity_event_index WHERE projector_version='4' LIMIT 1").fetchone():
            versions += ('4',)
        expected_subjects = {(v, sid): eid for v in versions for sid, eid in subjects.items()}
        expected_beliefs = {(v, bid): sid for v in versions for bid, sid in associations.items()}
        identity_rows = conn.execute('SELECT projector_version,subject_id,latest_event_id FROM identity_event_index').fetchall()
        belief_rows = conn.execute('SELECT projector_version,belief_id,subject_id FROM belief_event_index').fetchall()
        inventories = [('identity_event_index', expected_subjects, {(r[0], r[1]): r[2] for r in identity_rows}, len(identity_rows)),
                       ('belief_event_index', expected_beliefs, {(r[0], r[1]): r[2] for r in belief_rows}, len(belief_rows))]
    for table, expected, stored, count in inventories:
        report.check('freshness', table, count == len(stored), 'duplicate append freshness identity')
        for key in sorted(expected.keys() | stored.keys()):
            report.check('freshness', f'{table}/{key}', key in expected and key in stored and expected[key] == stored[key],
                         'missing, extra or differing append index relative to the full committed log')


def _audit_access_paths(conn, report):
    """Check actual O8 index associations independently of the production DDL."""
    paths = {
        'mentions_text': ('o3_mentions', 'text_bytes', 'mention_key'),
        'mentions_subject': ('o3_mentions', 'subject_id', 'mention_key'),
        'subjects_lifecycle': ('o3_subjects', 'lifecycle_status', 'subject_key'),
        'beliefs_subject': ('o3_beliefs', 'subject_id', 'lifecycle_status', 'belief_key'),
        'beliefs_property': ('o3_beliefs', 'property_key', 'lifecycle_status', 'belief_key'),
        'beliefs_subject_property': ('o3_beliefs', 'subject_id', 'property_key', 'lifecycle_status', 'belief_key'),
        'event_profile': ('events', 'schema_version'),
    }
    for suffix, (table, *keys) in paths.items():
        name = 'idx_o3_' + suffix
        if table != 'events':
            keys.insert(0, 'projector_version')
        indexes = {r['name']: r for r in conn.execute(f'PRAGMA index_list({table})')}
        columns = [(r['name'], r['desc'], r['coll']) for r in conn.execute(f'PRAGMA index_xinfo({name})')
                   if r['key']]
        report.check('coverage', name, name in indexes and not indexes[name]['partial']
                     and not indexes[name]['unique'] and columns == [(key, 0, 'BINARY') for key in keys],
                     'missing or inconsistent discovery access path')


def _audit_discovery(conn, report, records, entries, position):
    """Enumerate every O8 column directly from this verifier's replay."""
    selected = report.data['projector']
    params = (selected,)
    if conn.execute('SELECT version FROM schema_meta').fetchone()[0] != 6:
        if getattr(report, 'require_discovery', False):
            report.check('coverage', 'o3_builds', False, 'discovery requires schema 6')
        return
    rows = {table: [tuple(row) for row in conn.execute(
        f'SELECT * FROM {table} WHERE projector_version=?', params)]
        for table in ('o3_builds', 'o3_subjects', 'o3_mentions', 'o3_beliefs')}
    if not any(rows.values()) and not getattr(report, 'require_discovery', False):
        return
    # Strict logs and nonpositive starts were already checked before replay.
    if selected in ('2', '3') and entries and entries[0][0] > 0:
        _audit_positions(entries, report)
    _audit_access_paths(conn, report)
    if records is None:
        report.check('coverage', 'o3_builds', False, 'published prefix cannot be reconstructed')
        return
    if position == 0:
        for table in ('committed_roots', 'committed_nodes', 'candidate_relations',
                      *(f'projected_{kind}' for kind in KINDS)):
            present = conn.execute(f'SELECT 1 FROM {table} WHERE projector_version=? LIMIT 1', params).fetchone()
            report.check('coverage', table, present is None, 'nonempty discovery genesis')
    event = next((e for p, e, _ in entries if p == position), {})
    expected = {
        'o3_builds': [(selected, 'nyx-o3-index/1', position, event.get('event_id'), event.get('event_hash'))],
        'o3_subjects': [(selected, sid, sid.encode(), subject['lifecycle_status'],
                         subject['constituting_mention_id'], subject['event_id'])
                        for sid, subject in records['entities'].items()],
        'o3_mentions': [(selected, mid, mid.encode(), mention['subject_id'],
                         mention['text'].encode(), mention['event_id'])
                        for mid, mention in records['mentions'].items()],
        'o3_beliefs': [(selected, bid, bid.encode(), belief['subject_id'], belief['property_id'],
                        belief['property_id'].encode(), belief['lifecycle_status'])
                       for bid, belief in records['beliefs'].items()],
    }
    for table, inventory in expected.items():
        report.check('coverage', table, len(inventory) == len(rows[table]) and
                     set(inventory) == set(rows[table]), 'missing, extra or altered discovery row')


def verify_discovery(db, *, projector_version):
    """Require a ready O3 publication, even when every row was removed."""
    if projector_version not in ('2', '3', '4'):
        raise ValueError('unsupported discovery projector')
    report = Report(db, projector_version)
    report.require_discovery = True
    try:
        with closing(open_readonly(db)) as conn:
            verify_connection(conn, projector_version, report)
    except (sqlite3.Error, OSError, ValueError, LookupError, TypeError, AttributeError) as error:
        report.check('coverage', 'o3_inventory', False, type(error).__name__)
    return report.result()


def _audit_positions(entries, report):
    """Check the entire ordered log, including any unpublished suffix."""
    for expected, (position, envelope, _) in enumerate(entries, 1):
        if position != expected:
            report.check('coverage', envelope['event_id'], False, 'non-contiguous event positions')
            report.data['freshness'].update(state='unknown', unpublished_events=None)
            break


def verify_connection(conn, version, report):
    conn.row_factory = sqlite3.Row
    conn.execute('BEGIN')  # One consistent snapshot for log, roots and progress.
    entries = read_log(conn, report)
    report.data['event_count'] = len(entries)
    if version not in ('0', '1', '2', '3', '4'):
        for kind in ('coverage', 'merkle', 'lineage'):
            report.skip(kind, version, 'unsupported projector contract')
        return
    if version == '3' and not report.check('coverage', 'schema',
            conn.execute('SELECT version FROM schema_meta').fetchone()[0] in (5, 6),
            'projector 3 requires schema 5'):
        return
    if version == '4' and not report.check('coverage', 'schema',
            conn.execute('SELECT version FROM schema_meta').fetchone()[0] == 6,
            'projector 4 requires schema 6'):
        return
    check_freshness(conn, version, entries, report)
    records, headers, trees = load_projection(conn, version, report)
    progress_rows = conn.execute('SELECT log_position,event_id FROM derived_progress WHERE projector_version=?', (version,)).fetchall()
    report.check('coverage', 'derived_progress', len(progress_rows) <= 1, 'duplicate publication checkpoint')
    progress = progress_rows[0] if progress_rows else None
    tip = entries[-1][0] if entries else 0
    position = progress[0] if progress else 0
    if progress:
        prefix_valid = report.check('coverage', 'derived_progress', type(position) is int and
                                    any(p == position and e['event_id'] == progress[1] for p, e, _ in entries),
                                    'progress does not identify a log prefix')
        if not prefix_valid:
            position = 0  # Only a loop bound; no publication position is inferred.
    elif version in ('1', '2', '3', '4') and (any(records.values()) or (trees and trees.nodes)):
        prefix_valid = False
        report.check('coverage', 'derived_progress', False, 'materialization exists without a publication checkpoint')
    elif version == '0' and records['beliefs']:
        prefix_valid = False
        report.skip('coverage', 'derived_progress', 'legacy materialization has no recorded applied position')
    else:
        prefix_valid = True
    report.data['freshness'] = dict(state=('unknown' if not prefix_valid or (not progress and version == '0' and records['beliefs']) else
                                          'unpublished' if position < tip else 'current'),
                                   applied_position=progress[0] if progress else None, append_position=tip,
                                   unpublished_events=sum(p > position for p, _, _ in entries) if prefix_valid else None)
    # Zero denotes an empty prefix. Older unindexed positive gaps stay unchanged.
    if version == '4' or (entries and entries[0][0] <= 0):
        _audit_positions(entries, report)
    ids = {e['event_id'] for _, e, _ in entries}
    represented = set(records['events']) if version != '0' else set()
    for kind, members in records.items():
        for key, record in members.items():
            for ref in references(record):
                valid = isinstance(ref, str) and ref in ids
                report.check('coverage', f'{kind}/{key}', valid, f'projected reference absent from log: {ref!r}')
                if version == '0' and valid:
                    represented.add(ref)
    for p, envelope, _ in entries:
        if envelope['event_id'] not in represented:
            if not prefix_valid:
                report.skip('coverage', envelope['event_id'], 'missing projected event; publication position is unknown')
                continue
            if p > position:
                report.data['pending'].append(dict(check='coverage', location=envelope['event_id'],
                    log_position=p, applied_position=position, message='committed but unpublished'))
                continue
        report.check('coverage', envelope['event_id'], envelope['event_id'] in represented,
                     'event missing from projection despite publication progress claiming it was applied')
    replay = Replay(version, conn)
    expected = deepcopy(replay.records)
    expected_relations = {}
    # A frozen reducer may refuse a later pending transition. The already
    # reconstructed publication must still undergo every equality check.
    prefix_complete = position == 0
    complete = True
    for p, envelope, payload in entries:
        if not complete:
            report.skip('coverage', envelope['event_id'], 'independent reconstruction unavailable after earlier unsupported/invalid event')
            continue
        try:
            replay.append(envelope, payload)
            if p == position:
                expected = deepcopy(replay.records)
                expected_relations = dict(replay.relations)
                prefix_complete = True
        except NotImplementedError as error:
            complete = False
            if version in ('3', '4') and envelope['event_type'] in TRANSITIONS:
                report.check('coverage', envelope['event_id'], False, str(error))
            else:
                report.skip('coverage', envelope['event_id'], str(error))
        except (KeyError, TypeError, ValueError) as error:
            complete = False
            report.check('coverage', envelope['event_id'], False, f'independent reconstruction failed: {error}')
    if version in ('2', '3', '4'):
        reconstructed = expected if prefix_valid and prefix_complete else None
        _audit_discovery(conn, report, reconstructed, entries, position)
    if prefix_valid and (complete or (version in ('2', '3', '4') and prefix_complete)):
        for kind in KINDS:
            compare_maps(kind, expected[kind], records[kind], report)
        if version in ('2', '3', '4'):
            pairs = {hashing.canonical_json([b['subject_id'], b['property_id']]): bid for bid, b in expected['beliefs'].items()}
            compare_maps('current_beliefs', pairs, records.get('current_beliefs', {}), report)
        if version in ('3', '4'):
            event_positions = {e['event_id']: p for p, e, _ in entries}
            expected_rows = {(cid, eid, relation, event_positions[eid])
                             for (cid, eid), relation in expected_relations.items()}
            rows = conn.execute("SELECT target_candidate_id,event_id,relation,log_position "
                                "FROM candidate_relations WHERE projector_version=?", (version,)).fetchall()
            report.check('relations', 'inventory', len(rows) == len(expected_rows) and
                         {tuple(row) for row in rows} == expected_rows,
                         'missing, extra, duplicate or altered relation relative to recorded transitions')
            by_candidate = {cid: (eid, relation) for cid, eid, relation, _ in expected_rows}
            for cid, candidate in records['claim_candidates'].items():
                if not isinstance(candidate, dict):
                    report.check('relations', cid, False, 'candidate is not a record')
                    continue
                ending = by_candidate.get(cid)
                status = 'live' if ending is None else {rel: state for state, rel in TRANSITIONS.values()}[ending[1]]
                report.check('relations', cid, candidate.get('live_status') == status and
                             candidate.get('superseding_events') == ([] if ending is None else [ending[0]]),
                             'candidate status/superseding events differ from relation and recorded event')
    else:
        report.skip('coverage', 'projection equality', 'complete reconstruction or valid publication prefix unavailable')
    if version in ('2', '3', '4'):
        check_headers(headers, trees, replay, entries, report)
        # Publication retains immutable nodes (ADR 0025); checking only the
        # surviving current header would miss deletion of historical lineage.
        retained = {header.get('view_version_hash') for where, header in headers
                    if where.startswith('node/') and isinstance(header, dict)
                    and isinstance(header.get('view_version_hash'), str)}
        event_positions = {e['event_id']: p for p, e, _ in entries}
        for (bid, eid), (_, header) in replay.history.items():
            if prefix_valid and event_positions[eid] <= position:
                report.check('lineage', f'{bid}/{eid}', header['view_version_hash'] in retained,
                             'published historical lineage header is absent from retained nodes')
    else:
        report.skip('merkle', version, 'this projector has no ADR 0025 Merkle representation')
        report.skip('lineage', version, 'no separately retained historical lineage records; final lineage compared with reconstructed belief under coverage')
    report.skip('coverage', 'projected_as_of', 'evaluation-only time is not compared; no shared evaluation time was requested')


def verify_store(db, projector='0'):
    report = Report(db, projector)
    try:
        with closing(open_readonly(db)) as conn:
            verify_connection(conn, projector, report)
    except (sqlite3.Error, OSError, ValueError, LookupError, TypeError, AttributeError) as error:
        report.data['failures'].append(dict(check='store', location=str(db), message=f'{type(error).__name__}: {error}'))
    return report.result()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--db', required=True)
    parser.add_argument('--projector', default='0')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    result = verify_store(args.db, args.projector)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    else:
        for category in ('failures', 'pending', 'unchecked'):
            for item in result[category]:
                print(f"{category.upper()} [{item['check']}] {item['location']}: {item['message']}")
        print('Checked: ' + ', '.join(f'{k}={v}' for k, v in result['checked'].items()))
        print('Freshness: ' + json.dumps(result.get('freshness', {'state': 'unchecked'})))
        if 'merkle_inventory' in result:
            print('Merkle inventory: ' + json.dumps(result['merkle_inventory']))
        print(f"{len(result['failures'])} failures; {len(result['pending'])} pending events; {len(result['unchecked'])} unchecked findings")
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
