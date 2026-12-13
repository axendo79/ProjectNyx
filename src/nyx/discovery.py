"""ADR 0037 O2–O9. Literal public discovery on one explicit publication."""
import base64
from contextlib import closing, contextmanager, ExitStack
import json
import re
import sqlite3

from . import discovery_index as index, joint_schema, hashing, integrity, projection, raw_projection, storage
from .contract_versions import CURSOR_FORMAT, INDEX_FORMAT, PAGE_FORMAT, require_discovery_projector

_LISTS = ('list_subjects', 'list_mentions', 'list_properties', 'list_beliefs')
_SEARCH = 'find_mention'


class _Invalid(ValueError):
    pass


def _text(value):
    if not isinstance(value, str) or not value:
        raise _Invalid('invalid_query')
    try:
        return value.encode('utf-8')
    except UnicodeError as exc:
        raise _Invalid('invalid_query') from exc


def _descriptor(operation, *, projector_version, source, as_of, lifecycle='all',
                page_size=100, **fields):
    require_discovery_projector(projector_version=projector_version)
    if type(page_size) is not int or not 1 <= page_size <= 1000:
        raise _Invalid('invalid_page_size')
    if operation not in (*_LISTS, _SEARCH) or lifecycle not in ('all', 'current'):
        raise _Invalid('invalid_query')
    allowed = set() if operation == 'list_subjects' else {'subject_id'}
    if operation == 'list_beliefs':
        allowed.add('property_id')
    if operation == _SEARCH:
        allowed.update(('text', 'mode'))
        _text(fields.get('text'))
        if fields.get('mode') not in ('exact', 'prefix'):
            raise _Invalid('invalid_query')
    if fields.keys() - allowed:
        raise _Invalid('invalid_query')
    for key in ('subject_id', 'property_id'):
        if fields.get(key) is not None:
            _text(fields[key])
    return dict(operation=operation, projector_version=projector_version, source=source,
                index_format=INDEX_FORMAT, as_of=as_of, lifecycle=lifecycle, page_size=page_size,
                order='text-id-utf8/1' if operation == _SEARCH else 'id-utf8/1',
                subject_id=fields.get('subject_id'), property_id=fields.get('property_id'),
                mode=fields.get('mode'), text=fields.get('text'))


def _encode(value):
    data = hashing.canonical_json(value).encode('utf-8')
    return base64.urlsafe_b64encode(data).decode('ascii').rstrip('=')


def _decode(cursor):
    if cursor is None:
        return None
    try:
        if not isinstance(cursor, str) or not re.fullmatch('[A-Za-z0-9_-]+', cursor):
            raise ValueError
        token = json.loads(base64.urlsafe_b64decode(cursor + '=' * (-len(cursor) % 4)))
        if (_encode(token) != cursor or not isinstance(token, dict)
                or set(token) != {'format', 'query', 'genesis', 'prefix', 'last_key'}
                or token['format'] != CURSOR_FORMAT or not isinstance(token['query'], dict)):
            raise ValueError
        query = token['query']
        if query['source'] == 'live':
            if query['as_of'] is not None:
                raise ValueError
        elif query['source'] == 'replay':
            projection._instant(query['as_of'], 'as_of')
        else:
            raise ValueError
        fields = {k: query[k] for k in ('subject_id', 'property_id', 'mode', 'text') if query[k] is not None}
        canonical = _descriptor(query['operation'], projector_version=query['projector_version'],
                                source=query['source'], as_of=query['as_of'], lifecycle=query['lifecycle'],
                                page_size=query['page_size'], **fields)
        if query != canonical:
            raise ValueError
        for name in ('prefix', 'genesis'):
            part = token[name]
            expected = {'event_id', 'event_hash'}
            if name == 'prefix':
                expected.add('log_position')
                if type(part['log_position']) is not int or part['log_position'] <= 0:
                    raise ValueError
            if set(part) != expected or not re.fullmatch('[0-9a-f]{64}', part['event_hash']):
                raise ValueError
            _text(part['event_id'])
        keys = token['last_key']
        if not isinstance(keys, list) or len(keys) != (2 if token['query']['operation'] == _SEARCH else 1):
            raise ValueError
        for key in keys:
            if not re.fullmatch('(?:[0-9a-f]{2})+', key):
                raise ValueError
            bytes.fromhex(key).decode('utf-8')
        return token
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise _Invalid('invalid_cursor') from exc


def _successor(key):
    for i in range(len(key)-1, -1, -1):
        if key[i] < 255:
            return key[:i] + bytes([key[i]+1])
    return None


def _select(conn, query, keys=None, *, eligible=False):
    op = query['operation']
    order = {
        'list_subjects': ('s.subject_key',), 'list_mentions': ('m.mention_key',),
        'list_beliefs': ('b.belief_key',), 'list_properties': ('b.property_key',),
        _SEARCH: ('m.text_bytes', 'm.mention_key'),
    }[op]
    if op == 'list_subjects':
        table, columns, alias = 'o3_subjects s', 's.*', 's'
    elif op in ('list_mentions', _SEARCH):
        table = 'o3_mentions m LEFT JOIN o3_subjects s USING(projector_version,subject_id)'
        columns, alias = 'm.*,s.lifecycle_status,s.subject_key', 'm'
    else:
        table = 'o3_beliefs b LEFT JOIN o3_subjects s USING(projector_version,subject_id)'
        columns, alias = 'b.*,s.subject_key', 'b'
        if op == 'list_properties':
            # SQLite selects bare columns from the row with the single MIN.
            # Unique belief keys give each distinct property a deterministic
            # association to validate against the committed snapshot.
            columns += ',min(b.belief_key)'
    where, args = [alias+'.projector_version=?'], [query['projector_version']]
    if query['subject_id'] is not None:
        where.append(alias+'.subject_id=?')
        args.append(query['subject_id'])
    if query['lifecycle'] == 'current':
        where.append(('b' if alias == 'b' else 's') + ".lifecycle_status='current'")
    if query['property_id'] is not None:
        where.append('b.property_key=?')
        args.append(_text(query['property_id']))
    if op == _SEARCH:
        text = _text(query['text'])
        where.append('m.text_bytes=?' if query['mode'] == 'exact' else 'm.text_bytes>=?')
        args.append(text)
        upper = _successor(text)
        if query['mode'] == 'prefix' and upper is not None:
            where.append('m.text_bytes<?')
            args.append(upper)
    ordering = ','.join(order)
    if keys is not None:
        operator = '=' if eligible else '>'
        where.append(f"({ordering}) {operator} ({','.join('?' for _ in keys)})")
        args.extend(keys)
    group = ' GROUP BY b.property_key' if op == 'list_properties' else ''
    sql = f"SELECT {columns} FROM {table} WHERE {' AND '.join(where)}{group} ORDER BY {ordering} LIMIT ?"
    return conn.execute(sql, [*args, 1 if eligible else query['page_size']+1]).fetchall()


def _require(condition):
    if not condition:
        raise index.Unavailable('invalid_association')


def _item(row, query, prefix, snapshot):
    try:
        return _checked_item(row, query, prefix, snapshot)
    except (ValueError, KeyError, TypeError) as error:
        raise index.Unavailable('invalid_association') from error


def _checked_item(row, query, prefix, snapshot):
    op = query['operation']
    if op == 'list_properties':
        row = row[:-1]
    version, identifier, key, *rest = row
    _require(version == query['projector_version'] and key == _text(identifier))
    if op == 'list_subjects':
        status, mid, eid = rest
        subject = snapshot.record('entities', identifier)
        item = dict(subject_id=identifier, lifecycle_status=status, constituting_mention_id=mid, event_id=eid)
        _require(subject and all(subject[k] == v for k, v in item.items()))
    elif op in ('list_properties', 'list_beliefs'):
        sid, prop, prop_key, status, subject_key = rest
        _require(prop_key == _text(prop) and subject_key == _text(sid))
        belief = snapshot.header(identifier)
        item = dict(belief_id=identifier, subject_id=sid, property_id=prop, lifecycle_status=status)
        _require(belief and all(belief[k] == v for k, v in item.items()))
        if op == 'list_properties':
            return {'property_id': prop}, [prop_key.hex()]
        item['handle'] = dict(belief_id=identifier, projector_version=version, prefix=prefix,
                              source=query['source'])
    else:
        sid, raw, eid, status, subject_key = rest
        _require(subject_key == _text(sid) and isinstance(raw, bytes))
        item = dict(mention_id=identifier, subject_id=sid, text=raw.decode('utf-8'), event_id=eid)
        mention = snapshot.record('mentions', identifier)
        subject = snapshot.record('entities', sid)
        _require(mention == item and subject and subject['lifecycle_status'] == status)
        item['lifecycle_status'] = status
        if op == _SEARCH:
            _require(status in ('current', 'historical'))
            _require(item['text'].startswith(query['text']))
            return item, [raw.hex(), key.hex()]
    _require(status in ('current', 'historical'))
    return item, [key.hex()]


def _position(row):
    return dict(zip(('log_position', 'event_id', 'event_hash'), row))


def _page(conn, query, token, snapshot, prefix, tip, genesis):
    metadata = dict(format=PAGE_FORMAT, query=query, prefix=prefix, tip=tip,
                    stale=prefix['log_position'] < tip['log_position'],
                    projector_version=query['projector_version'], index_format=INDEX_FORMAT)
    if query['source'] == 'replay':
        metadata['as_of'] = query['as_of']
    keys = None
    if token is not None:
        if (hashing.canonical_json(token['query']) != hashing.canonical_json(query)
                or token['genesis'] != genesis):
            raise _Invalid('invalid_cursor')
        if token['prefix'] != prefix:
            return dict(metadata, status='restart_required')
        keys = [bytes.fromhex(value) for value in token['last_key']]
        eligible = _select(conn, query, keys, eligible=True)
        if not eligible or _item(eligible[0], query, prefix, snapshot)[1] != token['last_key']:
            raise _Invalid('invalid_cursor')
    sid = query['subject_id']
    if sid is not None:
        scope = conn.execute('SELECT * FROM o3_subjects WHERE projector_version=? AND subject_id=?',
                             (query['projector_version'], sid)).fetchone()
        if scope is None:
            return dict(metadata, status='unknown_scope')
        _item(scope, query | {'operation': 'list_subjects'}, prefix, snapshot)
    rows = _select(conn, query, keys)
    end = len(rows) <= query['page_size']
    results = [_item(row, query, prefix, snapshot) for row in rows[:query['page_size']]]
    cursor = None if end else _encode(dict(format=CURSOR_FORMAT, query=query, genesis=genesis,
                                           prefix=prefix, last_key=results[-1][1]))
    return dict(metadata, status='ok', items=[item for item, _ in results],
                returned_count=len(results), end=end, next_cursor=cursor)


@contextmanager
def _transaction(conn):
    if not isinstance(conn, storage.ReadOnlyConnection) or conn.execute('PRAGMA query_only').fetchone() != (1,):
        raise ValueError('discovery requires storage.open_readonly')
    if conn.in_transaction:
        yield
    else:
        conn.execute('BEGIN')
        try:
            yield
        finally:
            # sqlite3.Connection.commit()/rollback() are no-ops in autocommit mode.
            if conn.in_transaction:
                conn.execute('ROLLBACK')


def _live(conn, operation, *, projector_version, cursor, **fields):
    try:
        query = _descriptor(operation, projector_version=projector_version, source='live', as_of=None, **fields)
        token = _decode(cursor)
        with _transaction(conn), ExitStack() as scope:
            prefix = _position(index.anchor(conn, projector_version=projector_version))
            tip = conn.execute('SELECT rowid,event_id,event_hash FROM events ORDER BY rowid DESC LIMIT 1').fetchone()
            first = conn.execute('SELECT event_id,event_hash FROM events ORDER BY rowid LIMIT 1').fetchone()
            genesis = dict(zip(('event_id', 'event_hash'), first or (None, None)))
            try:
                snapshot = storage._read_snapshot(conn, projector_version, scope=scope)
            except ValueError as exc:
                raise index.Unavailable('invalid_projection') from exc
            return _page(conn, query, token, snapshot, prefix, _position(tip or (0, None, None)), genesis)
    except _Invalid as error:
        return {'status': str(error)}
    except index.Unavailable as error:
        return {'status': 'unavailable', 'reason': str(error)}
    except (sqlite3.DatabaseError, integrity.IntegrityError, UnicodeError, KeyError, TypeError):
        return {'status': 'unavailable', 'reason': 'invalid_index'}


def list_subjects(conn, *, projector_version, lifecycle='all', page_size=100, cursor=None):
    return _live(conn, 'list_subjects', projector_version=projector_version, lifecycle=lifecycle,
                 page_size=page_size, cursor=cursor)


def list_mentions(conn, *, projector_version, subject_id=None, lifecycle='all', page_size=100, cursor=None):
    return _live(conn, 'list_mentions', projector_version=projector_version, lifecycle=lifecycle,
                 page_size=page_size, cursor=cursor, subject_id=subject_id)


def find_mention(conn, *, text, mode, projector_version, subject_id=None, lifecycle='all',
                 page_size=100, cursor=None):
    return _live(conn, 'find_mention', projector_version=projector_version, lifecycle=lifecycle,
                 page_size=page_size, cursor=cursor, subject_id=subject_id, text=text, mode=mode)


def list_properties(conn, *, projector_version, subject_id=None, lifecycle='all', page_size=100, cursor=None):
    return _live(conn, 'list_properties', projector_version=projector_version, lifecycle=lifecycle,
                 page_size=page_size, cursor=cursor, subject_id=subject_id)


def list_beliefs(conn, *, projector_version, subject_id=None, property_id=None, lifecycle='all',
                 page_size=100, cursor=None):
    return _live(conn, 'list_beliefs', projector_version=projector_version, lifecycle=lifecycle,
                 page_size=page_size, cursor=cursor, subject_id=subject_id, property_id=property_id)


def read_details(conn, *, projector_version, handle):
    require_discovery_projector(projector_version=projector_version)
    if (not isinstance(handle, dict) or handle.get('projector_version') != projector_version
            or handle.get('source') != 'live' or not isinstance(handle.get('belief_id'), str)):
        raise ValueError('invalid discovery handle')
    with _transaction(conn), ExitStack() as scope:
        try:
            prefix = _position(index.anchor(conn, projector_version=projector_version))
        except index.Unavailable as error:
            return {'status': 'unavailable', 'reason': str(error)}
        if prefix != handle.get('prefix'):
            return {'status': 'restart_required', 'prefix': prefix}
        bid = handle['belief_id']
        snapshot = storage._read_snapshot(conn, projector_version, scope=scope)
        belief = snapshot.belief(bid)
        if belief is None:
            raise KeyError(bid)
        candidates = (dict(live=belief['claim_candidates'], retained=[]) if projector_version == '2'
                      else storage._candidate_sets(conn, snapshot, belief, projector_version,
                                                   separate_live=True))
        tip = conn.execute('SELECT max(rowid) FROM events').fetchone()[0] or 0
        return dict(status='ok', prefix=prefix, stale=tip > prefix['log_position'],
                    belief=belief, **candidates)


def replay_discovery(raw_log, *, as_of, projector_version, query, cursor=None):
    """Replay the full raw log and evaluate the selected prefix in memory only."""
    require_discovery_projector(projector_version=projector_version)
    if (not isinstance(query, dict) or 'operation' not in query or not set(query) <=
            {'operation', 'lifecycle', 'page_size', 'subject_id', 'property_id', 'text', 'mode'}):
        return {'status': 'invalid_query'}
    try:
        descriptor = _descriptor(**query, source='replay', as_of=as_of, projector_version=projector_version)
        token = _decode(cursor)
        pairs = list(raw_log)
        if projector_version == '4':
            snapshot = raw_projection.project_snapshot(pairs, as_of=as_of, projector_version=projector_version)
        else:
            checked = [(env, integrity.decode_recorded(env, body, projector_version=projector_version))
                       for env, body in pairs]
            snapshot = projection.project_snapshot(list(integrity.verified_log(checked)), as_of, projector_version)

        def position(count):
            if not count:
                return _position((0, None, None))
            env = pairs[count-1][0]
            return _position((count, env.event_id, env.event_hash))

        genesis = position(min(1, len(pairs)))
        del genesis['log_position']
        with closing(sqlite3.connect(':memory:')) as memory:
            # No Layer A or profile inventory is needed in the ephemeral query database.
            ddl = joint_schema._DISCOVERY.read_text(encoding='utf-8')
            for statement in storage._schema_statements(ddl):
                if 'CREATE INDEX idx_o3_event_profile' not in statement:
                    memory.execute(statement)
            for name, rows in index.membership(snapshot, projector_version=projector_version).items():
                if rows:
                    marks = ','.join('?' for _ in rows[0])
                    memory.executemany(f'INSERT INTO o3_{name} VALUES ({marks})', rows)
            return _page(memory, descriptor, token, snapshot, position(snapshot.log_position),
                         position(len(pairs)), genesis)
    except _Invalid as error:
        return {'status': str(error)}
