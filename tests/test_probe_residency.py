"""Offline process memory checks. Do not assert platform-specific costs."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import probe_residency as probe


def test_persistent_workers_serve_multiple_cycles_in_isolation(tmp_path):
    run = subprocess.run([sys.executable, '-IBS', str(Path(probe.__file__).resolve()),
                          '--events', '10', '--cycles', '1'],
                         cwd=tmp_path, capture_output=True, timeout=180, check=True)
    assert run.stderr == b'' and not list(tmp_path.iterdir())
    result = json.loads(run.stdout)
    assert result['events'] == 10 and result['cycles'] == 1
    assert result['verified_replies'] == 48 and len(result['runs']) == 4
    assert set(result['database_bytes']) == {'3', '4'}
    assert set(result['response_sha256']) == {'3', '4'}
    assert len(set(result['response_sha256'].values())) == 2
    assert not any(key in run.stdout for key in (b'Harbor', b'gauge/', b'.key', b'event_id',
                                                  b'event_hash', b'candidate_id', b'one-time'))
    assert [(r['paired'], r['traced']) for r in result['runs']] == [
        (False, False), (True, False), (False, True), (True, True)]
    for run in result['runs']:
        assert 0 <= run['overlap'] <= (4 if run['paired'] else 0)
        for version in ('3', '4'):
            rows = run['workers'][version]
            assert [m['task'] for m in rows] == [
                'ready', 'live', 'history', 'miss', 'batch', 'denied', 'live']
            assert rows[-1]['output_bytes'] == rows[1]['output_bytes']
            assert rows[-2]['context_bytes'] == rows[3]['context_bytes'] == 0
            assert rows[4]['context_bytes'] > rows[1]['context_bytes'] > 0
            for m in rows:
                if run['traced']:
                    assert m['peak_bytes'] >= m['live_bytes'] >= 0
                else:
                    assert m['peak_bytes'] is m['live_bytes'] is None
                assert m['cpu_ns'] >= 0 and m['elapsed_ns'] >= 0
                for k in ('rss_bytes', 'high_water_bytes'):
                    assert m[k] is None or m[k] >= 0


@pytest.mark.parametrize('events,cycles', [(11, 1), (10, True), (64, 0), (10, 1000), (30.0, 1)])
def test_only_bounded_synthetic_profiles(events, cycles):
    with pytest.raises(ValueError):
        probe.measure(events, cycles)


def test_wrong_actor_or_unverified_reply_is_a_measurement_failure():
    assert probe.check({}, 'denied', b'{"complete":false,"status":"denied"}') == 0
    for bad in (b'{"complete":false,"status":"denied","extra":1}', b'{"status":"ok"}'):
        with pytest.raises(RuntimeError):
            probe.check({}, 'denied', bad)


@pytest.mark.parametrize('bad', [b'{"complete":0,"status":"denied"}',
                                 b'{"status":"ok","status":"denied","complete":false}'])
def test_denial_requires_exact_boolean_and_unique_members(bad):
    with pytest.raises((RuntimeError, ValueError)):
        probe.check({}, 'denied', bad)


@pytest.mark.parametrize('bad', [dict(extra='sensitive'), dict(cpu_ns=True), dict(cpu_ns=-1),
                                 dict(cpu_ns=1), dict(collections='3'), dict(live_bytes=1),
                                 dict(rss_bytes=-1), dict(high_water_bytes=True)])
def test_reject_unknown_diagnostic_fields_and_regressing_counters(bad):
    counters = dict(cpu_ns=100, collections=1, live_bytes=None, peak_bytes=None,
                    rss_bytes=None, high_water_bytes=None)
    probe.validate_sample(counters, False, 10)
    with pytest.raises(RuntimeError):
        probe.validate_sample(counters | bad, False, 10)


def test_grader_rejects_metadata_and_inner_substitutions(tmp_path):
    case = probe.seed(tmp_path, '3', 10)
    with probe.launch(case, False) as (child, _):
        _, _, body, _ = probe.read(child, probe.request(case, 'live'), None)
        probe.read(child, probe.request(case, 'denied'), None)
    original = json.loads(body)
    assert probe.check(case, 'live', body) > 0
    for name, wrong in [('extra', 1), ('unchecked', []), ('tip', 10.0), ('live', 2),
                        ('mentions', False), ('scope', 'history'), ('order', 'recent')]:
        with pytest.raises(RuntimeError):
            probe.check(case, 'live', json.dumps(original | {name: wrong}).encode())
    rows = [json.loads(row) for row in original['context'].splitlines()]
    rows[0]['support'][0]['position'] = float(rows[0]['support'][0]['position'])
    altered = ''.join(probe.agent_memory.encode(row) + '\n' for row in rows)
    with pytest.raises(RuntimeError):
        probe.check(case, 'live', json.dumps(dict(original, context=altered, utf8_bytes=len(altered.encode()))).encode())
