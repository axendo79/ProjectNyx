# Repeat the paired observation

Use trusted source trees on the same host. Supply the absolute
path of [049](https://github.com/axendo79/ProjectNyx/commit/3cb9232675b36b15af0629ff15254e8d702e9611)
and this implementation as the first and second arguments.
Save the code below as a scratch file named measure.py. Use CPython
3.14.2 with SQLite, a private temporary directory and no other inputs.

    python -IBS measure.py "$BEFORE" "$AFTER" > observations.jsonl

Each arm loads its own reader and batch module. The staging and field
decoding modules are unchanged. Inputs are generated locally. A
fresh source path can change receipts. Compare response digests only
within each paired run. Timing excludes collection before each call.
Allocation tracing excludes SQLite native memory and other processes.
Take the median of the six numbered observations per method and arm.
The other row holds count and peak observations from separate calls.

```python
from hashlib import sha256
import gc
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
import tracemalloc
from unittest.mock import patch

before, after = (Path(p).resolve() for p in sys.argv[1:])
sys.path[:0] = [str(after),str(after/'src')]
from scripts import intake


def reader(root):
    def load(script):
        spec = importlib.util.spec_from_file_location(script,root/'scripts'/(script+'.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    ctx = load('intake_context')
    ctx.intake_review = load('intake_review')
    return ctx


def emit(**data):
    print(json.dumps(data,sort_keys=True,separators=(',',':')),flush=True)


arms = {'before':reader(before),'after':reader(after)}
queries = [dict(term='fixture',limit=16,max_bytes=4096),dict(term='offset',limit=8),
           dict(term='none'),dict(project='frame-1',key='offset')]


def call(arm,mode):
    ctx = arms[arm]
    if mode=='batch':
        output = ctx.batch(home,{'lab':1},queries,expected=pins)
    else:
        output = [ctx.context(home,{'lab':1},expected=pins,**req) for req in queries]
    return intake.wire.encode(output)


def counts(arm,mode):
    rev = arms[arm].intake_review
    orig, clone = intake.wire.encode,rev.deepcopy
    tally = dict(encoded=0,copies=0)
    def encode(obj):
        data = orig(obj)
        tally['encoded'] += len(data)
        return data
    def copy(obj):
        tally['copies'] += 1
        return clone(obj)
    with patch.object(intake.wire,'encode',encode),patch.object(rev,'deepcopy',copy):
        assert call(arm,mode)==ref
    return tally


for n,distinct in [(8,8),(64,64),(512,512),(512,8)]:
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)/'files'
        folder.mkdir()
        home=Path(tmp)/'catalog'
        intake.initialize(home)
        for i in range(n):
            x=i%distinct
            text=f'project: frame-{x%4}\ntopic: cad\nclaim: offset = {x%5} mm\nfixture {x}\n'
            (folder/f'{i:03}.md').write_bytes(text.encode())
        pins={'lab':intake.scan(home,'lab',folder)['receipt']}
        ref=call('before','separate')
        for mode in ('separate','batch'):
            case=dict(files=n,unique=distinct,mode=mode)
            for arm in arms:
                assert call(arm,mode)==ref
            for iteration in range(6):
                for arm in (list(arms) if iteration%2==0 else reversed(arms)):
                    gc.collect()
                    start,cpu=perf_counter_ns(),process_time_ns()
                    answer=call(arm,mode)
                    wall,cycles=perf_counter_ns()-start,process_time_ns()-cpu
                    assert answer==ref
                    emit(**case,arm=arm,iteration=iteration+1,wall_ns=wall,cpu_ns=cycles)
            for arm in arms:
                tally=counts(arm,mode)
                gc.collect()
                tracemalloc.start()
                assert call(arm,mode)==ref
                peak=tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                emit(**case,arm=arm,**tally,peak=peak,reply_bytes=len(ref),reply_sha256=sha256(ref).hexdigest())
```
