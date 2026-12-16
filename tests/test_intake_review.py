from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

import association_cases as cases
import document_cases as office
from scripts import intake, intake_review as review


def stage(tmp_path, files):
    root = tmp_path / 'drop'
    root.mkdir()
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode() if type(data) is str else data)
    home = tmp_path / 'stage'
    intake.initialize(home)
    receipt = intake.scan(home, 'lab', root)['receipt']
    return home, root, receipt


def test_independent_labels_survive_updates_and_replay(tmp_path):
    home, root, first = stage(tmp_path, cases.v1)
    early = review.review(home, {'lab':1}, expected={'lab':first})
    (root / cases.F).unlink()
    for name, data in cases.v2.items():
        (root/name).write_bytes(data.encode())
    second = intake.scan(home, 'lab', root)['receipt']
    latest = review.review(home, {'lab':None}, expected={'lab':second})
    with pytest.raises(ValueError):
        review.review(home, {'lab':None}, expected={'lab':first})
    assert review.review(home, {'lab':1}, expected={'lab':first}) == early
    for result, labels, source, conflicts, pair in [
        (early, cases.decl, cases.v1, ['clearance','label'], cases.F),
        (latest, cases.late, cases.v2, ['orientation'], cases.N)
    ]:
        assert result['untrusted'] and result['complete'] and result['freshness']=='unchecked'
        docs = result['documents']
        assert [d['path'] for d in docs] == sorted(source)
        for doc in docs:
            raw = source[doc['path']].encode()
            assert doc['source_sha256'] == sha256(raw).hexdigest()
            signals = doc['signals']
            for signal, (line, kind, key, *values) in zip(signals, labels[doc['path']], strict=True):
                assert (signal['kind'],signal['key']) == (kind,key)
                assert signal.get('value') == (values[0] if values else None)
                cite = signal['cite']
                assert 0 <= cite['start'] < cite['end'] <= len(raw)
                assert raw[:cite['start']].count(b'\n')+1 == line
                assert kind.encode() in raw[cite['start']:cite['end']]
        assert [d['path'] for d in docs if d['project_status']=='ambiguous'] == [cases.A]
        assert [d['path'] for d in docs if d['project_status']=='absent'] == [cases.U]
        assert {k:[docs[i]['path'] for i in v] for k,v in result['projects'].items()} == {
            'flux-7':sorted([cases.M,cases.C,cases.L,pair]), 'flux-70':[cases.B]}
        assert {k:[docs[i]['path'] for i in v] for k,v in result['topics'].items()} == {
            'alignment':sorted([cases.M,pair]),'gauge':sorted([cases.C,cases.B]),
            'polar':sorted([cases.U,cases.A])}
        groups = result['comparisons']
        assert [(g['project'],g['key']) for g in groups if g['different']] == [
            ('flux-7',key) for key in conflicts]
        for group in groups:
            signals = [docs[i]['signals'][j] for i,j in group['references']]
            assert all(s['key']==group['key'] for s in signals)
            if group['key']=='shelf':
                assert [s['kind'] for s in signals] == ['correction']
            if group['project']=='flux-7' and group['key']=='clearance':
                assert Counter(s['value'] for s in signals) == (
                    {'0.22 mm':2,'0.27 mm':1,'0.25 mm':2} if pair==cases.F else {'0.25 mm':3})
    assert intake.verify(home,expected={'lab':second})['pinned']


def test_exact_grammar_and_encoded_field_attribution(tmp_path):
    home, _, _ = stage(tmp_path,cases.edge)
    result = review.review(home,{'lab':1})
    plain, inline = result['documents']
    assert plain['projects']==['a'] and plain['topics']==['b'*48]
    assert plain['unrecognized']==5 and not result['complete']
    assert len(inline['signals'])==3
    for signal in inline['signals']:
        cite = signal['cite']
        assert cite['role']=='system' and cite['session']=='room-1' and cite['unit']=='field'
        raw = cases.edge['inline.json'].encode()[cite['start']:cite['end']]
        assert json.loads(b'"'+raw+b'"')[cite['character']:].startswith(signal['kind']+':')


def test_search_rules_originals_and_separate_rendered_coordinates(tmp_path,monkeypatch):
    home, root, pin = stage(tmp_path,{'a.docx':office.docx(),'b.docx':office.docx(),
                                      'other.odt':office.odt(),'unreadable.pdf':office.pdf()})
    extra = tmp_path/'note.md'
    extra.write_bytes(('project: shelf\nCafé '+office.TOPIC).encode('utf-8'))
    other = intake.scan(home,'other',extra)['receipt']
    called = []
    original = review.documents.extract
    def counting(path,*args,**kwargs):
        called.append(path)
        return original(path,*args,**kwargs)
    monkeypatch.setattr(review.documents,'extract',counting)
    result = review.review(home,{'other':None,'lab':1}, term=office.TOPIC,
                           topics={'sensor':'Café'},projects={'kit':office.TOPIC},
                           expected={'lab':pin,'other':other})
    assert called == ['a.docx','other.odt','unreadable.pdf']
    assert result['matches']==7 and result['returned']==7
    assert result['duplicates']==[[0,1]] and not result['complete']
    assert result['topics']=={'sensor':[0,1,2,4]}
    assert result['project_leads']=={'kit':[0,1,2,4]} and result['projects']=={'shelf':[4]}
    docs = result['documents']
    for index, units in enumerate([office.DOCX,office.DOCX,office.ODT]):
        doc = docs[index]
        assert doc['project_status']=='absent' and doc['member_sha256']
        for hit, text in zip(doc['hits'],units,strict=True):
            raw = text.encode()
            assert 'start' not in hit and hit['rendered_sha256']==sha256(raw).hexdigest()
            assert raw[hit['rendered_start']:hit['rendered_end']] == office.TOPIC.encode()
    assert docs[3]['status']=='unavailable' and not docs[3]['signals']
    assert docs[4]['hits'][0]['start']==len('project: shelf\nCafé '.encode())
    assert root.exists()


def test_incomplete_match_budget_still_counts_later_files(tmp_path):
    home, _, _ = stage(tmp_path,{'a.md':'aa'*500,'b.txt':'aa','z.html':'<p>aa</p>'})
    output = review.review(home,{'lab':1},term='aa',limit=2)
    assert (output['matches'],output['returned'],output['complete']) == (502,2,False)
    assert [h['start'] for h in output['documents'][0]['hits']] == [0,2]
    assert not output['documents'][1]['hits']
    with sqlite3.connect(home/intake.DB) as db:
        db.execute("UPDATE blobs SET data=x'6161' WHERE length(data)>100")
    with pytest.raises(ValueError):
        review.review(home,{'lab':1},term='aa',limit=1)


def test_scoped_and_bounded_retrieval_in_a_new_process(tmp_path):
    home, _, _ = stage(tmp_path,{'demo.txt':'project: lab\nclaim: update = open'})
    command = [sys.executable,'-IBS',str(Path(review.__file__)),str(home),'lab@1',
               '--topic','task=update','--term','open']
    result = json.loads(subprocess.check_output(command))
    assert result == review.review(home,{'lab':1},topics={'task':'update'},term='open')
    for extra in [['--topic','task=bad'],['lab@1'],['--project','wrong'],['--limit','0']]:
        proc = subprocess.run(command+extra,capture_output=True)
        assert proc.returncode and json.loads(proc.stdout)['status']=='unavailable'
        assert b'open' not in proc.stdout and not proc.stderr


@pytest.mark.parametrize('options', [
    {'limit':True},{'term':''},{'topics':{'a':'x'*1025}},{'projects':{'A':'x'}},
    {'topics':{'a':''}},{'expected':{}},{'max_bytes':1},
])
def test_no_silent_prefix_on_bad_controls(tmp_path,options):
    home, _, _ = stage(tmp_path,{'a.md':'project: abc'})
    with pytest.raises(ValueError):
        review.review(home,{'lab':None},**options)


def test_duplicate_bytes_different_formats_and_late_ambiguity(tmp_path):
    body = 'project: old\nclaim: setting = on\nproject: new'
    home, _, _ = stage(tmp_path,{'raw.txt':body,'wrong.json':body})
    report = review.review(home,{'lab':None},projects={'old':'setting'})
    assert not report['complete'] and report['duplicates']==[[0,1]]
    assert not report['comparisons'] and report['documents'][1]['status']=='invalid'
    assert report['documents'][0]['project_status']=='ambiguous'


@pytest.mark.parametrize('path,obj',[
    ('a.json',{'role':'project: role','content':'claim: mode = wrong'}),
    ('b.json',{'role':['project: role'],'session':{'name':'claim: mode = on'}}),
    ('c.jsonl',[{'session':'project: role','content':'claim: mode = off'}]),
    ('d.json',{'session':'claim: mode = on','role':'claim: mode = off','content':'project: actual'}),
])
def test_role_and_session_searchable_but_cannot_create_signals(tmp_path,path,obj):
    raw = json.dumps(obj)
    home, _, _ = stage(tmp_path,{path:raw})
    result = review.review(home,{'lab':1},term=':',projects={'masked':'project: role'},
                           topics={'other':'mode = on'})
    assert not result['comparisons'] and not result['project_leads'] and not result['topics']
    assert result['matches']==raw.count(': ')-raw.count('": ')
    assert all(x['cite']['locator'].endswith('/content') for x in result['documents'][0]['signals'])


def test_reserved_component_filter_uses_encoded_pointer_segments(tmp_path):
    home, _, _ = stage(tmp_path,{'item.json':json.dumps({'a/role':'project: part','roleplay':'topic: parts'})})
    result = review.review(home,{'lab':1})
    assert result['projects']=={'part':[0]} and result['topics']=={'parts':[0]}


def test_many_multibyte_document_spans_use_one_coordinate_map(tmp_path,monkeypatch):
    class Counted(str):
        encoded = 0

        def __getitem__(self,index):
            return Counted(super().__getitem__(index))

        def encode(self,*args,**kwargs):
            Counted.encoded += len(self)
            return super().encode(*args,**kwargs)

    text = Counted('🌎'*8000+'\n'+'topic: a\n'*1600)
    home, _, _ = stage(tmp_path,{'item.docx':office.docx()})
    def extract(*args,**kwargs):
        return dict(status='ok',profile='document-body/1',unit='paragraph',units=[text],
                    source_sha256='ignored',document_complete=False)

    monkeypatch.setattr(review.documents,'extract',extract)
    doc = review.review(home,{'lab':1})['documents'][0]
    assert len(doc['signals'])==1600
    assert Counted.encoded <= 4*len(text)
    for i, signal in enumerate(doc['signals']):
        assert signal['cite']['rendered_start']==32001 + 9*i


def test_exact_compact_budget_and_cache_does_not_alias_reports(tmp_path):
    data = 'topic: ledger\nclaim: note = résumé'
    home, _, _ = stage(tmp_path,{'a.md':data,'b.md':data})
    result = review.review(home,{'lab':1},term='note',limit=1)
    assert result['matches']==2 and result['returned']==1
    size = len(intake.wire.encode(result))
    assert review.review(home,{'lab':1},term='note',limit=1,max_bytes=size)==result
    with pytest.raises(ValueError):
        review.review(home,{'lab':1},term='note',limit=1,max_bytes=size-1)
    a,b = result['documents']
    a['signals'][0]['cite']['start'] = -1
    assert b['signals'][0]['cite']['start']==0


@pytest.mark.parametrize('suffix',['htm','html'])
def test_fragmentary_html_can_supply_search_and_leads_only(tmp_path,suffix):
    body = '<p>project: flux-7<b>0</b></p><p>claim: clearance = 25<span>0 mm</span></p>'
    home, _, _ = stage(tmp_path,{'item.'+suffix:body})
    result = review.review(home,{'lab':1},term='clearance',topics={'fit':'clearance'})
    assert not result['projects'] and not result['comparisons']
    assert result['matches']==1 and result['topics']=={'fit':[0]}
    assert not result['documents'][0]['declarations_enabled']
