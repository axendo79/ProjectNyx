"""Synthetic stat views exercise Windows handle and path checks on every host."""
from types import SimpleNamespace
import os
import stat

import pytest

from scripts import intake


def _record(info, **changes):
    values = {name:getattr(info,name) for name in (
        'st_mode','st_dev','st_ino','st_nlink','st_size','st_mtime_ns','st_ctime_ns')}
    return SimpleNamespace(**(values|changes))


@pytest.mark.parametrize('change', [
    {}, {'st_size':54}, {'st_dev':83}, {'st_ino':51}, {'st_mtime_ns':57},
    {'st_mode':stat.S_IFDIR},{'st_nlink':2},{'st_file_attributes':stat.FILE_ATTRIBUTE_REPARSE_POINT},
])
def test_cross_view_uses_identity_links_size_and_modification_time(change):
    before = SimpleNamespace(st_mode=stat.S_IFREG,st_dev=5,st_ino=44,st_size=4,
                             st_nlink=1,st_mtime_ns=99,st_ctime_ns=100)
    opened = _record(before,st_ctime_ns=71,**change)
    if change:
        with pytest.raises(ValueError):
            intake._match_open(before,opened,windows=True)
    else:
        intake._match_open(before,opened,windows=True)
    with pytest.raises(ValueError):
        intake._match_open(before,opened,windows=False)


def test_same_api_stamps_remain_exact_for_the_entire_read(tmp_path,monkeypatch):
    file = tmp_path/'reading.md'
    file.write_bytes(b'exact')
    fstat = os.fstat
    calls = []
    def handle(fd):
        info = fstat(fd)
        calls.append(fd)
        return _record(info,st_ctime_ns=info.st_ctime_ns+1000)
    with monkeypatch.context() as patch:
        patch.setattr(intake,'WINDOWS',True,raising=False)
        patch.setattr(intake.os,'fstat',handle)
        assert intake._read(file,100)==b'exact'
        assert len(calls)>=2


@pytest.mark.parametrize('attribute',['st_ctime_ns','st_mtime_ns','st_dev','st_ino','st_size','st_nlink'])
def test_handle_change_during_read_refuses(tmp_path,monkeypatch,attribute):
    file = tmp_path/'reading.md'
    file.write_bytes(b'exact')
    fstat = os.fstat
    first = True
    def handle(fd):
        nonlocal first
        info = fstat(fd)
        if first:
            first = False
            return info
        return _record(info,**{attribute:getattr(info,attribute)+1})
    with monkeypatch.context() as patch:
        patch.setattr(intake,'WINDOWS',True,raising=False)
        patch.setattr(intake.os,'fstat',handle)
        with pytest.raises(ValueError):
            intake._read(file,100)
