# Repeat the worker study

Use a trusted Cloud Linux checkout, CPython 3.14.2 with SQLite 3.50.4
and the [three revisions](README.md). For each earlier pin, export
`src`, `scripts` and `schema.sql` with `git archive` into a new empty
scratch directory. Copy only the final 064 probe into each export's
scripts directory. Do not modify any historical worktree. The 064
run used the cumulative validation source compared against the
implementation before commit.

The measured probe SHA-256 was
`7248325aabe1fc404fc65b8e2cc9b9a890f755ad9608e05c06ea29ad28f71500`.
Use the three source roots for A, B and C, respectively, and set PY
to the absolute path of the interpreter. Save this shell fragment in
a new private scratch directory. The script generates disposable
histories. No account, existing store or model endpoint is needed.

```sh
set -eu
for pair in 10:044 10:045 10:064 30:064 30:045 30:044 64:045 64:044 64:064
do
  n=${pair%:*}
  tag=${pair#*:}
  case "$tag" in
    044) dir=$A ;;
    045) dir=$B ;;
    064) dir=$C ;;
  esac
  "$PY" -IBS "$dir/scripts/probe_residency.py" --events "$n" --cycles 4 > "$tag-$n.json"
done
"$PY" -IBS - <<'PY' > samples.jsonl
from pathlib import Path
import json
for path in sorted(Path('.').glob('0??-*.json')):
    data = json.loads(path.read_bytes())
    print(json.dumps(dict(source=path.stem[:3], **data), sort_keys=True, separators=(',', ':')))
PY
```

Save the code below as summarize.py. Run
`python -IBS summarize.py samples.jsonl` on the supplied samples to
check the fifteen rows. New timing and memory observations can vary.
The digest checks compare arms on the same host. Different line endings
can change the response bytes across platforms.

```python
"""Summarize only matching schedules with complete synthetic evidence."""
import json
from pathlib import Path
from statistics import median
import sys

records = [json.loads(line) for line in Path(sys.argv[1]).read_text(encoding='ascii').splitlines()]
data = {(obj['source'], obj['events']): obj for obj in records}
assert len(data) == len(records) == 9
for n in (10, 30, 64):
    reference = data['064', n]
    for version in ('044', '045', '064'):
        obj = data[version, n]
        assert obj['response_sha256'] == reference['response_sha256']
        assert obj['cycles'] == 4 and obj['verified_replies'] == 144
        assert obj['database_bytes'] == reference['database_bytes']
        assert [(r['paired'], r['traced']) for r in obj['runs']] == [
            (False, False), (True, False), (False, True), (True, True)]
        for trial in obj['runs']:
            assert 0 <= trial['overlap'] <= (16 if trial['paired'] else 0)
            for rows in trial['workers'].values():
                assert [m['task'] for m in rows] == ['ready'] + 4*['live', 'history', 'miss', 'batch'] + ['denied', 'live']
                assert rows[1]['output_bytes'] == rows[-1]['output_bytes']
                for a,b in zip(rows, rows[1:]):
                    assert b['collections'] >= a['collections'] and b['cpu_ns'] >= 0
                    assert (b['peak_bytes'] is not None) == trial['traced']

def fmt(values, unit):
    if any(x is None for x in values):
        return 'unavailable'
    return f'{median(values)/unit:.2f}'

for n in (10,30,64):
    for rev in ('044','045','064'):
        obj = data[rev,n]
        plain, pair, traced, paired_trace = obj['runs']
        groups = [rows[1:17] for rows in pair['workers'].values()]
        traced_groups = [rows[1:17] for rows in paired_trace['workers'].values()]
        last = [x[-1] for x in groups]
        stats = [
            n, rev, pair['overlap'],
            fmt([x['rss_bytes'] for x in last], 1048576),
            fmt([x['high_water_bytes'] for x in last], 1048576),
            fmt([x[-1]['live_bytes'] for x in traced_groups],1024),
            fmt([max(m['peak_bytes'] for m in x) for x in traced_groups],1024),
            fmt([x[16]['collections'] - x[0]['collections'] for x in pair['workers'].values()],1)]
        print('| ' + ' | '.join(map(str,stats)) + ' |')

for n in (10,30,64):
    obj = data['064',n]
    for trial in obj['runs'][:2]:
        rows = [m for x in trial['workers'].values() for m in x[1:17]]
        contexts = sum(m['context_bytes'] for m in rows)
        first = [x[1] for x in trial['workers'].values()]
        print('|', n, '|', 'paired' if trial['paired'] else 'serial', '|',
              sum(obj['database_bytes'].values()), '|', contexts, '|',
              fmt([m['cpu_ns'] for m in rows],1e6), '|',
              fmt([m['elapsed_ns'] for m in rows],1e6), '|',
              fmt([m['elapsed_ns'] for m in first],1e6), '|')
```
