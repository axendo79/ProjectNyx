"""Offline host checks, read-only service health and optional disposable smoke test."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import discovery_index
from scripts import agent_memory as memory, local_memory as local


def runtime():
    with closing(sqlite3.connect(':memory:')) as db:
        try:
            db.execute('CREATE VIRTUAL TABLE test USING fts5(text)')
            fts = True
        except sqlite3.Error:
            fts = False
    return dict(python=sys.version.split()[0], platform=sys.platform, sqlite=sqlite3.sqlite_version,
                python_supported=sys.version_info >= (3, 14), comparison_fts5=fts)


def deployment(home):
    """One verified read transaction per agent. No event text, key or exception details."""
    try:
        config = local.load(home)
    except local.POSSIBLE:
        return dict(status='unavailable', issue='layout_or_configuration')
    try:
        local.validate_keys(home, config)
    except local.POSSIBLE:
        return dict(status='unavailable', issue='key_inventory')
    stats = {}
    for name, spec in config['agents'].items():
        projector_version = spec['projector_version']
        owner = memory.identity(name, projector_version)
        try:
            db = local.directory(local.store(home, name), owner)
            with memory.checked(db, owner) as (conn, report, sources):
                applied, _, _ = discovery_index.anchor(conn, projector_version=projector_version)
                stats[name] = dict(status='ok' if applied == len(sources) else 'pending',
                                   projector_version=projector_version, published=applied,
                                   events=len(sources), unchecked=len(report['unchecked']))
        except local.POSSIBLE:
            stats[name] = dict(status='unavailable', projector_version=projector_version)
    states = {item['status'] for item in stats.values()}
    worst = next(label for label in ('unavailable', 'pending', 'ok') if label in states)
    return dict(status=worst, profile=config['profile'], agents=stats)


def smoke():
    from scripts import local_demo

    results = {}
    for selected in ('3', '4'):
        try:
            with TemporaryDirectory(prefix='nyx-smoke-') as folder:
                trial = local_demo.demonstrate(Path(folder) / 'disposable', selected)
                results[selected] = bool(trial['restart_equal'] and trial['evidence']['complete']
                                         and len(trial['mock_replies']) == 4)
        except Exception:
            results[selected] = False
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--home', type=Path)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    info = runtime()
    ok = info['python_supported']
    result = dict(runtime=info)
    if args.home is not None:
        result['deployment'] = deployment(args.home)
        ok = ok and result['deployment']['status'] == 'ok'
    if args.smoke:
        result['smoke'] = smoke()
        ok = ok and all(result['smoke'].values())
    memory.emit(dict(status='ok' if ok else 'attention', **result))
    return int(not ok)


if __name__ == '__main__':
    sys.exit(main())
