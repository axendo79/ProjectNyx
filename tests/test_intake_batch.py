from collections import defaultdict
import gc
import sqlite3
import weakref

import pytest

from scripts import intake, intake_context as client, intake_review, intake_compare, intake_views
import document_cases


def load(tmp_path):
    sources, queries = intake_compare.inputs(intake_compare.plan())
    catalog = intake_compare.Catalog(tmp_path,sources)
    grouped = defaultdict(list)
    for original in queries:
        request = original.copy()
        selected = tuple(sorted(request.pop('scope').items()))
        grouped[selected].append(request)
    return catalog, grouped


def named(tmp_path, data):
    home = tmp_path/'stage'
    path = tmp_path/'note.md'
    path.write_bytes(data)
    intake.initialize(home)
    pin = intake.scan(home,'notes',path)['receipt']
    return home,path,pin


def test_all_twenty_one_contexts_are_wire_equivalent_with_less_work(tmp_path, monkeypatch):
    catalog, grouped = load(tmp_path)
    counts = defaultdict(int)
    read, decode = intake._blob,intake_views.extract
    def blob(*args):
        counts['blobs'] += 1
        return read(*args)
    def extract(*args):
        counts['fields'] += 1
        return decode(*args)
    monkeypatch.setattr(intake,'_blob',blob)
    monkeypatch.setattr(intake_views,'extract',extract)
    original = []
    for scope, requests in grouped.items():
        pins = {name:catalog.pins[name,rev] for name,rev in scope}
        data = [client.context(catalog.home,dict(scope),expected=pins,**q) for q in requests]
        original.append(intake.wire.encode(data))
    assert counts=={'blobs':94,'fields':94}
    counts.clear()
    for (scope,requests), baseline in zip(grouped.items(),original,strict=True):
        pins = {name:catalog.pins[name,rev] for name,rev in scope}
        result = client.batch(catalog.home,dict(scope),requests,expected=pins)
        assert intake.wire.encode(result)==baseline
    assert counts['blobs']==counts['fields'] < 40


def test_latest_resolves_once_even_when_capture_advances_during_decode(tmp_path,monkeypatch):
    home, path, pin = named(tmp_path,b'abc')
    extract = intake_views.extract
    def advance(*args):
        path.write_bytes(b'xyz')
        intake.scan(home,'notes',path)
        return extract(*args)
    queries = [{'term':'abc'},{'term':'xyz'}]
    monkeypatch.setattr(intake_views,'extract',advance)
    result = client.batch(home,{'notes':None},queries,expected={'notes':pin})
    assert [r['matches'] for r in result]==[1,0]
    assert {r['scopes'][0]['receipt'] for r in result}=={pin}
    with pytest.raises(ValueError):
        client.batch(home,{'notes':None},queries,expected={'notes':pin})
    monkeypatch.setattr(intake_views,'extract',extract)
    assert [r['matches'] for r in client.batch(home,{'notes':None},queries)]==[0,1]
    with sqlite3.connect(home/intake.DB) as db:
        db.execute("UPDATE blobs SET data=x'0079' WHERE data=?",(b'xyz',))
    with pytest.raises(ValueError):
        client.batch(home,{'notes':None},queries)


def test_budget_is_for_the_whole_list_and_duplicates_are_independent(tmp_path):
    home, _, _ = named(tmp_path,'星星'.encode())
    requests = [{'term':'星'}]*3
    result = client.batch(home,{'notes':1},requests)
    size = len(intake.wire.encode(result))
    assert client.batch(home,{'notes':1},requests,max_bytes=size)==result
    with pytest.raises(ValueError):
        client.batch(home,{'notes':1},requests,max_bytes=size-1)
    result[0]['scopes'][0]['revision']=42
    result[0]['rows'][0]['cite']['start']=23
    assert result[1]['scopes'][0]['revision']==1 and result[1]['rows'][0]['cite']['start']==0


@pytest.mark.parametrize('queries',[
    [],[{'term':'x'}]*17,[{'term':'x','selections':{'unrelated':1}}],
    [{'term':'x'},{'key':'x'}],[{'term':'x','expected':{}}],
    [{'term':'x','pdf_wheel':'reader'}],[{'term':'x','key':None}],['x']
])
def test_no_scope_or_decoder_override_and_no_partial_result(tmp_path,queries):
    home, _, _ = named(tmp_path,b'abc')
    with pytest.raises(ValueError):
        client.batch(home,{'notes':None},queries)


def test_drop_body_cache_on_success_or_failure_without_collection(tmp_path,monkeypatch):
    home, _, _ = named(tmp_path,b'abc')
    original = intake_views.extract
    refs = []
    def observe(*args):
        result = original(*args)
        refs.append(weakref.ref(result[1][0]))
        return result
    monkeypatch.setattr(intake_views,'extract',observe)
    enabled = gc.isenabled()
    gc.disable()
    try:
        client.batch(home,{'notes':1},[{'term':'abc'},{'term':'b'}])
        assert len(refs)==1 and refs[0]() is None
        with pytest.raises(ValueError):
            client.batch(home,{'notes':1},[{'term':'abc'},{'term':'b','max_bytes':1}])
        assert len(refs)==2 and refs[-1]() is None
    finally:
        if enabled:
            gc.enable()


def test_repeated_archive_decoding_is_bounded_and_suffix_sensitive(tmp_path,monkeypatch):
    source, home = tmp_path/'docs',tmp_path/'home'
    source.mkdir()
    raw = document_cases.docx()
    for name in ('a.docx','b.docx','c.odt'):
        (source/name).write_bytes(raw)
    intake.initialize(home)
    intake.scan(home,'lab',source)
    queries = [{'term':document_cases.TOPIC},{'term':'log'},{'project':'lab','key':'size'}]
    expected = [client.context(home,{'lab':1},**query) for query in queries]
    decode = intake_review.documents.extract
    paths = []
    def count(path,*args,**kwargs):
        paths.append(path)
        return decode(path,*args,**kwargs)
    monkeypatch.setattr(intake_review.documents,'extract',count)
    assert client.batch(home,{'lab':1},queries)==expected
    assert paths==['a.docx','c.odt']


def test_bounded_body_cache_falls_back_without_rechecking_selected_blobs(tmp_path,monkeypatch):
    root, home = tmp_path/'docs', tmp_path/'stage'
    root.mkdir()
    for i in range(70):
        (root/f'{i:02}.md').write_bytes(f'note {i}'.encode())
    intake.initialize(home)
    intake.scan(home,'lab',root)
    requests = [{'term':'note'},{'term':'note 66'}]
    expected = [client.context(home,{'lab':1},**req) for req in requests]
    original = intake_views.extract
    seen = []
    def count(path,data):
        seen.append(path)
        return original(path,data)
    monkeypatch.setattr(intake_views,'extract',count)
    assert client.batch(home,{'lab':1},requests)==expected
    assert len(seen)==76 and seen[-6:]==[f'{i}.md' for i in range(64,70)]


def test_same_batch_cannot_retry_a_failed_optional_decoder(tmp_path,monkeypatch):
    source = tmp_path/'trial.pdf'
    source.write_bytes(document_cases.pdf())
    home = tmp_path/'stage'
    intake.initialize(home)
    intake.scan(home,'lab',source)
    attempts = []

    def declined(*args):
        attempts.append(1)
        if len(attempts)>1:
            pytest.fail('a reported decoder failure was retried inside one request')
        return None

    monkeypatch.setattr(intake_review.documents,'_pdf',declined)
    result = client.batch(home,{'lab':1},[{'term':'a'},{'term':'b'}],pdf_wheel=tmp_path/'wheel')
    assert attempts==[1]
    assert all(r['failures']=={'unavailable':1} and not r['complete'] for r in result)


@pytest.mark.parametrize('files,admitted',[
    ({f'{i}.html':b'<p>'+str(i).encode()+b'&amp;'*1024+b'</p>' for i in range(6)},4),
    ({f'{i}.txt':str(i).encode().ljust(256*1024) for i in range(4)},2),
])
def test_cache_accounts_for_entity_maps_and_byte_offset_storage(tmp_path,monkeypatch,files,admitted):
    root, home = tmp_path/'source', tmp_path/'stage'
    root.mkdir()
    for name, data in files.items():
        (root/name).write_bytes(data)
    intake.initialize(home)
    intake.scan(home,'trial',root)
    requests = [{'term':'missing'},{'term':'1'}]
    expected = [client.context(home,{'trial':1},**q) for q in requests]
    original = intake_views.extract
    calls = []
    def count(path,data):
        calls.append(path)
        return original(path,data)
    monkeypatch.setattr(intake_views,'extract',count)
    assert client.batch(home,{'trial':1},requests)==expected
    assert calls==sorted(files)+sorted(files)[admitted:]
