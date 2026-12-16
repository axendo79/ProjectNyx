"""NEW synthetic inputs for whitespace around JSON member separators."""
import json

import pytest

from scripts import intake_views as views
from test_intake_chat import stage, read


@pytest.mark.parametrize('before', ['', ' ', '\t', '\r\n', '  \r\n\t '])
@pytest.mark.parametrize('after', ['', ' ', '\t\r\n '])
def test_padded_members_keep_pointers_and_utf8_offsets(before, after):
    sep = before + ',' + after
    array = '[' + sep.join(['"🧭"', 'false', 'null', '-2.3e+3', '{}', '[]', r'"a\u0062"']) + ']'
    obj = '{' + sep.join(['"a/~":' + array, '"b" : "final"']) + '}'
    data = (' \t[' + sep.join([obj, '"last"']) + ']\n').encode()
    assert json.loads(data)[0]['a/~'][-1] == 'ab'
    status, parts, offsets = views.extract('export.json', data)
    assert status == 'ok'
    assert [(part.locator, part.text, data[offsets[part.start]:offsets[part.end]]) for part in parts] == [
        ('/0/a~1~0/0', '🧭', '🧭'.encode()),
        ('/0/a~1~0/1', 'false', b'false'),
        ('/0/a~1~0/2', 'null', b'null'),
        ('/0/a~1~0/3', '-2.3e+3', b'-2.3e+3'),
        ('/0/a~1~0/6', 'ab', br'a\u0062'),
        ('/0/b', 'final', b'final'),
        ('/1', 'last', b'last'),
    ]


def test_line_numbers_and_sessions_survive_separator_padding():
    raw = b'{"k":1 \t, "x":0}\r\n{"session":"return" , "role":"user" , "content":"late"}'
    status, parts, offsets = views.extract('chat.jsonl', raw)
    assert status == 'ok'
    late = parts[-1]
    assert (late.locator, late.role, late.session) == ('line 2 /content', 'user', 'return')
    assert raw[offsets[late.start]:offsets[late.end]] == b'late'


def test_padded_array_reaches_body_search_without_reencoding(tmp_path):
    raw = b'[{"messages":[]}\r\n ,{"messages":[{"role":"user" , "content":"rim"}]}]'
    home, _, _, pin = stage(tmp_path, raw)
    result = read(home, pin)
    assert result['complete'] and result['matches'] == 1
    hit, = result['hits']
    assert hit['locator'] == '/1/messages/0/content'
    assert raw[hit['start']:hit['end']] == b'rim'


@pytest.mark.parametrize('bad', [b'[1 , ]', b'[1  2]', b'[1 , , 2]', b'[1\x0b, 2]',
                                 b'{"body":"a" , "body":"b"}', br'{"x":1 , "\u0078":2}'])
def test_invalid_grammar_or_duplicate_name_still_refuses_whole_view(bad):
    assert views.extract('export.json',bad) == ('invalid', [], ())
