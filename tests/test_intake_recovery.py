from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

import document_cases
from scripts import intake, intake_recovery as recovery, intake_review


def captured(root):
    source, folder = root/'stage', root/'files'
    folder.mkdir()
    intake.initialize(source)
    note = folder/'first.md'
    note.write_bytes(b'project: lab\nclaim: size = 3 mm')
    (folder/'copy.txt').write_bytes(note.read_bytes())
    (folder/'spec.docx').write_bytes(document_cases.docx())
    early = intake.scan(source,'files',folder)['receipt']
    note.write_bytes(b'project: lab\ncorrection: size = 4 mm')
    (folder/'spec.docx').unlink()
    last = intake.scan(source,'files',folder)['receipt']
    chat = root/'chat.json'
    chat.write_text('{"content":"project: lab","role":"reviewer"}',encoding='ascii')
    pin = intake.scan(source,'chat',chat)['receipt']
    return source, early, {'files':last,'chat':pin}


def test_complete_backup_and_reconstruction_after_source_loss(tmp_path):
    source, early, pins = captured(tmp_path)
    archive, target = tmp_path/'archive', tmp_path/'restored'
    expected = [intake_review.review(source,{'files':n,'chat':1},term='size') for n in (1,2)]
    ticket = recovery.backup(source,archive,expected=pins)
    assert ticket['receipts']==pins and ticket['status']=='ok'
    digest = sha256((archive/intake.DB).read_bytes()).hexdigest()
    assert ticket['sha256']==digest
    assert {p.name for p in archive.iterdir()} == {intake.DB,'ARCHIVE'}
    with pytest.raises(ValueError):
        intake.verify(archive)
    source.rename(tmp_path/'retired')
    (tmp_path/'files').rename(tmp_path/'removed')
    restored = recovery.restore(archive,target,expected=pins,sha256=digest)
    assert restored['status']=='ok' and restored['receipts']==pins
    assert intake.verify(target,expected=pins)['pinned']
    for n in (1,2):
        assert intake_review.review(target,{'files':n,'chat':1},term='size')==expected[n-1]
    assert intake.manifest(target,'files',1)['receipt']==early
    assert intake.original(target,'files',1,'spec.docx')==document_cases.docx()
    with closing(sqlite3.connect(target/intake.DB)) as db:
        assert db.execute('PRAGMA journal_mode').fetchone()==('wal',)
    (tmp_path/'files').mkdir()
    intake.scan(target,'files',tmp_path/'files')
    assert intake.manifest(target,'files')['revision']==3
    assert sha256((archive/intake.DB).read_bytes()).hexdigest()==digest


def test_pinned_snapshot_includes_wal_and_excludes_later_commit(tmp_path,monkeypatch):
    source, _, pins = captured(tmp_path)
    archive, target = tmp_path/'backup',tmp_path/'out'
    item = tmp_path/'files'/'first.md'
    with closing(sqlite3.connect(source/intake.DB)) as held:
        held.execute('PRAGMA journal_mode')
        item.write_bytes(b'new WAL only')
        pins['files'] = intake.scan(source,'files',item.parent)['receipt']
        assert (source/(intake.DB+'-wal')).stat().st_size>0
        copy = recovery._copy
        def advance(*args,**kwargs):
            item.write_bytes(b'advanced')
            intake.scan(source,'files',item.parent)
            return copy(*args,**kwargs)
        with monkeypatch.context() as patch:
            patch.setattr(recovery,'_copy',advance)
            ticket = recovery.backup(source,archive,expected=pins)
        assert intake.manifest(source,'files')['revision']==4
    recovery.restore(archive,target,sha256=ticket['sha256'],expected=pins)
    assert intake.original(target,'files',3,'first.md')==b'new WAL only'
    assert intake.manifest(target,'files')['revision']==3


@pytest.mark.parametrize('fault',['missing','extra','prior','bytes','blob','schema','sidecar','marker'])
def test_restore_requires_independent_digest_and_exact_receipts(tmp_path,fault):
    source, early, pins = captured(tmp_path)
    archive, target = tmp_path/'backup', tmp_path/'target'
    digest = recovery.backup(source,archive,expected=pins)['sha256']
    path = archive/intake.DB
    if fault=='missing':
        del pins['chat']
    elif fault=='extra':
        pins['additional'] = '0'*64
    elif fault=='prior':
        pins['files'] = early
    elif fault=='bytes':
        path.write_bytes(path.read_bytes()[:-10])
    elif fault in ('blob','schema'):
        with closing(sqlite3.connect(path)) as db:
            if fault=='blob':
                db.execute("UPDATE blobs SET data=x'00' WHERE data=?",(document_cases.docx(),))
            else:
                db.execute('CREATE TABLE foreign_table (x)')
            db.commit()
        digest = sha256(path.read_bytes()).hexdigest()
    elif fault=='sidecar':
        (archive/(intake.DB+'-wal')).write_bytes(b'')
    else:
        (archive/'ARCHIVE').write_bytes(b'corrupt')
    damaged = path.read_bytes()
    with pytest.raises((ValueError,sqlite3.Error)):
        recovery.restore(archive,target,expected=pins,sha256=digest)
    assert not (target/intake.DB).exists() and path.read_bytes()==damaged


def test_refuse_unpinned_or_damaged_prior_history_before_publication(tmp_path):
    source, early, pins = captured(tmp_path)
    for i, bad in enumerate([None,{},dict(pins,files=early),dict(pins,files=3)]):
        with pytest.raises(ValueError):
            recovery.backup(source,tmp_path/f'bad{i}',expected=bad)
    with closing(sqlite3.connect(source/intake.DB)) as db:
        db.execute("DELETE FROM blobs WHERE data=?",(document_cases.docx(),))
        db.commit()
    with pytest.raises(ValueError):
        recovery.backup(source,tmp_path/'damaged',expected=pins)
    assert not (tmp_path/'damaged'/intake.DB).exists()


def test_existing_targets_foreign_directories_and_unsafe_ancestors(tmp_path):
    source, _, pins = captured(tmp_path)
    old = tmp_path/'existing'
    old.mkdir()
    marker = old/'contents'
    marker.write_bytes(b'protected')
    protected = tmp_path/'protected'
    protected.mkdir()
    (protected/'nyx-local.json').touch()
    for dest in (source,old,source/'inside',Path('relative'),tmp_path/'..'/'invalid',
                 tmp_path/'.git',protected/'backup'):
        with pytest.raises((ValueError,OSError)):
            recovery.backup(source,dest,expected=pins)
    assert marker.read_bytes()==b'protected'
    archive = tmp_path/'archive'
    digest = recovery.backup(source,archive,expected=pins)['sha256']
    for dest in (source,archive,archive/'inside',old):
        with pytest.raises((ValueError,OSError)):
            recovery.restore(archive,dest,expected=pins,sha256=digest)
    assert marker.read_bytes()==b'protected' and intake.verify(source,expected=pins)['pinned']


@pytest.mark.parametrize('operation',['backup','restore'])
@pytest.mark.parametrize('phase',['before','after'])
def test_process_interruption_and_fresh_retry(tmp_path,operation,phase):
    source, _, pins = captured(tmp_path)
    destination = tmp_path/'attempt'
    options = dict(expected=pins)
    if operation=='restore':
        archive = tmp_path/'archive'
        options['sha256'] = recovery.backup(source,archive,expected=pins)['sha256']
        source = archive
    code = """
import os,sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from scripts import intake_recovery as r
publish=r._publish
def stop(*args):
    if sys.argv[2]=='after':
        publish(*args)
    os._exit(87)
r._publish=stop
getattr(r,sys.argv[3])(Path(sys.argv[4]), Path(sys.argv[5]), **json.loads(sys.argv[6]))
"""
    command = [sys.executable,'-IBS','-c',code,str(Path(recovery.__file__).parents[1]),phase,
               operation,str(source),str(destination),json.dumps(options)]
    assert subprocess.run(command).returncode==87
    assert (destination/intake.DB).exists()==(phase=='after')
    with pytest.raises((ValueError,OSError)):
        getattr(recovery,operation)(source,destination,**options)
    if phase=='after':
        if operation=='restore':
            assert intake.verify(destination,expected=pins)['pinned']
        else:
            recovery.inspect(destination,expected=pins,sha256=intake.memory.checksum(destination/intake.DB))
    assert getattr(recovery,operation)(source,tmp_path/'new',**options)['receipts']==pins


def test_cli_recovery_cannot_take_pins_from_archive(tmp_path):
    source, _, pins = captured(tmp_path)
    archive, target = tmp_path/'archive',tmp_path/'target'
    cli = [sys.executable,'-IBS',str(Path(recovery.__file__))]
    args = [arg for k,v in pins.items() for arg in ('--expected',k+'='+v)]
    ticket = json.loads(subprocess.check_output([*cli,'backup',source,archive,*args]))
    cmd = [*cli,'restore',archive,target,'--sha256',ticket['sha256']]
    for malformed in [[],args[:2],args+args[:2],['--expected','objects=wrong']]:
        proc = subprocess.run(cmd+malformed,capture_output=True)
        assert proc.returncode and json.loads(proc.stdout)=={'status':'unavailable'}
        assert not proc.stderr and not target.exists()
    assert json.loads(subprocess.check_output(cmd+args))['receipts']==pins


@pytest.mark.parametrize('attempt',['inspect','restore'])
def test_reject_wal_backup_without_creating_sidecars(tmp_path,attempt):
    source, _, pins = captured(tmp_path)
    archive = tmp_path/'artifact'
    recovery.backup(source,archive,expected=pins)
    with closing(sqlite3.connect(archive/intake.DB)) as db:
        assert db.execute('PRAGMA journal_mode=WAL').fetchone()==('wal',)
    contents = {p.name:p.read_bytes() for p in archive.iterdir()}
    assert contents.keys()=={'ARCHIVE',intake.DB}
    assert contents[intake.DB][18:20]==b'\x02\x02'
    digest = sha256(contents[intake.DB]).hexdigest()
    with pytest.raises(ValueError):
        if attempt=='inspect':
            recovery.inspect(archive,expected=pins,sha256=digest)
        else:
            recovery.restore(archive,tmp_path/'recovered',expected=pins,sha256=digest)
    assert not (tmp_path/'recovered').exists()
    assert {p.name:p.read_bytes() for p in archive.iterdir()}==contents


@pytest.mark.parametrize('operation',['backup','restore'])
def test_interrupted_destinations_cannot_be_reingested_or_nested(tmp_path,monkeypatch,operation):
    source, _, pins = captured(tmp_path)
    dest = tmp_path/'unfinished'
    args = dict(expected=pins)
    selected = source
    if operation=='restore':
        selected = tmp_path/'archive'
        args['sha256'] = recovery.backup(source,selected,expected=pins)['sha256']
    def stop(*args):
        raise InterruptedError
    with monkeypatch.context() as patch:
        patch.setattr(recovery,'_publish',stop)
        with pytest.raises(InterruptedError):
            getattr(recovery,operation)(selected,dest,**args)
    for item in [dest,dest/recovery.PENDING]:
        with pytest.raises(ValueError):
            intake.scan(source,'unfinished',item)
    with pytest.raises(ValueError):
        recovery.backup(source,dest/'inside',expected=pins)
    assert intake.verify(source,expected=pins)['pinned']


def test_inspect_rejects_ambiguous_cli_fingerprint(tmp_path):
    source, _, pins = captured(tmp_path)
    archive = tmp_path/'archive'
    digest = recovery.backup(source,archive,expected=pins)['sha256']
    cmd = [sys.executable,'-IBS',str(Path(recovery.__file__)),'inspect',archive,
           '--sha256','0'*64,'--sha256',digest,
           *[arg for k,v in pins.items() for arg in ('--expected',k+'='+v)]]
    proc = subprocess.run(cmd,capture_output=True)
    assert proc.returncode and json.loads(proc.stdout)=={'status':'unavailable'}


def test_rehashed_archive_cannot_hide_trailing_damage(tmp_path):
    source, _, pins = captured(tmp_path)
    archive = tmp_path/'archive'
    recovery.backup(source,archive,expected=pins)
    with (archive/intake.DB).open('ab') as out:
        out.write(b'not a page')
    with pytest.raises(ValueError):
        recovery.inspect(archive,expected=pins,sha256=intake.memory.checksum(archive/intake.DB))
