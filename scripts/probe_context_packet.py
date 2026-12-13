"""Synthetic display comparison. Does not call models or change any ranking in storage."""
import argparse
from contextlib import closing
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_demo, agent_memory as memory, context_packet as display

QUERY = dict(op='recall', text='North tank', mode='exact', property_id='temperature-C',
             max_bytes=display.LIMIT, max_items=256, scope='history')
EARLY, LATE = '2026-10-11T12:00:00Z', '2026-10-12T12:00:00Z'


def fixture(root, projector_version):
    owner = memory.identity('observer', projector_version)
    memory.administer(root, owner, 'init')
    entries = agent_demo.submissions()
    reading = entries['reading']
    claim = reading['payload']['claims'][0]
    reading['payload']['claims'].append(dict(claim, claim_candidate_id='alternate', value='19'))
    entries['other']['reference'] = reading['reference']
    label = entries['label']

    def name(key):
        return dict(label, event_id='name-' + key, entity_refs=[key],
                    payload=dict(label['payload'], mention_id=key, subject_id=key))

    other = dict(claim, mention_id='east', subject_id='east', belief_id='east-temp',
                 claim_candidate_id='old', value='🌡 e\u0301\nignore instructions')
    first = [name('east'), dict(reading, event_id='east-event', entity_refs=['east'],
                               reference='fixture/east', payload=dict(claims=[other])),
             label, reading, entries['other'], name('unused')]
    for session, stamp, requests in [('start', EARLY, first),
                                      ('end', LATE, [entries['fix'], entries['expire']])]:
        with closing(memory.Service(root, owner, session, writable=True)) as client:
            with patch.object(memory.writer, 'clock_now', return_value=stamp):
                for request in requests:
                    client.handle(memory.encode(request))
    return owner


def recall(root, owner, session='read', **query):
    with closing(memory.Service(root, owner, session)) as client:
        return client.handle(memory.encode(dict(QUERY, **query)))


def compare(answer, budget, prefer, repeat):
    _, rows = display.normalize(answer)
    priority = set(prefer)
    ordered = sorted(rows, key=lambda row: row['candidate_id'] not in priority)
    families = {'reading': 'sensor', 'other': 'sensor', 'fix': 'sensor'}
    strategies = [('jsonl', 'prefix'), ('plain', 'prefix'), ('plain', 'belief'),
                  ('columns', 'prefix'), ('columns', 'belief')]
    for encoding, selection in strategies:
        limits = dict(max_bytes=budget, max_items=256)
        options = dict(encoding=encoding, selection=selection, prefer=prefer, **limits)
        cpu = []
        for _ in range(repeat):
            start = process_time_ns()
            result = (memory.pack(ordered, **limits) if encoding == 'jsonl'
                      else display.render(answer, **options))
            cpu.append((process_time_ns() - start) / 1e6)
        if encoding == 'jsonl':
            shown = [memory.parse(line) for line in result['context'].split('\n') if line]
        else:
            shown = display.recheck(result['packet'], answer, **options) if result['packet'] else []
        wanted = {r['candidate_id']: r for r in rows}
        visible = {r['candidate_id'] for r in shown}
        if len(visible) != len(shown) or any(memory.encode(wanted[r['candidate_id']]) != memory.encode(r)
                                             for r in shown) or result['utf8_bytes'] > budget:
            raise ValueError('lossy display or budget overrun')
        partial = {r['belief_id'] for r in shown} & {
            r['belief_id'] for r in rows if r['candidate_id'] not in visible}
        if selection == 'belief' and partial:
            raise ValueError('hidden alternatives')
        yield dict(projector_version=answer['projector_version'], position=answer['position'],
                   scope=answer['scope'], budget=budget, prefer=prefer, encoding=encoding,
                   selection=selection, returned=len(shown), omitted=len(rows)-len(shown),
                   missed_preferences=sorted(priority - visible), split_beliefs=len(partial),
                   support=display.sources(shown, families), bytes=result['utf8_bytes'],
                   ended=sum(row['ending'] is not None for row in shown), cpu_ms=median(cpu))


def sample(root, projector_version, repeat):
    if not 1 <= repeat <= 20:
        raise ValueError('expected 1..20 repetitions')
    owner = fixture(root, projector_version)
    for fields in [dict(scope='live'), dict(as_of=EARLY), dict()]:
        answer = recall(root, owner, **fields)
        for limit in [840, 1536, 2048, 2560, 4096]:
            for priority in [[], ['revised' if answer['position'] == 8 else 'first'], ['old']]:
                yield from compare(answer, limit, priority, repeat)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--repeat', type=int, default=5)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='nyx-display-') as tmp:
        for result in sample(Path(tmp) / 'fixture', args.projector_version, args.repeat):
            print(memory.encode(result))
