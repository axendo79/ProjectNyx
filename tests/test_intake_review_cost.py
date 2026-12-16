from copy import deepcopy
import json

import pytest

import document_cases
from scripts import intake, intake_context as context, intake_review as review


def stage(tmp_path,files):
    folder, home = tmp_path/'inputs',tmp_path/'catalog'
    folder.mkdir()
    for name,data in files.items():
        (folder/name).write_bytes(data)
    intake.initialize(home)
    pin = intake.scan(home,'input',folder)['receipt']
    return home,{'input':pin}


def sample(n):
    return {f'{i:03}.md':f'project: side-{i%2}\ntopic: guide\nclaim: offset = {i} \t α⭐\n'.encode()
            for i in range(n)}


@pytest.mark.parametrize('n',[0,1,2,9,10,11,99,100,101,512])
def test_exact_compact_report_limit_uses_native_wire_bytes(tmp_path,n):
    files = sample(n)
    if n:
        files['000.md'] = 'project: lamp\nclaim: offset = A"\\B⭐\n'.encode()
    home, pins = stage(tmp_path,files)
    def ask(**kwargs):
        return review.review(home,{'input':1},expected=pins,term='offset',limit=11,
                             topics={'lead':'⭐'},projects={'lamp':'guide'},**kwargs)
    result = ask()
    encoded = intake.wire.encode(result)
    assert len(result['documents'])==n and result['matches']==n
    assert encoded==json.dumps(result,ensure_ascii=True,separators=(',',':')).encode('ascii')
    assert intake.wire.encode(ask(max_bytes=len(encoded)))==encoded
    with pytest.raises(ValueError):
        ask(max_bytes=len(encoded)-1)


def test_no_second_encoding_of_documents_or_unnecessary_copies(tmp_path,monkeypatch):
    files = sample(70)
    files['z.md'] = files['000.md']
    home, pins = stage(tmp_path,files)
    calls, copies = [], []
    encode = intake.wire.encode
    def trace(item):
        if type(item) is dict:
            if item.get('profile')=='review/1':
                calls.append(('report',len(item['documents'])))
            elif 'signals' in item:
                calls.append(('document',item['path']))
        return encode(item)
    def track(item):
        copies.append(item['path'])
        return deepcopy(item)
    monkeypatch.setattr(intake.wire,'encode',trace)
    monkeypatch.setattr(review,'deepcopy',track)
    result = review.review(home,{'input':1},expected=pins,term='offset',limit=16)
    assert calls==[('document',name) for name in sorted(files)]+[('report',0)]
    assert copies==['z.md']
    assert result['matches']==71 and result['returned']==16


def test_duplicates_keep_independent_nested_fields_across_limits(tmp_path):
    data = b'project: same\ntopic: job\nclaim: state = ok\nstate\n'
    home, pins = stage(tmp_path,{f'{i}.md':data for i in range(4)})
    result = review.review(home,{'input':1},expected=pins,term='state',limit=5)
    docs = result['documents']
    assert [len(d['hits']) for d in docs]==[2,2,1,0]
    assert result['duplicates']==[[0,1,2,3]]
    before = deepcopy(docs)
    for i,d in enumerate(docs):
        d['signals'][0]['cite']['start'] = 100
        if d['hits']:
            d['hits'][0]['excerpt'] = 'replacement'
        d['topics'].clear()
        d['projects'].clear()
        assert docs[i+1:]==before[i+1:]
    assert review.review(home,{'input':1},expected=pins,term='state',limit=5)['documents']==before


def test_full_cache_keeps_pin_for_unavailable_pdf_and_skips_late_admission(tmp_path,monkeypatch):
    home,pins = stage(tmp_path,dict(sample(66),**{'z.pdf':document_cases.pdf()}))
    attempts, probes = [], []
    def unavailable(*args):
        attempts.append(1)
        return None
    monkeypatch.setattr(review.documents,'_pdf',unavailable)
    body = review._body
    class Measured(str):
        def encode(self,*args,**kwargs):
            probes.append(1)
            return super().encode(*args,**kwargs)
    def marked(path,*args):
        doc,units,offsets = body(path,*args)
        if path in ('064.md','065.md'):
            units = [(Measured(text),source) for text,source in units]
        return doc,units,offsets
    monkeypatch.setattr(review,'_body',marked)
    responses = context.batch(home,{'input':1},[{'term':'miss'},{'term':'guide'}],
                              expected=pins,pdf_wheel=tmp_path/'test')
    assert attempts==[1]
    assert all(r['failures']=={'unavailable':1} and not r['complete'] for r in responses)
    assert not probes
