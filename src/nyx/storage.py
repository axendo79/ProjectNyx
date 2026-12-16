"""Layer A storage — the append-only Reality Layer, and derived-table access.

spec/NYX_ARCHITECTURE.md §1 (substrate, write path) and
spec/NYX_V0_IMPLEMENTATION.md §4 (schema). The append is THE durable commit
(Invariant 8) — everything else is a reconstructible derivative.

Append-only is engine-enforced (UPDATE/DELETE triggers in schema.sql), not a
convention (Invariant 1). `append_submission` assigns ordinary writer positions;
`safe_append_event` preserves low-level exact-pair integrity checks. Both use the
same locked insertion helpers for envelope, payload and append freshness.
Version 0 uses entity_event_index; versions 1/2 use identity_event_index and
belief_event_index. Derived publication and its progress commit separately.
"""

from __future__ import annotations

import json
import re
import sqlite3
import warnings
from functools import partial
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import hashing, projection, committed, committed_storage, forward, integrity, writer
from .events import Envelope, Payload
from . import merkle, raw_projection
from .projection import _instant
from .reducer import EventDelta, RECORD_KINDS, SUPPORTED_EVENTS

# schema.sql lives at the repo root: src/nyx/storage.py -> parents[2].
_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema.sql"

_EVENT_COLUMNS = (
    "event_id", "idempotency_key", "schema_version", "event_type",
    "occurred_at", "recorded_at", "source", "source_class", "origin_type",
    "payload_hash", "entity_refs", "prev_event_hash", "event_hash",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


DATABASE_SCHEMA_VERSION = 6  # ADR 0036 V6. Existing versions 4 and 5 remain supported.
_RELATION_DDL = "CREATE TABLE candidate_relations (\n    projector_version TEXT NOT NULL,\n    target_candidate_id TEXT NOT NULL,\n    event_id TEXT NOT NULL,\n    relation TEXT NOT NULL CHECK (relation IN ('corrected_by','replaced_by','expired_at')),\n    log_position INTEGER NOT NULL CHECK (log_position > 0),\n    PRIMARY KEY (projector_version, target_candidate_id, event_id)\n);"
# Initialization diagnostics, not an identity or compatibility signal.
CREATED_BY = "nyx/0.0.0"


class SchemaCompatibilityError(RuntimeError):
    """ADR 0011 refusal, with a stable classification for diagnostics."""

    def __init__(self, reason: str, detail: str):
        self.reason = reason
        super().__init__(f"{reason}: {detail}")


# Ignore comments, whitespace, keyword case and identifier quoting when
# comparing CHECK expressions. Quoted text must not supply decoy constraints.
_SQL_TOKEN = re.compile(
    r"--[^\n]*|/\*.*?\*/|'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|"
    r"`(?:``|[^`])*`|\[[^\]]*\]|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|[^\s]",
    re.DOTALL,
)


def _check_constraints(sql: str) -> list[tuple[str, ...]]:
    tokens = [m.group() for m in _SQL_TOKEN.finditer(sql)
              if not m.group().startswith(("--", "/*"))]
    checks = []
    for index, token in enumerate(tokens):
        if token.lower() != "check" or tokens[index + 1:index + 2] != ["("]:
            continue
        depth = 1
        expression = []
        for part in tokens[index + 2:]:
            if part == "(":
                depth += 1
            elif part == ")":
                depth -= 1
            if depth == 0:
                break
            if part.startswith(('"', "`", "[")):
                part = part[1:-1]
            expression.append(part if part.startswith("'") else part.lower())
        if depth:
            raise SchemaCompatibilityError("malformed_metadata", "unterminated CHECK constraint")
        checks.append(tuple(expression))
    return sorted(checks)


class BackdatedRecordingError(ValueError):
    """ADR 0010: a new event cannot precede the log tip's recording time."""


def _validate_schema(conn: sqlite3.Connection) -> None:
    """Inspect metadata without modifying it (ADR 0011)."""
    _validate_metadata(conn, (4, 5, 6))


def _validate_metadata(conn, supported):
    meta = conn.execute(
        "SELECT type, sql FROM sqlite_master WHERE name = 'schema_meta'"
    ).fetchone()
    if meta is None:
        raise SchemaCompatibilityError("missing_metadata", "schema_meta is absent")
    if meta[0] != "table":
        raise SchemaCompatibilityError("malformed_metadata", "schema_meta is not a table")
    columns = conn.execute("PRAGMA table_xinfo(schema_meta)").fetchall()
    if [column[1] for column in columns] != ["id", "version", "created_at", "created_by"]:
        raise SchemaCompatibilityError("malformed_metadata", "schema_meta must have four fields")
    if any(column[6] != 0 for column in columns):
        raise SchemaCompatibilityError("malformed_metadata", "generated metadata columns are prohibited")
    if _check_constraints(meta[1]) != sorted([
        ("id", "=", "1"),
        ("typeof", "(", "version", ")", "=", "'integer'", "and", "version", ">", "0"),
    ]):
        raise SchemaCompatibilityError("malformed_metadata", "invalid schema_meta CHECK constraints")
    count = conn.execute("SELECT count(*) FROM schema_meta").fetchone()[0]
    if count != 1:
        raise SchemaCompatibilityError("malformed_metadata", "schema_meta must contain exactly one row")
    row = conn.execute(
        "SELECT id, version, created_at, created_by, typeof(id), typeof(version), "
        "typeof(created_at), typeof(created_by) FROM schema_meta"
    ).fetchone()
    identifier, version, created_at, created_by, *types = row
    if types != ["integer", "integer", "text", "text"] or identifier != 1:
        raise SchemaCompatibilityError("malformed_metadata", "invalid ID or metadata storage types")
    if version == 0:
        raise SchemaCompatibilityError("zero_version", "explicit schema version zero is unsupported")
    if version < 0:
        raise SchemaCompatibilityError("malformed_metadata", "schema version must be positive")
    if version not in supported:
        raise SchemaCompatibilityError("unsupported_version", f"unsupported schema version {version}")
    expected_columns = [("INTEGER", 0, 1), ("INTEGER", 1, 0), ("TEXT", 1, 0), ("TEXT", 1, 0)]
    if [(col[2].upper(), col[3], col[5]) for col in columns] != expected_columns:
        raise SchemaCompatibilityError("malformed_metadata", "invalid schema_meta column definitions")


def _schema_statements(script: str):
    """Keep trigger bodies intact without executescript's implicit COMMIT."""
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            yield statement
            statement = ""
    # A trailing comment is harmless; execute also rejects incomplete SQL.
    if statement.strip():
        yield statement


def init_db(db_path: str | Path, create: bool = False, *,
            clock=None, threshold=None, report_policy=None, indexed_projectors=None) -> sqlite3.Connection:
    """Validate each new connection; initialize only with explicit authorization.

    ADR 0011: no migration, repair, auto-stamping, or identity monitoring.
    Existing databases are opened without SQLite's implicit file creation.
    Holds sole-writer ownership until close. Clock/threshold overrides are test
    seams only; production uses writer.MAX_CLOCK_SKEW, never runtime settings.
    """
    from .report_policy import ReportDeployment, PolicySnapshot, ReportPolicyError
    if indexed_projectors is not None:
        if not isinstance(indexed_projectors, (set, frozenset)) or not indexed_projectors <= {'2', '3', '4'}:
            raise ValueError('indexed_projectors must be an explicit set of discovery projectors')
        indexed_projectors = frozenset(indexed_projectors)
    if create and indexed_projectors is None:
        raise ValueError('schema 6 requires explicit indexed_projectors')
    if isinstance(db_path, ReportDeployment):
        return db_path.open_writer(create=create, clock=clock, threshold=threshold, indexed_projectors=indexed_projectors)
    if report_policy is not None and not isinstance(report_policy, PolicySnapshot):
        raise ReportPolicyError('deployment: expected validated immutable policy snapshot')
    uri = Path(db_path).resolve().as_uri() + ("?mode=rwc" if create else "?mode=rw")
    owner = writer.acquire(db_path)
    try:
        conn = sqlite3.connect(uri, uri=True,
                               factory=partial(writer.WriterConnection, report_policy=report_policy))
    except BaseException:
        owner.close()
        raise
    conn.owner_lock = owner
    conn.clock = writer.clock_now if clock is None else clock
    conn.threshold = writer.MAX_CLOCK_SKEW if threshold is None else threshold
    try:
        if not isinstance(conn.threshold, timedelta) or conn.threshold < timedelta(0):
            raise ValueError("writer threshold must be a nonnegative timedelta")
        if create:
            emptiness_sql = (
                "SELECT count(*) FROM sqlite_master "
                "WHERE type IN ('table','index','view','trigger') "
                r"AND name NOT LIKE 'sqlite\_%' ESCAPE '\'"
            )
            if conn.execute(emptiness_sql).fetchone()[0]:
                raise SchemaCompatibilityError("nonempty_database", "fresh initialization requires an empty database")
            # WAL cannot be selected inside a transaction. Do it before creating
            # any schema, so a configuration failure cannot leave committed DDL.
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("BEGIN IMMEDIATE")
            # Recheck under the write lock before creating anything.
            if conn.execute(emptiness_sql).fetchone()[0]:
                raise SchemaCompatibilityError("nonempty_database", "fresh initialization requires an empty database")
            from . import joint_schema
            joint_schema.create_layout(conn)
            _validate_schema(conn)
            conn.commit()
        else:
            # One consistent read transaction for row count and metadata inspection.
            conn.execute("BEGIN")
            _validate_schema(conn)
            conn.commit()
        version = conn.execute('SELECT version FROM schema_meta').fetchone()[0]
        if version == 6 and indexed_projectors is None:
            raise ValueError('schema 6 requires explicit indexed_projectors')
        if version != 6 and indexed_projectors:
            raise SchemaCompatibilityError('schema_requires_migration', 'discovery requires schema 6')
        conn._indexed_projectors = indexed_projectors if version == 6 else None
        conn.reconciled = False
        return conn
    except BaseException:
        conn.rollback()
        conn.close()
        raise


class ReadOnlyConnection(sqlite3.Connection):
    """Connection opened by open_readonly with SQLite write prevention."""


def open_readonly(db_path: str | Path) -> sqlite3.Connection:
    """Open an existing store read-only and run the unchanged schema validator.

    mode=ro protects the database; query_only and the authorizer also refuse
    temporary writes, attachments and attempts to change connection pragmas.
    The caller owns the connection lifetime and any subsequent read transaction.
    """
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, factory=ReadOnlyConnection)
    try:
        conn.execute("PRAGMA query_only=ON")
        conn.set_authorizer(_readonly_authorizer)
        conn.execute("BEGIN")
        _validate_schema(conn)
        conn.commit()
        return conn
    except BaseException:
        conn.close()
        raise


def _readonly_authorizer(action, arg1, arg2, database, trigger):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION,
                  sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and (
        (arg2 is None and arg1.lower() in ("query_only", "schema_version", "user_version", "database_list"))
        or arg1.lower() in ("table_info", "table_xinfo", "index_info", "index_xinfo", "index_list")
    ):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def read_store_metadata(conn: sqlite3.Connection) -> dict:
    """Stored schema, event count and versions with persisted rows (not registry entries).

    Presence includes append-side indexes and retained materializations, even
    when a version has no published progress yet. No replay or content audit.
    """
    if not conn.in_transaction:
        with _read_transaction(conn):
            return read_store_metadata(conn)
    tables = [table for table, _ in _RECORD_TABLES.values()]
    tables += ["derived_progress", "identity_event_index", "belief_event_index",
               "committed_roots", "committed_nodes"]
    versions = {row[0] for row in conn.execute(" UNION ".join(
        f"SELECT projector_version FROM {table}" for table in tables))}
    if conn.execute("SELECT EXISTS(SELECT 1 FROM resolved_beliefs) OR "
                    "EXISTS(SELECT 1 FROM entity_event_index)").fetchone()[0]:
        versions.add("0")
    return {"schema_version": conn.execute("SELECT version FROM schema_meta").fetchone()[0],
            "event_count": conn.execute("SELECT count(*) FROM events").fetchone()[0],
            "projector_versions": sorted(versions)}


def read_projection_status(conn: sqlite3.Connection, projector_version: str = "0") -> dict:
    """Disclose stored applied progress against the full log tip, without replay.

    Legacy rows without a checkpoint have unknown freshness. Their timestamps
    and lineage are not substitutes for an applied position (ADR 0014).
    """
    _registered_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if not conn.in_transaction:
        with _read_transaction(conn):
            return read_projection_status(conn, projector_version)
    row = conn.execute(
        "SELECT d.log_position,d.event_id,e.event_id FROM derived_progress d "
        "LEFT JOIN events e ON e.rowid=d.log_position WHERE d.projector_version=?",
        (projector_version,)).fetchone()
    latest = conn.execute("SELECT rowid,event_id,event_hash FROM events ORDER BY rowid DESC LIMIT 1").fetchone()
    progress = None if row is None else {"projector_version": projector_version,
        "log_position": row[0], "event_id": row[1]}
    freshness = None if latest is None else dict(zip(("log_position", "event_id", "event_hash"), latest))
    if projector_version == "0":
        present = bool(conn.execute("SELECT EXISTS(SELECT 1 FROM resolved_beliefs)").fetchone()[0])
    else:
        tables = [table for table, _ in _RECORD_TABLES.values()] + ["committed_roots"]
        present = any(conn.execute(f"SELECT EXISTS(SELECT 1 FROM {table} WHERE projector_version=?)",
                                  (projector_version,)).fetchone()[0] for table in tables)
    if projector_version == "0" and row is None and present:
        return {"stale": None, "freshness_state": "unknown", "derived_progress": None,
                "append_freshness": freshness, "freshness_scope": "log",
                "reason": "legacy materialization has no recorded applied progress"}
    stale = projection.is_stale(None if row is None else row[0],
        None if latest is None else latest[0], record_present=present or row is not None,
        progress_valid=row is None or row[1] == row[2])
    return {"stale": stale, "freshness_state": "stale" if stale else "fresh",
            "derived_progress": progress, "append_freshness": freshness, "freshness_scope": "log"}


def last_event_hash(conn: sqlite3.Connection) -> str | None:
    """Return the most recently appended event_hash (chain tip), or None if empty.
    Fold/insertion order is rowid (§1)."""
    row = conn.execute("SELECT event_hash FROM events ORDER BY rowid DESC LIMIT 1").fetchone()
    return row[0] if row else None


@contextmanager
def _write_transaction(conn):
    """Pair an explicit SQLite BEGIN with SQL completion in every driver mode."""
    if conn.in_transaction:
        raise RuntimeError("write requires its own transaction")
    conn.execute("BEGIN IMMEDIATE")
    try:
        # Append, publication and rebuild share this boundary. A plain
        # connection has no enrollment configuration, even for an empty set.
        if (not isinstance(conn, writer.WriterConnection) or conn.owner_lock is None
                or conn.owner_lock.closed or getattr(conn, 'indexed_projectors', None) is None):
            if conn.execute("SELECT version FROM schema_meta").fetchone()[0] == 6:
                raise RuntimeError("configured schema 6 owner required")
        yield
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _require_reconciled(conn):
    """An existing publication cannot be silently disabled by an empty selection."""
    desired = getattr(conn, 'indexed_projectors', None)
    if desired is None:
        return
    if desired and not conn.reconciled:
        raise RuntimeError('explicit discovery reconciliation required')
    ready = {v for v, in conn.execute('SELECT projector_version FROM o3_builds')}
    if ready != desired:
        raise RuntimeError('discovery configuration differs from ready publications')
    if desired:
        from . import discovery_index
        for selected in desired:
            try:
                discovery_index.anchor(conn, projector_version=selected)
            except discovery_index.Unavailable as error:
                if str(error) != 'unsupported_log_profile':
                    raise


def safe_append_event(conn: sqlite3.Connection, envelope: Envelope, payload: Payload,
                      projector_version: str = "0") -> bool:
    """Append a validated retained pair and freshness in one transaction.

    Return False only for an identical recorded retry. Reused IDs or idempotency
    keys with different contents refuse; they are not silently ignored.

    Idempotency is enforced by the unique index on idempotency_key. Formerly
    `safe_write_jsonl` under the superseded flat-JSONL design (spec/HANDOFF_2026-07-11.md).
    """
    integrity.check_submission_profile(envelope, payload, projector_version=projector_version)
    _registered_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if projector_version in ("1", "2", "3", "4"):
        return _append_stage_two(conn, envelope, payload, projector_version)
    if conn.in_transaction:
        raise RuntimeError("append requires its own transaction")
    with _write_transaction(conn):
        return _append_legacy_locked(conn, envelope, payload)


def _append_legacy_locked(conn, envelope, payload, before_insert=None):
    if _is_recorded_retry(conn, envelope, payload):
        return False
    _require_reconciled(conn)
    data = integrity.decode_payload(envelope, payload)
    from .report_policy import guard
    guard(conn, envelope, data, projector_version='0')
    if envelope.event_type not in projection._VALUE_SETTING:
        raise NotImplementedError(f"append handler for {envelope.event_type!r} not implemented")
    integrity.validate_legacy_submission(data)
    # Refuse unworked origin semantics before the append-only commit (ADR 0004).
    # Both ordinary submissions and safe_append_event share this boundary.
    projection._state_for_origin(envelope.origin_type)
    previous = conn.execute(
        "SELECT event_hash, recorded_at FROM events ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    recorded_at = _instant(envelope.recorded_at, "recorded_at")
    if previous and recorded_at < _instant(previous[1], "recorded_at"):
        raise BackdatedRecordingError(
            f"recorded_at {envelope.recorded_at!r} precedes previous event {previous[1]!r}"
        )
    if envelope.prev_event_hash != (None if previous is None else previous[0]):
        raise integrity.IntegrityError("event was built against a different append position")
    if before_insert is not None:
        before_insert()
    conn.execute(
        f"INSERT INTO events ({','.join(_EVENT_COLUMNS)}) VALUES ({','.join('?' for _ in _EVENT_COLUMNS)})",
        tuple(getattr(envelope, col) for col in _EVENT_COLUMNS))
    # Payloads are keyed by event ID, not content hash (ADR 0007). Conflicting
    # identities have already refused under the same write lock.
    conn.execute(
        "INSERT INTO payloads (event_id, payload_hash, canonical_entity_id, ciphertext, redacted) "
        "VALUES (?,?,?,?,?)",
        (payload.event_id, payload.payload_hash, payload.canonical_entity_id,
         payload.ciphertext, int(payload.redacted)),
    )
    # Synchronous stale-read index, keyed by the belief's entity (§1/§4). For the
    # skeleton the belief_id stands in as the entity key (one belief, no graph yet).
    entity_id = data["belief_id"]
    conn.execute(
        "INSERT INTO entity_event_index (entity_id, latest_event_id, latest_event_hash, updated_at) "
        "VALUES (?,?,?,?) "
        "ON CONFLICT(entity_id) DO UPDATE SET "
        "latest_event_id=excluded.latest_event_id, "
        "latest_event_hash=excluded.latest_event_hash, updated_at=excluded.updated_at",
        (entity_id, envelope.event_id, envelope.event_hash, _now_iso()),
    )
    return True


def append_submission(conn, request, projector_version):
    """Assign positions only for a new semantic request; return the committed pair.

    Low-level exact-pair appends remain separate integrity boundaries. This is
    the ordinary writer path, with both clock checks under the append lock.
    New requests require derived progress at the log tip; this path never
    publishes on behalf of its caller. Committed retries need no publication.
    """
    writer.preflight(request, projector_version=projector_version)
    _registered_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    data = writer.validate_request(request)
    if not isinstance(conn, writer.WriterConnection) or conn.owner_lock is None:
        raise RuntimeError("ordinary append requires the owning writer connection")
    envelope, payload = request
    key = hashing.idempotency_key(json.loads(envelope.source)["actor_id"], envelope.occurred_at, data)
    with conn.append_lock:
        if conn.in_transaction:
            raise RuntimeError("append requires its own transaction")
        with _write_transaction(conn):
            writer.preflight(request, projector_version=projector_version)
            if projector_version == "4":
                retained = _matching_submission(conn, request, key, projector_version=projector_version)
                if retained is not None:
                    return retained
            rows = conn.execute("SELECT event_id FROM events WHERE event_id=? OR idempotency_key=?",
                                (envelope.event_id, key)).fetchall()
            if rows:
                stored = _recorded_pair(conn, rows[0][0])
                if len(rows) != 1 or writer.semantic_contents(*stored) != writer.semantic_contents(*request):
                    raise integrity.IntegrityError("retry differs from retained semantic contents")
                return stored
            _require_reconciled(conn)
            from .report_policy import guard
            guard(conn, envelope, data, projector_version=projector_version)
            tip = conn.execute(
                "SELECT event_id,event_hash,recorded_at,rowid FROM events ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            if projector_version == "0":
                integrity.validate_legacy_submission(data)
            stamp, instant = writer.sample(conn.clock)
            if tip is not None and _instant(tip[2], "recorded_at") - instant > conn.threshold:
                raise writer.ClockSkewError("tip_ahead_of_clock", tip, stamp, conn.threshold)
            recorded_at = tip[2] if tip is not None and _instant(tip[2], "recorded_at") > instant else stamp
            previous = None if tip is None else tip[1]
            pair = (writer.assign_strict(request, recorded_at, previous, projector_version=projector_version)
                    if projector_version == "4" else writer.assign(request, recorded_at, previous))

            def validate_assignment():
                observed, second = writer.sample(conn.clock)
                if _instant(recorded_at, "recorded_at") - second > conn.threshold:
                    raise writer.ClockSkewError("assignment_ahead_of_clock", tip, observed, conn.threshold)

            if projector_version == "0":
                progress = conn.execute(
                    "SELECT log_position,event_id FROM derived_progress WHERE projector_version='0'"
                ).fetchone()
                if ((0, None) if progress is None else progress) != (
                        (0, None) if tip is None else (tip[3], tip[0])):
                    raise ProjectionBehindError(
                        "derived prefix is behind append position; publish pending events first")
                prior = read_belief(conn, data["belief_id"], "0")
                projection.assert_not_backdated(prior, envelope.event_type, envelope.occurred_at)
                _append_legacy_locked(conn, *pair, before_insert=validate_assignment)
            else:
                _append_stage_two_locked(conn, *pair, projector_version, before_insert=validate_assignment)
            return pair


def _recorded_pair(conn, event_id):
    pair = _load_retained(conn, event_id)
    if pair is not None:
        integrity.decode_payload(*pair)
    return pair


@contextmanager
def _read_transaction(conn):
    """Borrow caller snapshots. End an owned BEGIN even under autocommit=True."""
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN")
    try:
        yield
    finally:
        if conn.in_transaction:
            conn.execute("ROLLBACK")


def retrieve_submission(conn, request, *, projector_version):
    """S5 read-only retrieval for the strict writer, before publication or eligibility."""
    from .contract_versions import STRICT_PROJECTOR
    if projector_version != STRICT_PROJECTOR:
        raise ValueError("strict retrieval requires projector_version 4")
    writer.preflight(request, projector_version=projector_version)
    require_projector_schema(conn, projector_version)
    return _retrieve_before_publication(conn, request, projector_version=projector_version)


def _retrieve_before_publication(conn, request, *, projector_version):
    writer.preflight(request, projector_version=projector_version)
    data = writer.validate_request(request)
    envelope, _ = request
    key = hashing.idempotency_key(json.loads(envelope.source)["actor_id"], envelope.occurred_at, data)
    with _read_transaction(conn):
        return _matching_submission(conn, request, key, projector_version=projector_version)


def _matching_submission(conn, request, key, *, projector_version):
    rows = conn.execute("SELECT event_id FROM events WHERE event_id=? OR idempotency_key=?",
                        (request[0].event_id, key)).fetchall()
    if not rows:
        from .contract_versions import STRICT_ENVELOPE
        if projector_version == "4" and request[0].schema_version != STRICT_ENVELOPE:
            raise integrity.IntegrityError("new admission requires schema_version 1")
        return None
    if len(rows) != 1:
        raise integrity.IntegrityError("retry differs from retained semantic contents")
    stored = _load_retained(conn, rows[0][0])
    integrity.decode_recorded(*stored, projector_version=projector_version)
    if writer.semantic_contents(*stored) != writer.semantic_contents(*request):
        raise integrity.IntegrityError("retry differs from retained semantic contents")
    return stored


def _load_retained(conn, event_id):
    """Read one retained submission and check its actual predecessor association."""
    row = conn.execute(
        f"SELECT e.rowid, e.{',e.'.join(_EVENT_COLUMNS)}, "
        "p.payload_hash,p.event_id,p.canonical_entity_id,p.ciphertext,p.redacted, "
        "(SELECT event_hash FROM events prior WHERE prior.rowid<e.rowid ORDER BY prior.rowid DESC LIMIT 1) "
        "FROM events e LEFT JOIN payloads p ON p.event_id=e.event_id WHERE e.event_id=?",
        (event_id,)).fetchone()
    if row is None:
        return None
    envelope = Envelope(**dict(zip(_EVENT_COLUMNS, row[1:1+len(_EVENT_COLUMNS)])))
    payload = Payload(*row[1+len(_EVENT_COLUMNS):-1])
    if envelope.prev_event_hash != row[-1]:
        raise integrity.IntegrityError("stored event predecessor mismatch")
    return envelope, payload


def find_recorded_event(conn, idempotency_key):
    """Retrieve a verified retained pair for a legacy raw-submission retry."""
    if not conn.in_transaction:
        with _read_transaction(conn):
            return find_recorded_event(conn, idempotency_key)
    row = conn.execute("SELECT event_id FROM events WHERE idempotency_key=?", (idempotency_key,)).fetchone()
    return None if row is None else _recorded_pair(conn, row[0])


def _is_recorded_retry(conn, envelope, payload):
    rows = conn.execute(
        "SELECT event_id FROM events WHERE event_id=? OR idempotency_key=?",
        (envelope.event_id, envelope.idempotency_key)).fetchall()
    if not rows:
        return False
    if len(rows) != 1 or _recorded_pair(conn, rows[0][0]) != (envelope, payload):
        raise integrity.IntegrityError("retry differs from retained recorded IDs or submitted contents")
    return True


def _append_stage_two(conn, envelope, payload, version):
    """Validate at the locked append prefix; exact retained submissions retry."""
    if conn.in_transaction:
        raise RuntimeError("append requires its own transaction")
    with _write_transaction(conn):
        return _append_stage_two_locked(conn, envelope, payload, version)


def _append_stage_two_locked(conn, envelope, payload, projector_version, before_insert=None):
    integrity.check_submission_profile(envelope, payload, projector_version=projector_version)
    if projector_version == "4":
        stored = _load_retained(conn, envelope.event_id)
        if stored is not None:
            integrity.decode_recorded(*stored, projector_version=projector_version)
            if stored != (envelope, payload):
                raise integrity.IntegrityError("retry differs from retained recorded IDs or submitted contents")
            return False
        if envelope.schema_version != "1":
            raise integrity.IntegrityError("new admission requires schema_version 1")
        if conn.execute("SELECT 1 FROM events WHERE idempotency_key=?", (envelope.idempotency_key,)).fetchone():
            raise integrity.IntegrityError("retry differs from retained recorded IDs or submitted contents")
    elif _is_recorded_retry(conn, envelope, payload):
        return False
    if payload.redacted or payload.ciphertext is None or payload.canonical_entity_id is not None:
        raise NotImplementedError("stage two does not implement redaction or canonical key binding")
    _require_reconciled(conn)
    data = integrity.decode_recorded(envelope, payload, projector_version=projector_version)
    if projector_version == "4" and "report_vocabulary" in json.loads(envelope.source).get("config", {}):
        raise integrity.IntegrityError("strict admission excludes report production")
    from .report_policy import guard
    guard(conn, envelope, data, projector_version=projector_version)
    if envelope.event_type not in SUPPORTED_EVENTS and not (
            projector_version in ("3", "4") and envelope.event_type in forward.TRANSITIONS):
        raise NotImplementedError(f"stage two refuses {envelope.event_type!r}")
    tip = conn.execute(
        "SELECT rowid,event_id,event_hash,recorded_at FROM events ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if tip and _instant(envelope.recorded_at, "recorded_at") < _instant(tip[3], "recorded_at"):
        raise BackdatedRecordingError("recorded_at precedes previous event")
    snapshot = _read_snapshot(conn, projector_version)
    if (snapshot.log_position, snapshot.event_id) != ((0, None) if tip is None else tip[:2]):
        raise ProjectionBehindError("derived prefix is behind append position; publish pending events first")
    if envelope.prev_event_hash != (None if tip is None else tip[2]):
        raise integrity.IntegrityError("event was built against a different append position")
    if projector_version == "4":
        if tip and not conn.execute("SELECT 1 FROM events WHERE schema_version='1' LIMIT 1").fetchone():
            raw_projection.prove_adoption(read_raw_events(conn, projector_version="4"),
                                          as_of=envelope.recorded_at, projector_version="4")
        delta = raw_projection._delta(snapshot, envelope, data, envelope.recorded_at)
    else:
        delta = projection.PROJECTORS[projector_version].reduce(snapshot, envelope, data, envelope.recorded_at)
    if before_insert is not None:
        before_insert()
    conn.execute(
        f"INSERT INTO events ({','.join(_EVENT_COLUMNS)}) VALUES ({','.join('?' for _ in _EVENT_COLUMNS)})",
        tuple(getattr(envelope, col) for col in _EVENT_COLUMNS),
    )
    conn.execute("INSERT INTO payloads VALUES (?,?,?,?,?)", (
        payload.event_id, payload.payload_hash, payload.canonical_entity_id,
        payload.ciphertext, int(payload.redacted)))
    subjects = set(delta.entities) | {b["subject_id"] for b in delta.beliefs.values()}
    # Both projectors consume this same event contract. Freshness describes
    # Layer A, while progress remains separately pinned to each projector.
    versions = ("1", "2")
    if projector_version == "3" or conn.execute(
            "SELECT 1 FROM identity_event_index WHERE projector_version='3' LIMIT 1").fetchone():
        versions += ("3",)
        _initialize_forward_freshness(conn)
    if projector_version == "4" or conn.execute(
            "SELECT 1 FROM identity_event_index WHERE projector_version='4' LIMIT 1").fetchone():
        versions += ("4",)
    for compatible_projector_version in versions:
        for subject_id in subjects:
            conn.execute(
                "INSERT INTO identity_event_index VALUES (?,?,?) "
                "ON CONFLICT(projector_version,subject_id) DO UPDATE SET latest_event_id=excluded.latest_event_id",
                (compatible_projector_version, subject_id, envelope.event_id))
        for belief_id, belief in delta.beliefs.items():
            conn.execute(
                "INSERT INTO belief_event_index VALUES (?,?,?) "
                "ON CONFLICT(projector_version,belief_id) DO NOTHING",
                (compatible_projector_version, belief_id, belief["subject_id"]))
    return True


def _load_unverified_raw_pairs(conn, *, projector_version):
    """Storage shape only. The caller must validate all pairs before use."""
    if projector_version != "4":
        raise ValueError("raw storage replay requires projector_version 4")
    require_projector_schema(conn, projector_version)
    rows = conn.execute(
        f"SELECT e.rowid,e.{',e.'.join(_EVENT_COLUMNS)},p.payload_hash,p.event_id,p.canonical_entity_id,"
        "p.ciphertext,p.redacted FROM events e LEFT JOIN payloads p ON p.event_id=e.event_id ORDER BY e.rowid")
    pairs = []
    for position, row in enumerate(rows, 1):
        if position != row[0]:
            raise integrity.IntegrityError("non-contiguous event positions")
        pairs.append((Envelope(*row[1:1+len(_EVENT_COLUMNS)]), Payload(*row[1+len(_EVENT_COLUMNS):])))
    return pairs


def read_raw_events(conn, *, projector_version):
    """Return a verified raw history, retaining the exact payload strings."""
    pairs = _load_unverified_raw_pairs(conn, projector_version=projector_version)
    raw_projection._checked(pairs, projector_version)
    return pairs


def _strict_snapshot(conn, *, as_of, projector_version):
    # project_snapshot checks every original pair before the cutoff.
    pairs = _load_unverified_raw_pairs(conn, projector_version=projector_version)
    return raw_projection.project_snapshot(pairs, as_of=as_of, projector_version=projector_version)


def _strict_next(conn, position):
    """Check the raw published anchor and next pair before one incremental reduction."""
    previous_hash = previous_at = None
    if position:
        row = conn.execute('SELECT event_id FROM events WHERE rowid=?', (position,)).fetchone()
        if row is None:
            raise integrity.IntegrityError('missing strict publication anchor')
        anchor = _load_retained(conn, row[0])
        integrity.decode_recorded(*anchor, projector_version='4')
        previous_hash = anchor[0].event_hash
        previous_at = _instant(anchor[0].recorded_at, 'recorded_at')
    row = conn.execute('SELECT rowid, event_id FROM events WHERE rowid>? ORDER BY rowid LIMIT 1',
                       (position,)).fetchone()
    if row is None:
        return []
    if row[0] != position + 1:
        raise integrity.IntegrityError('non-contiguous event positions')
    pair = _load_retained(conn, row[1])
    data = integrity.decode_recorded(*pair, projector_version='4')
    checked = integrity._verified_chain([(pair[0], data)], previous_hash, previous_at)
    return [(row[0], env, body) for env, body in checked]


def _strict_log(conn):
    raw = _load_unverified_raw_pairs(conn, projector_version="4")
    return [(i, env, data) for i, (env, data) in enumerate(raw_projection._checked(raw, "4"), 1)]


def read_all_events(conn: sqlite3.Connection) -> list[tuple[Envelope, dict]]:
    """Read and verify the complete Layer A chain, including every payload row.

    Missing or mismatched content refuses. Redaction remains unsupported; no
    absent payload is skipped or represented as usable evidence.
    """
    return [(env, data) for _, env, data in _pending_events(conn, 0)]


def evaluate_whole_view(
    conn: sqlite3.Connection,
    as_of: str,
    projector_version: str = "0",
) -> dict[str, dict]:
    """Evaluate the complete view at an explicit shared time (ADR 0012).

    This opt-in operation reconstructs from one log read. It does not reuse or
    rewrite materialized rows: their cutoff/version cannot be established from
    their timestamps alone. Ordinary read_belief remains a materialized read.
    The selected projector evaluates every included event at as_of, including
    any time-dependent fields; no result is obtained by relabeling cached rows.
    """
    if not isinstance(as_of, str):
        raise ValueError("whole-view evaluation requires an explicit as_of timestamp")
    _instant(as_of, "as_of")
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if projector_version == "4":
        return _strict_snapshot(conn, as_of=as_of, projector_version=projector_version).beliefs()
    return projection.project(read_all_events(conn), as_of, projector_version)


def read_belief(conn: sqlite3.Connection, belief_id: str,
                projector_version: str = "0") -> dict | None:
    """Read one materialized belief, or None; versions 1 and 2 include a stale label.

    read_belief_status exposes progress/freshness separately, including when no
    belief has been materialized yet. Version 0 retains its original return shape.
    """
    _registered_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if projector_version in ("1", "2", "3", "4"):
        # Row and freshness come from one consistent SQLite read snapshot. Stale
        # metadata is operational disclosure, not part of the projected content.
        status = read_belief_status(conn, belief_id, projector_version)
        belief = status["belief"]
        return None if belief is None else {**belief, "stale": status["stale"]}
    row = conn.execute(
        "SELECT belief_id, current_value, value_occurred_at, verification_state, "
        "verifiability, display_origin, supporting_events, opposing_events, "
        "superseding_events, resolution_basis, view_version_hash, projected_as_of, updated_at "
        "FROM resolved_beliefs WHERE belief_id = ?",
        (belief_id,),
    ).fetchone()
    if row is None:
        return None
    belief = {
        "belief_id": row[0], "current_value": row[1], "value_occurred_at": row[2],
        "verification_state": row[3], "verifiability": row[4], "display_origin": row[5],
        "supporting_events": json.loads(row[6]), "opposing_events": json.loads(row[7]),
        "superseding_events": json.loads(row[8]), "resolution_basis": row[9],
        "view_version_hash": row[10], "projected_as_of": row[11], "updated_at": row[12],
    }
    return belief


def upsert_belief(conn: sqlite3.Connection, belief: dict) -> None:
    """Materialize a folded belief into resolved_beliefs (a reconstructible
    derivative — Invariant 8; always rebuildable from Layer A via full replay)."""
    with conn:
        _upsert_legacy_belief(conn, belief)


def _upsert_legacy_belief(conn: sqlite3.Connection, belief: dict) -> None:
    """Original row serialization, within the caller's transaction."""
    conn.execute(
            "INSERT INTO resolved_beliefs (belief_id, current_value, value_occurred_at, "
            "verification_state, verifiability, display_origin, supporting_events, "
            "opposing_events, superseding_events, resolution_basis, view_version_hash, "
            "projected_as_of, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(belief_id) DO UPDATE SET "
            "current_value=excluded.current_value, value_occurred_at=excluded.value_occurred_at, "
            "verification_state=excluded.verification_state, verifiability=excluded.verifiability, "
            "display_origin=excluded.display_origin, supporting_events=excluded.supporting_events, "
            "opposing_events=excluded.opposing_events, "
            "superseding_events=excluded.superseding_events, "
            "resolution_basis=excluded.resolution_basis, "
            "view_version_hash=excluded.view_version_hash, projected_as_of=excluded.projected_as_of, "
            "updated_at=excluded.updated_at",
            (belief["belief_id"], belief["current_value"], belief["value_occurred_at"],
             belief["verification_state"], belief["verifiability"], belief["display_origin"],
             json.dumps(belief["supporting_events"]), json.dumps(belief["opposing_events"]),
             json.dumps(belief["superseding_events"]), belief["resolution_basis"],
             belief["view_version_hash"], belief["projected_as_of"], belief["updated_at"]),
        )


class ProjectionBehindError(RuntimeError):
    """Acceptance requires materialization at the actual pre-append prefix."""


def _registered_projector(version: str):
    if version == "4":
        return raw_projection
    if not isinstance(version, str) or version not in projection.PROJECTORS:
        raise ValueError(f"Unsupported projector_version: {version!r}")
    return projection.PROJECTORS[version]


def _snapshot_projector(version: str):
    projector = _registered_projector(version)
    if projector is not raw_projection and not isinstance(projector, projection.ReducerProjector):
        raise ValueError(f"Projector {version!r} does not use the snapshot boundary")
    return projector


_RECORD_TABLES = {
    "beliefs": ("projected_beliefs", "belief_id"),
    "entities": ("projected_entities", "subject_id"),
    "mentions": ("projected_mentions", "mention_id"),
    "entity_links": ("projected_entity_links", "mention_id"),
    "claim_candidates": ("projected_claim_candidates", "claim_candidate_id"),
    "events": ("projected_events", "event_id"),
}


def _read_snapshot(conn: sqlite3.Connection, version: str, *, scope=None) -> projection.Snapshot:
    """Caller owns one transaction across these reads and publication/acceptance."""
    if not conn.in_transaction:
        raise RuntimeError("snapshot reads require a transaction")
    if version in ("2", "3", "4"):
        require_projector_schema(conn, version)
        if scope is not None:
            return committed_storage._read_snapshot_for(conn, version, scope=scope)
        return committed_storage.read_snapshot(conn) if version == "2" else committed_storage.read_snapshot_for(conn, version)
    progress = conn.execute(
        "SELECT log_position, event_id FROM derived_progress WHERE projector_version = ?",
        (version,),
    ).fetchone()
    records = {}
    if version == "0":
        beliefs = {key: read_belief(conn, key) for (key,) in conn.execute(
            "SELECT belief_id FROM resolved_beliefs"
        ).fetchall()}
    else:
        for kind, (table, column) in _RECORD_TABLES.items():
            records[kind] = {key: json.loads(content) for key, content in conn.execute(
                f"SELECT {column}, content FROM {table} WHERE projector_version = ?", (version,))}
        beliefs = records.pop("beliefs")
    if progress is None:
        if beliefs or any(records.values()):
            raise RuntimeError("unproven derived rows; recover by full replay")
        return projection.Snapshot({}, projector_version=version)
    applied = conn.execute("SELECT event_id FROM events WHERE rowid = ?", (progress[0],)).fetchone()
    if applied != (progress[1],):
        raise RuntimeError("derived progress does not identify a log prefix; recover by full replay")
    return projection.Snapshot(beliefs, *progress, projector_version=version, **records)


def read_snapshot(conn, projector_version):
    """Read all derived records and progress in one consistent transaction."""
    _snapshot_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    with _read_transaction(conn):
        snapshot = _read_snapshot(conn, projector_version)
        return snapshot.detached() if projector_version in ("2", "3", "4") else snapshot


def _read_record(conn, kind, identifier, projector_version):
    _snapshot_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if projector_version in ("2", "3", "4"):
        def read():
            snapshot = _read_snapshot(conn, projector_version)
            if kind == "claim_candidates" and projector_version in ("3", "4"):
                return _indexed_candidate(snapshot, identifier)
            return snapshot.record(kind, identifier)

        if conn.in_transaction:
            return read()
        with _read_transaction(conn):
            return read()
    table, column = _RECORD_TABLES[kind]
    row = conn.execute(f"SELECT content FROM {table} WHERE projector_version=? AND {column}=?",
                       (projector_version, identifier)).fetchone()
    return None if row is None else json.loads(row[0])


class StaleProjectionWarning(UserWarning):
    """A raw identity lookup used an incomplete publication; status is attached."""

    def __init__(self, status):
        self.status = status
        super().__init__("identity projection is stale; absence is not authoritative; "
                         "inspect read_identity_status for progress and append freshness")


def read_identity_status(conn, kind, identifier, projector_version):
    """Read identity content and freshness together without replaying pending events.

    For an absent mention/link its subject is not known from materialization, so
    conservatively disclose whole-log lag. Once caught up, absence is conclusive.
    Existing records and entity IDs use the append-side subject index.
    """
    _snapshot_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if kind not in ("entities", "mentions", "entity_links"):
        raise ValueError("identity status requires an entity, mention, or entity link")
    if not conn.in_transaction:
        with _read_transaction(conn):
            return read_identity_status(conn, kind, identifier, projector_version)
    record = _read_record(conn, kind, identifier, projector_version)
    progress_row = conn.execute(
        "SELECT d.log_position,d.event_id,e.event_id FROM derived_progress d "
        "LEFT JOIN events e ON e.rowid=d.log_position WHERE d.projector_version=?",
        (projector_version,)).fetchone()
    position = None if progress_row is None else progress_row[0]
    progress = None if progress_row is None else {
        "projector_version": projector_version, "log_position": position, "event_id": progress_row[1]}
    subject = identifier if kind == "entities" else (None if record is None else record["subject_id"])
    if subject is None:
        scope = "log"
        latest = conn.execute("SELECT rowid,event_id,event_hash FROM events ORDER BY rowid DESC LIMIT 1").fetchone()
    else:
        scope = "subject"
        latest = conn.execute(
            "SELECT e.rowid,e.event_id,e.event_hash FROM identity_event_index i "
            "JOIN events e ON e.event_id=i.latest_event_id WHERE i.projector_version=? AND i.subject_id=?",
            (projector_version, subject)).fetchone()
    freshness = None if latest is None else {
        "log_position": latest[0], "event_id": latest[1], "event_hash": latest[2]}
    # With no known subject, a missing record does not itself prove staleness:
    # the whole-log position establishes whether this absence is authoritative.
    present = record is not None or (scope == "log" and position is not None)
    stale = projection.is_stale(position, None if latest is None else latest[0],
                                record_present=present,
                                progress_valid=progress_row is None or progress_row[1] == progress_row[2])
    return {"record": record, "stale": stale, "derived_progress": progress,
            "append_freshness": freshness, "freshness_scope": scope}


def read_entity_status(conn, subject_id, projector_version):
    return read_identity_status(conn, "entities", subject_id, projector_version)


def read_mention_status(conn, mention_id, projector_version):
    return read_identity_status(conn, "mentions", mention_id, projector_version)


def read_entity_link_status(conn, mention_id, projector_version):
    return read_identity_status(conn, "entity_links", mention_id, projector_version)


def _read_identity(conn, kind, identifier, version):
    status = read_identity_status(conn, kind, identifier, version)
    if status["stale"]:
        warnings.warn(StaleProjectionWarning(status), stacklevel=3)
    return status["record"]


def read_entity(conn, subject_id, projector_version):
    return _read_identity(conn, "entities", subject_id, projector_version)


def read_mention(conn, mention_id, projector_version):
    return _read_identity(conn, "mentions", mention_id, projector_version)


def read_entity_link(conn, mention_id, projector_version):
    return _read_identity(conn, "entity_links", mention_id, projector_version)


def read_claim_candidate(conn, claim_candidate_id, projector_version):
    return _read_record(conn, "claim_candidates", claim_candidate_id, projector_version)


def read_claim_candidate_value(conn, claim_candidate_id, projector_version):
    candidate = read_claim_candidate(conn, claim_candidate_id, projector_version)
    if candidate is None:
        raise KeyError(f"unknown ClaimCandidate: {claim_candidate_id!r}")
    return candidate["value"]


def read_belief_scalar(conn, belief_id, projector_version):
    from .reducer import scalar_belief_value
    belief = read_belief(conn, belief_id, projector_version)
    if belief is None:
        raise KeyError(f"unknown belief: {belief_id!r}")
    return scalar_belief_value(belief)


def lookup_current_belief_id(conn, subject_id, property_id, projector_version):
    """Writer lookup uses the recorded pair, with exact string equality."""
    _snapshot_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    row = conn.execute(
        "SELECT belief_id FROM projected_beliefs WHERE projector_version=? "
        "AND json_extract(content,'$.subject_id')=? AND json_extract(content,'$.property_id')=? "
        "AND json_extract(content,'$.lifecycle_status')='current'",
        (projector_version, subject_id, property_id)).fetchone()
    return None if row is None else row[0]


def _publish_delta(conn: sqlite3.Connection, version: str, position: int, delta) -> None:
    """Persist the complete reducer result; never complete semantics in storage.

    Deliberately no connection context/commit here: all rows and progress belong
    to the caller's single publication transaction.
    """
    if not conn.in_transaction:
        raise RuntimeError("delta publication requires a transaction")
    if version in ("2", "3", "4"):
        if version == "2":
            committed_storage.publish(conn, delta)
        else:
            committed_storage.publish_for(conn, delta, version)
    for key, belief in ({} if version in ("2", "3", "4") else delta.beliefs).items():
        if version == "0":
            _upsert_legacy_belief(conn, belief)
        else:
            conn.execute(
                "INSERT INTO projected_beliefs (projector_version, belief_id, content) VALUES (?, ?, ?) "
                "ON CONFLICT(projector_version, belief_id) DO UPDATE SET content=excluded.content",
                (version, key, hashing.canonical_json(belief)),
            )
    if version not in ("0", "2", "3", "4"):
        for kind in RECORD_KINDS:
            if kind == "beliefs":
                continue
            table, column = _RECORD_TABLES[kind]
            for key, record in getattr(delta, kind).items():
                if kind == "entity_links":
                    conn.execute(
                        "INSERT INTO projected_entity_links VALUES (?,?,?,?,?) "
                        "ON CONFLICT(projector_version,mention_id) DO UPDATE SET "
                        "content=excluded.content,link_state=excluded.link_state,"
                        "entity_link_confidence=excluded.entity_link_confidence",
                        (version, key, hashing.canonical_json(record), record["link_state"],
                         record["entity_link_confidence"]))
                else:
                    conn.execute(
                        f"INSERT INTO {table} VALUES (?,?,?) ON CONFLICT(projector_version,{column}) "
                        "DO UPDATE SET content=excluded.content",
                        (version, key, hashing.canonical_json(record)))
    conn.execute(
        "INSERT INTO derived_progress (projector_version, log_position, event_id) VALUES (?, ?, ?) "
        "ON CONFLICT(projector_version) DO UPDATE SET "
        "log_position=excluded.log_position, event_id=excluded.event_id",
        (version, position, delta.event_id),
    )
    if version in ("3", "4"):
        for relation in getattr(delta, "relations", {}).values():
            if relation["log_position"] != position:
                raise ValueError("relation publication position mismatch")
            conn.execute("INSERT INTO candidate_relations VALUES (?,?,?,?,?)",
                (version, relation["target_candidate_id"], relation["event_id"],
                 relation["relation"], position))

    if version in (getattr(conn, 'indexed_projectors', None) or ()):
        from .discovery_index import publish_delta
        publish_delta(conn, delta, position, projector_version=version)


def _pending_events(conn: sqlite3.Connection, position: int, *, limit: int = -1):
    if not conn.in_transaction:
        with _read_transaction(conn):
            return _pending_events(conn, position, limit=limit)
    previous_hash, previous_recorded_at = None, None
    if position:
        anchor = conn.execute(
            f"SELECT {','.join(_EVENT_COLUMNS)} FROM events WHERE rowid=?", (position,)).fetchone()
        if anchor is None:
            raise integrity.IntegrityError("missing event at derived progress")
        envelope, _ = _recorded_pair(conn, anchor[0])
        previous_hash = envelope.event_hash
        previous_recorded_at = _instant(envelope.recorded_at, "recorded_at")
    elif conn.execute("SELECT 1 FROM events WHERE rowid <= 0 LIMIT 1").fetchone() is not None:
        # Starting at the empty prefix must not silently omit stored events.
        raise integrity.IntegrityError("nonpositive event position")
    rows = conn.execute(
        f"SELECT e.rowid, e.{', e.'.join(_EVENT_COLUMNS)}, "
        "p.payload_hash,p.event_id,p.canonical_entity_id,p.ciphertext,p.redacted "
        "FROM events e LEFT JOIN payloads p ON p.event_id = e.event_id "
        "WHERE e.rowid > ? ORDER BY e.rowid LIMIT ?", (position, limit),
    ).fetchall()
    entries = []
    for row in rows:
        envelope = Envelope(**dict(zip(_EVENT_COLUMNS, row[1:1+len(_EVENT_COLUMNS)])))
        payload = Payload(*row[1+len(_EVENT_COLUMNS):])
        entries.append((envelope, integrity.decode_payload(envelope, payload)))
    verified = integrity.verified_log(entries, previous_hash, previous_recorded_at)
    return [(row[0], envelope, data) for row, (envelope, data) in zip(rows, verified)]


def _legacy_publication_position(conn: sqlite3.Connection) -> int:
    """Validate the legacy prefix without loading beliefs unrelated to its fold."""
    if not conn.in_transaction:
        raise RuntimeError("snapshot reads require a transaction")
    progress = conn.execute(
        "SELECT log_position, event_id FROM derived_progress WHERE projector_version='0'"
    ).fetchone()
    if progress is None:
        if conn.execute("SELECT 1 FROM resolved_beliefs LIMIT 1").fetchone() is not None:
            raise RuntimeError("unproven derived rows; recover by full replay")
        return 0
    applied = conn.execute("SELECT event_id FROM events WHERE rowid = ?", (progress[0],)).fetchone()
    if applied != (progress[1],):
        raise RuntimeError("derived progress does not identify a log prefix; recover by full replay")
    return progress[0]


def materialize_pending(conn: sqlite3.Connection, as_of: str,
                        projector_version: str) -> int:
    """Worker path: publish each next complete event once, in log order.

    Append has already committed in a separate transaction. A retry after worker
    acknowledgement loss starts after published progress. Crash recovery uses
    rebuild_projection(), never a possibly partial snapshot.
    """
    projector = _registered_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    cutoff = _instant(as_of, "as_of")
    if conn.in_transaction:
        raise RuntimeError("derived publication requires its own transaction")
    applied = 0
    while True:
        with _write_transaction(conn):
            _require_reconciled(conn)
            if projector_version == "3":
                _initialize_forward_freshness(conn)
            if projector_version == "4":
                _initialize_strict_freshness(conn)
            if projector_version == "0":
                log_position = _legacy_publication_position(conn)
            else:
                snapshot = _read_snapshot(conn, projector_version)
                log_position = snapshot.log_position
            pending = (_strict_next(conn, log_position) if projector_version == "4"
                       else _pending_events(conn, log_position, limit=1))
            if not pending or _instant(pending[0][1].recorded_at, "recorded_at") > cutoff:
                return applied
            position, envelope, payload = pending[0]
            if projector_version == "4":
                delta = raw_projection._delta(snapshot, envelope, payload, as_of)
            elif isinstance(projector, projection.ReducerProjector):
                delta = projector.reduce(snapshot, envelope, payload, as_of)
            else:
                # Keep the registered legacy fold and its serialization intact.
                # Progress lets version 0 catch up after writes under version 1.
                if envelope.event_type not in projection._VALUE_SETTING:
                    raise NotImplementedError(f"fold handler for {envelope.event_type!r} not implemented")
                key = payload["belief_id"]
                delta = EventDelta(envelope.event_id, {
                    key: projector(read_belief(conn, key), envelope, payload, as_of),
                })
            _publish_delta(conn, projector_version, position, delta)
        applied += 1


def rebuild_projection(conn: sqlite3.Connection, as_of: str,
                       projector_version: str) -> dict[str, dict]:
    """Recovery: full replay from Layer A, atomically replace this version's view.

    No reads of derived rows or progress authorize reconstruction. On any failure
    the previous publication remains committed and available with stale labels.
    """
    _snapshot_projector(projector_version)
    if conn.in_transaction:
        raise RuntimeError("recovery requires its own transaction")
    with _write_transaction(conn):
        desired = getattr(conn, 'indexed_projectors', None)
        if desired is not None and projector_version not in desired:
            if conn.execute('SELECT 1 FROM o3_builds WHERE projector_version=?', (projector_version,)).fetchone():
                raise RuntimeError('explicit discovery reconciliation required')
        return _rebuild_locked(conn, as_of, projector_version)


def _rebuild_locked(conn, as_of, projector_version):
    projector = _snapshot_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    cutoff = _instant(as_of, "as_of")
    enrolled = projector_version in (getattr(conn, 'indexed_projectors', None) or ())
    if enrolled:
        from . import discovery_index
        if projector_version in ("2", "3"):
            # The pending reader starts after zero. Check all rowids before
            # clearing the build, even when the cutoff excludes the gap.
            # Distinct integer positions fill 1..N iff both endpoints agree.
            first, last, size = conn.execute(
                "SELECT (SELECT min(rowid) FROM events), (SELECT max(rowid) FROM events), "
                "(SELECT count(*) FROM events)").fetchone()
            if size and (first != 1 or last != size):
                raise integrity.IntegrityError("non-contiguous event positions")
        discovery_index._clear(conn, projector_version)
        discovery_index._genesis(conn, projector_version)
    if projector_version == "3":
        _initialize_forward_freshness(conn)
    if projector_version == "4":
        _initialize_strict_freshness(conn)
    log = _strict_log(conn) if projector_version == "4" else _pending_events(conn, 0)
    for table, _ in _RECORD_TABLES.values():
        conn.execute(f"DELETE FROM {table} WHERE projector_version = ?", (projector_version,))
    if projector_version in ("2", "3", "4"):
        conn.execute("DELETE FROM committed_roots WHERE projector_version=?", (projector_version,))
        conn.execute("DELETE FROM committed_nodes WHERE projector_version=?", (projector_version,))
    if projector_version in ("3", "4"):
        conn.execute("DELETE FROM candidate_relations WHERE projector_version=?", (projector_version,))
    conn.execute("DELETE FROM derived_progress WHERE projector_version = ?", (projector_version,))
    snapshot = (committed.Snapshot() if projector_version == "2"
                else raw_projection.Snapshot() if projector_version == "4"
                else forward.Snapshot() if projector_version == "3"
                else projection.Snapshot({}, projector_version=projector_version))
    for next_position, envelope, payload in log:
        if _instant(envelope.recorded_at, "recorded_at") > cutoff:
            break
        delta = (raw_projection._delta(snapshot, envelope, payload, as_of) if projector_version == "4"
                 else projector.reduce(snapshot, envelope, payload, as_of))
        snapshot = snapshot.apply(delta, next_position)
        _publish_delta(conn, projector_version, next_position, delta)
    if enrolled:
        discovery_index.anchor(conn, projector_version=projector_version)
        expected = discovery_index.membership(snapshot, projector_version=projector_version)
        for table, rows in expected.items():
            actual = conn.execute(f'SELECT * FROM o3_{table} WHERE projector_version=? ORDER BY 3',
                                  (projector_version,)).fetchall()
            if actual != rows:
                raise integrity.IntegrityError('reconstructed membership mismatch')
    return snapshot.beliefs()


def read_belief_status(conn: sqlite3.Connection, belief_id: str,
                       projector_version: str) -> dict:
    """One consistent materialized read with append freshness and derived progress.

    No reconstruction or digest comparison. The append-side belief association
    also locates a subject before the first belief has been materialized.
    Version 0 uses its legacy append index and recorded publication checkpoint;
    a legacy record without that checkpoint returns stale=None (unknown).
    """
    if projector_version == "0":
        return _read_legacy_belief_status(conn, belief_id)
    _snapshot_projector(projector_version)
    if projector_version in ("3", "4"):
        require_projector_schema(conn, projector_version)
    if projector_version in ("2", "3", "4") and not conn.in_transaction:
        with _read_transaction(conn):
            return read_belief_status(conn, belief_id, projector_version)
    row = conn.execute(
        "SELECT b.content, d.log_position, d.event_id, e.rowid, e.event_id, "
        "e.event_hash, applied.event_id "
        "FROM (SELECT ? AS belief_id, ? AS projector_version) AS request "
        "LEFT JOIN projected_beliefs b ON b.belief_id=request.belief_id "
        "AND b.projector_version=request.projector_version "
        "LEFT JOIN derived_progress d ON d.projector_version=request.projector_version "
        "LEFT JOIN belief_event_index bi ON bi.belief_id=request.belief_id "
        "AND bi.projector_version=request.projector_version "
        "LEFT JOIN identity_event_index i ON i.subject_id=COALESCE("
        "json_extract(b.content,'$.subject_id'),bi.subject_id) "
        "AND i.projector_version=request.projector_version "
        "LEFT JOIN events e ON e.event_id=i.latest_event_id "
        "LEFT JOIN events applied ON applied.rowid=d.log_position",
        (belief_id, projector_version),
    ).fetchone()
    content, position, event_id, latest_position, latest_id, latest_hash, applied_id = row
    progress = None if position is None else {"projector_version": projector_version,
                                            "log_position": position, "event_id": event_id}
    freshness = None if latest_position is None else {
        "log_position": latest_position, "event_id": latest_id, "event_hash": latest_hash,
    }
    stale = projection.is_stale(position, latest_position, record_present=content is not None,
                                progress_valid=position is None or event_id == applied_id)
    belief = None if content is None else json.loads(content)
    if projector_version in ("2", "3", "4") and belief is not None:
        snapshot = _read_snapshot(conn, projector_version)
        if snapshot.header(belief_id) != belief:
            raise ValueError("belief lookup header differs from committed record")
        belief = snapshot.belief(belief_id)
    return {"belief": belief, "stale": stale,
            "derived_progress": progress, "append_freshness": freshness}


def _read_legacy_belief_status(conn, belief_id):
    if not conn.in_transaction:
        with _read_transaction(conn):
            return _read_legacy_belief_status(conn, belief_id)
    belief = read_belief(conn, belief_id, "0")
    status = read_projection_status(conn, "0")
    latest = conn.execute(
        "SELECT e.rowid,e.event_id,e.event_hash FROM entity_event_index i "
        "JOIN events e ON e.event_id=i.latest_event_id WHERE i.entity_id=?", (belief_id,)).fetchone()
    freshness = None if latest is None else dict(zip(("log_position", "event_id", "event_hash"), latest))
    progress = status["derived_progress"]
    if belief is not None and progress is None:
        stale = None
    else:
        stale = projection.is_stale(None if progress is None else progress["log_position"],
            None if latest is None else latest[0], record_present=belief is not None,
            progress_valid=progress is None or conn.execute(
                "SELECT event_id FROM events WHERE rowid=?", (progress["log_position"],)
            ).fetchone() == (progress["event_id"],))
    result = {"belief": belief, "stale": stale, "derived_progress": progress,
              "append_freshness": freshness,
              "freshness_state": "unknown" if stale is None else ("stale" if stale else "fresh")}
    if stale is None:
        result["reason"] = "legacy materialization has no recorded applied progress"
    return result


def require_projector_schema(conn, projector_version):
    """ADR 0035: selecting 3 never migrates a legacy store."""
    _validate_schema(conn)
    if projector_version == "4" and conn.execute("SELECT version FROM schema_meta").fetchone() != (6,):
        raise SchemaCompatibilityError("unsupported_projector_schema", "projector 4 requires schema 6")
    if projector_version in ("3", "4"):
        if conn.execute("SELECT version FROM schema_meta").fetchone() not in ((5,), (6,)):
            raise SchemaCompatibilityError("unsupported_projector_schema", "projector 3 requires schema 5")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='candidate_relations'").fetchone() is None:
            raise SchemaCompatibilityError("missing_relations", "schema 5 requires candidate_relations")


def _initialize_strict_freshness(conn):
    if conn.execute("SELECT 1 FROM identity_event_index WHERE projector_version='4' LIMIT 1").fetchone():
        return
    conn.execute("INSERT INTO identity_event_index SELECT '4',subject_id,latest_event_id "
                 "FROM identity_event_index WHERE projector_version='2'")
    conn.execute("INSERT INTO belief_event_index SELECT '4',belief_id,subject_id "
                 "FROM belief_event_index WHERE projector_version='2'")


def _initialize_forward_freshness(conn):
    """Initialize 3's compatible prefix only on explicit forward publication/write.

    Frozen writers do not introduce an unselected version's rows. Once selected,
    subsequent compatible appends maintain all active indexes in the append lock.
    """
    if not conn.in_transaction:
        raise RuntimeError("freshness initialization requires a transaction")
    if conn.execute("SELECT 1 FROM identity_event_index WHERE projector_version='3' LIMIT 1").fetchone():
        return
    conn.execute("INSERT INTO identity_event_index SELECT '3',subject_id,latest_event_id "
                 "FROM identity_event_index WHERE projector_version='2'")
    conn.execute("INSERT INTO belief_event_index SELECT '3',belief_id,subject_id "
                 "FROM belief_event_index WHERE projector_version='2'")


def read_claim_candidate_details(conn, candidate_id, projector_version):
    """Indexed named read, including the validated relation ending live status."""
    if projector_version not in ("3", "4"):
        raise ValueError("ending relations require explicit projector 3")
    require_projector_schema(conn, projector_version)
    if not conn.in_transaction:
        with _read_transaction(conn):
            return read_claim_candidate_details(conn, candidate_id, projector_version)
    snapshot = _read_snapshot(conn, projector_version)
    return _candidate_details(conn, snapshot, candidate_id, projector_version)


def _indexed_candidate(snapshot, candidate_id, *, expected=None):
    """Match exact committed values, including JSON number types and signed zero."""
    leaf = merkle.get_leaf(snapshot.roots["claim_candidates"], candidate_id)
    if leaf is None:
        return None
    candidate = json.loads(leaf.value)
    if (not isinstance(candidate, dict) or candidate.get("claim_candidate_id") != candidate_id
            or not isinstance(candidate.get("belief_id"), str) or not candidate["belief_id"]
            or "value" not in candidate or not isinstance(candidate.get("superseding_events"), list)
            or candidate.get("live_status") not in ("live", "corrected", "replaced", "expired")):
        raise ValueError("belief candidate differs from indexed candidate")
    if expected is None:
        # Named lookup follows one membership path without enumerating the belief.
        tree = snapshot.collection_trees(candidate["belief_id"])["claim_candidates"]
        member = merkle.get_leaf(tree, candidate_id)
        matches = member is not None and member.value == leaf.value
    else:
        # The set reader has already reconstructed the entire collection.
        matches = hashing.canonical_json(expected) == leaf.value
    if not matches:
        raise ValueError("belief candidate differs from indexed candidate")
    return candidate


def _candidate_details(conn, snapshot, candidate_id, projector_version, *, expected=None):
    """Validate one indexed candidate and its stored relation on this read transaction."""
    candidate = _indexed_candidate(snapshot, candidate_id, expected=expected)
    if candidate is None:
        return None
    rows = conn.execute("SELECT target_candidate_id,event_id,relation,log_position "
        "FROM candidate_relations WHERE projector_version=? AND target_candidate_id=?",
        (projector_version, candidate_id)).fetchall()
    ending = None
    if candidate["superseding_events"]:
        if len(candidate["superseding_events"]) != 1:
            raise ValueError("candidate has invalid ending relations")
        eid = candidate["superseding_events"][0]
        entry = snapshot.event(eid)
        position = conn.execute("SELECT rowid FROM events WHERE event_id=?", (eid,)).fetchone()
        if (entry is None or position is None or position[0] > snapshot.log_position
                or entry["envelope"]["event_type"] not in forward.TRANSITIONS
                or candidate_id not in entry["payload"]["targets"]):
            raise ValueError("candidate relation has no matching recorded transition")
        ending = {"target_candidate_id": candidate_id, "event_id": eid,
            "relation": forward.TRANSITIONS[entry["envelope"]["event_type"]][1], "log_position": position[0]}
    expected = [] if ending is None else [tuple(ending.values())]
    if rows != expected:
        raise ValueError("stored candidate relation differs from committed records")
    forward.validate_ending(candidate, ending)
    return {"candidate": candidate, "ending_relation": ending}


def read_candidate_sets(conn, belief_id, projector_version):
    """Complete materialized live and retained sets at the published cutoff."""
    if projector_version not in ("3", "4"):
        raise ValueError("live/retained sets require explicit projector 3")
    require_projector_schema(conn, projector_version)
    if not conn.in_transaction:
        with _read_transaction(conn):
            return read_candidate_sets(conn, belief_id, projector_version)
    # Keep the validated root inventory and lazy node cache local to this
    # transaction. Check the independent candidate index and relation for every row.
    snapshot = _read_snapshot(conn, projector_version)
    belief = snapshot.belief(belief_id)
    if belief is None:
        return None
    return _candidate_sets(conn, snapshot, belief, projector_version, separate_live=False)


def _candidate_sets(conn, snapshot, belief, projector_version, *, separate_live):
    """Check every member of a belief loaded from this transaction's snapshot."""
    live, retained = [], []
    for candidate in belief["claim_candidates"]:
        details = _candidate_details(conn, snapshot, candidate["claim_candidate_id"], projector_version,
                                     expected=candidate)
        if details is None:
            raise ValueError("belief candidate differs from indexed candidate")
        # Detail also returns the belief. Keep its contents independently
        # editable. A set-only caller needs just one copy of each live row.
        if details["ending_relation"] is None:
            live.append(details["candidate"] if separate_live else candidate)
        else:
            retained.append(details)
    return {"live": live, "retained": retained}


def migrate_working_copy(source_path, working_path):
    """Explicitly migrate an exact, distinct working copy, never its source."""
    source_path, working_path = Path(source_path).resolve(), Path(working_path).resolve()
    if source_path == working_path or source_path.samefile(working_path):
        raise ValueError("migration requires distinct source and working copy")
    with closing(open_readonly(source_path)) as source:
        if source.execute("SELECT version FROM schema_meta").fetchone() != (4,):
            raise ValueError("migration source must be schema 4")
        image = sqlite3.connect(":memory:")
        try:
            source.backup(image)
            reference = tuple(image.iterdump())
        finally:
            image.close()
    conn = init_db(working_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        if tuple(conn.iterdump()) != reference:
            raise ValueError("working path must contain an exact copy of the source")
        for table in ("committed_nodes", "committed_roots"):
            ddl = next(statement for statement in _schema_statements(_SCHEMA_PATH.read_text(encoding="utf-8"))
                       if "CREATE TABLE " + table + " (" in statement)
            ddl = ddl[ddl.index("CREATE TABLE " + table):]
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY 1,2").fetchall()
            conn.execute(ddl.replace("CREATE TABLE " + table,
                                     "CREATE TABLE " + table + "_schema5", 1))
            conn.execute(f"INSERT INTO {table}_schema5 SELECT * FROM {table}")
            if conn.execute(f"SELECT * FROM {table}_schema5 ORDER BY 1,2").fetchall() != rows:
                raise ValueError("committed migration row mismatch")
            conn.execute(f"DROP TABLE {table}")
            conn.execute(f"ALTER TABLE {table}_schema5 RENAME TO {table}")
        for statement in _schema_statements(_RELATION_DDL):
            conn.execute(statement)
        conn.execute("UPDATE schema_meta SET version=5 WHERE id=1")
        require_projector_schema(conn, "3")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
