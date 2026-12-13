"""ADR 0036 S7. Explicit, read-only inspection of retained JSON member names."""
from contextlib import closing
import json

from .contract_versions import STRICT_PROJECTOR
from .storage import open_readonly


def _findings(value, path):
    if isinstance(value, tuple):
        seen = set()
        for key, child in value:
            if key in seen:
                yield path, key
            seen.add(key)
            yield from _findings(child, [*path, key])
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from _findings(child, [*path, i])


def audit(db_path, *, projector_version):
    """Inspect recorded profiles without imposing new validity on old history."""
    if projector_version != STRICT_PROJECTOR:
        raise ValueError('payload-key audit requires explicit projector_version 4')
    findings, errors = [], []
    with closing(open_readonly(db_path)) as db:
        db.execute('BEGIN')
        for eid, schema, text, redacted in db.execute(
                'SELECT e.event_id,e.schema_version,p.ciphertext,p.redacted '
                'FROM events e LEFT JOIN payloads p ON p.event_id=e.event_id ORDER BY e.rowid'):
            identity = dict(event_id=eid, schema_version=schema)
            if schema not in ('0', '1'):
                errors.append(dict(identity, reason='unsupported_profile'))
            elif redacted or not isinstance(text, str):
                errors.append(dict(identity, reason='unavailable'))
            else:
                try:
                    tree = json.loads(text, object_pairs_hook=tuple, parse_int=str, parse_float=str)
                    for path, key in _findings(tree, []):
                        findings.append(dict(identity, path=path, key=key,
                                             reason='duplicate_payload_key', integrity_failure=schema == '1'))
                except json.JSONDecodeError:
                    errors.append(dict(identity, reason='invalid_json'))
                except RecursionError:
                    errors.append(dict(identity, reason='unavailable'))
    return dict(findings=findings, errors=errors)
