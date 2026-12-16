"""Pinned observations for the fixed offline checks. Use fresh, private directories."""
from hashlib import sha256
import os
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
from scripts import offline_checks as checks, local_package
from scripts.offline_checks import intake, intake_recovery, memory, require


NAME = 'offline.jsonl'
FORMAT = 'nyx-offline-checks/1'
LINE = 4096
EXTRA = ('intake intake_views intake_documents intake_recovery intake_review intake_context '
         'intake_compare operation_memory local_package offline_checks offline_history').split()
FILES = sorted([*local_package.FILES, 'tests/intake_collection.json',
                *(f'scripts/{name}.py' for name in EXTRA)])
COSTS = ('wall_ns','cpu_ns','peak_traced_bytes','storage_bytes','context_bytes','recovery_ns')


def _fingerprint(names):
    return sha256(memory.encode({name:memory.checksum(ROOT/name) for name in names}).encode()).hexdigest()


def _build():
    return _fingerprint(FILES)


def _workload():
    return _fingerprint(name for name in FILES if name.endswith('.json') or name in (
        'scripts/offline_checks.py','scripts/intake_compare.py','scripts/offline_history.py',
        'scripts/agent_demo.py'))


def _runtime():
    fields = [sys.implementation.name,sys.hexversion,sys.platform,sys.maxsize,sqlite3.sqlite_version]
    return sha256(memory.encode(fields).encode()).hexdigest()


def _pin(value):
    require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value))


def _line(item):
    data = memory.encode(item).encode()
    require(0<len(data)<=LINE)
    return data+b'\n'


def _header(parent=None,retained=0,discarded_bytes=0):
    return dict(format=FORMAT,build=_build(),runtime=_runtime(),workload=_workload(),
                parent=parent,retained=retained,discarded_bytes=discarded_bytes)


def _summary(header,items,digest):
    failed = [item['case'] for item in items if item['status']=='failed']
    return dict(status='failed' if failed else 'passed',failed=failed,sha256=digest,**header)


def _location(directory):
    require(directory.name.casefold() not in (*intake.MARKERS,NAME))
    intake._parents(directory)
    for parent in directory.parents:
        try:
            (parent/NAME).lstat()
        except FileNotFoundError:
            continue
        raise ValueError('nested history')


def _load(directory, expected, *, complete):
    _pin(expected)
    _location(directory)
    intake_recovery._entries(directory,{NAME})
    count = len(checks.CASES)
    data = intake._read(directory/NAME,(count+2)*(LINE+1))
    # Only the last fragment can be outside a complete, independently
    # pinned prefix. Never advance over a complete but unacknowledged line.
    prefix, newline, torn = data.rpartition(b'\n')
    require(newline and len(torn)<=LINE and not (complete and torn))
    require(sha256(prefix+newline).hexdigest()==expected)
    lines = prefix.split(b'\n')
    require(len(lines)==count+2 if complete else 1<=len(lines)<=count+1)
    rows = []
    for line in lines:
        require(0<len(line)<=LINE)
        item = memory.parse(line.decode('ascii'))
        require(_line(item)==line+b'\n')
        rows.append(item)
    head = rows.pop(0)
    require(head.keys()=={'format','build','runtime','workload','parent','retained','discarded_bytes'})
    require(head['format']==FORMAT)
    for key in ('build','runtime','workload'):
        _pin(head[key])
    require(type(head['retained']) is int and 0<=head['retained']<=count)
    require(type(head['discarded_bytes']) is int and 0<=head['discarded_bytes']<=LINE)
    if head['parent'] is None:
        require(head['retained']==head['discarded_bytes']==0)
    else:
        _pin(head['parent'])
    if complete:
        seal = rows.pop()
        require(seal==dict(sha256=sha256(b'\n'.join(lines[:-1])+b'\n').hexdigest()))
    require(head['retained']<=len(rows))
    for case,row in zip(checks.CASES,rows):
        checks.validate(row,case)
    return head, rows, len(torn)


def verify(directory, expected):
    head, items, _ = _load(directory,expected,complete=True)
    return _summary(head,items,expected)


def _write(directory, head, saved, checkpoint):
    _location(directory)
    directory.mkdir(mode=0o700)
    digest = sha256()
    with (directory/NAME).open('xb') as stream:
        def append(row):
            data = _line(row)
            require(stream.write(data)==len(data))
            digest.update(data)

        def sync(count):
            stream.flush()
            os.fsync(stream.fileno())
            if checkpoint is not None:
                checkpoint(dict(status='checkpoint',count=count,sha256=digest.hexdigest()))

        append(head)
        for old in saved:
            append(old)
        sync(len(saved))
        for i,case in enumerate(checks.CASES[len(saved):],len(saved)+1):
            append(checks.validate(checks.run_case(case),case))
            sync(i)
        require(head==_header(head['parent'],head['retained'],head['discarded_bytes']))
        append(dict(sha256=digest.hexdigest()))
        stream.flush()
        os.fsync(stream.fileno())
    return verify(directory,digest.hexdigest())


def run(directory, *, checkpoint=None):
    return _write(directory,_header(),[],checkpoint)


def recover(source, expected, destination, *, checkpoint=None):
    previous, saved, torn = _load(source,expected,complete=False)
    head = _header(expected,len(saved),torn)
    require(all(previous[k]==head[k] for k in ('build','runtime','workload')))
    return _write(destination,head,saved,checkpoint)


def compare(before, old_pin, after, new_pin, percent):
    require(type(percent) is int and 1<=percent<=1000)
    base, old, _ = _load(before,old_pin,complete=True)
    current, new, _ = _load(after,new_pin,complete=True)
    require(base['runtime']==current['runtime'] and base['workload']==current['workload'])
    failures, repeat, recovered, deltas = [], [], [], {}
    for previous, latest in zip(old,new,strict=True):
        case = latest['case']
        if latest['status']=='failed':
            action = 'inspect-isolation' if case=='isolation' else (
                'inspect-adapter' if case.startswith('mock-') else 'inspect-evidence')
            failures.append(dict(case=case,action=action,reason=latest['reason']))
        elif previous['status']=='failed':
            recovered.append(case)
        else:
            deltas[case] = {k:latest[k]-previous[k] for k in COSTS}
            higher = [k for k in COSTS if 100*deltas[case][k]>percent*previous[k]]
            if higher:
                repeat.append(dict(case=case,action='repeat',metrics=higher))
    order = ('inspect-isolation','inspect-evidence','inspect-adapter')
    failures.sort(key=lambda item:order.index(item['action']))
    return dict(status='failed' if failures else 'review' if repeat else 'passed',
                before=old_pin,after=new_pin,percent=percent,build_changed=base['build']!=current['build'],
                deltas=deltas,recovered=recovered,recommendations=failures+repeat)


def main():
    parser = checks.Parser(description=__doc__,allow_abbrev=False,
        usage='%(prog)s run NEW | verify DIR SHA | recover DIR PREFIX_SHA NEW | '
              'compare OLD OLD_SHA NEW NEW_SHA PERCENT')
    parser.add_argument('action',choices=['run','verify','recover','compare'])
    parser.add_argument('arguments',nargs='*')
    command = parser.parse_args()
    args = command.arguments
    try:
        if command.action=='run':
            folder, = args
            result = run(Path(folder),checkpoint=memory.emit)
        elif command.action=='verify':
            folder, expected = args
            result = verify(Path(folder),expected)
        elif command.action=='recover':
            source, expected, folder = args
            result = recover(Path(source),expected,Path(folder),checkpoint=memory.emit)
        else:
            before, old, after, new, percent = args
            require(re.fullmatch('[1-9][0-9]{0,3}',percent))
            result = compare(Path(before),old,Path(after),new,int(percent))
    except (ValueError,OSError,TypeError,RuntimeError,ArithmeticError):
        memory.emit(dict(status='unavailable'))
        return 2
    memory.emit(result)
    return int(result['status']!='passed')


if __name__=='__main__':
    sys.exit(main())
