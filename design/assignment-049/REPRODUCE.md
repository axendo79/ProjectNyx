# Reproduce the batch observations

Save this Python block outside the source checkout in trusted scratch
space. From the checkout root run `python -IBS /absolute/path/to/compare.py`
with CPython 3.14.2. Each JSON line reports one method on synthetic files.
All sources and stores are temporary. Compare like sizes and equal
outputs before interpreting timing. No model or network is used.

```python
import json,sys,time,tracemalloc
from collections import Counter,defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path[:0]=[str(Path.cwd()),str(Path.cwd()/'src')]
from scripts import intake, intake_context as client, intake_compare as comparison,intake_views

def invoke(mode,groups):
    result=[]
    for selection, requests, pins in groups:
        if mode=='batch':
            answers=client.batch(home,selection,requests,expected=pins)
        else:
            answers=[client.context(home,selection,expected=pins,**q) for q in requests]
        result.append(intake.wire.encode(answers))
    return result

def record(size,mode,groups):
    cpu=time.process_time_ns()
    start=time.perf_counter_ns()
    result=invoke(mode,groups)
    elapsed=time.perf_counter_ns()-start
    cpu=time.process_time_ns()-cpu
    tracemalloc.start()
    assert result==invoke(mode,groups)
    peak=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    counts=Counter()
    blob, decode = intake._blob, intake_views.extract
    def fetch(*args):
        counts['blobs']+=1
        return blob(*args)
    def fields(*args):
        counts['decodes']+=1
        return decode(*args)
    with patch.object(intake,'_blob',fetch),patch.object(intake_views,'extract',fields):
        assert result==invoke(mode,groups)
    print(json.dumps(dict(size=size,mode=mode,wall_ns=elapsed,cpu_ns=cpu,
                 peak_traced_bytes=peak,output_bytes=sum(map(len,result)),**counts)),flush=True)
    return result

for size in ('fixture',8,64,256,512):
    with TemporaryDirectory() as temp:
        tmp=Path(temp)
        if size=='fixture':
            sources,queries=comparison.inputs(comparison.plan())
            catalog=comparison.Catalog(tmp,sources)
            home=catalog.home
            by_scope=defaultdict(list)
            for q in queries:
                by_scope[tuple(sorted(q.pop('scope').items()))].append(q)
            groups=[(dict(scope),items,{n:catalog.pins[n,v] for n,v in scope}) for scope,items in by_scope.items()]
        else:
            source=tmp/'source'
            source.mkdir()
            home=tmp/'catalog'
            intake.initialize(home)
            for i in range(size):
                (source/f'{i:03}.md').write_bytes(
                    f'project: frame-{i%4}\ntopic: cad\nclaim: offset = {i%5} mm\nfixture {i}\n'.encode())
            pin=intake.scan(home,'lab',source)['receipt']
            groups=[({'lab':1},[dict(term='fixture',limit=16,max_bytes=4096),
                dict(term='offset',limit=8),dict(term='none'),dict(project='frame-1',key='offset')],{'lab':pin})]
        control=None
        for order in [('separate','batch'),('batch','separate'),('separate','batch')]:
            for method in order:
                current=record(size,method,groups)
                if control is None:control=current
                assert current==control
```
