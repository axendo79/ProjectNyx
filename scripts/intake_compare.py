"""Offline, fixed synthetic source trial. Only numeric observations and category labels leave a worker."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
from scripts import intake, intake_context, intake_views
from scripts.intake import memory, require, wire

DIGEST = 'ae0a7a160a2e644b035d67c5a03d872f7baaf04976d8888018b2ac1b2804cf4d'
METHODS = ('none','dictionary','sqlite','fts5','chronological','intake')


def plan():
    data = (ROOT/'tests'/'intake_collection.json').read_bytes()
    require(sha256(data).hexdigest()==DIGEST)
    return json.loads(data)


def inputs(fixture):
    """Remove all answer keys, occurrence labels and task IDs before dispatch."""
    sources = {}
    for name, versions in fixture['snapshots'].items():
        for revision, labels in enumerate(versions,1):
            sources[name,revision] = [tuple(fixture['files'][key]) for key in labels]
    queries = [{key:case[key] for key in ('scope','term','project','key','limit') if key in case}
               for case in fixture['literals']+fixture['relations']]
    return sources, [dict(q,scope=q['scope'].copy()) for q in queries]


def _answer(rows, matches, complete, different=None):
    return dict(rows=rows,matches=matches,complete=complete,different=different,available=True)


def expected(fixture, case):
    rows = []
    for name, revision in sorted(case['scope'].items()):
        for label in fixture['snapshots'][name][revision-1]:
            path, text = fixture['files'][label]
            source = [name,revision,path,sha256(text.encode()).hexdigest()]
            if 'term' in case:
                for target, start, end in case['hits']:
                    if target==label:
                        rows.append(source+[start,end,None,case['term']])
            elif label in case['refs']:
                kind, key, value, start, end = fixture['facts'][label]
                require(key==case['key'])
                rows.append(source+[start,end,kind,value])
    rows.sort()
    return _answer(rows[:case.get('limit')],len(rows),case['complete'],case.get('different'))


def score(fixture, case, actual):
    truth = expected(fixture,case)
    # A correct occurrence beyond the prescribed prefix is a ranking
    # mismatch. Count factual errors against the complete occurrence set.
    whole = expected(fixture,dict(case,limit=None)) if 'limit' in case else truth
    wanted = Counter(map(wire.encode,whole['rows']))
    prefix = Counter(map(wire.encode,truth['rows']))
    returned = Counter(map(wire.encode,actual['rows']))
    correct = sum((wanted & returned).values())
    matched = memory.encode(truth)==memory.encode(actual)
    return dict(category='literal' if 'term' in case else 'comparison',
                matched_task=matched, fully_delivered=matched and truth['complete'],
                returned=len(actual['rows']),correct=correct,missing=truth['matches']-correct,
                incorrect=len(actual['rows'])-correct,
                outside_prefix=correct-sum((prefix & returned).values()),
                normalized_bytes=len(wire.encode(actual)),reported_complete=actual['complete'])


class Catalog:
    def __init__(self, root, sources):
        self.home = root/'catalog'
        self.pins = {}
        intake.initialize(self.home)
        for (name,rev), files in sources.items():
            path = root/name
            path.mkdir()
            for filename, text in files:
                (path/filename).write_bytes(text.encode())
            result = intake.scan(self.home,name,path)
            require(result['revision']==rev)
            self.pins[name,rev] = result['receipt']
            path.rename(root/(name+str(rev)))
        self.storage = sum(p.stat().st_size for p in self.home.iterdir())

    def query(self, request):
        args = request.copy()
        scope = args.pop('scope')
        pins = {name:self.pins[name,rev] for name,rev in scope.items()}
        data = intake_context.context(self.home,scope,expected=pins,**args)
        rows = [[row['collection'],row['revision'],row['path'],row['source_sha256'],
                 row['cite']['start'],row['cite']['end'],row.get('kind'),row.get('value',args.get('term'))]
                for row in data['rows']]
        return _answer(rows,data['matches'],data['complete'],data.get('different')), len(wire.encode(data))


def _index(path, text):
    """Controls share the field decoder, then separately parse this fixture's simple grammar."""
    raw = text.encode()
    status, parts, offsets = intake_views.extract(path,raw)
    fields, facts, projects = [], [], set()
    for part in parts:
        fields.append((part.text,offsets[part.start],offsets[part.end],part.whole))
        for line in re.finditer(r'[^\r\n]+',part.text):
            tag = re.fullmatch(r'project: ([a-z0-9-]+)',line[0])
            if tag:
                projects.add(tag[1])
            value = re.fullmatch(r'(claim|correction): ([a-z]+) = (.+)',line[0])
            if value:
                left,right = part.span(*line.span())
                facts.append((value[2],offsets[left],offsets[right],value[1],value[3]))
    project = next(iter(projects)) if len(projects)==1 else None
    return sha256(raw).hexdigest(),status,fields,[(project,*item) for item in facts]


class Control:
    """Exact selected snapshots or a two-document arrival window. No inferred transitions."""
    def __init__(self, root, sources, method):
        self.method = method
        self.db = None
        self.storage = 0
        self.documents = {}
        self.fields = {}
        self.facts = {}
        if method=='none':
            return
        if method in ('sqlite','fts5'):
            path = root/'control.sqlite'
            self.db = sqlite3.connect(path)
            try:
                if method=='fts5':
                    self.db.execute('CREATE VIRTUAL TABLE cells USING fts5(body,doc UNINDEXED,lo UNINDEXED,hi UNINDEXED,whole UNINDEXED)')
                else:
                    self.db.execute('CREATE TABLE cells(body,doc,lo,hi,whole)')
                    self.db.execute('CREATE INDEX by_doc ON cells(doc)')
                self.db.execute('CREATE TABLE facts(doc,project,key,lo,hi,kind,value)')
                self.db.execute('CREATE INDEX by_fact ON facts(doc,project,key)')
            except BaseException:
                self.db.close()
                raise
        try:
            self._populate(sources)
            if self.db is not None:
                self.db.commit()
                self.storage = path.stat().st_size
        except BaseException:
            if self.db is not None:
                self.db.close()
            raise

    def _populate(self,sources):
        ordinal = 0
        for scope, files in sources.items():
            self.documents[scope] = []
            for filename,text in files:
                ordinal += 1
                digest,status,fields,facts = _index(filename,text)
                self.documents[scope].append((ordinal,[*scope,filename,digest],status))
                if self.db is None:
                    self.fields[ordinal] = fields
                    self.facts[ordinal] = facts
                else:
                    self.db.executemany('INSERT INTO cells VALUES(?,?,?,?,?)',
                                        [(value,ordinal,*meta) for value,*meta in fields])
                    self.db.executemany('INSERT INTO facts VALUES(?,?,?,?,?,?,?)',
                                        [(ordinal,*row) for row in facts])

    def _cells(self, doc, term):
        if self.db is None:
            return self.fields[doc]
        sql = 'SELECT body,lo,hi,whole FROM cells WHERE doc=? AND '
        if self.method=='fts5':
            return self.db.execute(sql+'cells MATCH ?', (doc,'"'+term.replace('"','""')+'"'))
        return self.db.execute(sql+'instr(body,?)>0',(doc,term))

    def _facts(self, doc, project, key):
        if self.db is None:
            return [row[2:] for row in self.facts[doc] if row[:2]==(project,key)]
        return self.db.execute('SELECT lo,hi,kind,value FROM facts WHERE doc=? AND project=? AND key=?',
                               (doc,project,key))

    def query(self, request):
        if self.method=='none':
            return dict(_answer([],0,False),available=False), None
        docs = [item for scope in request['scope'].items() for item in self.documents[scope]]
        selected = sorted(docs)[-2:] if self.method=='chronological' else docs
        complete = len(selected)==len(docs)
        term = request.get('term')
        rows = []
        for doc, source, status in selected:
            if status!='ok':
                complete = False
            if term is None:
                rows.extend(source+list(item) for item in self._facts(doc,request['project'],request['key']))
                continue
            for body, lo, hi, whole in self._cells(doc,term):
                pos = 0
                while (i := body.find(term,pos))!=-1:
                    pos = i+len(term)
                    start = lo if whole else lo+len(body[:i].encode())
                    end = hi if whole else start+len(term.encode())
                    rows.append(source+[start,end,None,term])
        rows.sort()
        limit = request.get('limit',32)
        different = len({r[-1] for r in rows})>1 if term is None and rows else None
        return _answer(rows[:limit],len(rows),complete and len(rows)<=limit,different), None


def _timed(op):
    cpu = time.process_time_ns()
    start = time.perf_counter_ns()
    output = op()
    return output,time.perf_counter_ns()-start,time.process_time_ns()-cpu


def _work(reader, repeat, reference):
    # A separate untimed pass. Do not retain callback arguments, SQL or
    # material from the imported source. Workers run one method at a time.
    from unittest.mock import patch
    counts = dict(decoded_files=0,blob_checks=0,control_sql=0)
    decode, blob = intake_views.extract, intake._blob

    def fields(*args):
        counts['decoded_files'] += 1
        return decode(*args)

    def check(*args):
        counts['blob_checks'] += 1
        return blob(*args)

    def statement(_):
        counts['control_sql'] += 1

    db = reader.db if isinstance(reader,Control) else None
    if db is not None:
        db.set_trace_callback(statement)
    try:
        with patch.object(intake_views,'extract',fields), patch.object(intake,'_blob',check):
            require(repeat()==reference)
    finally:
        if db is not None:
            db.set_trace_callback(None)
    return counts


def measure(method):
    require(method in METHODS)
    fixture = plan()
    sources, queries = inputs(fixture)
    head = dict(schema='source-trial/1',method=method,plan_sha256=DIGEST,
                python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,platform=sys.platform)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        def build():
            if method=='intake':
                return Catalog(root,sources)
            return Control(root,sources,method)
        try:
            reader, build_wall, build_cpu = _timed(build)
        except sqlite3.OperationalError as exc:
            if method=='fts5' and str(exc)=='no such module: fts5':
                return dict(head,status='unavailable',reason='fts5_unavailable')
            raise
        try:
            def run(q):
                answer, native_size = reader.query(q)
                return wire.encode(answer),native_size
            def repeat():
                return [run(q) for q in queries]
            results = [_timed(lambda:run(q)) for q in queries]
            repeated, wall, cpu = _timed(repeat)
            require(repeated==[item[0] for item in results])
            require(not tracemalloc.is_tracing())
            tracemalloc.start()
            try:
                require(repeat()==repeated)
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            work = _work(reader,repeat,repeated)
        finally:
            if isinstance(reader,Control) and reader.db is not None:
                reader.db.close()

    tasks = []
    for case, ((data,native),elapsed,used) in zip(fixture['literals']+fixture['relations'],results,strict=True):
        row = score(fixture,case,json.loads(data))
        tasks.append(dict(row,wall_ns=elapsed,cpu_ns=used,native_bytes=native))
    totals = {k:sum(t[k] for t in tasks)
              for k in ('fully_delivered','correct','missing','incorrect','outside_prefix','normalized_bytes','wall_ns','cpu_ns')}
    totals['matched_tasks'] = sum(t['matched_task'] for t in tasks)
    return dict(head,status='ok',tasks=tasks,totals=totals,repeat_identical=True,
                repeat_wall_ns=wall,repeat_cpu_ns=cpu,build_wall_ns=build_wall,build_cpu_ns=build_cpu,
                storage_bytes=reader.storage,peak_traced_bytes=peak,
                source_bytes=sum(len(v.encode()) for files in sources.values() for _,v in files),
                repeat_work=work,verified_human_effort=None,tokens=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--method',choices=METHODS,action='append')
    parser.add_argument('--worker',choices=METHODS,help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        memory.emit(measure(args.worker))
        return
    for method in args.method or METHODS:
        command = [sys.executable,'-IBS',str(Path(__file__).resolve()),'--worker',method]
        memory.emit(json.loads(subprocess.check_output(command,timeout=120)))


if __name__=='__main__':
    main()
