"""NEW ADR 0037 O12/A12. Bounded synthetic observations, no timing gate."""
from contextlib import closing
import json
import sqlite3
from time import perf_counter_ns

import pytest

from nyx import discovery, discovery_index, storage
from test_reducer_boundary import event, mention, T2


@pytest.mark.parametrize('size, matching', [(8, 2), (32, 2), (32, 16)])
def test_literal_search_work(tmp_path, size, matching):
    path = tmp_path / 'db'
    previous = None
    published = []
    with closing(storage.init_db(path, create=True, indexed_projectors={'2'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for i in range(size):
            record = mention(f's-{i}', f'm-{i:03d}')
            record['text'] = '😀%_literal' if i < matching else 'unrelated'
            previous = event('entity_mention_recorded', record, i+1, previous)
            storage.safe_append_event(db, *previous, '2')
            start = perf_counter_ns()
            writes = db.total_changes
            storage.materialize_pending(db, T2, '2')
            published.append((db.total_changes-writes, perf_counter_ns()-start))
        start = perf_counter_ns()
        before = db.total_changes
        storage.rebuild_projection(db, T2, '2')
        rebuild = (db.total_changes-before, perf_counter_ns()-start)
    with closing(storage.open_readonly(path)) as reader:
        trials = []
        for temperature in ('first_connection_query', 'repeated_query'):
            sql, steps = [], []
            reader.set_trace_callback(sql.append)
            reader.set_progress_handler(lambda: steps.append(1), 1)
            start = perf_counter_ns()
            page = discovery.find_mention(reader, text='😀%_', mode='prefix', page_size=2,
                                          projector_version='2')
            elapsed = perf_counter_ns()-start
            reader.set_progress_handler(None, 0)
            reader.set_trace_callback(None)
            assert page['returned_count'] == 2 and page['end'] == (matching == 2)
            assert not any('payloads' in q.lower() for q in sql)
            search, = [q for q in sql if 'FROM o3_mentions m' in q]
            plan = [r[-1] for r in reader.execute('EXPLAIN QUERY PLAN ' + search)]
            assert any('SEARCH m USING INDEX idx_o3_mentions_text' in line for line in plan)
            assert not any('TEMP B-TREE' in line for line in plan)
            # Replay the exact statement with a non-deterministic witness in the
            # selected key range. Confirm instrumentation preserves the plan.
            visited = []
            def visit(key):
                visited.append(key)
                return 1
            reader.create_function('visit', 1, visit)
            measured = search.replace(' WHERE ', ' WHERE visit(m.mention_key) AND ', 1)
            assert [r[-1] for r in reader.execute('EXPLAIN QUERY PLAN ' + measured)] == plan
            assert reader.execute(measured).fetchall() == reader.execute(search).fetchall()
            assert len(visited) == min(3, matching)
            trials.append(dict(run=temperature, sql_statements=len(sql), vm_steps=len(steps),
                               range_keys_seen=len(visited), key_bytes=sum(map(len, visited)),
                               response_bytes=len(json.dumps(page, ensure_ascii=False).encode()),
                               elapsed_ns=elapsed, plan=plan))
        print(json.dumps(dict(size=size, matching=matching, sqlite=sqlite3.sqlite_version,
                              database_bytes=path.stat().st_size, queries=trials,
                              publication_changes=sum(v[0] for v in published),
                              publication_ns=sum(v[1] for v in published),
                              rebuild_changes=rebuild[0], rebuild_ns=rebuild[1])))
