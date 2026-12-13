"""The experimental lab has no shared process or in-memory session state."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/memory_lab.py'


def cli(directory, *command, fails=False):
    process = subprocess.run([sys.executable, '-B', str(SCRIPT), '--lab', str(directory),
                              '--projector-version', '3', *command], capture_output=True, text=True)
    assert process.returncode == int(fails), (process.stdout, process.stderr)
    return json.loads(process.stdout or process.stderr)


def test_cross_session_history_provenance_retry_and_archive(tmp_path):
    lab, saved, fresh = (tmp_path / n for n in ('lab', 'saved', 'fresh'))
    assert cli(lab, 'init')['event_count'] == 0
    for event_id in ('label', 'reading', 'other'):
        committed = cli(lab, 'submit', event_id)['committed']
    cutoff = committed['recorded_at']
    before = cli(lab, 'belief', 'temperature')
    assert [c['value'] for c in before['candidates']['live']] == ['31', '14']
    fix = cli(lab, 'submit', 'fix')['committed']
    cli(lab, 'submit', 'expire')
    assert cli(lab, 'submit', 'fix')['committed'] == fix
    assert cli(lab, 'verify')['event_count'] == 5
    assert cli(lab, 'find', 'North', '--mode', 'prefix')['items'][0]['subject_id'] == 'tank'
    assert cli(lab, 'list', 'tank')['items'][0]['belief_id'] == 'temperature'
    current = cli(lab, 'belief', 'temperature')
    assert current['stale'] is False
    candidate, = current['candidates']['live']
    assert (candidate['value'], candidate['source']['actor_id']) == ('13', 'synthetic-meter')
    assert [e['event_id'] for e in candidate['provenance_paths'][0]] == ['label', 'fix']
    assert {c['ending_relation']['event_id'] for c in current['candidates']['retained']} == {'fix', 'expire'}
    old = cli(lab, 'belief', 'temperature', '--as-of', cutoff)
    assert old['position'] == 3 and old['candidates'] == before['candidates']
    assert old['source'] == 'replay'
    cli(lab, 'backup', lab / 'inside', fails=True)
    cli(lab, 'backup', saved)
    cli(lab, 'backup', saved, fails=True)
    cli(saved, 'restore', lab, fails=True)
    cli(saved, 'restore', fresh)
    assert cli(fresh, 'belief', 'temperature') == current
    assert cli(fresh, 'belief', 'temperature', '--as-of', cutoff) == old
    assert cli(fresh, 'verify')['ok']
    (saved / 'backup.sha256').write_text('0' * 64)
    assert 'checksum' in cli(saved, 'restore', tmp_path / 'bad', fails=True)['message']
    assert not (tmp_path / 'bad').exists()


def test_lab_recovery_is_explicit_and_keeps_events(tmp_path):
    lab = tmp_path / 'test'
    cli(lab, 'init')
    cli(lab, 'submit', 'label')
    path = lab / 'memory.sqlite'
    with closing(sqlite3.connect(path)) as db:
        log = db.execute('SELECT * FROM events').fetchall()
        db.execute('DELETE FROM o3_mentions')
        db.commit()
    assert not cli(lab, 'verify', fails=True)['ok']
    cli(lab, 'submit', 'reading', fails=True)
    assert cli(lab, 'recover')['ok']
    assert cli(lab, 'find', 'North tank', '--mode', 'exact')['items'][0]['mention_id'] == 'sensor'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        assert db.execute('SELECT * FROM events').fetchall() == log


def test_lab_requires_dedicated_directory_and_unambiguous_request(tmp_path):
    lab = tmp_path / 'lab'
    cli(lab, 'init')
    cli(lab, 'init', fails=True)
    catalog = tmp_path / 'bad.json'
    catalog.write_text('{"dup": {"payload": {"x": 1, "x": 2}}}')
    error = cli(lab, 'submit', 'dup', '--catalog', catalog, fails=True)
    assert error['error'] == 'DuplicatePayloadKey'
    assert cli(lab, 'verify')['event_count'] == 0
    (lab / '.nyx-lab').unlink()
    for command in [('submit', 'label'), ('recover',), ('backup', tmp_path / 'save')]:
        assert 'dedicated' in cli(lab, *command, fails=True)['message']


def test_retry_and_conflict_leave_unpublished_history_alone(tmp_path):
    from nyx import discovery_index, storage
    from scripts.memory_lab import request

    lab = tmp_path / 'lab'
    catalog = SCRIPT.parents[1] / 'examples/memory.json'
    cli(lab, 'init')
    label = cli(lab, 'submit', 'label')['committed']
    path = lab / 'memory.sqlite'
    with closing(storage.init_db(path, indexed_projectors={'3'}, clock=lambda: label['recorded_at'])) as db:
        discovery_index.reconcile(db, as_of=label['recorded_at'])
        envelope, payload = storage.append_submission(db, request(catalog, 'reading'), '3')
    assert cli(lab, 'belief', 'temperature')['stale']
    altered = json.loads(catalog.read_bytes())
    altered['label']['source']['config']['run'] = 'changed'
    altered['new-id'] = altered['reading']
    different = tmp_path / 'different.json'
    different.write_text(json.dumps(altered))
    for event in ('label', 'new-id'):
        assert cli(lab, 'submit', event, '--catalog', different, fails=True)['error'] == 'IntegrityError'
        assert cli(lab, 'belief', 'temperature')['stale']
    receipt = cli(lab, 'submit', 'reading')
    assert receipt['committed']['event_hash'] == envelope.event_hash
    assert receipt['payload']['ciphertext'] == payload.ciphertext
    assert cli(lab, 'belief', 'temperature')['stale']
    assert cli(lab, 'recover')['event_count'] == 2
    assert not cli(lab, 'belief', 'temperature')['stale']


def test_lab_refuses_link_destination_before_opening_source(tmp_path, monkeypatch):
    import pytest
    from scripts.memory_lab import copy_lab

    destination = tmp_path / 'reserved'
    original = Path.is_symlink
    monkeypatch.setattr(Path, 'is_symlink', lambda p: p == destination or original(p))
    for restoring in (True, False):
        with pytest.raises(FileExistsError):
            copy_lab(tmp_path / 'unused' / 'db', destination, '3', restoring=restoring)


def test_out_of_range_utc_cutoff_is_a_command_error(tmp_path):
    lab = tmp_path / 'lab'
    cli(lab, 'init')
    result = cli(lab, 'belief', 'missing', '--as-of', '0001-01-01T00:00:00+01:00', fails=True)
    assert result['error'] == 'OverflowError'
