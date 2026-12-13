"""NEW O2/O9 cases from draft 33 bound to real operations, plus NEW ADR 0037 A1–A9 cases."""
import inspect

import pytest


O2 = {
    'list_subjects': ({'projector_version'},
        {'lifecycle': 'all', 'page_size': 100, 'cursor': None}),
    'list_mentions': ({'projector_version'},
        {'subject_id': None, 'lifecycle': 'all', 'page_size': 100, 'cursor': None}),
    'find_mention': ({'text', 'mode', 'projector_version'},
        {'subject_id': None, 'lifecycle': 'all', 'page_size': 100, 'cursor': None}),
    'list_properties': ({'projector_version'},
        {'subject_id': None, 'lifecycle': 'all', 'page_size': 100, 'cursor': None}),
    'list_beliefs': ({'projector_version'},
        {'subject_id': None, 'property_id': None, 'lifecycle': 'all',
         'page_size': 100, 'cursor': None}),
}


@pytest.mark.parametrize('name', tuple(O2))
def test_o2_declared_inputs_are_keyword_only_and_selection_is_required(o3_operations, name):
    parameters = inspect.signature(o3_operations[name]).parameters
    required, optional = O2[name]
    for key in required | optional.keys():
        assert parameters[key].kind is inspect.Parameter.KEYWORD_ONLY
    for key in required:
        assert parameters[key].default is inspect.Parameter.empty
    for key, value in optional.items():
        assert parameters[key].default == value
        assert type(parameters[key].default) is type(value)


@pytest.mark.parametrize('name', tuple(O2))
def test_o2_omitted_projector_refuses_before_connection_access(o3_operations, name):
    accesses = []

    class NoConnectionAccess:
        def __getattribute__(self, attribute):
            accesses.append(attribute)
            raise AssertionError('connection accessed before selector refusal')

    supplied = {'text': 'synthetic', 'mode': 'exact'} if name == 'find_mention' else {}
    # A required keyword-only argument must fail Python argument binding.
    with pytest.raises(TypeError):
        o3_operations[name](NoConnectionAccess(), **supplied)
    assert accesses == []


def test_o9_replay_requires_explicit_keyword_inputs(replay_discovery):
    parameters = inspect.signature(replay_discovery).parameters
    for name in ('as_of', 'projector_version', 'query'):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert parameters[name].default is inspect.Parameter.empty
    assert parameters['cursor'].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters['cursor'].default is None


def test_o9_omitted_projector_does_not_iterate_raw_log(replay_discovery):
    iterations = []

    class NoLogRead:
        def __iter__(self):
            iterations.append(True)
            raise AssertionError('raw log read before selector refusal')

    # query is intentionally opaque: omitted selector must refuse before its use.
    with pytest.raises(TypeError):
        replay_discovery(NoLogRead(), as_of='2026-10-28T12:00:00Z', query=object())
    assert iterations == []

from contextlib import closing
import base64
import json
import sqlite3

from nyx import discovery_index, storage
from test_discovery_membership import history
from test_reducer_boundary import T2


@pytest.fixture
def o3_operations():
    from nyx import discovery
    return {name: getattr(discovery, name) for name in O2}


@pytest.fixture
def replay_discovery():
    from nyx.discovery import replay_discovery
    return replay_discovery


@pytest.fixture(params=['2','3','4'])
def ready(tmp_path, request):
    from nyx import discovery
    version = request.param
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors={version})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in history():
            storage.safe_append_event(db, *pair, '2')
            storage.materialize_pending(db, T2, '2')
            if version != '2':
                storage.materialize_pending(db, T2, version)
        with closing(storage.open_readonly(path)) as reader:
            yield discovery, reader, db, version


@pytest.mark.parametrize('name', tuple(O2))
def test_unsupported_before_work(name, o3_operations):
    extra = {'text': 'x', 'mode': 'exact'} if name == 'find_mention' else {}
    for version in ('0','1','5',None,4):
        with pytest.raises(ValueError):
            o3_operations[name](object(), projector_version=version, **extra)


def test_typed_traversal_and_exact_keys(ready):
    api, reader, db, version = ready
    kwargs = dict(projector_version=version)
    before = tuple(db.iterdump())
    assert [i['subject_id'] for i in api.list_subjects(reader, **kwargs)['items']] == ['first','second']
    assert len(api.list_mentions(reader, subject_id='first', **kwargs)['items']) == 1
    assert api.list_properties(reader, **kwargs)['items'] == [{'property_id': 'RAM'}]
    assert api.list_properties(reader, subject_id='absent', **kwargs)['status'] == 'unknown_scope'
    assert api.list_beliefs(reader, property_id='missing', **kwargs)['items'] == []
    item = api.list_beliefs(reader, subject_id='second', **kwargs)['items'][0]
    details = api.read_details(reader, handle=item['handle'], **kwargs)
    assert len(details['live']) == 2 and details['retained'] == []
    assert tuple(db.iterdump()) == before and reader.total_changes == 0
    assert not reader.in_transaction
    with pytest.raises(ValueError):
        api.list_subjects(db, **kwargs)


def test_pages_bind_every_field(ready):
    api, reader, _, version = ready
    kwargs = dict(text='e\u0301_%', mode='prefix', page_size=1, projector_version=version)
    page = api.find_mention(reader, **kwargs)
    assert page['returned_count'] == 1 and not page['end']
    token = page['next_cursor']
    assert '=' not in token
    last = api.find_mention(reader, cursor=token, **kwargs)
    assert last['end'] and last['next_cursor'] is None
    assert [i['mention_id'] for i in page['items'] + last['items']] == ['first','second']
    for change in (dict(text='é'), dict(mode='exact'), dict(page_size=2), dict(lifecycle='current'),
                   dict(subject_id='first')):
        assert api.find_mention(reader, cursor=token, **(kwargs | change))['status'] == 'invalid_cursor'
    for token2 in (token + '=', '!', '', {}, False):
        assert api.find_mention(reader, cursor=token2, **kwargs)['status'] == 'invalid_cursor'
    raw = json.loads(base64.urlsafe_b64decode(token + '=' * (-len(token) % 4)))
    for altered in (raw | {'extra': 0}, raw | {'last_key': ['00','00']},
                    raw | {'prefix': raw['prefix'] | {'log_position': True}}):
        bad = base64.urlsafe_b64encode(json.dumps(altered, sort_keys=True, separators=(',', ':'),
                                                ensure_ascii=False).encode()).decode().rstrip('=')
        assert api.find_mention(reader, cursor=bad, **kwargs)['status'] == 'invalid_cursor'


def test_literal_limits_and_history(ready):
    api, reader, _, version = ready
    kwargs = dict(projector_version=version)
    for bad in (0, True, 1001, 1.0, '1'):
        assert api.list_subjects(reader, page_size=bad, **kwargs)['status'] == 'invalid_page_size'
    for bad in ('', '\ud800', None):
        assert api.find_mention(reader, text=bad, mode='exact', **kwargs)['status'] == 'invalid_query'
    for text in ('é_%😀', 'E', '%', '_'):
        assert api.find_mention(reader, text=text, mode='prefix', **kwargs)['items'] == []
    pairs = history()
    result = api.replay_discovery(pairs, query={'operation':'list_mentions'},
                                  as_of=pairs[0][0].recorded_at, **kwargs)
    assert result['returned_count'] == 1 and result['stale']
    assert result['query']['source'] == 'replay'
    full = api.replay_discovery(pairs, query={'operation':'list_mentions'}, as_of=T2, **kwargs)
    assert full['items'] == api.list_mentions(reader, **kwargs)['items']
    assert not full['stale']


def test_concurrent_append_then_publication_restart(ready):
    from nyx import events
    from test_reducer_boundary import event, mention
    api, reader, db, version = ready
    kwargs = dict(projector_version=version, page_size=1)
    first = api.list_beliefs(reader, **kwargs)
    cursor = first['next_cursor']
    handle = first['items'][0]['handle']
    pair = event(events.ENTITY_MENTION_RECORDED, mention('three', 'three'), 5, history()[-1],
                 recorded_at=history()[-1][0].recorded_at)
    storage.safe_append_event(db, *pair, '2')
    assert api.list_beliefs(reader, cursor=cursor, **kwargs)['stale']
    observed = []
    def publish(sql):
        if 'FROM o3_beliefs b' in sql and not observed:
            observed.append(storage.materialize_pending(db, T2, version))
    reader.set_trace_callback(publish)
    prior = api.list_beliefs(reader, cursor=cursor, **kwargs)
    reader.set_trace_callback(None)
    assert observed == [1]
    assert prior['status'] == 'ok' and prior['stale'] and prior['prefix'] == first['prefix']
    assert api.list_beliefs(reader, cursor=cursor, **kwargs)['status'] == 'restart_required'
    assert api.read_details(reader, handle=handle, projector_version=version)['status'] == 'restart_required'


def test_cold_readonly_scope_and_replay_corruption(ready):
    from dataclasses import replace
    from nyx import integrity
    api, reader, db, version = ready
    log = history()
    env, body = log[-1]
    with pytest.raises(integrity.IntegrityError):
        api.replay_discovery([*log[:-1], (env, replace(body, ciphertext='{}'))],
                             as_of=log[0][0].recorded_at, projector_version=version,
                             query={'operation':'list_mentions'})
    with db:
        db.execute("UPDATE o3_mentions SET text_bytes=? WHERE mention_id='first' AND projector_version=?",
                   (b'changed', version))
    assert api.list_mentions(reader, projector_version=version)['status'] == 'unavailable'


def test_autocommit_reader_releases_only_owned_snapshot(ready):
    api, reader, db, version = ready
    reader.autocommit = True
    assert api.list_subjects(reader, projector_version=version)['status'] == 'ok'
    assert not reader.in_transaction
    reader.execute('BEGIN')
    reader.execute('SAVEPOINT caller')
    assert api.list_subjects(reader, projector_version=version)['status'] == 'ok'
    reader.execute('ROLLBACK TO caller')
    reader.execute('RELEASE caller')
    assert reader.in_transaction
    reader.execute('ROLLBACK')


def test_distinct_property_before_page_and_unicode_prefix(ready):
    api, reader, _, version = ready
    result = api.list_properties(reader, projector_version=version, page_size=1)
    assert result['items'] == [{'property_id': 'RAM'}] and result['end']
    result = api.list_properties(reader, subject_id='second', projector_version=version, page_size=1)
    assert result['items'] == [{'property_id': 'RAM'}] and result['end']
    assert api.find_mention(reader, text='e\u0301_%😀', mode='prefix', projector_version=version)['returned_count'] == 2
    assert api._successor(b'\x61\xff') == b'b' and api._successor(b'\xff') is None


def test_replay_cursor_tied_cutoff_and_suffix(ready):
    from nyx import events
    from test_reducer_boundary import event, mention
    api, _, _, version = ready
    log = history()
    args = dict(projector_version=version, query={'operation':'list_mentions','page_size':1},
                as_of=log[1][0].recorded_at)
    first = api.replay_discovery(log[:2], **args)
    cursor = first['next_cursor']
    second = api.replay_discovery(log, cursor=cursor, **args)
    assert second['stale'] and second['items'][0]['mention_id'] == 'second'
    tied = event(events.ENTITY_MENTION_RECORDED, mention('tie','tie'), 3, log[1], recorded_at=args['as_of'])
    assert api.replay_discovery([*log[:2], tied], cursor=cursor, **args)['status'] == 'restart_required'


def test_scoped_discovery_drops_nodes_before_cyclic_collection(ready, monkeypatch):
    from copy import deepcopy
    import gc
    import weakref
    from nyx import merkle

    api, reader, _, version = ready
    reader.autocommit = True
    reader.execute('SAVEPOINT own')
    # An ordinary lazy snapshot in the same caller transaction must keep
    # working, including its cached node identity, through scoped cleanup.
    held = storage._read_snapshot(reader, version)
    root = held.roots['beliefs']
    resolved = root.resolve()
    assert deepcopy(root).resolve() is resolved
    captured = []
    decode = merkle.decode

    def track(raw, digest, loader):
        node = decode(raw, digest, loader)
        captured.append((weakref.ref(node), weakref.ref(loader)))
        return node

    def released():
        assert captured
        assert not any(node() is not None for node, _ in captured)
        assert not any(loader() is not None for _, loader in captured)
        assert reader.in_transaction and reader.total_changes == 0
        assert root.resolve() is resolved
        captured.clear()

    monkeypatch.setattr(merkle, 'decode', track)
    active = gc.isenabled()
    gc.disable()
    try:
        page = api.list_beliefs(reader, subject_id='second', projector_version=version)
        released()
        handle = page['items'][0]['handle']
        detail = api.read_details(reader, projector_version=version, handle=handle)
        released()
        assert len(detail['live']) == 2 and detail['belief'] == held.belief(handle['belief_id'])
        captured.clear()

        # Refuse after decoding a real page, inside the caller's transaction.
        original = api._page

        def refuse(*args, **kwargs):
            original(*args, **kwargs)
            raise ValueError('synthetic page failure')

        with monkeypatch.context() as patch:
            patch.setattr(api, '_page', refuse)
            with pytest.raises(ValueError, match='synthetic page failure'):
                api.list_subjects(reader, projector_version=version)
            released()
        with pytest.raises(KeyError):
            api.read_details(reader, projector_version=version, handle=dict(handle, belief_id='absent'))
        released()
        assert api.read_details(reader, projector_version=version, handle=handle) == detail
        released()
    finally:
        if active:
            gc.enable()
        reader.execute('ROLLBACK TO own')
        reader.execute('RELEASE own')
    assert not reader.in_transaction
