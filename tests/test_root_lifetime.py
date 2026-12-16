"""A completed independent audit must release its temporary recursive tree state."""
import gc
import weakref

import pytest

from nyx import merkle
from scripts import verify_store as verifier


@pytest.mark.parametrize('mode', ['success','collision','interrupted'])
def test_release_temporary_leaf_digests_before_cyclic_gc(monkeypatch,mode):
    class Leaf(str):
        pass

    class Interrupted(Exception):
        pass

    members = {f'k{i}':i for i in range(8)}
    expected = merkle.digest(merkle.rebuild(members.items()))
    original = verifier.digest
    refs = []

    def track(obj):
        if obj['kind']=='leaf':
            result = Leaf(original(obj))
            refs.append(weakref.ref(result))
            return result
        if mode=='interrupted':
            raise Interrupted
        return original(obj)

    def run():
        if mode=='collision':
            with pytest.raises(ValueError,match='^distinct Merkle keys have a routing hash collision$'):
                verifier._full_root(members,route=lambda _:0)
        elif mode=='interrupted':
            with pytest.raises(Interrupted):
                verifier._full_root(members)
        else:
            assert verifier._full_root(members)==expected

    monkeypatch.setattr(verifier,'digest',track)
    enabled = gc.isenabled()
    gc.disable()
    try:
        run()
        assert len(refs)==len(members)
        assert sum(ref() is not None for ref in refs)==0
    finally:
        if enabled:
            gc.enable()


def test_fresh_rebuild_for_every_prefix_and_changed_historical_value(monkeypatch):
    # Compare with independent insertion-path construction on the control
    # side. Never call it in the verifier and count every actual leaf.
    values = [(f'item-{i}-Ω',{'x':[i,None,True]},) for i in range(64)]
    prefixes = [dict(values[:i]) for i in range(65)]
    changed = dict(prefixes[-1])
    changed[values[0][0]] = {'x':[0,None,False]}
    cases = [*prefixes,changed,prefixes[-1]]
    controls = [merkle.digest(merkle.rebuild(reversed(list(m.items())))) for m in cases]
    assert controls[-2] != controls[-1]
    original = verifier.digest
    leaves = []

    def count(obj):
        if obj['kind']=='leaf':
            leaves.append(obj['key'])
        return original(obj)

    def forbidden(*args,**kwargs):
        pytest.fail('independent reconstruction used a normal tree operation')

    monkeypatch.setattr(verifier,'digest',count)
    for name in ('put','rebuild','items'):
        monkeypatch.setattr(merkle,name,forbidden)
    for members, expected in zip(cases,controls,strict=True):
        leaves.clear()
        assert verifier._full_root(members)==expected
        assert sorted(leaves)==sorted(members)
