"""NEW ADR 0036 S6, V2/V5/V7 and T4–6 witnesses."""
from dataclasses import replace
import json

import pytest

from nyx import integrity, projection
from nyx.strict_payload import DuplicatePayloadKey
from test_event_integrity import entries, rehash
from test_forward_expiry import canonical_order_log
from test_reducer_boundary import T0, T2, decoded


@pytest.mark.parametrize('pairs', [entries('2'), canonical_order_log(canonical=True)])
def test_every_old_prefix_complete_equivalence(pairs):
    from nyx import raw_projection
    raw_projection.prove_adoption(pairs, as_of=T2, projector_version='4')
    for end in range(len(pairs) + 1):
        raw = pairs[:end]
        old = projection.project_snapshot(decoded(raw), T2, '3')
        new = raw_projection.project_snapshot(raw, as_of=T2, projector_version='4')
        assert new.relations() == old.relations()
        assert new.projector_version == '4'
        for bid in old.beliefs():
            assert old.belief(bid)['view_version_hash'] != new.belief(bid)['view_version_hash']
            assert old.candidate_sets(bid) == new.candidate_sets(bid)


def test_mixed_profile_retains_old_duplicate_and_tied_positions():
    from nyx import raw_projection
    first, second, third = entries('2')
    raw = '{"text":"old",' + first[1].ciphertext[1:]
    first = first[0], replace(first[1], ciphertext=raw)
    env = rehash(third[0], schema_version='1', recorded_at=second[0].recorded_at)
    pairs = [first, second, (env, third[1])]
    replay = raw_projection.project_snapshot(pairs, as_of=env.recorded_at, projector_version='4')
    assert replay.log_position == 3
    assert replay.record('mentions', 'm-a')['text'] == 'the device'
    assert len(replay.candidate_sets('b-a')['live']) == 2
    for version in ('0', '1', '2', '3'):
        with pytest.raises(integrity.IntegrityError):
            projection.project(decoded(pairs), T0, version)
    with pytest.raises(ValueError):
        raw_projection.prove_adoption(pairs, as_of=T2, projector_version='4')


def test_bad_suffix_before_cutoff_and_raw_required():
    from nyx import raw_projection
    pairs = entries('2')
    env, body = pairs[-1]
    strict = rehash(env, schema_version='1')
    text = '{"claims":[],' + body.ciphertext[1:]
    assert json.loads(text) == json.loads(body.ciphertext)
    for bad, error in [
        ((strict, replace(body, ciphertext=text)), DuplicatePayloadKey),
        ((strict, replace(body, ciphertext=None)), integrity.IntegrityError),
        ((rehash(env, schema_version='9'), body), integrity.IntegrityError),
        ((rehash(env, prev_event_hash=None), body), integrity.IntegrityError),
        ((strict, json.loads(body.ciphertext)), integrity.IntegrityError),
    ]:
        with pytest.raises(error):
            raw_projection.project_snapshot([*pairs[:-1], bad], as_of=T0, projector_version='4')


def test_no_invented_legacy_conversion_or_early_cutoff_proof():
    from nyx import raw_projection
    for pairs, when in [(entries('0'), T2), (entries('2'), T0)]:
        with pytest.raises((ValueError, NotImplementedError)):
            raw_projection.prove_adoption(pairs, as_of=when, projector_version='4')
