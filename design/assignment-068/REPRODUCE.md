# Reproduce the exact capture boundaries

Copy the following block into repeat.py in a disposable directory
outside the trusted checkout. Run it from the checkout root using
CPython 3.14.2. It imports the [independent fixture](../../tests/bench_exports.py)
and generates its data in a temporary directory. The measurement
combines the original independent probe with its fixture imports.
It uses no external data or services.

    python -IBS "$D/repeat.py" > "$D/observed.jsonl"

Compare the source digest, original and selected bytes, complete and
unchecked counts, match totals and packet bytes against the
[recorded samples](large.jsonl). Timing and traced allocations vary.

```python
"""Run the NEW fixture and pre-existing independent oracle against 068."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from time import perf_counter_ns, process_time_ns
import sys,json,tracemalloc,statistics
HERE=Path(__file__).resolve().parent
sys.path[:0] = [str(Path.cwd()), str(Path.cwd()/'src'), str(Path.cwd()/'tests')]
from bench_exports import produce,render,expectations,TERM,SLOT
from scripts import intake,intake_records as records
TESTS=[expectations(path,data) for path,data in produce().items()]

def compact(x):return json.dumps(x,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('ascii')
def digest(data):return sha256(data).hexdigest()
def refusal(fn):
 try:fn()
 except ValueError:return
 raise AssertionError('unexpected acceptance')
def open_capture(tmp,files):
 source=tmp/'export';source.mkdir()
 home=tmp/'catalog';intake.initialize(home)
 for name,data in files.items():(source/name).write_bytes(data)
 info=intake.scan(home,'export',source)
 assert intake.verify(home,expected={'export':info['receipt']})['pinned']
 return home,source,info
def ask(home,pin,path,first,last,**extra):
 opts=dict(expected=pin,layout='messages',framing='lines' if path.endswith('.jsonl') else 'array',
           term=TERM,first=first,last=last)
 return records.search(home,'export',1,path,**(opts|extra))
def verify_common(reply,raw,pin,name,first,last):
 assert reply['source_sha256']==digest(raw) and reply['source_bytes']==len(raw)
 assert reply['receipt']==pin and reply['path']==name and reply['collection']=='export' and reply['revision']==1
 assert reply['first']==first and reply['last']==last and reply['profile']=='conversation-records/1'
 assert reply['scope']=='selected records' and reply['untrusted'] and reply['freshness']=='unchecked' and not reply['document_complete']
def refused(reply,reason,n=None):
 assert reply['status']==reason and not reply['complete']
 assert reply['records']==reply['unchecked_bodies']==n
 assert not reply['hits'] and all(reply[k]==0 for k in ['parts','messages','conversations','matches','omitted'])
def check_citation(candidate,want,raw,lines):
 for key in ('character','unit','start','end'):assert candidate[key]==want[key]
 prefix=f"line {want['record']} " if lines else ''
 assert candidate['locator']==prefix+want['pointer']
 assert candidate['conversation']==(prefix if lines else "/"+str(want['record']-1))
 assert candidate['branch']=='linear'
 for label in ('role','session','conversation_id'):
    data=candidate[label];assert data['value']==want[label] and data['status']=='text'
    a,b=want[label+'_span'];assert (data['start'],data['end'])==(a,b)
    assert raw[a:b].decode()==data['value']
 cite=raw[candidate['start']:candidate['end']]
 if want['unit']=='field':
    decoded=json.loads(b'"'+cite+b'"')
    assert decoded.index(TERM)==want['character'] and TERM.encode() not in cite
 else:assert cite==TERM.encode()
def test(tmp):
 original=produce()
 filler=[render(3)]*20
 # Manufactured in advance. Retain the 12 independent records exactly, including padding.
 lines=b''.join(filler)+original['bench.jsonl']
 padded=list(filler)
 padded[0]=padded[0][:-35]+b'\r\n'
 array=b'['+b','.join(padded)+b','+original['bench.json'][1:]
 assert len(lines)==len(array)==2**20
 files={'max.jsonl':lines,'max.json':array}
 home,source,info=open_capture(tmp,files)
 assert info['new_blobs']==info['files']==2
 pin=info['receipt'];db=home/intake.DB;before=digest(db.read_bytes())
 for name,data in files.items():
    assert intake.original(home,'export',1,name)==data
    islines=name.endswith('.jsonl')
    case=next(t for t in TESTS if t['path']==('bench.jsonl' if islines else 'bench.json'))
    delta=20*SLOT if islines else 20*(SLOT+1)-33
    assert data[delta+(0 if islines else 1):]==original[case['path']][0 if islines else 1:]
    expected=[]
    for h in case['hits']:
        row=dict(h)
        row['record']+=20
        if not islines:
            row['pointer']='/'+str(row['record']-1)+'/'+row['pointer'].split('/',2)[2]
        for k in ('role_span','conversation_id_span','session_span'):row[k]=[z+delta for z in row[k]]
        row['start']+=delta;row['end']+=delta;expected.append(row)
    for first,last in [(31,31),(25,32)]:
        def call():return ask(home,pin,name,first,last)
        ans=call()
        verify_common(ans,data,pin,name,first,last)
        assert ans['records']==32 and ans['unchecked_bodies']==32-(last-first+1)
        assert ans['selected_bytes']==SLOT*(last-first+1)
        assert ans['end']-ans['start']==ans['selected_bytes']+(0 if islines else last-first)
        assert ans['complete']==(first==31)
        exact=[h for h in expected if first<=h['record']<=last]
        for h,w in zip(ans['hits'],exact,strict=True):check_citation(h,w,data,islines)
        cpu=[];elapsed=[]
        for _ in range(3):
            begin=perf_counter_ns();clock=process_time_ns();out=call()
            cpu.append((process_time_ns()-clock)//1000);elapsed.append((perf_counter_ns()-begin)//1000)
            assert ans==out
        tracemalloc.start();out=call();_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        assert out==ans
        print(json.dumps(dict(file=name,source_bytes=len(data),sha256=digest(data),selected=[first,last],
                     matches=len(exact),complete=ans['complete'],selected_bytes=ans['selected_bytes'],unchecked_bodies=ans['unchecked_bodies'],
                     packet_bytes=len(compact(ans)),traced_peak=peak,median_cpu_us=statistics.median(cpu),
                     median_elapsed_us=statistics.median(elapsed)),sort_keys=True),flush=True)
    refused(ask(home,pin,name,24,32),'limit',32)
 assert before==digest(db.read_bytes())
 for ext,data in files.items():
    path=tmp/('exceeds-'+ext);path.write_bytes(data+b' ')
    refusal(lambda:intake.scan(home,'excess',path))
 assert intake.verify(home,expected={'export':pin})['pinned']
 print(json.dumps(dict(capture_overflow=2**20+1,overflow_refusals=2,read_only=True,all_unchecked_on_limit=True)),flush=True)
if __name__=='__main__':
 with TemporaryDirectory(dir=HERE) as t:test(Path(t))
```
