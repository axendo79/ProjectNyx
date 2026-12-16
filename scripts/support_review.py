"""Display alternative caller-supplied links in one complete, trusted client trace."""
from collections import defaultdict, deque
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_memory as memory, context_packet as display, local_transport as wire
from scripts.context_packet import require, valid_digest

ORIGIN = ('agent', 'session', 'projector_version', 'source', 'as_of', 'position',
          'prefix_hash', 'tip', 'published', 'unchecked')
ENDINGS = {'corrected_by': 'corrected', 'expired_at': 'expired', 'replaced_by': 'replaced'}


def _request(dependencies, signals, targets, as_of):
    require(type(dependencies) is type(signals) is dict and type(targets) is list)
    require(1 <= len(targets) <= 64 and len(dependencies) + len(signals) <= 64)
    require(all(type(ids) is list for ids in dependencies.values()))
    require(len(dependencies) + len(signals) + sum(map(len, dependencies.values())) <= 64)
    require(all(value in ('weakened', 'withdrawn') for value in signals.values()))
    ids = [*dependencies, *signals, *targets, *(i for group in dependencies.values() for i in group)]
    require(all(type(i) is str and 0 < len(i) <= wire.INPUT for i in ids))
    names = set(dependencies) | set(signals)
    for supports in dependencies.values():
        names.update(memory.identifiers(supports))
    require(set(memory.identifiers(targets)) <= names)
    request = dict(op='trace', include_sources=True, dependencies=dependencies, signals=signals)
    if as_of is not None:
        require(type(as_of) is str and 0 < len(as_of) <= wire.INPUT)
        request['as_of'] = as_of
    encoded = memory.encode(request)
    require(display.size(encoded) <= wire.INPUT)
    return encoded, names


def _origin(answer, as_of, expected):
    require(isinstance(answer, dict) and all(answer.get(k) == v for k, v in expected.items())
            and answer.get('interpretation') == 'Possible loss of support. Falsity is undetermined.'
            and answer.get('status') == 'ok' and answer.get('complete') is True
            and answer.get('stale') is False and answer.get('missing') == []
            and all(k in answer for k in ORIGIN) and display.size(memory.encode(answer)) <= display.LIMIT)
    origin = {k: answer[k] for k in ORIGIN}
    unchecked = origin['unchecked']
    require(isinstance(unchecked, list)
            and all(isinstance(item, dict) and set(item) == {'check', 'location', 'message'}
                    and all(isinstance(v, str) and v for v in item.values()) for item in unchecked)
            and any(item['check'] == 'coverage' and item['location'] == 'projected_as_of'
                    for item in unchecked)
            and all(type(origin[k]) is int and 0 <= origin[k] <= origin['tip']
                    for k in ('tip', 'published', 'position'))
            and origin['position'] > 0 and valid_digest(origin['prefix_hash']))
    require(origin['as_of'] == as_of and origin['source'] == ('published' if as_of is None else 'replay'))
    if as_of is None:
        require(origin['position'] == origin['tip'] == origin['published'])
    return origin


def _observed(claim, sources, agent):
    support = memory.identifiers(claim.get('supporting_events'))
    require(len(support) == 1 and support[0] in sources)
    source = sources[support[0]]
    require(claim.get('source') == dict(actor_id=agent, config=dict(
                session=source['session'], reference=source['source']))
            and claim.get('recorded_at') == source['recorded_at']
            and claim.get('origin_type') == 'observed' and claim.get('source_class') == 'direct_observation'
            and claim.get('verification_basis') == dict(kind='direct_observation', event_ids=support))
    paths = claim.get('provenance_paths')
    require(isinstance(paths, list) and len(paths) == 1 and isinstance(paths[0], list)
            and len(paths[0]) == 2 and paths[0][1] == dict(event_id=support[0],
                belief_id=claim.get('belief_id'), claim_candidate_id=claim['claim_candidate_id']))
    # Ordinary candidates require a prior mention in a separate event.
    mention = paths[0][0]
    require(source['position'] > 1 and isinstance(mention, dict)
            and memory.label(mention.get('event_id')) not in sources
            and mention.get('mention_id') == memory.label(claim.get('mention_id'))
            and mention.get('subject_id') == memory.label(claim.get('subject_id')))
    return support


def _time(value):
    when = datetime.fromisoformat(memory.label(value))
    require(when.tzinfo is not None)
    return when


def _inventory(answer, origin, names, query):
    sources, evidence = answer.get('sources'), answer.get('evidence')
    signals, deps = query['signals'], query['dependencies']
    require(isinstance(sources, dict) and isinstance(evidence, dict) and names == set(evidence))
    require(answer.get('supplied_signals') == signals)
    supports, endings, times, nodes = defaultdict(list), {}, {}, {}
    for eid, item in sources.items():
        require(isinstance(item, dict) and set(item) == set(display.SOURCE) and item['event_id'] == eid
                and type(item['position']) is int and 0 < item['position'] <= origin['position']
                and item['position'] not in times and valid_digest(item['event_hash']))
        if item['position'] == origin['position']:
            require(item['event_hash'] == origin['prefix_hash'])
        memory.label(eid)
        memory.attribution_label(item['source'])
        memory.attribution_label(item['session'])
        times[item['position']] = _time(item['recorded_at'])
    ordered = [times[pos] for pos in sorted(times)]
    require(ordered == sorted(ordered))
    if origin['as_of'] is not None:
        cutoff = _time(origin['as_of'])
        require(all(time <= cutoff for time in ordered))
    for cid in sorted(names):
        detail = evidence[cid]
        require(isinstance(detail, dict) and 'ending_relation' in detail)
        claim, ending = detail.get('candidate'), detail['ending_relation']
        require(isinstance(claim, dict) and claim.get('claim_candidate_id') == cid)
        support = _observed(claim, sources, origin['agent'])
        scope = tuple(memory.label(claim.get(key)) for key in ('belief_id', 'subject_id', 'property_id'))
        supports[support[0]].append(scope)
        if ending is not None:
            require(isinstance(ending, dict) and set(ending) == {
                'target_candidate_id', 'relation', 'event_id', 'log_position'})
            eid, role = ending['event_id'], ending['relation']
            require(ending['target_candidate_id'] == cid and isinstance(role, str) and role in ENDINGS
                    and claim.get('live_status') == ENDINGS[role] and claim.get('superseding_events') == [eid]
                    and isinstance(eid, str) and eid in sources and type(ending['log_position']) is int
                    and sources[eid]['position'] == ending['log_position']
                    and all(sources[sid]['position'] < ending['log_position'] for sid in support))
            require(endings.setdefault(eid, (role, scope)) == (role, scope))
        else:
            require(claim.get('live_status') == 'live' and claim.get('superseding_events') == [])
        nodes[cid] = dict(support=support, ending=ending, signal=signals.get(cid),
                          dependencies=deps.get(cid, []))
    require(supports.keys() | endings.keys() == set(sources))
    for eid in endings.keys() & supports.keys():
        # An observed transition may also introduce one in-scope successor.
        role, scope = endings[eid]
        require(role != 'expired_at' and supports[eid] == [scope])
    return nodes, sources


def _paths(nodes):
    # Validate the single breadth-first path selected by the trusted trace.
    reverse = {name: [] for name in nodes}
    selected = {}
    for name, node in nodes.items():
        if node['ending'] or node['signal']:
            selected[name] = [name]
        for source in node['dependencies']:
            reverse[source].append(name)
    queue = deque(selected)
    while queue:
        current = queue.popleft()
        for dependent in reverse[current]:
            if dependent not in selected:
                selected[dependent] = selected[current] + [dependent]
                queue.append(dependent)
    return selected


def _reachable(nodes, start):
    # A node reaches itself through a nonempty chain only in a cycle.
    seen, stack = set(), nodes[start]['dependencies'][:]
    while stack:
        node = stack.pop()
        if node not in seen:
            seen.add(node)
            stack.extend(nodes[node]['dependencies'])
    return seen


def review(read, *, agent, session, projector_version, dependencies, signals, targets,
           max_bytes, as_of=None):
    """Ask a trusted read capability for one trace. Return all reachable direct links or refuse."""
    require(type(max_bytes) is int and 1 <= max_bytes <= display.LIMIT)
    expected = memory.identity(agent, projector_version) | dict(session=memory.attribution_label(session))
    encoded, names = _request(dependencies, signals, targets, as_of)
    targets = targets[:]
    # The trace itself does not echo the graph. Bind the original request,
    # including edges not present on any selected path, to this one response.
    answer = read(json.loads(encoded))
    query = json.loads(encoded)
    origin = _origin(answer, as_of, expected)
    nodes, sources = _inventory(answer, origin, names, query)
    paths = _paths(nodes)
    require(paths == answer.get('review_paths'))
    selected = {name: paths.get(name) for name in targets}
    reachable = set(targets)
    for target in targets:
        reachable.update(_reachable(nodes, target))
    kept = {name: nodes[name] for name in sorted(reachable)}
    events = {eid: sources[eid] for node in kept.values() for eid in node['support']}
    for node in kept.values():
        if node['ending']:
            eid = node['ending']['event_id']
            events[eid] = sources[eid]
    binding = sha256(memory.encode(dict(query=query, answer=answer, targets=targets)).encode()).hexdigest()
    packet = memory.encode(dict(format='nyx-support-review/1', origin=origin, targets=targets,
                                binding=binding, selected=selected, nodes=kept, events=events,
                                cycle_members=[name for name in kept if name in _reachable(kept, name)],
                                edge_count=sum(len(node['dependencies']) for node in kept.values()),
                                supplied_nodes=len(nodes), independence='undetermined',
                                interpretation=answer['interpretation']))
    if display.size(packet) > max_bytes:
        raise ValueError('review budget cannot preserve all supplied alternatives for the targets')
    return packet
