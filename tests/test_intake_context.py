from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import intake, intake_context as context, intake_review, intake_recovery

FILE = Path(__file__).with_name('intake_collection.json')
CASES = json.loads(FILE.read_bytes())


@pytest.fixture(scope='module')
def catalog(tmp_path_factory):
    assert sha256(FILE.read_bytes()).hexdigest()=='ae0a7a160a2e644b035d67c5a03d872f7baaf04976d8888018b2ac1b2804cf4d'
    tmp = tmp_path_factory.mktemp('contexts')
    home = tmp/'stage'
    intake.initialize(home)
    labels, pins = {}, {}
    for name, snapshots in CASES['snapshots'].items():
        for revision, docs in enumerate(snapshots,1):
            source = tmp/name
            source.mkdir()
            for label in docs:
                path, text = CASES['files'][label]
                (source/path).write_bytes(text.encode())
                labels[name,revision,path] = label
            pins[name,revision] = intake.scan(home,name,source)['receipt']
            source.rename(tmp/(name+str(revision)))
    current = {name:pins[name,len(revs)] for name,revs in CASES['snapshots'].items()}
    ticket = intake_recovery.backup(home,tmp/'archive',expected=current)
    intake_recovery.restore(tmp/'archive',tmp/'copy',expected=current,sha256=ticket['sha256'])
    return (home,tmp/'copy'),labels,pins


def ask(catalog, case):
    paths, labels, pins = catalog
    options = {k:case[k] for k in ('term','project','key','limit') if k in case}
    expected = {name:pins[name,rev] for name,rev in case['scope'].items()}
    first, second = [context.context(path,case['scope'],expected=expected,**options) for path in paths]
    assert first==second
    assert first['status']=='ok' and first['complete'] is case['complete']
    assert first['untrusted'] and not first['document_complete'] and first['freshness']=='unchecked'
    assert {s['collection']:s['receipt'] for s in first['scopes']}==expected
    for row in first['rows']:
        label = labels[row['collection'],row['revision'],row['path']]
        text = CASES['files'][label][1]
        assert sha256(text.encode()).hexdigest()==row['source_sha256']
        if label=='chat':
            tag = CASES['fields']['chat']
            assert all(row['cite'][k]==tag[k] for k in ('locator','role','session','unit'))
            attr = 'term_character' if 'term' in options else 'signal_character'
            assert row['cite']['character']==tag[attr]
    return first


@pytest.mark.parametrize('case',CASES['literals'],ids=lambda c:c['id'])
def test_independent_literals_and_citations_after_recovery(catalog,case):
    result = ask(catalog,case)
    _, labels, _ = catalog
    hits = [[labels[r['collection'],r['revision'],r['path']],r['cite']['start'],r['cite']['end']]
            for r in result['rows']]
    assert hits==case['hits'][:case.get('limit')]
    assert result['matches']==len(case['hits'])
    assert result['omitted']==len(case['hits'])-len(hits)
    if 'gaps' in case['scope']:
        assert result['failures']=={'unsupported':1,'invalid':1}
    else:
        assert not result['failures']


@pytest.mark.parametrize('case',CASES['relations'],ids=lambda c:c['id'])
def test_independent_scoped_differences_and_omissions(catalog,case):
    result = ask(catalog,case)
    _, labels, _ = catalog
    assert result['different'] is case['different']
    assert result['matches']==len(case['refs']) and not result['omitted']
    for row, ref in zip(result['rows'],case['refs'],strict=True):
        assert labels[row['collection'],row['revision'],row['path']]==ref
        fact = CASES['facts'][ref]
        cite = row['cite']
        assert [row['kind'],case['key'],row['value'],cite['start'],cite['end']]==fact
        source = CASES['files'][ref][1].encode()
        project = row['project_cite']
        assert source[project['start']:project['end']]==('project: '+case['project']).encode()


def test_never_display_one_side_after_budget_loss(catalog):
    home = catalog[0][0]
    options = {'project':'lumen-7','key':'spacing'}
    scope = {'lab':2,'notes':1}
    result = context.context(home,scope,**options)
    assert len(result['rows'])==3
    size = len(intake.wire.encode(result))
    assert context.context(home,scope,max_bytes=size,**options)==result
    for controls in [{'max_bytes':size-1},{'limit':2}]:
        limited = context.context(home,scope,**options,**controls)
        assert not limited['complete'] and limited['different']
        assert limited['rows']==[] and limited['matches']==limited['omitted']==3
        assert len(intake.wire.encode(limited)) < size
    assert result['excluded_claims']==2


def test_prefix_budget_includes_escapes_envelope_and_omission_digits(tmp_path,monkeypatch):
    home = tmp_path/'stage'
    intake.initialize(home)
    data = tmp_path/'many.md'
    data.write_bytes(('A⭐"\\'*12).encode())
    intake.scan(home,'trial',data)
    calls = []
    reader = intake_review.review
    def count(*args,**kwargs):
        calls.append(1)
        return reader(*args,**kwargs)
    monkeypatch.setattr(intake_review,'review',count)
    full = context.context(home,{'trial':1},term='⭐')
    assert len(full['rows'])==12
    for n in (0,1,2,3,9,10,11,12):
        expected = dict(full,rows=full['rows'][:n],complete=n==12,omitted=12-n)
        cap = len(intake.wire.encode(expected))
        assert context.context(home,{'trial':1},term='⭐',max_bytes=cap)==expected
        if n:
            smaller = context.context(home,{'trial':1},term='⭐',max_bytes=cap-1)
            assert smaller['rows']==full['rows'][:n-1]
        else:
            with pytest.raises(ValueError):
                context.context(home,{'trial':1},term='⭐',max_bytes=cap-1)
    assert len(calls)==17


@pytest.mark.parametrize('controls', [
    {},{'term':'a','key':'value'},{'key':'x'},{'term':'x','project':'lab'},
    {'project':'lab','key':'bad?'},{'term':'x','limit':False},{'term':'x','max_bytes':True},
    {'term':'x','expected':{'lab':'0'*64}},{'term':'x','max_bytes':524289}])
def test_no_inferred_selector_or_unpinned_fallback(catalog,controls):
    with pytest.raises(ValueError):
        context.context(catalog[0][0],{'lab':1},**controls)


def test_cli_lost_selection_does_not_disclose_term(catalog):
    path = catalog[0][1]
    cmd = [sys.executable,'-IBS',str(Path(context.__file__)),str(path),'lab@2','--term','prism-17']
    assert json.loads(subprocess.check_output(cmd))==context.context(path,{'lab':2},term='prism-17')
    for suffix in [['--max-bytes','24'],['--term','other'],['--expected','lab=stale'],['lab@1']]:
        result = subprocess.run(cmd+suffix,capture_output=True)
        assert result.returncode and json.loads(result.stdout)=={'status':'unavailable','complete':False}
        assert not result.stderr and b'prism' not in result.stdout


def test_disabled_format_cannot_support_complete_negative(tmp_path):
    home = tmp_path/'stage'
    intake.initialize(home)
    page = tmp_path/'note.html'
    page.write_bytes(b'<p>project: trial</p><p>claim: size = 25<span>0</span></p>')
    intake.scan(home,'demo',page)
    relation = context.context(home,{'demo':1},project='trial',key='size')
    assert relation['disabled']==1 and not relation['complete']
    assert relation['rows']==[] and relation['different'] is None
    literal = context.context(home,{'demo':1},term='size')
    assert literal['matches']==1 and literal['complete']


def test_same_project_reference_copies_are_independent_and_bound(tmp_path):
    home = tmp_path/'stage'
    intake.initialize(home)
    note = tmp_path/'note.md'
    note.write_bytes(b'project: test\nclaim: size = 4\ncorrection: size = 5')
    intake.scan(home,'demo',note)
    response = context.context(home,{'demo':1},project='test',key='size')
    first, later = response['rows']
    first['project_cite']['start'] = -1
    assert later['project_cite']['start']==0 and response['different']
