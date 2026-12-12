"""ADR 0036 V1–V2 contract identifiers, independent of installed capabilities.

Selecting a new envelope profile does not authorize an append, choose a decoder
for recorded history, register a projector, or establish index readiness.
"""

STRICT_PROJECTOR = '4'
STRICT_ENVELOPE = '1'
STRICT_LINEAGE = 'nyx-belief-lineage/4'
JOINT_SCHEMA = 6
INDEX_FORMAT = 'nyx-o3-index/1'
PAGE_FORMAT = 'nyx-o3-page/1'
CURSOR_FORMAT = 'nyx-o3-cursor/1'


def new_envelope_profile(*, projector_version: str) -> str:
    """Select the required profile for new events only. Retries retain theirs."""
    if isinstance(projector_version, str):
        if projector_version == STRICT_PROJECTOR:
            return STRICT_ENVELOPE
        if projector_version in ('0', '1', '2', '3'):
            return '0'
    raise ValueError('unsupported projector_version for new admission')


def require_discovery_projector(*, projector_version: str) -> None:
    """Reject selectors outside the V2 discovery column before accessing storage."""
    if not isinstance(projector_version, str) or projector_version not in ('2', '3', STRICT_PROJECTOR):
        raise ValueError('unsupported projector_version for discovery')
