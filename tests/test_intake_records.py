"""NEW caller-selected conversation ranges with independently labelled byte positions."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

from bench_exports import produce, expectations, SLOT, TERM
from scripts import intake, intake_chat, intake_records, intake_views, intake_recovery
from test_intake_chat import stage, CASES


def query(home, pin, path, first=1, last=1, revision=1, **options):
    framing = 'lines' if path.endswith('.jsonl') else 'array'
    args = dict(framing=framing, expected=pin, layout='messages', term=TERM)
    args.update(options)
    return intake_records.search(home, 'case', revision, path, first=first, last=last, **args)


@pytest.mark.parametrize('name', ['bench.jsonl', 'replica.jsonl', 'bench.json', 'malformed.jsonl'])
def test_manual_bench_windows_and_absolute_citations(tmp_path, name):
    data = produce()[name]
    truth = expectations(name, data)
    home, source, _, pin = stage(tmp_path, data, name)
    source.unlink()
    original = sha256((home / intake.DB).read_bytes()).digest()
    whole = intake_chat.search(home, 'case', 1, name, expected=pin, layout='messages', term=TERM)
    assert whole['status'] == ('unsupported' if name.endswith('.jsonl') else 'limit')
    for window in truth['windows']:
        first, last = window['records_inclusive']
        result = query(home, pin, name, first, last)
        assert result['records'] == 12 and result['source_sha256'] == truth['sha256']
        assert result['path'] == name and result['receipt'] == pin
        assert [result['start'], result['end']] == window['span']
        assert result['selected_bytes'] == SLOT * (last - first + 1)
        assert result['unchecked_bodies'] == (12 if window.get('invalid_duplicate_key') else 12 - (last - first + 1))
        assert result['untrusted'] and not result['document_complete']
        if window.get('invalid_duplicate_key'):
            assert result['status'] == 'invalid' and not result['complete'] and result['hits'] == []
            continue
        assert result['status'] == 'ok' and result['complete'] == (not window['unsupported_parts'])
        assert result['matches'] == len(window['matched_records']) == len(result['hits'])
        assert result['parts'] == window['supported_parts']
        assert result['unsupported_parts'] == window['unsupported_parts']
        assert result['unavailable_messages'] == window['unavailable_messages']
        hits = [h for h in truth['hits'] if first <= h['record'] <= last]
        for hit, expected in zip(result['hits'], hits, strict=True):
            prefix = f"line {expected['record']} " if name.endswith('.jsonl') else ''
            assert hit['locator'] == prefix + expected['pointer']
            for key in ('character', 'unit', 'start', 'end'):
                assert hit[key] == expected[key]
            for key in ('role', 'session', 'conversation_id'):
                label = hit[key]
                assert label['value'] == expected[key]
                assert [label['start'], label['end']] == expected[key + '_span']
                assert data[label['start']:label['end']].decode() == expected[key]
    assert query(home, pin, name, 1, 9)['status'] == 'limit'
    assert intake.original(home, 'case', 1, name) == data
    assert sha256((home / intake.DB).read_bytes()).digest() == original


@pytest.mark.parametrize('raw', [b'[{},]', b'[{}, 1 2]', b'[{},{"x":1,"x":2}]', b'{}',
                                 b'[{}]garbage', b'[{} , [1,2}', b'[{}, "\xff"]', b'[ ,{}]'])
def test_entire_array_grammar_is_required(tmp_path, raw):
    home, _, _, pin = stage(tmp_path, raw)
    result = query(home, pin, 'chat.json')
    assert result['status'] == 'invalid' and result['hits'] == [] and not result['complete']


def test_line_boundaries_and_no_hidden_partial_results(tmp_path):
    raw = b'{"messages":[{"content":"Larch-7"}]}\r\n'
    data = raw + b'\xff\n' + raw.rstrip()
    home, _, _, pin = stage(tmp_path, data, 'chat.jsonl')
    answer = query(home, pin, 'chat.jsonl', 1, 3)
    assert answer['status'] == 'invalid' and answer['hits'] == [] and not answer['complete']
    answer = query(home, pin, 'chat.jsonl', 3, 3)
    assert answer['complete'] and answer['unchecked_bodies'] == 2
    assert answer['hits'][0]['start'] == data.rindex(TERM.encode())
    assert answer['end'] == len(data) and answer['start'] == len(raw) + 2


def test_quoted_delimiters_escaped_backslashes_and_budget(tmp_path):
    group = dict(session='🌍', messages=[dict(content='"\\]} ,\\"[ Larch-7')])
    data = json.dumps([{}, group, group], ensure_ascii=False).encode()
    home, _, _, pin = stage(tmp_path, data)
    result = query(home, pin, 'chat.json', 2, 3)
    assert result['matches'] == 2 and result['complete'] and result['records'] == 3
    cost = len(intake.wire.encode(result))
    assert query(home, pin, 'chat.json', 2, 3, max_bytes=cost) == result
    smaller = query(home, pin, 'chat.json', 2, 3, max_bytes=cost-1)
    assert smaller['hits'] == result['hits'][:1] and not smaller['complete'] and smaller['omitted'] == 1
    with pytest.raises(ValueError):
        query(home, pin, 'chat.json', 2, 3, max_bytes=10)


def test_explicit_selectors_and_pins(tmp_path):
    home, _, _, pin = stage(tmp_path, b'[{},{}]')
    for options in [dict(first=0), dict(first=True), dict(first=2, last=1), dict(last=3),
                    dict(last=1.0), dict(last=129), dict(layout='guess'), dict(framing='lines'),
                    dict(term=''), dict(limit=True), dict(revision=True), dict(max_bytes=False)]:
        with pytest.raises(ValueError):
            query(home, pin, 'chat.json', **options)
    with pytest.raises(ValueError):
        query(home, '0'*64, 'chat.json')
    with pytest.raises(ValueError):
        query(home, pin, '../chat.json')


def test_aggregate_field_and_byte_limits(tmp_path):
    row = json.dumps({'messages': [], 'extra': list(range(2100))}).encode()
    home, _, _, pin = stage(tmp_path, b'[' + row + b',' + row + b']')
    assert query(home, pin, 'chat.json', 1, 1)['complete']
    assert query(home, pin, 'chat.json', 1, 2)['status'] == 'limit'
    data = b'{"messages":[]}'.ljust(intake_views.MAX_BYTES + 1)
    (tmp_path/'other').mkdir()
    home, _, _, pin = stage(tmp_path/'other', data, 'chat.jsonl')
    assert query(home, pin, 'chat.jsonl')['status'] == 'limit'


def test_reopen_restored_mapping_and_lookup_old_alternatives(tmp_path):
    home, source, data, first = stage(tmp_path, CASES['branches'])
    source.write_bytes(json.dumps(CASES['swapped']).encode())
    last = intake.scan(home, 'case', source)['receipt']
    source.unlink()
    archive, restored = tmp_path / 'copy', tmp_path / 'new'
    digest = intake_recovery.backup(home, archive, expected={'case': last})['sha256']
    intake_recovery.restore(archive, restored, expected={'case': last}, sha256=digest)
    for revision, pin, selected in [(1, first, 'pick/2~x'), (2, last, 'pick/1')]:
        result = query(home, pin, 'chat.json', revision=revision, layout='mapping', term='rim')
        assert result['complete'] and result['matches'] == 3 and result['unchecked_bodies'] == 1
        assert [h['node'] for h in result['hits'] if h['branch'] == 'reported'] == [selected]
        command = [sys.executable, '-IBS', str(Path(intake_records.__file__)), str(restored),
                   'case', str(revision), 'chat.json', pin, 'array', 'mapping', '1', '1', 'rim']
        assert json.loads(subprocess.check_output(command)) == result
        error = subprocess.run(command[:-2] + ['129', 'rim'], capture_output=True)
        assert error.returncode == 1 and json.loads(error.stdout) == {'status': 'unavailable'}
    assert intake.original(restored, 'case', 1, 'chat.json') == data


def test_disclose_framing_limit_without_large_output(tmp_path):
    home, _, _, pin = stage(tmp_path, b'{}\n' * (intake_views.MAX_PARTS + 1), 'chat.jsonl')
    result = query(home, pin, 'chat.jsonl')
    assert result['status'] == 'limit' and not result['hits'] and result['records'] is None


@pytest.mark.parametrize('empty', [b'[]', b' [ \r\n\t ]\t'])
def test_empty_array_has_no_selectable_record(tmp_path, empty):
    home, _, _, pin = stage(tmp_path, empty)
    with pytest.raises(ValueError):
        query(home, pin, 'chat.json')
