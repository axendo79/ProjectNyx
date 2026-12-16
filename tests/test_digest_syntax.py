"""NEW ADR 0025 §§2,6. The digest predicate accepts exactly 64 lowercase hex digits."""
import pytest

from nyx import merkle

GOOD = '0123456789abcdef' * 4


def test_single_character_mutations_and_lengths():
    alphabet = ''.join(map(chr, range(128))) + '‐Ａａ０١²é\u200b\u0301😀\ud800'
    for i in range(64):
        for char in alphabet:
            value = GOOD[:i] + char + GOOD[i + 1:]
            assert merkle.valid_hash(value) is (char in '0123456789abcdef')
    for length in (0, 1, 31, 32, 63, 64, 65, 1024, 1 << 18):
        assert merkle.valid_hash('a' * length) is (length == 64)
    assert merkle.valid_hash(GOOD + '\n') is False


@pytest.mark.parametrize('other', [None, False, 0, 1.0, GOOD.encode(), [GOOD], {}, object()])
def test_non_text_refusal(other):
    assert merkle.valid_hash(other) is False


def test_text_subclasses_keep_iteration_and_short_circuit_behavior():
    class Redirected(str):
        def __iter__(self):
            return iter(GOOD)

    class Unreadable(str):
        def __iter__(self):
            raise RuntimeError('unreadable')

    class Prefix(str):
        def __iter__(self):
            yield 'A'
            raise AssertionError('unexpected additional character')

    assert merkle.valid_hash(Redirected('x' * 64)) is True
    assert merkle.valid_hash(Unreadable('x')) is False
    assert merkle.valid_hash(Prefix(GOOD)) is False
    with pytest.raises(RuntimeError, match='unreadable'):
        merkle.valid_hash(Unreadable(GOOD))
