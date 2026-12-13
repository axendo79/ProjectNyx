"""Recover omitted source rows from an authorized fresh answer without mixing tips."""
from contextlib import closing
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import pytest

from scripts import agent_memory as memory, context_packet as display, local_inference, local_memory as local
from scripts import probe_disagreement as fixture

OPTIONS = dict(max_bytes=2600, max_items=3)
QUERY = dict(text=fixture.CUE, mode='exact', scope='history', property_id='signal',
             max_items=32, max_bytes=32768)


def reread(home, version, session, query=QUERY):
    return local_inference.read_context(home, home/'keys/read-reviewer.key', agent='reviewer',
                                        session=session, projector_version=version,
                                        max_output_bytes=65536, query=query)


@pytest.fixture(params=['3', '4'], scope='module')
def example(tmp_path_factory, request):
    parent = tmp_path_factory.mktemp('review')
    home, restored = parent / 'fresh', parent / 'copy'
    version = request.param
    config = local.initialize(home, {'reviewer': version}, 'standard')
    owner = memory.identity('reviewer', version)
    with patch.object(memory.writer, 'clock_now', return_value=fixture.EARLY) as clock:
        with closing(memory.Service(local.store(home, 'reviewer'), owner, 'recording', writable=True)) as client:
            for stamp, item in fixture.requests(16, False):
                clock.return_value = stamp
                client.handle(memory.encode(item))
    answer = reread(home, version, 'evening')
    with local.exclusive(home):
        local.offline(home, config, 'backup', 'reviewer', 'snapshot')
        local.offline(home, config, 'restore', 'reviewer', 'snapshot', restored)
    return home, restored, version, answer


def test_recover_original_sources_after_restart_and_restore(example):
    home, restored, version, answer = example
    original = display.normalize(answer)[1]
    assert len(original) == 23
    frame = display.review_page(answer, **OPTIONS)
    # Re-enter with no in-process service state and a fresh read capability.
    process = subprocess.run(
        [sys.executable, '-IBS', str(Path(local_inference.__file__)), '--home', str(restored),
         '--key-file', str(restored/'keys/read-reviewer.key'), '--agent', 'reviewer',
         '--projector-version', version, '--session', 'morning', '--max-output-bytes', '65536',
         '--expected-prefix', answer['prefix_hash']], capture_output=True, check=True,
        input=memory.encode(QUERY).encode(), timeout=60)
    fresh = memory.parse(process.stdout.decode())
    assert fresh['session'] == 'morning' and fresh['query'] == answer['query']
    assert frame == display.review_page(fresh, **OPTIONS)
    collected = []
    while frame is not None:
        page = memory.parse(frame)
        assert not page['complete'] and display.size(frame) <= OPTIONS['max_bytes']
        assert page['before'] == len(collected)
        assert 1 <= len(page['rows']) <= OPTIONS['max_items']
        assert page['origin']['prefix_hash'] == answer['prefix_hash']
        collected.extend(page['rows'])
        assert page['after'] == 23 - len(collected)
        frame = display.review_page(fresh, previous=frame, **OPTIONS)
    assert memory.encode(collected) == memory.encode(original)
    assert {r['live_status'] for r in collected} == {'live', 'corrected', 'expired'}
    assert reread(home, version, 'evening') == answer


def test_wrong_query_prefix_frame_or_budget_cannot_advance(example):
    home, _, version, current = example
    frame = display.review_page(current, **OPTIONS)
    early = reread(home, version, 'another', dict(QUERY, as_of=fixture.EARLY))
    same_rows = reread(home, version, 'another', dict(QUERY, max_items=31))
    assert same_rows['context'] == current['context']
    for changed in (early, same_rows, dict(current, stale=True), dict(current, agent='peer'),
                    dict(current, prefix_hash='0'*64), dict(current, complete=False)):
        with pytest.raises(ValueError):
            display.review_page(changed, previous=frame, **OPTIONS)
    for supplied in ('', frame+' ', memory.encode(dict(memory.parse(frame), before=3)), True):
        with pytest.raises(ValueError):
            display.review_page(current, previous=supplied, **OPTIONS)
    with pytest.raises(ValueError):
        display.review_page(current, previous=frame, max_bytes=2601, max_items=3)
    with pytest.raises(ValueError, match='every whole row'):
        display.review_page(current, max_bytes=100, max_items=3)


def test_complete_frame_and_no_silent_oversize_hole(example):
    _, _, _, answer = example
    ample = dict(max_items=32, max_bytes=65536)
    full = display.review_page(answer, **ample)
    assert memory.parse(full)['complete'] and display.review_page(answer, previous=full, **ample) is None
    _, rows = display.normalize(answer)
    rows[-1]['value'] = '🌊' * 1000
    expanded = dict(answer, **memory.pack(rows, max_bytes=32768, max_items=32))
    with pytest.raises(ValueError, match='every whole row'):
        display.review_page(expanded, **OPTIONS)


def test_unchanged_replay_at_a_newer_tip_starts_over(example):
    home, _, version, _ = example
    early = reread(home, version, 'first', dict(QUERY, as_of=fixture.EARLY))
    frame = display.review_page(early, **OPTIONS)
    newer = dict(early, tip=early['tip'] + 1)
    with pytest.raises(ValueError):
        display.review_page(newer, previous=frame, **OPTIONS)
    assert display.review_page(newer, **OPTIONS) != frame
