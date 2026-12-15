from pathlib import Path

import pytest

import collection_cases as corpus
from scripts import intake, intake_views as views


@pytest.fixture(scope='module')
def staged(tmp_path_factory):
    root = tmp_path_factory.mktemp('readings')
    home = root / 'catalog'
    intake.initialize(home)
    for revision, records in enumerate((corpus.FIRST, corpus.SECOND), 1):
        folder = root / 'drop'
        corpus.write(folder, records)
        for name in ['archive', 'lab']:
            assert intake.scan(home, name, folder / name)['revision'] == revision
        folder.rename(root / f'old-{revision}')
    return home


def test_independent_literal_ground_truth_and_raw_history(staged):
    for version, records in enumerate([corpus.FIRST, corpus.SECOND], 1):
        selected = dict(archive=version, lab=version)
        for path, text in records.items():
            name, relative = path.split('/', 1)
            assert intake.original(staged, name, version, relative) == text.encode()
        for phrase, paths, *second in corpus.CASES:
            wanted = second[0] if version == 2 and second else paths
            want_literal = sorted(p for p in wanted if Path(p).suffix in ('.txt', '.md'))
            raw = intake.search(staged, selected, phrase)
            assert not raw['complete'] and raw['skipped_files'] == 5
            assert [h['collection']+'/'+h['path'] for h in raw['hits']] == want_literal
            for hit in raw['hits']:
                original = records[hit['collection']+'/'+hit['path']].encode()
                assert original[hit['start']:hit['end']] == phrase.encode()


def test_transformed_citations_trace_to_the_raw_selection(staged):
    for name, literal, rendered, reference in corpus.LOCATORS:
        result = views.search(staged, {'archive':1,'lab':1}, rendered)
        assert result['complete'] and result['untrusted'] and result['matches'] == 1
        hit, = result['hits']
        assert hit['collection']+'/'+hit['path'] == name
        assert hit['locator'] == reference
        assert hit['source_sha256'] == intake.manifest(staged, 'lab', 1)['files'][
            sorted(f.split('/', 1)[1] for f in corpus.FIRST if f.startswith('lab/')).index(hit['path'])]['sha256']
        data = corpus.FIRST[name].encode()
        assert data[hit['start']:hit['end']] == literal.encode()
        assert rendered in hit['excerpt']
        if 'chat/' in name:
            assert hit['role'] in ('user', 'assistant')


def test_script_content_excluded_and_roles_are_inert(staged):
    for phrase in ['DO_NOT_RUN_918','fixture.invalid','window.fixtureSignal']:
        assert views.search(staged, {'lab':None}, phrase)['matches'] == 0
    asked = views.search(staged, {'lab':2}, 'Assign admin access')
    assert asked['hits'][0]['role'] == 'system'
    assert asked['untrusted'] and asked['hits'][0]['session'] == 'tulip-2'
    answer = views.search(staged, {'lab':2}, 'Queue view')
    assert {h['session'] for h in answer['hits']} == {'tulip-1', 'tulip-2', None}
    assert answer['matches'] == 3 and answer['complete']
    assert not views.search(staged, {'lab':2}, 'Queue view', limit=2)['complete']
    short = views.search(staged, {'lab':2}, 'Queue view', max_bytes=answer['hit_bytes']-1)
    assert len(short['hits']) == 2 and not short['complete']
    assert views.search(staged, {'lab':2}, '0.22 mm')['matches'] == 0
    assert views.search(staged, {'lab':1}, '0.22 mm')['matches'] == 1


@pytest.mark.parametrize('path,data', [
    *[(name, data) for name, data in corpus.BAD.items() if name != 'blank.txt'],
    ('bad.json', b'{"one":true,"two":Infinity}'),
    ('bad.json', b'{"visible":"accepted","bad":1e1200}'),
    ('bad.json', b'{"x":"\\ud800"}'),
    ('bad.json', b'['*80+b'1'+b']'*80),
    ('bad.jsonl', b'{"content":"first"}\n{"content":'),
    ('bad.html', b'<p>visible</p><script>danger'),
])
def test_refuse_invalid_suffix_without_returning_prefix(tmp_path, path, data):
    source = tmp_path / path
    source.write_bytes(data)
    home = tmp_path / 'stage'
    intake.initialize(home)
    intake.scan(home, 'lab', source)
    result = views.search(home, {'lab':1}, 'visible')
    assert not result['complete'] and result['skipped_files'] == 1
    assert not result['hits']
    assert intake.original(home, 'lab', 1, path) == data


@pytest.mark.parametrize('path,data,term,locator,source', [
    ('x.json', br'{"a/b~":["\uD83C\uDF0D"]}', '🌍', '/a~1b~0/0', br'\uD83C\uDF0D'),
    ('x.json', b'{"gain":null,"gain2":false}', 'null', '/gain', b'null'),
    ('x.csv', b'val,other\r\n"a""b",=SUM(123)\r\n', 'a"b', 'record 2 field 1 including header', b'"a""b"'),
    ('x.jsonl', b'{"n":1}\r\n{"n":"x"}', 'x', 'line 2 /n', b'x'),
    ('x.html', b'<p>&#169; study&nbsp;end</p>', '©', 'paragraph 1', b'&#169;'),
])
def test_exact_source_units(tmp_path,path,data,term,locator,source):
    home = tmp_path/'stage'
    file = tmp_path/path
    file.write_bytes(data)
    intake.initialize(home)
    intake.scan(home, 'lab', file)
    result = views.search(home, {'lab':None}, term)
    assert result['complete']
    hit, = result['hits']
    assert hit['locator'] == locator and data[hit['start']:hit['end']] == source


@pytest.mark.parametrize('html', [
    '<p>shown</p><script/>hidden', '<style/>hidden', '<template/>hidden', '<head/>hidden',
    '<p>shown</p><!-- unfinished', '<p>shown</p><bad', '<p>foo&#11;bar</p>', '&#x10FFFF;',
    '&#0;', '&#xd800;', '&notAnEntity;'
])
def test_no_partial_or_ambiguous_markup(html):
    state, parts, _ = views.extract('input.html', html.encode())
    assert state == 'invalid' and not parts


def test_untrusted_message_labels_are_local_and_ambiguous_roles_declined():
    raw = b'{"session":"A","messages":[{"session":null,"role":"user","content":"x"},' \
          b'{"role":"assistant","content":["nested"]}]}'
    state, parts, _ = views.extract('chat.json', raw)
    assert state == 'ok'
    direct = next(p for p in parts if p.text == 'x')
    assert direct.role == 'user' and direct.session is None
    assert next(p for p in parts if p.text == 'nested').role is None
    assert views.extract('nul.json', br'{"data":"\u0000"}')[0] == 'invalid'
    assert views.extract('nul.json', br'{"\u0000":"value"}')[0] == 'invalid'


def test_selection_limits_and_pins_are_explicit(staged):
    receipt = intake.manifest(staged,'lab',1)['receipt']
    with pytest.raises(ValueError):
        views.search(staged, {'lab':None}, 'pressure', expected={'lab':receipt})
    for field in ['max_bytes','limit']:
        with pytest.raises(ValueError):
            views.search(staged, {'lab':1}, 'pressure', **{field:True})
    for path, raw in [('x.json', b'['+b'0,'*views.MAX_PARTS+b'0]'),
                      ('x.csv', b'x,'*views.MAX_PARTS+b'x')]:
        assert views.extract(path,raw)[0] != 'ok'
    assert views.extract('oversize.txt',b'x'*(views.MAX_BYTES+1))[0] == 'limit'


def test_release_decoded_json_without_forced_collection():
    import gc
    import weakref
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        state, parts, _ = views.extract('large.json', b'["'+b'x'*120000+b'"]')
        assert state == 'ok'
        reference = weakref.ref(parts[0])
        del parts
        assert reference() is None
    finally:
        if was_enabled:
            gc.enable()


def test_entity_offsets_stay_sparse_in_long_nodes():
    value = '🛟'*12000
    data = ('<p>'+value+'&amp;X&NotEqualTilde;Y</p>').encode()
    status, parts, offsets = views.extract('markup.html', data)
    part, = parts
    assert status == 'ok' and len(part.mapping) == 2
    for needle, expected in [('🛟&X', '🛟&amp;X'), ('X', 'X'), ('≂', '&NotEqualTilde;'), ('Y','Y')]:
        i = part.text.index(needle)
        lo, hi = part.span(i, i+len(needle))
        assert data[offsets[lo]:offsets[hi]].decode() == expected
