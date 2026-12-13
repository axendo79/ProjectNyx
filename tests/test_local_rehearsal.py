"""The multi-agent rehearsal must expose staggered recovery points without external inputs."""
import json
import os
import subprocess
import sys

import pytest

from scripts import local_demo as demo, local_recovery as recovery


def test_two_agents_independent_cutoffs_and_reconciliation(tmp_path):
    env = dict(os.environ, TMPDIR=str(tmp_path), TEMP=str(tmp_path), TMP=str(tmp_path))
    result = subprocess.run([sys.executable, '-IBS', demo.__file__, '--recovery'], cwd=tmp_path, env=env,
                            capture_output=True, timeout=120)
    assert result.returncode == 0 and not result.stderr
    assert json.loads(result.stdout) == {
        'status': 'ok', 'synchronized': False,
        'agents': {
            'east': {'projector_version': '3', 'restored': 2, 'source_tip': 4,
                     'absent_from_copy': 2, 'receipt_check': 'attention', 'historical_rows': 1},
            'west': {'projector_version': '4', 'restored': 5, 'source_tip': 5,
                     'absent_from_copy': 0, 'receipt_check': 'ok', 'historical_rows': 3}}}
    assert not list(tmp_path.iterdir())


def test_never_accept_a_path_or_ambiguous_selector(tmp_path):
    for args in ([], ['--rec'], ['--recovery', '--recovery'], ['--recovery', '--home', str(tmp_path)],
                 ['--recovery', '--projector-version', '3'], ['--projector-version', '4', '--recovery']):
        result = subprocess.run([sys.executable, '-IBS', demo.__file__, *args],
                                capture_output=True, timeout=30)
        assert result.returncode == 2 and not result.stdout
    assert not list(tmp_path.iterdir())


def test_restore_must_reissue_keys_and_match_selected_prefix(monkeypatch):
    original = recovery.restore_backup

    def different(*args, **kwargs):
        return dict(original(*args, **kwargs), published=0)

    monkeypatch.setattr(recovery, 'restore_backup', different)
    monkeypatch.setattr(demo, 'running', lambda *_: pytest.fail('listener'))
    monkeypatch.setattr(demo, 'mock', lambda *_: pytest.fail('model server'))
    with pytest.raises(ValueError):
        demo.rehearse_recovery()


def test_old_key_reused_for_a_different_role_fails_the_rehearsal(monkeypatch):
    original = recovery.restore_backup
    random_token = demo.local.secrets.token_hex

    def reused(home, agent, *args, **kwargs):
        secret = demo.local.keyfile(home / 'keys' / 'write-west.key')
        with monkeypatch.context() as patch:
            keys = iter([secret, random_token(32), random_token(32)])
            patch.setattr(demo.local.secrets, 'token_hex', lambda _: next(keys))
            return original(home, agent, *args, **kwargs)

    monkeypatch.setattr(recovery, 'restore_backup', reused)
    with pytest.raises(ValueError):
        demo.rehearse_recovery()


def test_same_number_of_live_ended_and_expired_but_wrong_candidates(monkeypatch):
    invoke = demo.cli

    def switched(*args, frames):
        reply, = invoke(*args, frames=frames)
        if frames[0]['agent'] == 'west' and 'context' in reply:
            rows = [json.loads(s) for s in reply['context'].splitlines()]
            first, revised = rows[:2]
            assert (first['candidate_id'], revised['candidate_id']) == ('first', 'revised')
            first['live_status'], revised['live_status'] = revised['live_status'], first['live_status']
            reply['context'] = ''.join(demo.memory.encode(row) + '\n' for row in rows)
        return [reply]

    monkeypatch.setattr(demo, 'cli', switched)
    with pytest.raises(ValueError):
        demo.rehearse_recovery()
