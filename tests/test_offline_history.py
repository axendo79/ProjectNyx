from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import offline_history as history

checks = history.checks


@pytest.fixture(scope='module')
def cases():
    records = {case:checks.run_case(case) for case in checks.CASES}
    assert all(r['status']=='passed' for r in records.values())
    return records


@pytest.fixture
def capture(cases, monkeypatch):
    calls = []
    def run(case):
        calls.append(case)
        return cases[case].copy()
    monkeypatch.setattr(checks,'run_case',run)
    return calls


def bad(case):
    return dict(case=case,status='failed',reason='worker')


def path(root):
    return root/history.NAME


def raw(root):
    return path(root).read_bytes()


def pin(root):
    return sha256(raw(root)).hexdigest()


def encode(items):
    return b''.join((json.dumps(item,sort_keys=True,separators=(',',':'))+'\n').encode() for item in items)


def records(root):
    return [json.loads(line) for line in raw(root).splitlines()]


def test_checkpoints_are_complete_prefixes_and_verify_is_read_only(tmp_path,capture):
    messages = []
    root = tmp_path/'trial'
    def saved(record):
        assert record['sha256']==pin(root)
        messages.append(record['count'])
    outcome = history.run(root,checkpoint=saved)
    assert messages==list(range(7)) and capture==list(checks.CASES)
    assert outcome['status']=='passed' and outcome['sha256']==pin(root)
    previous = raw(root),path(root).stat().st_mtime_ns
    assert history.verify(root,pin(root))==outcome
    assert previous==(raw(root),path(root).stat().st_mtime_ns)
    assert len(capture)==6 and len(records(root))==8
    assert tmp_path.name.encode() not in raw(root)
    with pytest.raises(FileExistsError):
        history.run(root)


@pytest.mark.parametrize('count',range(7))
def test_real_exit_at_each_boundary_preserves_failures_and_skips_completed_work(tmp_path,capture,count):
    old, new = tmp_path/'old',tmp_path/'new'
    root = Path(history.__file__).resolve().parents[1]
    code = """
import os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from scripts import offline_history as h
def checkpoint(r):
    if r['count']==int(sys.argv[3]):
        print(r['sha256'],flush=True)
        os._exit(17)
h.checks.run_case=lambda c:dict(case=c,status='failed',reason='timeout')
h.run(Path(sys.argv[2]),checkpoint=checkpoint)
"""
    result = subprocess.run([sys.executable,'-IBS','-c',code,str(root),str(old),str(count)],
                            capture_output=True)
    assert result.returncode==17 and result.stdout.decode().strip()==pin(old)
    original = raw(old)
    with pytest.raises(ValueError):
        history.verify(old,pin(old))
    with pytest.raises(ValueError):
        history.recover(old,'e'*64,new)
    assert not new.exists()
    saved = history.recover(old,pin(old),new)
    assert saved==history.verify(new,pin(new))
    assert saved['status']==('failed' if count else 'passed')
    assert saved['retained']==count and saved['parent']==pin(old)
    assert raw(old)==original and records(new)[1:1+count]==records(old)[1:]
    assert capture==list(checks.CASES[count:])
    with pytest.raises(ValueError):
        history.recover(new,pin(new),tmp_path/'again')


def test_torn_tail_requires_separate_complete_prefix_pin(tmp_path,capture):
    old, new = tmp_path/'old',tmp_path/'new'
    history.run(old)
    lines = raw(old).splitlines(keepends=True)
    prefix = b''.join(lines[:3])
    fragment = b'{"case":"sensitive value'
    path(old).write_bytes(prefix+fragment)
    token = sha256(prefix).hexdigest()
    with pytest.raises(ValueError):
        history.recover(old,pin(old),new)
    with pytest.raises(ValueError):
        history.verify(old,token)
    saved = history.recover(old,token,new)
    assert saved['discarded_bytes']==len(fragment) and saved['retained']==2
    assert fragment not in raw(new) and raw(old)==prefix+fragment


@pytest.mark.parametrize('change',['number','extra','case','metric','status','reorder','format',
                                    'seal','missing','duplicate','whitespace','type','oversized'])
def test_invalid_complete_records_refused_even_with_recomputed_file_hash(tmp_path,capture,change):
    old = tmp_path/'old'
    history.run(old)
    rows = records(old)
    if change=='number':
        rows[0]['retained'] = False
    if change=='extra':
        rows[1]['comment'] = 'private'
    if change=='case':
        rows[1]['case'] = 'not-a-case'
    if change=='metric':
        rows[1]['retrieved'] += 1
    if change=='status':
        rows[2] = bad('isolation')
    if change=='reorder':
        rows[3],rows[4] = rows[4],rows[3]
    if change=='format':
        rows[0]['format'] = 'other'
    if change=='seal':
        rows[-1]['sha256'] = 'f'*64
    if change=='missing':
        del rows[4]
    if change=='type':
        rows[1]['peak_traced_bytes'] = 1.0
    data = encode(rows)
    if change=='duplicate':
        data = data.replace(b'"queries":21',b'"queries":21,"queries":21')
    if change=='whitespace':
        data = b' '+data
    if change=='oversized':
        data += b'x'*65536
    path(old).write_bytes(data)
    with pytest.raises(ValueError):
        history.verify(old,pin(old))
    with pytest.raises(ValueError):
        history.recover(old,pin(old),tmp_path/'new')


def test_read_refuses_untrusted_substitution_and_malformed_interrupted_suffix(tmp_path,capture):
    old, new = tmp_path/'old',tmp_path/'new'
    original = history.run(old)
    rows = records(old)
    rows[1]['wall_ns'] += 1
    before = encode(rows[:-1])
    rows[-1]['sha256'] = sha256(before).hexdigest()
    path(old).write_bytes(encode(rows))
    with pytest.raises(ValueError):
        history.verify(old,original['sha256'])
    prefix = encode(rows[:3])
    for suffix in [b'bad\n',b'\n',b'x'*4097,encode(rows[2:3]),encode(rows[3:4])]:
        path(old).write_bytes(prefix+suffix)
        with pytest.raises(ValueError):
            history.recover(old,sha256(prefix).hexdigest(),new)
        assert not new.exists()


def test_different_runtime_cannot_resume_or_compare(tmp_path,capture,monkeypatch):
    a,b,c = (tmp_path/name for name in 'abc')
    history.run(a)
    head = records(a)[0]
    monkeypatch.setattr(history,'_runtime',lambda:'0'*64)
    assert head['runtime']!='0'*64
    history.run(b)
    with pytest.raises(ValueError):
        history.compare(a,pin(a),b,pin(b),25)
    path(a).write_bytes(encode(records(a)[:4]))
    with pytest.raises(ValueError):
        history.recover(a,pin(a),c)
    assert not c.exists()


def test_recovery_and_comparison_bind_different_inputs(tmp_path,capture,monkeypatch):
    a,b,c = (tmp_path/name for name in 'abc')
    history.run(a)
    monkeypatch.setattr(history,'_build',lambda:'a'*64)
    history.run(b)
    assert history.compare(a,pin(a),b,pin(b),25)['build_changed'] is True
    path(a).write_bytes(encode(records(a)[:4]))
    with pytest.raises(ValueError):
        history.recover(a,pin(a),c)
    monkeypatch.setattr(history,'_workload',lambda:'b'*64)
    history.run(c)
    with pytest.raises(ValueError):
        history.compare(b,pin(b),c,pin(c),25)


def test_prioritize_failure_over_cost_and_keep_recoveries_visible(tmp_path,cases,monkeypatch):
    a,b = tmp_path/'old',tmp_path/'new'
    before = {k:dict(v,cpu_ns=100) for k,v in cases.items()}
    after = {k:v.copy() for k,v in before.items()}
    before['records-3'] = bad('records-3')
    for case in ('isolation','mock-4','sources'):
        after[case] = bad(case)
    after['mock-3']['cpu_ns'] = 125
    after['records-4']['cpu_ns'] = 126
    monkeypatch.setattr(checks,'run_case',before.get)
    assert history.run(a)['status']=='failed'
    monkeypatch.setattr(checks,'run_case',after.get)
    assert history.run(b)['status']=='failed'
    report = history.compare(a,pin(a),b,pin(b),25)
    assert report['status']=='failed'
    assert [v['case'] for v in report['recommendations']]==['isolation','sources','mock-4','records-4']
    assert report['recovered']==['records-3']
    assert report['recommendations'][-1]==dict(case='records-4',action='repeat',metrics=['cpu_ns'])
    for percent in (0,True,2.5,-3,1001):
        with pytest.raises(ValueError):
            history.compare(a,pin(a),b,pin(b),percent)


def test_avoid_unrelated_directories_and_nested_destinations(tmp_path,capture):
    a = tmp_path/'a'
    history.run(a)
    (a/'extra').write_bytes(b'')
    with pytest.raises(ValueError):
        history.verify(a,pin(a))
    with pytest.raises(ValueError):
        history.run(a/'nested')
    protected = tmp_path/'protected'
    protected.mkdir()
    (protected/'identity.json').write_bytes(b'')
    for folder in (protected/'child',tmp_path/'..'/'sibling',Path('relative')):
        with pytest.raises(ValueError):
            history.run(folder)
    assert len(capture)==6


def test_usage_and_bad_paths_cannot_disclose_input(tmp_path):
    private = str(tmp_path/'canary-source-name')
    for args in [('run',private+'/child'),('verify',private,'x'),('compare',private)]:
        p = subprocess.run([sys.executable,'-IBS',history.__file__,*args],capture_output=True)
        assert p.returncode and b'canary' not in p.stdout+p.stderr


def test_manually_nested_history_refused_for_read_and_recovery(tmp_path,capture):
    parent = tmp_path/'parent'
    child = parent/'nested'
    history.run(parent)
    child.mkdir()
    path(child).write_bytes(raw(parent))
    with pytest.raises(ValueError):
        history.verify(child,pin(child))
    path(child).write_bytes(encode(records(parent)[:3]))
    with pytest.raises(ValueError):
        history.recover(child,pin(child),tmp_path/'resumed')
    assert len(capture)==6


@pytest.mark.parametrize('name',[*history.intake.MARKERS,history.NAME])
def test_reserved_names_refused_before_creating_history(tmp_path,monkeypatch,name):
    monkeypatch.setattr(checks,'run_case',lambda *_:pytest.fail('launched child'))
    for marker in (name,name.upper()):
        target = tmp_path/marker
        with pytest.raises(ValueError):
            history.run(target)
        assert not target.exists()
