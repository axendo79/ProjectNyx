"""Public synthetic source kit. The receiver has a trusted launcher and CPython only."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from scripts import offline_history, offline_package as kit


PIN = 'a'*40


@pytest.fixture(scope='module')
def entries():
    assert tuple(kit.FILES)==tuple(offline_history.FILES)
    return {name:(kit.ROOT/name).read_bytes() for name in kit.FILES}


@pytest.fixture(scope='module')
def bundle(entries):
    data = kit.package(entries,PIN)
    return data,sha256(data).hexdigest()


def cli(launcher,*args):
    p = subprocess.run([sys.executable,'-IBS',str(launcher),*map(str,args)],capture_output=True,
                       cwd=launcher.parent,timeout=120)
    assert not p.stderr
    return p.returncode,[json.loads(line) for line in p.stdout.splitlines()]


def test_exact_manifest_deterministic_and_utf8_lossless(entries,bundle):
    data, digest = bundle
    assert kit.package(dict(reversed(list(entries.items()))),PIN)==data
    assert kit.verify(data,digest)==(PIN,entries)
    assert kit.package(entries,'b'*40)!=data
    assert len(entries)==55 and not any(name.endswith(('sqlite','.pyc')) for name in entries)
    assert not any(name.startswith(('decisions/','spec/','.git/')) for name in entries)


@pytest.mark.parametrize('change',['path','missing','duplicate','space','body','format','oversize','commit','utf8'])
def test_verify_rejects_unexpected_data_even_when_digest_agrees(bundle,change):
    data,_ = bundle
    item = json.loads(data)
    if change=='path':
        item['files']['../other.py'] = 'extra'
    if change=='missing':
        del item['files']['scripts/intake.py']
    if change=='body':
        item['files']['scripts/intake.py'] = False
    if change=='format':
        item['format'] = 'unknown'
    if change=='commit':
        item['commit'] = 'abc'
    if change=='duplicate':
        data = data.replace(b'{"commit":',b'{"commit":"bad","commit":',1)
    elif change=='space':
        data = b' '+data
    elif change=='oversize':
        data = b' '*(kit.LIMIT+1)
    elif change=='utf8':
        data = b'\xff'+data
    else:
        data = (json.dumps(item,sort_keys=True,separators=(',',':'))+'\n').encode()
    with pytest.raises(ValueError):
        kit.verify(data,sha256(data).hexdigest())


def test_verify_authenticates_before_decode(bundle,monkeypatch):
    monkeypatch.setattr(kit.json,'loads',lambda *_:pytest.fail('decoded unpinned input'))
    for digest in ['0'*64,bundle[1].upper(),None]:
        with pytest.raises(ValueError):
            kit.verify(bundle[0],digest)


def test_standalone_without_checkout_or_installed_service(tmp_path,bundle):
    folder = tmp_path/'standalone β'
    folder.mkdir()
    runner = folder/'kit.py'
    shutil.copyfile(kit.__file__,runner)
    packet = folder/'checks.json'
    data,digest = bundle
    packet.write_bytes(data)
    rc, info = cli(runner,'inspect',packet,digest)
    assert rc==0 and info==[dict(status='ok',sha256=digest,commit=PIN,files=55,bytes=len(data))]
    target = folder/'first'
    rc, results = cli(runner,'run',packet,digest,target)
    assert rc==0 and results[-1]['status']=='passed'
    assert [r['count'] for r in results[:-1]]==list(range(7))
    assert results[-1]['build']==offline_history._build()
    final = results[-1]['sha256']
    assert cli(runner,'verify',packet,digest,target,final)==(0,[results[-1]])
    old = folder/'partial'
    old.mkdir()
    raw = (target/offline_history.NAME).read_bytes().splitlines(keepends=True)
    (old/offline_history.NAME).write_bytes(b''.join(raw[:-1])+b'{"s')
    restored = folder/'restored'
    rc, recovered = cli(runner,'recover',packet,digest,old,results[-2]['sha256'],restored)
    assert rc==0 and recovered[-1]['retained']==6 and recovered[-1]['discarded_bytes']==3
    rc, diff = cli(runner,'compare',packet,digest,target,final,restored,recovered[-1]['sha256'],1)
    assert rc==0 and diff[0]['recommendations']==[]
    assert set(folder.iterdir())=={runner,packet,target,old,restored}
    assert packet.read_bytes()==data


def test_invalid_command_or_pin_never_launches_and_preserves_existing_paths(tmp_path,bundle):
    path = tmp_path/'untrusted-canary'
    data,digest = bundle
    path.write_bytes(data)
    runner = Path(kit.__file__)
    for args in [('run',path,'f'*64,tmp_path/'absent'),('inspect',path,digest,'extra'),
                 ('verify',path,digest,path,'--help'),('run',path,digest,'--help'),
                 ('run',path,digest,path),('worker',path,digest,'records-4'),
                 ('inspect',path,'untrusted-canary'),('build','HEAD',path)]:
        assert cli(runner,*args)==(2,[dict(status='unavailable')])
    assert list(tmp_path.iterdir())==[path] and path.read_bytes()==data


def test_offline_marker_and_link_protections(tmp_path,bundle):
    data,digest = bundle
    p = tmp_path/'file'
    p.write_bytes(data)
    os.link(p,tmp_path/'hard')
    with pytest.raises(ValueError):
        kit.read(p)
    for marker in ['nyx-runtime.json','identity.json','nyx-intake.sqlite','offline.jsonl']:
        home = tmp_path/('home-'+marker)
        home.mkdir()
        (home/marker).write_bytes(b'')
        archive = home/'packet'
        archive.write_bytes(data)
        with pytest.raises(ValueError):
            kit.read(archive)
    for invalid in [Path('relative'),tmp_path/'..'/'escape',tmp_path/'.git'/'file']:
        with pytest.raises(ValueError):
            kit.location(invalid)


def test_fresh_only_and_no_source_reads_for_invalid_revision(tmp_path,entries,monkeypatch):
    target = tmp_path/'packet'
    calls = []
    def source(commit):
        calls.append(commit)
        return entries
    monkeypatch.setattr(kit,'source',source)
    info = kit.build(PIN,target)
    assert info['sha256']==sha256(target.read_bytes()).hexdigest() and calls==[PIN]
    with pytest.raises(FileExistsError):
        kit.build(PIN,target)
    assert kit.verify(target.read_bytes(),info['sha256'])==(PIN,entries)


@pytest.mark.parametrize('fault',[None,'link','wrong-object','changed-bytes','truncated','extra','missing','tree'])
def test_git_source_uses_regular_pinned_blobs_only(entries,monkeypatch,fault):
    from hashlib import sha1
    from types import SimpleNamespace
    tree, query, replies = [], [], []
    for i,(name,data) in enumerate(entries.items()):
        header = f'blob {len(data)}\0'.encode()
        oid = sha1(header+data,usedforsecurity=False).hexdigest()
        mode = '120000' if fault=='link' and i==0 else '100644'
        tree.append(f'{mode} blob {oid} {len(data)}\t{name}\0'.encode())
        query.append(oid.encode()+b'\n')
        if i==0 and fault=='changed-bytes':
            data = b'!'+data[1:]
        if i==0 and fault=='wrong-object':
            oid = 'f'*40
        replies.append(f'{oid} blob {len(data)}\n'.encode()+data+b'\n')
    seen = []
    def git(args,**kwargs):
        assert args[:4]==['git','--no-replace-objects','-C',str(kit.ROOT)]
        seen.append(args[4])
        if args[4:]==['cat-file','-t',PIN]:
            out = b'tree\n' if fault=='tree' else b'commit\n'
        elif args[4]=='ls-tree':
            assert args[5:]==['-rlz',PIN,'--',*kit.FILES]
            out = b''.join(tree[:-1] if fault=='missing' else tree)
        else:
            assert args[4:]==['cat-file','--batch'] and kwargs['input']==b''.join(query)
            out = b''.join(replies)
            if fault=='truncated':
                out = out[:-1]
            if fault=='extra':
                out += b'unknown'
        return SimpleNamespace(stdout=out)
    monkeypatch.setattr(kit.subprocess,'run',git)
    if fault:
        with pytest.raises(ValueError):
            kit.source(PIN)
    else:
        assert kit.source(PIN)==entries and seen==['cat-file','ls-tree','cat-file']


def test_bad_revision_not_sent_to_git(monkeypatch):
    monkeypatch.setattr(kit.subprocess,'run',lambda *_a,**_k:pytest.fail('sent revision to Git'))
    for value in ('HEAD','--help','a'*39,'A'*40,'0'*64,None):
        with pytest.raises(ValueError):
            kit.source(value)


def test_reserved_names_refused_before_creation(tmp_path,entries,monkeypatch):
    monkeypatch.setattr(kit,'source',lambda _commit:entries)
    for marker in kit.MARKERS:
        for name in (marker,marker.upper()):
            with pytest.raises(ValueError):
                kit.build(PIN,tmp_path/name)
            assert not (tmp_path/name).exists()


def test_reject_protected_scratch_and_do_not_launch(tmp_path,entries,monkeypatch):
    import tempfile
    temp = tmp_path/'scratch'
    temp.mkdir()
    marker = temp/'identity.json'
    marker.write_bytes(b'private-synthetic')
    monkeypatch.setattr(tempfile,'tempdir',str(temp))
    monkeypatch.setenv('TMPDIR',str(temp))
    monkeypatch.setattr(kit.subprocess,'run',lambda *_a,**_k:pytest.fail('started child'))
    with pytest.raises(ValueError):
        kit.execute('run',entries,[str(tmp_path/'fresh')])
    assert list(temp.iterdir())==[marker]


def test_git_is_local_and_uses_the_selected_checkout(monkeypatch):
    monkeypatch.setenv('GIT_DIR','unrelated')
    monkeypatch.setenv('GIT_ALTERNATE_OBJECT_DIRECTORIES','unrelated')
    def inspect(*args,**kwargs):
        env = kwargs['env']
        assert 'GIT_DIR' not in env and 'GIT_ALTERNATE_OBJECT_DIRECTORIES' not in env
        assert env['GIT_NO_LAZY_FETCH']=='1' and env['GIT_ALLOW_PROTOCOL']==''
        raise ValueError('expected stop')
    monkeypatch.setattr(kit.subprocess,'run',inspect)
    with pytest.raises(ValueError,match='expected stop'):
        kit.source(PIN)


def test_explicit_scratch_checked_before_any_tempfile_probe(tmp_path,entries,monkeypatch):
    (tmp_path/'identity.json').write_bytes(b'')
    monkeypatch.setenv('TMPDIR',str(tmp_path))
    monkeypatch.setattr(kit,'gettempdir',lambda:pytest.fail('probe before validation'))
    with pytest.raises(ValueError):
        kit.execute('run',entries,[str(tmp_path.parent/'synthetic-run')])


def test_interrupt_does_not_print_traceback_or_exception(monkeypatch,capsys):
    def stop(*args):
        raise KeyboardInterrupt('private-value')
    monkeypatch.setattr(kit,'build',stop)
    monkeypatch.setattr(sys,'argv',['kit','build',PIN,'private-value'])
    try:
        status = kit.main()
    except KeyboardInterrupt:
        pytest.fail('propagated interrupt')
    out, err = capsys.readouterr()
    assert status==130 and not err and json.loads(out)==dict(status='interrupted')
