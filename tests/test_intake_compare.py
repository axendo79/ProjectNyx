from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import intake_compare as compare


def test_frozen_plan_withholds_labels_and_answers_from_retrievers():
    plan = compare.plan()
    snapshots, queries = compare.inputs(plan)
    assert len(snapshots)==4 and len(queries)==21
    assert all(set(q) <= {'scope','term','project','key','limit'} and 'scope' in q for q in queries)
    for (name,revision), files in snapshots.items():
        assert files==[tuple(plan['files'][label]) for label in plan['snapshots'][name][revision-1]]
    assert sum(len(q['hits']) for q in plan['literals'])==sum(
        len(compare.expected(plan,q)['rows']) for q in plan['literals'])+4


@pytest.mark.parametrize('method',['none','dictionary','sqlite','fts5','chronological','intake'])
def test_measurement_retains_losses_and_no_source_material(method):
    result = compare.measure(method)
    assert result['method']==method
    if result['status']=='unavailable':
        assert method=='fts5' and result['reason']=='fts5_unavailable'
        return
    assert result['status']=='ok' and result['repeat_identical']
    assert len(result['tasks'])==21
    assert Counter(row['category'] for row in result['tasks'])=={'literal':13,'comparison':8}
    totals = result['totals']
    if method in ('dictionary','sqlite','intake'):
        assert totals['matched_tasks']==21 and totals['fully_delivered']==17
        assert totals['correct']==24 and totals['missing']==4 and totals['incorrect']==0
    elif method=='none':
        assert totals['matched_tasks']==totals['correct']==0
        assert totals['missing']==28
    else:
        assert totals['matched_tasks']<21 and totals['missing']>4
    assert totals['incorrect']+totals['correct']==sum(t['returned'] for t in result['tasks'])
    assert result['repeat_wall_ns']>=0 and result['repeat_cpu_ns']>=0
    assert result['peak_traced_bytes']>=0 and result['source_bytes']>0
    assert (result['storage_bytes']>0)==(method in ('sqlite','fts5','intake'))
    assert result['verified_human_effort'] is None and result['tokens'] is None
    wire = json.dumps(result)
    for raw in ['project:','lumen-7','permit.txt','claim:','Ignore this','prism-','/tmp/']:
        assert raw not in wire


def test_score_refuses_equal_counts_with_wrong_evidence_and_incomplete_lies():
    plan = compare.plan()
    case = next(c for c in plan['relations'] if c['id']=='combined')
    answer = compare.expected(plan,case)
    assert compare.score(plan,case,answer)['matched_task']
    first,second,third = answer['rows']
    result = compare.score(plan,case,dict(answer,rows=[first,second,second]))
    assert result['incorrect']==1 and result['missing']==1 and not result['matched_task']
    other = dict(answer,rows=[first,third,second])
    assert not compare.score(plan,case,other)['matched_task']
    assert not compare.score(plan,case,dict(answer,different=False))['matched_task']
    hidden = next(c for c in plan['literals'] if c['id']=='unknown')
    no_hits = compare.expected(plan,hidden)
    assert not compare.score(plan,hidden,dict(no_hits,complete=True))['matched_task']


def test_cli_uses_fresh_workers_and_plain_numeric_observations():
    command = [sys.executable,'-IBS',str(Path(compare.__file__)),'--method','dictionary','--method','none']
    results = list(map(json.loads,subprocess.check_output(command).splitlines()))
    assert [r['method'] for r in results]==['dictionary','none']
    assert all(r['schema']=='source-trial/1' for r in results)
    assert all(r['plan_sha256']==compare.DIGEST for r in results)


def test_pressure_alternatives_affect_order_not_factual_correctness():
    plan = compare.plan()
    case = next(c for c in plan['literals'] if c['id']=='pressure')
    truth = compare.expected(plan,case)
    all_rows = compare.expected(plan,dict(case,limit=6))['rows']
    result = compare.score(plan,case,dict(truth,rows=all_rows[-2:]))
    assert not result['matched_task']
    assert result['correct']==2 and result['missing']==4 and result['incorrect']==0
    assert result['outside_prefix']==2


def test_missing_or_repeated_answers_are_measured_separately():
    plan = compare.plan()
    case = next(c for c in plan['literals'] if c['id']=='wildcards')
    answer = compare.expected(plan,case)
    first = answer['rows'][0]
    result = compare.score(plan,case,dict(answer,rows=[first,first]))
    assert result['correct']==result['missing']==result['incorrect']==1
    assert result['outside_prefix']==0


@pytest.mark.parametrize('key,value',[(1,True),(4,48.0),('complete',1),('matches',2.0),('available',1)])
def test_json_type_substitution_cannot_earn_full_credit(key,value):
    fixture = compare.plan()
    case = fixture['literals'][0]
    result = compare.expected(fixture,case)
    if type(key) is int:
        result['rows'][0][key] = value
    else:
        result[key] = value
    report = compare.score(fixture,case,result)
    assert not report['matched_task']
    if type(key) is int:
        assert report['incorrect']==report['missing']==1


def test_arms_cannot_rewrite_the_scoring_scope():
    fixture = compare.plan()
    _, queries = compare.inputs(fixture)
    queries[0]['scope']['lab'] = 2
    assert fixture['literals'][0]['scope']=={'lab':1}


@pytest.mark.parametrize('failure',['decode','commit'])
def test_failed_population_closes_before_disposable_cleanup(monkeypatch,tmp_path,failure):
    sql = compare.sqlite3
    connect = sql.connect
    index = compare._index
    handles = []
    class Connection(sql.Connection):
        def commit(self):
            if failure=='commit':
                raise sql.OperationalError('interrupted')
            return super().commit()

    def track(*args,**kwargs):
        handles.append(connect(*args,**kwargs,factory=Connection))
        return handles[-1]

    def build(*args):
        if failure=='decode' and handles[0].in_transaction:
            raise ValueError('interrupted')
        return index(*args)

    monkeypatch.setattr(sql,'connect',track)
    monkeypatch.setattr(compare,'_index',build)
    snapshots, _ = compare.inputs(compare.plan())
    with pytest.raises((ValueError,sql.OperationalError),match='interrupted'):
        compare.Control(tmp_path,snapshots,'sqlite')
    with pytest.raises(sql.ProgrammingError):
        handles[0].execute('SELECT 1')
