"""NEW retained header work controls. Validate every reference at every occurrence."""
import pytest

from scripts import verify_store as audit


def test_identical_member_only_preserves_order_and_duplicate_failures():
    older = dict(event_id='start', payload={'event_id': 'ignore'}, nested=[dict(event_ids=['old', 'old'])])
    newer = dict(older, nested=[dict(event_ids=['new', 'new'])])
    retained = {}
    for member, expected in [(older, 'old'), (newer, 'new'), (older, 'old')]:
        assert list(audit.references(member, retained=retained)) == ['start', expected, expected]
    assert len(retained) == 2


@pytest.mark.parametrize('bad', [False, 0, None, {'event_id': 'nested'}, ['a'], 'x' * 257])
def test_ineligible_field_stays_in_place_and_cannot_end_the_walk(bad):
    record = dict(supporting_events=['a', bad, 'b'], final={'event_id': 'c'})
    retained = {}
    for _ in range(2):
        found = list(audit.references(record, retained=retained))
        assert found == ['a', bad, 'b', 'c'] and found[1] is bad
        assert not retained


def test_limit_traverses_every_id_and_additional_member():
    retained = {}
    member = dict(event_ids=['界'*256]*8)
    assert list(audit.references(member, retained=retained)) == member['event_ids']
    assert len(retained) == 1
    long = dict(event_ids=['A']*9 + ['B'])
    assert list(audit.references(long, retained=retained)) == long['event_ids']
    assert len(retained) == 1
    for i in range(600):
        extra = dict(event_id=str(i))
        assert list(audit.references(extra, retained=retained)) == [str(i)]
    assert len(retained) == 512


def test_lazy_walk_does_not_save_incomplete_traversal():
    class Broken(list):
        def __iter__(self):
            yield 'first'
            raise ValueError('broken traversal')

    retained = {}
    member = dict(event_ids=Broken())
    for stop in (True, False):
        stream = audit.references(member, retained=retained)
        assert next(stream) == 'first'
        if stop:
            stream.close()
        else:
            with pytest.raises(ValueError, match='broken traversal'):
                next(stream)
        assert not retained


def test_projection_and_new_audits_are_independent():
    member = dict(event_id='prior')
    assert list(audit.references(member, retained={})) == ['prior']
    member['event_id'] = 'later'
    assert list(audit.references(member)) == list(audit.references(member, retained={})) == ['later']


def test_recording_references_never_adds_a_recursion_frame():
    import sys

    def outcome(member, retained):
        try:
            return list(audit.references(member, retained=retained))
        except RecursionError:
            return 'recursion'

    limit = sys.getrecursionlimit()
    # Start one frame below the executing test so this also covers
    # test runners with different plugin stacks.
    frame, depth = sys._getframe(), 0
    while frame:
        frame = frame.f_back
        depth += 1
    base = max(0, limit-depth-24)
    nested = {'event_id': 'missing'}
    for _ in range(base):
        nested = [nested]
    outcomes = []
    for _ in range(48):
        member = {'unknown': nested}
        expected = outcome(member, None)
        assert outcome(member, {}) == expected
        outcomes.append(expected)
        nested = [nested]
    assert ['missing'] in outcomes and 'recursion' in outcomes
