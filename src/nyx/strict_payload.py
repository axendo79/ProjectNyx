"""ADR 0036 S2/S4. Check original payload text before mapping conversion."""
import json

from .integrity import IntegrityError


class DuplicatePayloadKey(IntegrityError):
    reason = 'duplicate_payload_key'

    def __init__(self, path, key):
        self.path = path
        self.key = key
        super().__init__(f'{self.reason} at {path!r}: {key!r}')


class _Object(list):
    """Ordered members, distinct from a JSON array even when empty."""


def _visit(value, path):
    if isinstance(value, _Object):
        seen = set()
        for key, child in value:
            if key in seen:
                raise DuplicatePayloadKey(path, key)
            seen.add(key)
            _visit(child, path + (key,))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _visit(child, path + (index,))


def check_keys(text: str) -> None:
    """Check names only. Existing value decoding and admission still apply."""
    if not isinstance(text, str):
        raise TypeError('payload text required')
    # object_pairs_hook runs bottom-up. Delay the check until we can traverse
    # from the root in source order. Defer numeric conversion to the real decoder.
    tree = json.loads(text, object_pairs_hook=_Object, parse_int=str, parse_float=str)
    _visit(tree, ())
