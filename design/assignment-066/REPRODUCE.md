# Repeat the digest comparison

Use a clean LF checkout of the parent and implementation linked in
the [study](README.md). Supply absolute paths. Review the source
pins and common digest against the first row of [results](results.jsonl).
Use a disposable directory outside either checkout and put the two
blocks below in the named files in that directory. Run with stock
CPython 3.14.2 and assertions enabled. The probe creates synthetic
stores under that directory. No live inputs are used.

    python -IBS paired.py "$BEFORE" "$AFTER" > repeated.jsonl
    python -IBS report.py repeated.jsonl

Each elapsed pair contains wall and CPU nanoseconds. Compare signed
differences within pairs. Do not treat a different checkout, missing
samples, a digest mismatch or a failed assertion as a timing result.

## paired.py

```python
"""Repeat on two trusted validation trees. Execute with -IBS and two root paths."""
import gc, json, sqlite3, subprocess, sys
from collections import Counter
from contextlib import closing, ExitStack
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

SELF = Path(__file__).resolve()
EARLY, LATE = '2026-11-02T00:00:00+00:00', '2026-11-03T00:00:00+00:00'
CASES = [('mentions', 8), ('mentions', 128), ('distributed', 128)]
TARGET = 'src/nyx/merkle.py'

def digest(data):
    return sha256(data).hexdigest()

def files(root):
    paths = [root / 'schema.sql']
    for directory in ('src/nyx', 'scripts'):
        paths.extend(p for p in (root / directory).rglob('*') if p.suffix in ('.py', '.sql'))
    return {p.relative_to(root).as_posix(): digest(p.read_bytes()) for p in sorted(paths)}

def emit(**record):
    print(json.dumps(record, sort_keys=True), flush=True)

def predicates(roots, pins, values, meta):
    # Same-worker predicate replay uses both complete modules, never copied functions.
    from importlib.util import spec_from_file_location, module_from_spec
    sys.path.insert(0, str(roots['before'] / 'src'))
    functions = {}
    for arm, tree in roots.items():
        path = tree / TARGET
        assert digest(path.read_bytes()) == pins[arm]
        name = 'nyx._paired_' + arm
        spec = spec_from_file_location(name, path)
        module = module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        functions[arm] = module.valid_hash
    for pair in range(1, 7):
        order = ('before', 'after') if pair % 2 else ('after', 'before')
        for arm in order:
            query = functions[arm]
            gc.collect()
            wall, cpu = perf_counter_ns(), process_time_ns()
            results = list(map(query, values))
            elapsed = [perf_counter_ns() - wall, process_time_ns() - cpu]
            assert len(results) == len(values) and all(value is True for value in results)
            emit(step='predicate', **meta, arm=arm, pair=pair, calls=len(values), elapsed=elapsed)

def drive(old, new):
    roots = {'before': old.resolve(), 'after': new.resolve()}
    base, revised = (files(tree) for tree in roots.values())
    assert {p for p in base.keys() | revised.keys() if base.get(p) != revised.get(p)} == {TARGET}
    pins = {'before': base[TARGET], 'after': revised[TARGET]}
    common = {k: v for k, v in base.items() if k != TARGET}
    emit(step='pins', python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
         modules=pins, common=digest(json.dumps(common, sort_keys=True).encode()), files=len(common))

    def call(arm, action):
        output = subprocess.check_output([sys.executable, '-IBS', str(SELF), action, str(path),
                                          shape, str(n), pins[arm]], cwd=roots[arm])
        result = json.loads(output)
        assert result.pop('module') == pins[arm]
        return result

    with TemporaryDirectory(dir=SELF.parent) as tmp:
        for shape, n in CASES:
            path = Path(tmp) / f'{shape}-{n}'
            meta = dict(shape=shape, n=n)
            source = call('before', 'create')
            emit(step='input', **meta, **source)
            target = None
            # Fresh interpreter for each arm, six balanced first reads per arm.
            for pair in range(1, 7):
                order = ('before', 'after') if pair % 2 else ('after', 'before')
                for arm in order:
                    result = call(arm, 'time')
                    assert result['source'] == source['source']
                    if target is None:
                        target = result['reply']
                    assert result['reply'] == target
                    emit(step='time', **meta, arm=arm, pair=pair, **result)
            reference = None
            for arm in roots:
                observed = call(arm, 'count')
                values = observed.pop('inputs')
                assert observed['source'] == source['source'] and observed['reply'] == target
                assert observed['report'] == source['report']
                if reference is None:
                    reference = observed
                assert observed == reference
                emit(step='count', arm=arm, **meta, **observed)
            predicates(roots, pins, values, meta)
    assert files(old.resolve()) == base and files(new.resolve()) == revised

def create(path, shape, n):
    m.administer(path, owner, 'init')
    fan = 1 if shape == 'mentions' else 4
    stamp = EARLY
    with closing(storage.init_db(path / m.DB, indexed_projectors={'4'}, clock=lambda: stamp)) as db:
        discovery_index.reconcile(db, as_of=EARLY)
        for i in range(n):
            stamp = EARLY if i < 3 else LATE
            k = i // fan
            eid, sid = 'label'+str(i), 'label'+str(k)
            if i % fan == 0:
                typ = 'entity_mention_recorded'
                body = dict(mention_id=sid, subject_id=sid, text='Unit '+str(k), link_state='constitutive')
            else:
                typ = 'observation_recorded'
                body = dict(claims=[dict(mention_id=sid, subject_id=sid, property_id='reading',
                          belief_id='b'+sid, claim_candidate_id='c'+str(i), value=str(i),
                          verifiability='externally_checkable')])
            request = m.prepare(owner, 'input', event_type=typ, event_id=eid, entity_refs=[sid],
                                reference='fixture/'+eid, occurred_at=EARLY, payload=' '+json.dumps(body)+' ')
            storage.append_submission(db, request, '4')
            assert storage.materialize_pending(db, stamp, '4') == 1
    result = v.verify_discovery(path / m.DB, projector_version='4')
    result.pop('db')
    assert result['ok'] and result['event_count'] == n
    return dict(source=m.checksum(path / m.DB), size=(path / m.DB).stat().st_size,
                report=digest(m.encode(result).encode()), inventory=result['merkle_inventory'])

def read(path, n, mode):
    query = dict(mode='prefix', text='Unit', property_id='reading', scope='live', max_bytes=4096, max_items=8)
    metrics = {}
    calls, inputs, reports = Counter(), [], []

    def monitor(stack, obj, attr):
        original = getattr(obj, attr)
        def tracked(*a, **kw):
            calls[attr] += 1
            if attr == 'valid_hash':
                inputs.append(a[0])
            result = original(*a, **kw)
            if attr == 'verify_connection':
                audit = a[2].result()
                assert audit.pop('db') == m.DB and audit['ok']
                reports.append(digest(m.encode(audit).encode()))
            return result
        stack.enter_context(patch.object(obj, attr, tracked))

    with closing(m.Service(path, owner, 'next')) as service, ExitStack() as stack:
        if mode == 'count':
            for obj, attr in [(v, 'verify_connection'), (v, 'read_log'), (v, '_full_root'),
                              (v.Trees, '_valid_hash'), (v.Trees, 'root'), (merkle, 'valid_hash'),
                              (integrity, 'decode_recorded')]:
                monitor(stack, obj, attr)
        gc.collect()
        wall, cpu = perf_counter_ns(), process_time_ns()
        answer = service.read('recall', as_of=EARLY, **query)
        elapsed = [perf_counter_ns() - wall, process_time_ns() - cpu]
        assert (answer['position'], answer['tip'], answer['source']) == (3, n, 'replay')
        assert (answer['mentions'], answer['live']) == ((3, 0) if shape == 'mentions' else (1, 2))
    if mode == 'time':
        metrics['elapsed'] = elapsed
    else:
        assert len(reports) == 1 and calls['decode_recorded'] == n
        assert all(type(s) is str and len(s) == 64 for s in inputs)
        metrics.update(report=reports[0], calls=calls, distinct=len(set(inputs)),
                       sequence=digest(''.join(inputs).encode()))
    return dict(source=m.checksum(path / m.DB), reply=digest(m.encode(answer).encode()), **metrics), inputs

if len(sys.argv) == 3:
    drive(*map(Path, sys.argv[1:]))
else:
    action, raw, shape, size, pin = sys.argv[1:]
    root = Path.cwd()
    sys.path[:0] = [str(root), str(root / 'src')]
    from scripts import agent_memory as m, verify_store as v
    from nyx import storage, merkle, discovery_index, integrity
    assert Path(merkle.__file__).resolve() == root / TARGET
    assert digest((root / TARGET).read_bytes()) == pin
    owner = m.identity('example', '4')
    path, n = Path(raw), int(size)
    if action == 'create':
        record = create(path, shape, n)
    else:
        record, captured = read(path, n, action)
        if action == 'count':
            record['inputs'] = captured
    emit(module=pin, **record)
```

## report.py

```python
from pathlib import Path
import json,sys,statistics
samples = [json.loads(row) for row in Path(sys.argv[1]).read_text().splitlines()]
assert len(samples)==82
print(samples[0])
for shape,n in [('mentions',8),('mentions',128),('distributed',128)]:
    group=[r for r in samples if r.get('shape')==shape and r['n']==n]
    assert len(group)==27
    counts=[r for r in group if r['step']=='count']
    assert len(counts)==2
    assert all(counts[0][key]==counts[1][key] for key in counts[0] if key!='arm')
    assert len({r['source'] for r in group if 'source' in r})==1
    assert len({r['reply'] for r in group if 'reply' in r})==1
    assert len({r['report'] for r in group if 'report' in r})==1
    print(shape,n,'calls',counts[0]['calls'],'distinct',counts[0]['distinct'])
    for method in ('time','predicate'):
        pairs=[r for r in group if r['step']==method]
        for clock,idx in [('wall',0),('cpu',1)]:
            def arm(k):
                rows=sorted([r for r in pairs if r['arm']==k],key=lambda r:r['pair'])
                assert [r['pair'] for r in rows]==list(range(1,7))
                return [r['elapsed'][idx]/1e6 for r in rows]
            a,b=arm('before'),arm('after')
            diffs=[y-x for x,y in zip(a,b)]
            line=[statistics.median(a),statistics.median(b),statistics.median(diffs),min(diffs),max(diffs)]
            print(method,clock,'before after delta min max (ms)',*[round(x,4) for x in line],'after lower',sum(d<0 for d in diffs))
```
