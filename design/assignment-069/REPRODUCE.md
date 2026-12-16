# Reproduce trace and dispatch measurements

Use the parent and implementation linked from the [study](README.md).
Recorded [parent](068.jsonl) and [revised](069.jsonl) samples preserve
all 92 pairs. Each row has a series label and the corresponding
sample object. Use a fresh disposable directory D outside both
checkouts for the following blocks. The fixed labels and repeated
characters are local synthetic fixtures. The probe runs in-process
without a listening socket or model. It never reads an existing store.

Run from each trusted checkout with CPython 3.14.2. Use assertions.
The first command emits twelve dispatched responses and the second
emits eight direct traces. Each command creates a new store.

    python -IBS "$D/generator.py" > "$D/dispatch.jsonl"
    python -IBS "$D/direct.py" > "$D/direct.jsonl"

For the second direct memory series, replace the single line
`gc.disable()` with `assert gc.isenabled()` in the disposable copy.
The collector census and traced calls are separate from uninstrumented
timing. Direct samples contain elapsed and process CPU nanoseconds.
Dispatch samples add CPU through the end of dispatch as the third
field. Compare byte lengths and digests, relation checks and counts
before timing. Requests at the envelope boundary must have exactly
the recorded lengths. Keep platform and interpreter versions with
any repeat. The [regressions](../../tests/test_trace_reads.py) exercise
interruption and savepoint handling. The full independent injection
scripts and historical attempts remain in the Cloud ledger.

## generator.py

```python
"""Synthetic mixed recall, trace and sessions profiles. No network or store path input."""
from contextlib import closing, ExitStack
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import process_time_ns, perf_counter_ns
from unittest.mock import patch
from collections import Counter
from statistics import median
import sys, json, gc
sys.path[:0] = [str(Path.cwd()),str(Path.cwd()/'src')]
from scripts import agent_memory as m, local_memory as local, local_transport as wire
from nyx import storage, discovery_index

ROOT=Path(__file__).resolve().parent
AT='2026-11-03T00:00:00+00:00'
NAME='observer'
READER='a'*64
def frame(request,session='ss'):
    raw=m.encode(dict(agent=NAME,session=session,request=request)).encode()
    assert len(raw)<=wire.INPUT
    return raw
def create(home,version,shape,extra):
    home.mkdir()
    root=local.store(home,NAME)
    owner=m.identity(NAME,version)
    m.administer(root,owner,'init')
    config=dict(format=local.FORMAT,profile='standard',operator=local.digest('c'*64),
                agents={NAME:dict(read=local.digest(READER),write=local.digest('b'*64),projector_version=version)})
    count=6 if shape=='sessions' else 32
    q,r=divmod(extra,count*6)
    # Apply the remainder to one event ID or claim value so the exact proposal fits.
    def padding(i):return 'é'*q+('x'*r if i==0 else '')
    def add(db,event,kind,subject,body,i):
        session='s'+str(i%3)
        fields=dict(event_id=event,event_type=kind,entity_refs=[subject],occurred_at=AT,payload=body,
                    reference='sample/'+str(i))
        frame(dict(op='submit',**fields),session)
        req=m.prepare(owner,session,**fields)
        storage.append_submission(db,req,version)
        assert storage.materialize_pending(db,AT,version)==1
    with closing(storage.init_db(root/m.DB,indexed_projectors={version},clock=lambda:AT)) as db:
        discovery_index.reconcile(db,as_of=AT)
        for i in range(6 if shape=='sessions' else 1):
            sid=f'u{i}'
            eid=f'label{i}'+(padding(i) if shape=='sessions' else '')
            add(db,eid,'entity_mention_recorded',sid,dict(subject_id=sid,mention_id=sid,
                text='Sample '+sid,link_state='constitutive'),i)
        if shape!='sessions':
            for i in range(count):
                claim=dict(subject_id='u0',mention_id='u0',property_id='measurement',belief_id='b',
                    claim_candidate_id=f'c{i:02d}',value='v'+padding(i),verifiability='externally_checkable')
                add(db,f'e{i}','observation_recorded','u0',dict(claims=[claim]),i)
    return local.Supervisor(home,config),root/m.DB
def request(mode):
    if mode=='sessions':
        return dict(op='sessions')
    if mode=='trace':
        return dict(op='trace',dependencies={f'c{i:02d}':([f'c{i-1:02d}'] if i else []) for i in range(32)},
                    signals={'c00':'withdrawn'},include_sources=True)
    queries=[]
    for i in range(12):
        queries.append(dict(text='Sample u0' if i%3==0 else 'Sample',mode='exact' if i%3==0 else 'prefix',
                    property_id='absent' if i%4==0 else 'measurement',scope='history' if i%2 else 'live',
                    max_bytes=2729 if i<11 else 2749,max_items=8))
    assert sum(q['max_bytes'] for q in queries)==32768
    return dict(op='batch',queries=queries)
def describe(app,raw):
    statements=[]
    counts=Counter()
    observed={}
    with ExitStack() as stack:
        def wrap(obj,key,label):
            previous=getattr(obj,key)
            def track(*args,**kwargs):
                counts[label]+=1
                before=process_time_ns()
                out=previous(*args,**kwargs)
                observed[label]=observed.get(label,0)+process_time_ns()-before
                if label=='audit':
                    db=args[0]
                    assert not db.total_changes and db.in_transaction
                    db.set_trace_callback(statements.append)
                return out
            stack.enter_context(patch.object(obj,key,track))
        wrap(m.verify_store,'verify_connection','audit')
        wrap(storage,'_read_snapshot','snapshot')
        wrap(storage,'_candidate_details','candidate')
        wrap(storage,'read_claim_candidate_details','public_detail')
        wrap(m.View,'trace','trace')
        wrap(m.View,'batch','batch')
        wrap(m.View,'lookup','lookup')
        wrap(m.View,'recall','recall')
        answer=app.dispatch(READER,raw)
        assert counts['audit']==1 and answer['status']=='ok',answer.get('status')
    nodes=[s for s in statements if 'SELECT content FROM committed_nodes WHERE' in s]
    observed.pop('lookup',None)
    return answer,dict(calls=counts,cpu_ns=observed,sql=len(statements),node_reads=len(nodes),distinct_nodes=len(set(nodes)),
        roots=sum('FROM committed_roots WHERE' in s for s in statements),
        relation_checks=sum('FROM candidate_relations WHERE' in s for s in statements))
def observe(app,raw,exact):
    reply,values=describe(app,raw)
    proposed=wire.encode(reply)
    if exact:assert len(proposed)==wire.OUTPUT,(len(proposed),exact)
    code,body=wire.response(reply)
    assert code==200 and proposed==body
    assert app.dispatch('d'*64,raw)==local.failure('denied')
    assert app.dispatch(READER,frame(dict(op='submit')))==local.failure('denied')
    if 'evidence' in reply:assert len(reply['evidence'])==len(reply['sources'])==len(reply['review_paths'])==32
    if 'sessions' in reply:assert sum(map(len,reply['sessions'].values()))==6
    if 'items' in reply:assert len(reply['items'])==12
    def check(obj):
        code2,response=wire.response(obj)
        assert (code2,response)==(code,body)
    samples=[]
    for i in range(3):
        gc.collect()
        wall,cpu=perf_counter_ns(),process_time_ns()
        result=app.dispatch(READER,raw)
        post=process_time_ns()
        check(result)
        samples.append([perf_counter_ns()-wall,process_time_ns()-cpu,post-cpu])
    wire_samples=[]
    for i in range(9):
        t=process_time_ns()
        check(reply)
        wire_samples.append(process_time_ns()-t)
    return dict(input=len(raw),output=len(body),digest=sha256(body).hexdigest(),samples=samples,wire_samples=wire_samples,
                **values)
def run(base):
    for version in ('3','4'):
        for shape in ('trace','sessions'):
            app,db=create(base/f'{version}-{shape}',version,shape,0)
            before=m.checksum(db)
            with app.serving():
                q=request(shape)
                small=app.dispatch(READER,frame(q))
                assert small['status']=='ok'
                extra=wire.OUTPUT-len(wire.encode(small))
                if shape=='trace':
                    for mode in ('trace','batch'):
                        req=request(mode)
                        for replay in (False,True):
                            args=dict(req,as_of=AT) if replay else req
                            values=observe(app,frame(args),False)
                            print(json.dumps(dict(version=version,op=mode,large=False,historical=replay,**values)),flush=True)
            assert m.checksum(db)==before
            app,db=create(base/f'{version}-{shape}-padded',version,shape,extra)
            before=m.checksum(db)
            with app.serving():
                values=observe(app,frame(q),True)
                for k in (-1,1):
                    reply=app.dispatch(READER,frame(q,'s'*(2+k)))
                    proposed=wire.encode(reply)
                    assert len(proposed)==wire.OUTPUT+k
                    code,body=wire.response(reply)
                    if k==1:
                        assert code==413 and body==wire.encode(dict(status='limit',complete=False,retain_requests=True))
                    else:assert code==200 and body==proposed
                print(json.dumps(dict(version=version,op=shape,large=True,historical=False,extra=extra,**values)),flush=True)
            assert m.checksum(db)==before

if __name__ == "__main__":
    with TemporaryDirectory(dir=ROOT) as tmp:
        run(Path(tmp))
```

## direct.py

```python
import sys,gc,tracemalloc,hashlib,json
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median
from time import perf_counter_ns,process_time_ns
root=Path(__file__).parent
sys.path.insert(0,str(root))
from generator import request,create,m,NAME
def census():
    return sum(type(x).__name__=='function' and x.__qualname__=='_read_snapshot_for.<locals>.load' for x in gc.get_objects())
def run(db,owner,kind,query):
    from collections import Counter
    with m.checked(db,owner) as (conn,report,sources):
        def invoke():
            view=m.View(conn,report,sources,owner['projector_version'])
            return view.trace(**query)
        statements=[]
        conn.set_trace_callback(statements.append)
        first=invoke()
        conn.set_trace_callback(None)
        assert conn.in_transaction and not conn.total_changes
        if kind=='empty':assert first['complete'] and not first['evidence']
        if kind=='present':assert first['complete'] and len(first['evidence'])==32
        if kind=='missing':assert not first['complete'] and len(first['missing'])==64
        if kind=='singleton':assert first['complete'] and len(first['evidence'])==1
        samples=[]
        for i in range(5):
            gc.collect()
            ts,tc=perf_counter_ns(),process_time_ns()
            out=invoke()
            samples.append([perf_counter_ns()-ts,process_time_ns()-tc])
            assert out==first
        gc.collect()
        prior=census()
        gc.disable()
        try:
            tracemalloc.start()
            answer=invoke()
            current,peak=tracemalloc.get_traced_memory()
            tracemalloc.stop()
            assert answer==first
            transient=census()-prior
        finally:gc.enable()
        gc.collect()
        assert census()==prior and conn.in_transaction and not conn.total_changes
        nodes=[s for s in statements if 'SELECT content FROM committed_nodes WHERE' in s]
        print(json.dumps(dict(v=owner['projector_version'],kind=kind,samples=samples,peak=peak,current=current,
            retained_loaders=transient,sql=len(statements),node_reads=len(nodes),distinct_nodes=len(set(nodes)),
            roots=sum('FROM committed_roots WHERE' in s for s in statements),
            relations=sum('FROM candidate_relations WHERE' in s for s in statements),
            digest=hashlib.sha256(m.encode(first).encode()).hexdigest())),flush=True)
with TemporaryDirectory(dir=root) as tmp:
    for v in ('3','4'):
        app,db=create(Path(tmp)/v,v,'trace',0)
        before=m.checksum(db)
        q=request('trace')
        q.pop('op')
        for k,query in [('empty',dict(dependencies={})),('singleton',dict(dependencies={'c00':[]})),('present',q),
                     ('missing',dict(dependencies={f'm{i:02d}':[] for i in range(64)}))]:
            run(db,m.identity(NAME,v),k,query)
        assert m.checksum(db)==before
```
