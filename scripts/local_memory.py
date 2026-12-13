"""A single-owner, local-only supervisor for isolated Nyx agent fixtures."""
import argparse
from contextlib import closing, contextmanager, ExitStack
import hashlib
import hmac
from pathlib import Path
import re
import secrets
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import storage, writer
from scripts import agent_memory as memory
from scripts import local_transport as wire

FORMAT = 'nyx-local/1'
PROFILES = {
    'compact': dict(events=512, batch=4, items=8, context=8192),
    'standard': dict(events=2048, batch=12, items=32, context=32768),
}
READS = {'sessions', 'event', 'candidate', 'trace', 'recall', 'batch'}
POSSIBLE = (ValueError, TypeError, KeyError, RuntimeError, OSError, sqlite3.Error, ArithmeticError)
TOKEN = re.compile('[a-f0-9]{64}')
NAME = re.compile('[a-z][a-z0-9-]{0,31}')


class Limit(ValueError):
    pass


def require(condition):
    if not condition:
        raise ValueError('invalid configuration or request')


def exact(obj, *keys):
    require(isinstance(obj, dict) and set(obj) == set(keys))


def name(text):
    require(isinstance(text, str) and NAME.fullmatch(text))
    return text


def plain(path, *, folder=False):
    require(not path.is_symlink() and not path.is_junction())
    require(path.is_dir() if folder else path.is_file() and path.stat().st_nlink == 1)
    return path


def local_path(path):
    require(path.is_absolute() and '..' not in path.parts and path.parent != path)
    require(not path.drive or re.fullmatch('[a-zA-Z]:', path.drive))
    require(not path.as_posix().startswith('//'))
    if sys.platform == 'win32':
        require(all(':' not in item and not item.endswith((' ', '.')) for item in path.parts[1:]))


def location(path, *, fresh=False):
    # The operator owns immutable ancestors. Never take a path from a request.
    local_path(path)
    for parent in reversed(path.parents):
        plain(parent, folder=True)
        for marker in ('nyx-local.json', memory.META, 'nyx-runtime.json'):
            try:
                (parent / marker).lstat()
            except FileNotFoundError:
                continue
            raise ValueError('nested installation or data directory')
    if fresh:
        require(not path.exists() and not path.is_symlink() and not path.is_junction())
    else:
        plain(path, folder=True)
    return path


def small(path, limit):
    with plain(path).open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit)
    return data.decode('utf-8')


def digest(secret):
    return hashlib.sha256(secret.encode('ascii')).hexdigest()


def validate(config):
    exact(config, 'format', 'profile', 'agents', 'operator')
    require(config['format'] == FORMAT and config['profile'] in PROFILES)
    agents = config['agents']
    require(isinstance(agents, dict) and 1 <= len(agents) <= 16)
    hashes = [config['operator']]
    for agent, item in agents.items():
        name(agent)
        exact(item, 'projector_version', 'read', 'write')
        memory.identity(agent, item['projector_version'])
        hashes.extend([item['read'], item['write']])
    require(all(TOKEN.fullmatch(value) for value in hashes) and len(set(hashes)) == len(hashes))
    return config


def store(home, agent):
    return home / ('store-' + name(agent))


def initialize(home, selectors, profile, *, archive=None):
    location(home, fresh=True)
    require(1 <= len(selectors) <= 16 and profile in PROFILES)
    require(archive is None or len(selectors) == 1)
    owners = {name(agent): memory.identity(agent, selector) for agent, selector in selectors.items()}
    home.mkdir(mode=0o700)
    keys = home / 'keys'
    keys.mkdir(mode=0o700)
    (home / 'archives').mkdir(mode=0o700)

    def issue(label):
        secret = secrets.token_hex(32)
        with (keys / (label + '.key')).open('x', encoding='ascii') as stream:
            stream.write(secret)
        return digest(secret)

    agents = {}
    for agent, owner in owners.items():
        target = store(home, agent)
        if archive is None:
            memory.administer(target, owner, 'init')
        else:
            memory.administer(archive, owner, 'restore', target)
        agents[agent] = dict(projector_version=owner['projector_version'],
                             read=issue('read-' + agent), write=issue('write-' + agent))
    config = validate(dict(format=FORMAT, agents=agents, profile=profile, operator=issue('operator')))
    # Publish the deployment description last. A partial directory cannot start.
    (home / 'nyx-local.json').write_bytes(memory.encode(config).encode())
    return config


def load(home):
    location(home)
    config = validate(memory.parse(small(home / 'nyx-local.json', 16384)))
    plain(home / 'keys', folder=True)
    plain(home / 'archives', folder=True)
    allowed = {'server.lock', 'keys', 'archives', 'nyx-local.json'}
    allowed.update(store(home, agent).name for agent in config['agents'])
    require(all(item.name in allowed for item in home.iterdir()))
    lock = home / 'server.lock'
    if lock.exists() or lock.is_symlink() or lock.is_junction():
        plain(lock)
    return config


def directory(path, owner, *, archive=False):
    plain(path, folder=True)
    for entry in path.iterdir():
        plain(entry)
    require((path / memory.META).stat().st_size < 1024)
    if archive:
        require((path / 'sha256').stat().st_size == 64)
    return memory.layout(path, owner, archive=archive)


@contextmanager
def exclusive(home):
    load(home)
    with writer.acquire(home / 'server'):
        yield load(home)


def backup_path(home, agent, label, *, create):
    parent = plain(home / 'archives', folder=True) / ('agent-' + name(agent))
    if create and not parent.exists():
        parent.mkdir(mode=0o700)
    plain(parent, folder=True)
    path = parent / ('copy-' + name(label))
    if create:
        require(not path.exists() and not path.is_symlink() and not path.is_junction())
    return path


def offline(home, config, action, agent, label=None, destination=None):
    owner = memory.identity(agent, config['agents'][agent]['projector_version'])
    path = store(home, agent)
    if action == 'restore':
        source = backup_path(home, agent, label, create=False)
        directory(source, owner, archive=True)
        initialize(destination, {agent: owner['projector_version']}, config['profile'], archive=source)
        path = store(destination, agent)
    db = directory(path, owner)
    if action == 'recover':
        # Explicit operator action on a disposable working copy. Derived
        # omissions must remain repairable. The client audits after reconcile.
        return memory.administer(path, owner, action)
    with memory.checked(db, owner) as (_, report, _):
        pass
    if action == 'backup':
        location_out = backup_path(home, agent, label, create=True)
        return memory.administer(path, owner, action, location_out)
    require(action in ('restore', 'verify'))
    return dict(status='ok', audit=report)


def bounded(op, fields, limits):
    if op in ('recall', 'batch'):
        queries = fields.get('queries') if op == 'batch' else [fields]
        require(isinstance(queries, list) and queries)
        if len(queries) > limits['batch']:
            raise Limit()
        total = 0
        for query in queries:
            require(isinstance(query, dict))
            for field in ('max_bytes', 'max_items'):
                require(type(query[field]) is int and query[field] >= 0)
            total += query['max_bytes']
            if total > limits['context'] or query['max_items'] > limits['items']:
                raise Limit()
    if op == 'trace':
        deps, signals = fields.get('dependencies'), fields.get('signals', {})
        require(isinstance(deps, dict) and isinstance(signals, dict))
        if len(deps) + len(signals) + sum(len(ids) for ids in deps.values()) > 64:
            raise Limit()


def failure(status):
    return dict(status=status, complete=False)


def issue_status(exc):
    if isinstance(exc, Limit):
        return 'limit'
    if isinstance(exc, (memory.Unavailable, sqlite3.Error, OSError, RuntimeError)):
        return 'unavailable'
    return 'error'


class Supervisor:
    """Serialized request dispatch. Authentication never relies on source attribution."""

    def __init__(self, home, config):
        self.home, self.config = home, validate(config)
        self.limits = PROFILES[config['profile']]
        self.stopping = False
        self.writers = {}

    @contextmanager
    def serving(self, selected=None):
        """Keep the ordinary SQLite owner lock between requests, even across sessions."""
        with ExitStack() as stack:
            try:
                for agent, spec in self.config['agents'].items():
                    if selected is not None and selected != agent:
                        continue
                    owner = memory.identity(agent, spec['projector_version'])
                    db = directory(store(self.home, agent), owner)
                    opened = storage.init_db(db, indexed_projectors={spec['projector_version']})
                    self.writers[agent] = stack.enter_context(closing(opened))
                yield self
            finally:
                self.writers.clear()

    @contextmanager
    def binding(self, root, owner, session, writing):
        service = memory.Service(root, owner, session, writable=writing)
        held = self.writers.get(owner['agent']) if writing else None
        if held is None:
            with closing(service):
                yield service
        else:
            service.db = held
            try:
                yield service
            finally:
                if held.owner_lock is None:
                    # Publication failure closed the owner. Restart explicitly.
                    self.stopping = True
                service.db = None

    def authorize(self, token):
        if isinstance(token, str) and TOKEN.fullmatch(token):
            candidate = digest(token)
            if hmac.compare_digest(candidate, self.config['operator']):
                return None, 'operator'
            for agent, spec in self.config['agents'].items():
                for role in ('read', 'write'):
                    if hmac.compare_digest(candidate, spec[role]):
                        return agent, role
        return None, None

    def dispatch(self, token, raw):
        agent, role = self.authorize(token)
        if role is None:
            return failure('denied')
        try:
            if len(raw) > wire.INPUT:
                raise Limit()
            envelope = memory.parse(raw.decode('utf-8'))
            if role == 'operator':
                if set(envelope) != {'op'}:
                    return failure('denied')
                if envelope['op'] not in ('status', 'stop'):
                    return failure('denied')
                self.stopping = envelope['op'] == 'stop'
                return dict(status='ok', service='stopping' if self.stopping else 'running',
                            format=FORMAT, profile=self.config['profile'])
            if envelope.get('agent') != agent:
                return failure('denied')
            exact(envelope, 'agent', 'session', 'request')
            session, request = name(envelope['session']), envelope['request']
            require(isinstance(request, dict))
            op = request.get('op')
            writing = op in ('submit', 'submit_many')
            if op not in READS and not (writing and role == 'write'):
                return failure('denied')
            owner = memory.identity(agent, self.config['agents'][agent]['projector_version'])
            root = store(self.home, agent)
            bounded(op, request, self.limits)
            db = directory(root, owner)
            with self.binding(root, owner, session, writing) as service:
                if writing:
                    return self.submit(service, db, op, request)
                return service.handle(memory.encode(request))
        except POSSIBLE as exc:
            return failure(issue_status(exc))

    def submit(self, service, db, op, request):
        if op == 'submit_many':
            exact(request, 'op', 'entries')
            entries = request['entries']
        else:
            entries = [request]
        require(isinstance(entries, list) and entries)
        if len(entries) > self.limits['batch']:
            raise Limit()
        # Reject malformed shapes before any commit. Semantic admission remains per event.
        for entry in entries:
            require(isinstance(entry, dict) and entry.get('op') == 'submit')
            fields = {key: value for key, value in entry.items() if key != 'op'}
            memory.prepare(service.owner, service.session, **fields)
        # Quotas count new IDs only. A retained retry must still be possible
        # at capacity or with a damaged derived index. The writer checks identity.
        with closing(storage.open_readonly(db)) as conn:
            conn.execute('BEGIN')
            sources = memory.attribution(conn, service.owner)
        new = {e['event_id'] for e in entries} - sources.keys()
        if new and len(sources) + len(new) > self.limits['events']:
            raise Limit()
        if new and service.db is not None and service.db.reconciled:
            with memory.checked(db, service.owner):
                pass
        receipts = []
        for entry in entries:
            try:
                receipts.append(service.handle(memory.encode(entry)))
            except POSSIBLE as exc:
                # A failed publication can leave this exact submission committed.
                return dict(**failure(issue_status(exc)), receipts=receipts,
                            uncertain_index=len(receipts), retain_requests=True)
        if op == 'submit':
            return receipts[0]
        return dict(status='ok', receipts=receipts)


def keyfile(path):
    local_path(path)
    for parent in reversed(path.parents):
        plain(parent, folder=True)
    token = small(path, 64)
    require(TOKEN.fullmatch(token))
    return token


def validate_keys(home, config):
    folder = home / 'keys'
    expected = {'operator': config['operator']}
    for agent, spec in config['agents'].items():
        for role in ('read', 'write'):
            expected[role + '-' + agent] = spec[role]
    require({p.name for p in folder.iterdir()} == {k + '.key' for k in expected})
    for label, value in expected.items():
        require(hmac.compare_digest(digest(keyfile(folder / (label + '.key'))), value))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('init', 'validate', 'verify', 'backup', 'restore', 'recover', 'start',
                   'stdio', 'call', 'status', 'stop'):
        cmd = commands.add_parser(action, allow_abbrev=False)
        if action not in ('call', 'status', 'stop'):
            cmd.add_argument('--home', required=True, type=Path)
        if action in ('call', 'status', 'stop', 'stdio'):
            cmd.add_argument('--key-file', required=True, type=Path)
        if action in ('call', 'status', 'stop'):
            cmd.add_argument('--port', type=int, required=True)
        if action == 'init':
            cmd.add_argument('--profile', choices=PROFILES, required=True)
            cmd.add_argument('--agent', action='append', required=True, metavar='NAME=PROJECTOR')
        if action in ('verify', 'backup', 'restore', 'recover'):
            cmd.add_argument('--agent', required=True)
        if action in ('backup', 'restore'):
            cmd.add_argument('--name', required=True)
        if action == 'restore':
            cmd.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args()
    try:
        action = args.action
        if action in ('call', 'stop', 'status'):
            token = keyfile(args.key_file)
            if action == 'call':
                return wire.stream(lambda raw: wire.call(args.port, token, raw))
            result = wire.call(args.port, token, memory.encode(dict(op=action)).encode())
        elif action == 'init':
            selectors = dict(item.split('=') for item in args.agent)
            require(len(selectors) == len(args.agent))
            initialize(args.home, selectors, args.profile)
            result = dict(status='ok', agents=len(selectors))
        elif action == 'validate':
            config = load(args.home)
            validate_keys(args.home, config)
            for agent, spec in config['agents'].items():
                directory(store(args.home, agent), memory.identity(agent, spec['projector_version']))
            result = dict(status='ok', agents=len(config['agents']), profile=config['profile'])
        else:
            with exclusive(args.home) as config:
                if action in ('start', 'stdio'):
                    app = Supervisor(args.home, config)
                    validate_keys(args.home, config)
                    if action == 'start':
                        with app.serving():
                            return wire.serve(app)
                    token = keyfile(args.key_file)
                    agent, role = app.authorize(token)
                    with ExitStack() as stack:
                        if role == 'write':
                            stack.enter_context(app.serving(agent))
                        return wire.stream(lambda raw: app.dispatch(token, raw), stop=lambda: app.stopping)
                result = offline(args.home, config, action, args.agent,
                                 getattr(args, 'name', None), getattr(args, 'destination', None))
        memory.emit(result)
        return int(result['status'] != 'ok')
    except POSSIBLE as exc:
        memory.emit(failure(issue_status(exc)))
        return 1


if __name__ == '__main__':
    sys.exit(main())
