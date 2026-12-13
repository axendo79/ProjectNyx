"""Offline test of pair visibility. Review order is temporary, never a decision on truth."""
import argparse
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_memory as memory, context_packet as display

EARLY, LATE = '2026-11-04T10:00:00Z', '2026-11-04T11:00:00Z'
CUE = 'Harbor 🌊'
QUERY = dict(op='recall', mode='exact', text=CUE, property_id='signal', max_items=256,
             max_bytes=display.LIMIT, scope='history')
# Review targets supplied separately from selection. Literal differences are intentional.
EARLY_PAIRS = (('a-old', 'a-error'), ('b-zero', 'b-flag'))
LATE_PAIRS = (('a-old', 'a-revised'), ('b-zero', 'b-flag'))
FAMILIES = {'e-a-old': 'station', 'e-a-copy': 'station', 'e-a-error': 'survey',
            'e-a-revised': 'survey', 'e-b-zero': 'team-b'}


def requests(count, reversed_names):
    def mention_id(subject):
        if subject in ('a', 'b'):
            return ('0' if (subject == 'a') == reversed_names else 'z') + subject
        return 'm-' + subject

    def frame(subject, name, kind, payload, reference):
        return dict(op='submit', event_id='e-' + name, event_type=kind, entity_refs=[subject],
                    occurred_at='2026-11-03T09:00:00Z', reference=reference, payload=payload)

    def label(subject, text=CUE):
        return frame(subject, 'name-' + subject, 'entity_mention_recorded',
                     dict(mention_id=mention_id(subject), subject_id=subject, text=text,
                          link_state='constitutive'), 'labels')

    def reading(subject, cid, value, ref):
        claim = dict(subject_id=subject, mention_id=mention_id(subject), property_id='signal',
                     belief_id='signal-' + subject, claim_candidate_id=cid, value=value,
                     verifiability='externally_checkable')
        if cid == 'a-revised':
            return frame(subject, cid, 'correction_appended', dict(claim=claim, targets=['a-error'],
                         basis=dict(kind='stated_error', statement='Synthetic transcription error')), ref)
        return frame(subject, cid, 'observation_recorded', dict(claims=[claim]), ref)

    yield EARLY, label('a')
    yield EARLY, reading('a', 'a-old', 'east', 'station')
    yield EARLY, reading('a', 'a-copy', 'east', 'station')
    yield EARLY, reading('a', 'a-error', 'west', 'survey')
    yield EARLY, label('b')
    yield EARLY, reading('b', 'b-zero', 0, 'team-b')
    yield EARLY, reading('b', 'b-flag', False, 'unknown')
    yield EARLY, reading('b', 'b-temp', 'unknown', 'notice')
    yield EARLY, label('empty')
    yield EARLY, label('annex', CUE + ' Annex')
    yield EARLY, reading('annex', 'other-name', 'south', 'near')
    for i in range(count):
        sid = 'site-' + str(i)
        yield EARLY, label(sid)
        yield EARLY, reading(sid, sid, 'north', 'repeat')
    yield LATE, reading('a', 'a-revised', 'north', 'survey')
    yield LATE, frame('b', 'expire', 'candidate_expired', dict(belief_id='signal-b', targets=['b-temp'],
                      basis=dict(kind='stated', statement='Temporary notice ended')), 'notice')


def answers(root, projector_version, count, reversed_names):
    if not 0 <= count <= 64:
        raise ValueError('expected 0..64 additional names')
    owner = memory.identity('reviewer', projector_version)
    memory.administer(root, owner, 'init')
    # The writer retains a clock function for the connection lifetime.
    with patch.object(memory.writer, 'clock_now', return_value=EARLY) as clock:
        with closing(memory.Service(root, owner, 'recording', writable=True)) as service:
            for stamp, request in requests(count, reversed_names):
                clock.return_value = stamp
                service.handle(memory.encode(request))
    with closing(memory.Service(root, owner, 'review')) as reader:
        for view, fields in [('live', dict(scope='live')), ('history', {}), ('early', dict(as_of=EARLY))]:
            response = reader.handle(memory.encode(dict(QUERY, **fields)))
            _, rows = display.normalize(response)
            expected = {'a-old', 'a-copy', 'b-zero', 'b-flag'} | {'site-' + str(i) for i in range(count)}
            if view != 'early':
                expected.add('a-revised')
            if view != 'live':
                expected.update(['a-error', 'b-temp'])
            if ({r['candidate_id'] for r in rows} != expected or response['mentions'] != count+3
                    or response['position'] != (11 if view == 'early' else 13) + 2*count):
                raise ValueError('incomplete or unexpected fixture')
            yield view, response


def review_ids(rows, preferred):
    """Select up to two different live literal values per group. No fixture labels here."""
    groups = defaultdict(dict)
    for row in sorted(rows, key=lambda r: r['candidate_id'] not in preferred):
        if row['ending'] is None:
            groups[row['belief_id']].setdefault(memory.encode(row['value']), row['candidate_id'])
    ids = list(preferred)
    for values in groups.values():
        if len(values) > 1:
            ids.extend(list(values.values())[:2])
    return list(dict.fromkeys(ids))


def render(answer, method, budget, preferred):
    _, rows = display.normalize(answer)
    limits = dict(max_bytes=budget, max_items=256)
    if method in ('jsonl', 'recent', 'ranked'):
        if method == 'ranked':
            ranks = {cid: i for i, cid in enumerate(review_ids(rows, preferred))}
            rows.sort(key=lambda r: ranks.get(r['candidate_id'], len(ranks)))
        if method == 'recent':
            rows.sort(key=lambda r: -max(e['position'] for e in r['support']))
        rows.sort(key=lambda r: r['candidate_id'] not in preferred)
        result = memory.pack(rows, **limits)
        shown = [memory.parse(line) for line in result['context'].split('\n') if line]
    else:
        if method not in ('prefix', 'belief', 'review'):
            raise ValueError('unknown display')
        # Column displays share one priority tier in original index order.
        options = dict(encoding='columns', selection='belief' if method == 'belief' else 'prefix',
                       prefer=review_ids(rows, preferred) if method == 'review' else preferred, **limits)
        result = display.render(answer, **options)
        shown = display.recheck(result['packet'], answer, **options) if result['packet'] else []
    return shown, result['utf8_bytes']


def grade(view, answer, method, budget, preferred):
    shown, size = render(answer, method, budget, preferred)
    _, rows = display.normalize(answer)
    by_id = {r['candidate_id']: r for r in rows}
    visible = {r['candidate_id'] for r in shown}
    if (len(visible) != len(shown) or size > budget
            or any(memory.encode(r) != memory.encode(by_id[r['candidate_id']]) for r in shown)):
        raise ValueError('lossy display')
    pairs = EARLY_PAIRS if view == 'early' else LATE_PAIRS
    for a, b in pairs:
        if (by_id[a]['belief_id'] != by_id[b]['belief_id'] or by_id[a]['ending'] or by_id[b]['ending']
                or memory.encode(by_id[a]['value']) == memory.encode(by_id[b]['value'])):
            raise ValueError('invalid label for this cutoff')
    widths = [len(visible.intersection(pair)) for pair in pairs]
    # A duplicate source or a third literal can show a difference without the
    # specified provenance. Measure this separately for each labelled belief.
    active = [r for r in shown if r['ending'] is None]
    alternatives = [len({memory.encode(r['value']) for r in active
                         if r['belief_id'] == by_id[a]['belief_id']}) for a, _ in pairs]
    support = display.sources(shown, FAMILIES)
    return dict(view=view, method=method, budget=budget, preferred=bool(preferred), bytes=size,
                visible_pairs=widths.count(2), partial_pairs=widths.count(1), hidden_pairs=widths.count(0),
                different=sum(k >= 2 for k in alternatives), one_value=alternatives.count(1),
                unseen=alternatives.count(0), old_visible='a-old' in visible, ended=sum(r['ending'] is not None for r in shown),
                omitted=len(rows)-len(shown), source_references=support['references'],
                classified_families=support['declared_families'], unknown_events=len(support['unclassified_events']))


def sample(projector_version, counts):
    for count in counts:
        for reverse in (False, True):
            with TemporaryDirectory(prefix='nyx-pairs-') as tmp:
                for view, answer in answers(Path(tmp) / 'trial', projector_version, count, reverse):
                    for budget in (1024, 1536, 2048, 3072, 4096):
                        for preferred in ([], ['a-old']):
                            for method in ('jsonl', 'recent', 'ranked', 'prefix', 'belief', 'review'):
                                yield dict(projector_version=projector_version, extra=count,
                                           reversed_names=reverse, **grade(view, answer, method, budget, preferred))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--extra', type=int, nargs='+', default=[0, 4, 16])
    args = parser.parse_args()
    for result in sample(args.projector_version, args.extra):
        print(memory.encode(result))
