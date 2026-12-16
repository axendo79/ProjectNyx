# Repeat the allocation and lifetime comparison

Save the Python block in a trusted scratch directory outside the checkout
as `measure.py`. Run `python -IBS /absolute/path/to/measure.py` from
each trusted source checkout with CPython 3.14.2. Redirect each output
to a distinct fresh file. Use only the disposable generated data.
No live service, model or network is required.

Pair rows by case, mode and profile. Require identical digests. The
[recorded pairs](allocations.jsonl) factor the common fields out.
For `trace`, each stage contains current and peak traced bytes. For
`census`, it contains build closure count and captured leaf slots.
`after` inside an individual observation denotes the final explicit
collection. The garbage inventory enables debug retention only in an
isolated one-read worker and cannot measure ordinary residency.
The example only changes collection controls in its own worker.

```python
"""Measure lifetime only, never patch verifier, writer clock is synthetic."""
import gc, hashlib, io, json, os, sqlite3, subprocess, sys, tracemalloc
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import FunctionType
from unittest.mock import patch

ROOT=Path.cwd()
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts import agent_memory as m, local_memory as l, local_check as c, verify_store as v
from nyx import writer
def load(home,version,size,fan):
    l.initialize(home,{'observer':version},'standard')
    path=l.store(home,'observer')
    svc=m.Service(path,m.identity('observer',version),'survey',writable=True)
    raws=[]
    try:
        with patch.object(writer,'clock_now',lambda:stamp):
            for n in range(size):
                sid='meter'+str(n//fan)
                stamp=(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(seconds=n)).isoformat()
                if n%fan==0:
                    kind='entity_mention_recorded'
                    payload=dict(mention_id='m'+sid,subject_id=sid,text='Signal '+sid,link_state='constitutive')
                else:
                    kind='observation_recorded'
                    payload=dict(claims=[dict(mention_id='m'+sid,subject_id=sid,property_id='height',belief_id='b'+sid,
                        claim_candidate_id='c'+str(n),value=str(n),verifiability='externally_checkable')])
                req=dict(event_id='e'+str(n),event_type=kind,occurred_at=stamp,
                         reference='lab/'+str(n),entity_refs=[sid],payload=payload)
                raws.append((m.encode(dict(agent='observer',session='survey',request=dict(op='submit',**req)))+'\n').encode())
                assert not svc.submit(req)['retry']
    finally: svc.close()
    return b''.join(raws)*2

def census(objects):
    slots=closures=0
    counts=Counter()
    funcs=Counter()
    for obj in objects:
        typ=type(obj)
        if typ is FunctionType:
            funcs[obj.__qualname__]+=1
            if obj.__qualname__=='_full_root.<locals>.build' and obj.__module__==v.__name__:
                cells={key:cell.cell_contents for key,cell in zip(obj.__code__.co_freevars,obj.__closure__)}
                assert cells['build'] is obj
                slots+=len(cells['leaves'])
                closures+=1
        if typ.__module__.startswith(('scripts.','nyx.','sqlite3')):
            counts[typ.__module__+'.'+typ.__qualname__]+=1
    return dict(closures=closures,leaves=slots,classes=dict(counts),functions=funcs.most_common(10))

def untracked_census():
    enabled=gc.isenabled()
    gc.disable()
    try:
        summary=census(gc.get_objects())
        return [summary['closures'],summary['leaves']]
    finally:
        if enabled: gc.enable()

def trial(mode,profile,run):
    gc.collect()
    gc.enable() if mode=='normal' else gc.disable()
    start_gc=[g['collections'] for g in gc.get_stats()]
    if profile=='garbage':gc.set_debug(gc.DEBUG_SAVEALL)
    if profile=='trace':tracemalloc.start()
    digs=set()
    stages=[]
    for _ in range(1 if profile=='garbage' else 3):
        result=run()
        digs.add(hashlib.sha256(m.encode(result).encode()).hexdigest())
        del result
        if profile=='trace':stages.append(tracemalloc.get_traced_memory())
        else:stages.append(untracked_census())
    assert len(digs)==1
    end_gc=[g['collections'] for g in gc.get_stats()]
    explicit=gc.collect()
    report=dict(mode=mode,profile=profile,digest=digs.pop(),automatic=[b-a for a,b in zip(start_gc,end_gc)],
                stages=stages,collected=explicit)
    if profile=='trace':
        report['after']=tracemalloc.get_traced_memory()
        tracemalloc.stop()
    elif profile=='garbage':
        report['summary']=census(gc.garbage)
        report['garbage_kinds']=Counter(type(o).__name__ for o in gc.garbage).most_common(10)
    else:
        report['after']=untracked_census()
    print(json.dumps(report,sort_keys=True),flush=True)

def worker(mode,profile,home):
    if home in ('success','collision'):
        fixture={f'k{i:03}':{'x':i} for i in range(512)}
        def run():
            if home=='success':return v._full_root(fixture)
            try:v._full_root(fixture,route=lambda _:1)
            except ValueError as exc:
                assert str(exc)=='distinct Merkle keys have a routing hash collision'
                return str(exc)
            raise AssertionError('missing failure')
    else:
        home=Path(home)
        token=l.keyfile(home/'keys/write-observer.key')
        data=sys.stdin.buffer.read()
        def run():
            answer=c.compare_requests(home,token,io.BytesIO(data),max_bytes=len(data))
            assert answer['status']=='ok' and answer['tip']==answer['matched']==answer['published']
            assert answer['requests']==2*answer['matched']
            return answer
    trial(mode,profile,run)

def exercise(desc,home,data=b''):
    digests=set()
    for mode in ('normal','disabled'):
        for profile in ['census','trace']+(['garbage'] if mode=='disabled' else []):
            reply=subprocess.check_output([sys.executable,'-IBS',__file__,mode,profile,home],input=data)
            report=json.loads(reply)
            digests.add(report['digest'])
            print(json.dumps(dict(case=desc,**report)),flush=True)
    assert len(digests)==1
if __name__=='__main__':
    if len(sys.argv)>1:worker(*sys.argv[1:])
    else:
        for key in ('success','collision'):exercise(key,key)
        for version,size,fan in [('3',64,2),('4',64,64),('3',128,128),('4',128,2)]:
            with TemporaryDirectory() as tmp:
                home=Path(tmp)/'home'
                data=load(home,version,size,fan)
                store=l.store(home,'observer')/m.DB
                original=m.checksum(store)
                exercise(f'p{version}-{size}-span{fan}',home,data)
                assert original==m.checksum(store)
```
