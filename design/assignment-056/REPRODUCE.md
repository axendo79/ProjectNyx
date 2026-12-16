# Repeat the early cutoff comparison

Set BEFORE to the absolute path of the parent checkout and AFTER to
the implementation checkout identified in [the record](README.md).
Use CPython 3.14.2 with SQLite. Save the following script as measure.py
in a scratch directory and run the command below with no external data.

    python -IBS measure.py "$BEFORE" "$AFTER" > observations.jsonl

Each pair alternates order. Times are wall and process CPU nanoseconds.
Verify that all eight rows per size share the same reply and snapshot
digests before taking medians by size and arm. The first trial during
development used an unsuitable synthetic clock and failed its cutoff
assertion. Only corrected runs appear in the observations.

```python
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from tempfile import TemporaryDirectory
import gc,json,subprocess,sys,tracemalloc
from unittest.mock import patch

EARLY,LATE = '2026-11-02T00:00:00+00:00','2026-11-03T00:00:00+00:00'
if len(sys.argv)==3:
    old,new = (Path(p).resolve() for p in sys.argv[1:])
    with TemporaryDirectory() as directory:
        base=Path(directory)
        for n in (8,64,128):
            store=base/str(n)
            def call(root, action):
                output = subprocess.check_output([sys.executable,'-IBS',str(Path(__file__).resolve()),
                                                  str(root),action,str(store),str(n)])
                return json.loads(output)
            source=call(old,'create')
            for j in range(4):
                versions=[('before',old),('after',new)]
                for label,root in (versions if j%2==0 else reversed(versions)):
                    observed=call(root,'read')
                    assert observed.pop('source')==source
                    print(json.dumps(dict(arm=label,n=n,pair=j+1,**observed),sort_keys=True),flush=True)
    sys.exit(0)

root,action,store,n=sys.argv[1:]
store,n=Path(store),int(n)
sys.path[:0]=[root,root+'/src']
from scripts import agent_memory as m
from nyx import writer
owner=m.identity('example','4')
query=dict(mode='prefix',text='Unit',property_id='reading',scope='live',max_bytes=4096,max_items=8)
if action=='create':
    m.administer(store,owner,'init')
    with closing(m.Service(store,owner,'input',writable=True)) as service, patch.object(writer,'clock_now') as clock:
        for k in range(n):
            eid='label'+str(k)
            data=dict(mention_id=eid,subject_id=eid,text='Unit '+str(k),link_state='constitutive')
            clock.return_value=EARLY if k<3 else LATE
            reply=service.handle(m.encode(dict(op='submit',event_type='entity_mention_recorded',
                    event_id=eid,entity_refs=[eid],reference='fixture/'+eid,occurred_at=EARLY,
                    payload=' '+json.dumps(data)+' ')))
            assert not reply['retry']
    print(json.dumps(m.checksum(store/m.DB)))
    sys.exit(0)

def timed(call):
    gc.collect()
    start,cpu=perf_counter_ns(),process_time_ns()
    result=call()
    return result,[perf_counter_ns()-start,process_time_ns()-cpu]

with closing(m.Service(store,owner,'next')) as service:
    answer,first=timed(lambda:service.read('recall',as_of=EARLY,**query))
    assert answer['position']==3 and answer['tip']==n and answer['source']=='replay'
    with m.checked(store/m.DB,owner) as (db,report,sources):
        build=lambda:m.View(db,report,sources,'4',as_of=EARLY)
        view,replay=timed(build)
        gc.collect()
        tracemalloc.start()
        other=build()
        peak=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert other.snapshot.complete()==view.snapshot.complete()
        summary=sha256(m.encode(view.snapshot.complete()).encode()).hexdigest()
print(json.dumps(dict(first=first,replay=replay,peak=peak,source=m.checksum(store/m.DB),
                      reply=sha256(m.encode(answer).encode()).hexdigest(),snapshot=summary)))
```
