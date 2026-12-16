import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts import offline_checks as checks


@pytest.mark.parametrize('case',['sources','isolation','mock-3','mock-4','records-3','records-4'])
def test_fresh_worker_returns_only_bounded_observations(case):
    item = checks.run_case(case)
    assert checks.validate(item,case)==item
    assert item['status']=='passed'
    assert item['wall_ns']>0 and item['cpu_ns']>=0 and item['peak_traced_bytes']>0
    assert item['storage_bytes']>0
    assert all(type(item[key]) is int for key in checks.METRICS)
    if case=='sources':
        assert item['retrieved']==24 and item['omitted']==4 and item['queries']==21
        assert item['recovery_ns']>0 and item['context_bytes']>0
    elif case.startswith('mock'):
        assert item['corrections']==1 and item['writes']==5 and item['profiles']==8
    elif case.startswith('records'):
        assert item['writes']==4 and item['retrieved']==4 and item['queries']==2
    else:
        assert item['refusals']>=4
    for forbidden in ('project:','system','label','observ','receipt','path','tmp','provider','source_sha'):
        assert forbidden not in json.dumps(item)


def test_unavailable_and_failed_worker_cannot_disclose_output(monkeypatch):
    for code, raw in [(0,b'private'),(0,b'{}'),(1,b'{}'),(0,b'{}\n{}\n'),
                      (0,b'{"status":"passed","private":true}'),(0,b'x'*65537)]:
        def child(*args,**kwargs):
            kwargs['stdout'].write(raw)
            return SimpleNamespace(returncode=code)
        monkeypatch.setattr(checks.subprocess,'run',child)
        failed = checks.run_case('sources')
        assert failed=={'case':'sources','status':'failed','reason':'worker'}
        assert checks.validate(failed,'sources')==failed
    def timeout(*args,**kwargs):
        raise subprocess.TimeoutExpired('private command',1,output=b'sensitive')
    monkeypatch.setattr(checks.subprocess,'run',timeout)
    assert checks.run_case('sources')=={'case':'sources','status':'failed','reason':'timeout'}


def test_closed_metrics_and_expected_outcome_contract(monkeypatch):
    good = checks.run_case('records-3')
    for changes in [dict(wall_ns=True),dict(cpu_ns=1.0),dict(context_bytes=-1),dict(storage_bytes=2**64),
                    dict(retrieved=3),dict(writes=7),dict(case='mock-3'),dict(raw='value'),
                    dict(status='failed'),dict(profiles=1)]:
        with pytest.raises(ValueError):
            checks.validate(dict(good,**changes),'records-3')
    fake = json.dumps(good).replace('"writes": 4','"writes": 5, "writes": 4')
    def child(*args,**kwargs):
        kwargs['stdout'].write(fake.encode())
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(checks.subprocess,'run',child)
    assert checks.run_case('records-3')['status']=='failed'


def test_no_user_command_or_store_selectors(monkeypatch):
    monkeypatch.setattr(checks.subprocess,'run',lambda *a,**k:pytest.fail('started unknown work'))
    for value in ['../../other','arbitrary.exe',None,[],True,'mock-1']:
        with pytest.raises(ValueError):
            checks.run_case(value)


def test_worker_launch_is_disposable_and_inherits_no_operator_input(monkeypatch):
    selected = []
    monkeypatch.setenv('NYX_UNUSED_PERSONAL_FIELD','not-for-worker')
    def observe(argv,**kwargs):
        assert argv[:2]==[sys.executable,'-IBS'] and argv[-1]=='isolation'
        assert Path(argv[2]).resolve()==Path(checks.__file__).resolve()
        root = Path(kwargs['cwd'])
        assert root.is_dir() and list(root.iterdir())==[]
        assert kwargs['stdin']==subprocess.DEVNULL
        assert 'NYX_UNUSED_PERSONAL_FIELD' not in kwargs['env']
        assert all(Path(kwargs['env'][k])==root for k in ('TMP','TEMP','TMPDIR'))
        selected.append(root)
        raise OSError('private detail')
    monkeypatch.setattr(checks.subprocess,'run',observe)
    assert checks.run_case('isolation')['status']=='failed'
    assert len(selected)==1 and not selected[0].exists()


def test_mocks_do_not_contact_an_inference_endpoint(monkeypatch,tmp_path):
    import socket
    monkeypatch.setattr(socket,'socket',lambda *a,**k:pytest.fail('unexpected network'))
    assert checks.exercise('mock-3',tmp_path)['profiles']==8


@pytest.mark.parametrize('field',['excerpt','freshness','project_cite','session','scope'])
def test_identical_damage_before_and_after_recovery_is_detected(tmp_path,monkeypatch,field):
    batch = checks.intake_context.batch
    def damaged(*args,**kwargs):
        results = batch(*args,**kwargs)
        for answer in results:
            if field=='freshness':
                answer['freshness'] = 'current'
            if field=='scope':
                answer['scopes'][0]['receipt'] = '0'*64
            for row in answer['rows']:
                if field=='excerpt' and 'excerpt' in row:
                    row['excerpt'] = ''
                if field=='project_cite' and 'project_cite' in row:
                    row['project_cite']['start'] += 1
                if field=='session' and row['cite']['session']:
                    row['cite']['session'] = 'wrong'
        return results
    monkeypatch.setattr(checks.intake_context,'batch',damaged)
    with pytest.raises(ValueError):
        checks.exercise('sources',tmp_path)


def test_role_cannot_assign_a_claim_to_a_project(tmp_path,monkeypatch):
    from dataclasses import replace
    from scripts import intake_views
    extract = intake_views.extract
    def insecure(*args):
        status, parts, offsets = extract(*args)
        return status,[replace(p,locator='/other') if p.locator=='/role' else p for p in parts],offsets
    monkeypatch.setattr(intake_views,'extract',insecure)
    with pytest.raises(ValueError):
        checks.exercise('isolation',tmp_path)


@pytest.mark.parametrize('field',['messages','question','evidence','tokens'])
def test_missing_or_altered_prompt_invalidates_check(tmp_path,monkeypatch,field):
    body = checks.local_inference.body
    def substitute(*args):
        request = json.loads(body(*args))
        if field=='messages':
            request['messages'].pop()
        elif field=='tokens':
            request['max_tokens'] = 1
        else:
            user = request['messages'][1]
            user['content'] = json.dumps(dict(json.loads(user['content']),**{field:None}))
        return json.dumps(request).encode()
    monkeypatch.setattr(checks.local_inference,'body',substitute)
    with pytest.raises(ValueError):
        checks.exercise('mock-4',tmp_path)


@pytest.mark.parametrize('field',['event_hash','candidate_id','position'])
def test_same_value_with_wrong_provenance_is_not_a_success(tmp_path,monkeypatch,field):
    read = checks.memory.Service.read
    def substitute(self,op,**kwargs):
        answer = read(self,op,**kwargs)
        if op=='recall':
            row = json.loads(answer['context'])
            if field=='candidate_id':
                row[field] = 'forged'
            else:
                row['support'][0][field] = 'forged'
            answer['context'] = json.dumps(row)+'\n'
        return answer
    monkeypatch.setattr(checks.memory.Service,'read',substitute)
    with pytest.raises(ValueError):
        checks.exercise('mock-3',tmp_path)


def test_cli_usage_errors_do_not_echo_arguments():
    for arg in ['--case','--worker','--unknown']:
        p = subprocess.run([sys.executable,'-IBS',checks.__file__,arg,'untrusted-value'],
                           capture_output=True)
        assert p.returncode==2 and not p.stdout and b'untrusted-value' not in p.stderr


def test_child_diagnostics_discarded_and_record_bounded_before_decode(monkeypatch):
    def child(*args,**kwargs):
        assert kwargs.get('stderr')==subprocess.DEVNULL
        kwargs['stdout'].write(b' '*4096+b'{}')
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(checks.subprocess,'run',child)
    monkeypatch.setattr(checks.memory,'parse',lambda *_:pytest.fail('read oversized record'))
    assert checks.run_case('isolation')['status']=='failed'
