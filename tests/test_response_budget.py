"""Response packing must keep exact bytes at the limit and avoid giant discarded buffers."""
import json

import pytest

from scripts import local_transport as wire


@pytest.mark.parametrize('token', ['a', '"', '\\', '\x01', '\x7f', 'é', '🌊', '\u2028', '📦\r\n\x00é"'])
def test_ascii_wire_exact_edges(token, monkeypatch):
    original = wire.encode
    result = dict(status='ok', values=[{}, (), 1, True, False, None, 1e-100, -0.0, {token: ''}])
    blank = len(original(result))
    width = len(original(token)) - 2
    for offset in (-1, 0, 1):
        units, pad = divmod(wire.OUTPUT + offset - blank, width)
        result['values'][-1][token] = token * units + 'x' * pad
        expected = original(result)
        assert len(expected) == wire.OUTPUT + offset

        def guard(obj):
            if obj is result and offset > 0:
                pytest.fail('serialized the oversized response')
            return original(obj)

        with monkeypatch.context() as patch:
            patch.setattr(wire, 'encode', guard)
            code, raw = wire.response(result)
        if offset <= 0:
            assert code == 200 and raw == expected
        else:
            assert code == 413 and raw == original(dict(status='limit', complete=False, retain_requests=True))


def test_repeated_oversized_receipts_keep_interrupted_index(monkeypatch):
    receipt = dict(publication={'tip': 'é' * 15500, 'published': 'é' * 15500})
    payload = dict(status='unavailable', receipts=[receipt] * 11, uncertain_index=11, retain_requests=True)
    original = wire.encode

    def guard(obj):
        if obj is payload:
            pytest.fail('serialized the oversized batch')
        return original(obj)

    monkeypatch.setattr(wire, 'encode', guard)
    code, data = wire.response(payload)
    assert code == 413 and json.loads(data) == dict(status='limit', complete=False,
                                                    retain_requests=True, uncertain_index=11)


def test_encoder_error_is_not_hidden_after_large_string():
    for value, expected in [(float('nan'), ValueError), (float('inf'), ValueError), (object(), TypeError)]:
        with pytest.raises(expected):
            wire.response(dict(status='ok', text='x' * wire.OUTPUT, tail=value))
    cycle = []
    cycle.append(cycle)
    with pytest.raises(ValueError):
        wire.response(dict(status='ok', tail=cycle))


def test_session_inventory_is_not_encoded_as_a_scalar(monkeypatch):
    from collections import defaultdict
    sessions = defaultdict(list, morning=['🌊' * 7000] * 12)
    payload = dict(status='ok', sessions=sessions)
    original = wire.encode

    def guard(obj):
        if obj is sessions or obj is payload:
            pytest.fail('encoded complete session inventory')
        return original(obj)

    monkeypatch.setattr(wire, 'encode', guard)
    assert wire.response(payload)[0] == 413


def test_non_text_keys_use_the_original_encoder():
    numeric = dict(status='ok', fields={1: 'one', None: 'empty'})
    assert wire.response(numeric) == (200, wire.encode(numeric))
    for key in ((1,), b'raw'):
        with pytest.raises(TypeError) as original:
            wire.encode({key: 1})
        with pytest.raises(TypeError) as reply:
            wire.response(dict(status='ok', text='x'*wire.OUTPUT, tail={key: 1}))
        assert str(reply.value) == str(original.value)


def test_invalid_number_keeps_serialization_diagnostics():
    payload = dict(status='ok', reply=[dict(value=float('inf'))])
    with pytest.raises(ValueError) as original:
        wire.encode(payload)
    with pytest.raises(ValueError) as checked:
        wire.response(payload)
    assert str(checked.value) == str(original.value)
    assert getattr(checked.value, '__notes__', []) == getattr(original.value, '__notes__', [])
