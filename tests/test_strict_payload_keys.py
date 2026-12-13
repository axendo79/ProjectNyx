"""NEW from ADR 0036 S2/S4 and T1. Independent JSON token walk for valid cases."""
import json

import pytest

from nyx.integrity import IntegrityError


def first_duplicate(text):
    decoder = json.JSONDecoder()
    def visit(i, path):
        i += len(text[i:]) - len(text[i:].lstrip())
        if text[i] not in '[{':
            return decoder.raw_decode(text, i)[1]
        obj = text[i] == '{'
        seen = set()
        i += 1
        index = 0
        while True:
            while text[i] in ' \t\n\r,':
                i += 1
            if text[i] in ']}':
                return i + 1
            if obj:
                name, i = decoder.raw_decode(text, i)
                if name in seen:
                    raise LookupError(path, name)
                seen.add(name)
                i = text.index(':', i) + 1
            else:
                name = index
            i = visit(i, path + (name,))
            index += 1
    try:
        visit(0, ())
    except LookupError as error:
        return error.args
    return None


@pytest.mark.parametrize('text', [
    r'{"name":1,"name":2}',
    r'{"name":1,"\u006eame":1}',
    r'{"claims":[{"value":{"x":1,"\u0078":2}}]}',
    r'{"a.b":[{},{"0":{"":1,"":2}}]}',
    r'{"a":0,"a":{"earlier":1,"earlier":2}}',
    r'{"a":{"earlier":1,"earlier":2},"a":0}',
    r'{"a\/b":0,"a/b":null}',
    r'{"\"":false,"\u0022":[]}',
    r'{"\\":0,"\u005c":{}}',
    r'{"😀":"secret","\ud83d\ude00":2}',
    '{"a":1,' + ','.join(f'"k{i}":{i}' for i in range(500)) + ',"a":false}',
    r'[{"claims":[{"value":[[{"a":true,"a":false}]]}]}]',
])
def test_recursive_decoded_duplicate_predicate(text):
    from nyx.strict_payload import DuplicatePayloadKey, check_keys

    with pytest.raises(DuplicatePayloadKey) as caught:
        check_keys(text)
    error = caught.value
    assert isinstance(error, IntegrityError)
    assert error.reason == 'duplicate_payload_key'
    assert (error.path, error.key) == first_duplicate(text)
    assert 'secret' not in str(error)


@pytest.mark.parametrize('text', [
    r'{"a":{"x":1},"b":{"x":2}}', r'{"Name":1,"name":2," name":3}',
    r'{"\u00e9":1,"e\u0301":2}', r'{"text":"{\"x\":1,\"x\":2}"}',
    r'[{"a":1},{"a":2}]', 'null', '{}', '[]',
])
def test_unique_controls(text):
    from nyx.strict_payload import check_keys

    assert first_duplicate(text) is None
    check_keys(text)


@pytest.mark.parametrize('text', ['{', '{"x":1,}', '{"x":1,"x":}', '{} []'])
def test_syntax_is_distinct(text):
    from nyx.strict_payload import check_keys

    with pytest.raises(json.JSONDecodeError):
        check_keys(text)


def test_duplicate_precedes_integer_conversion_limit():
    from nyx.strict_payload import DuplicatePayloadKey, check_keys

    with pytest.raises(DuplicatePayloadKey):
        check_keys('{"x":' + '9' * 10000 + ',"x":2}')
