"""Read an explicit range of complete conversation records from one captured export."""
from array import array
from dataclasses import replace
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import intake, intake_chat as chat, intake_views as views
from scripts.intake import local, memory, require

PROFILE = 'conversation-records/1'
WS = re.compile(rb'[ \t\r\n]*')


def _lines(data):
    start = 0
    for newline in re.finditer(rb'\r\n?|\n', data):
        yield start, newline.end()
        start = newline.end()
    if start < len(data):
        yield start, len(data)


def _array(data):
    """Locate possible member separators. Every member still needs full JSON validation."""
    left = WS.match(data).end()
    right = data.rfind(b']')
    require(left < right and data[left] == ord('[') and WS.fullmatch(data, right+1))
    start = left + 1
    if WS.fullmatch(data, start, right):
        return
    quote, backslash, comma = b'"\\,'
    depth = 0
    quoted = escaped = False
    for pos in range(start, right):
        char = data[pos]
        if quoted:
            if escaped:
                escaped = False
            elif char == backslash:
                escaped = True
            elif char == quote:
                quoted = False
        elif char == quote:
            quoted = True
        elif char in b'[{':
            depth += 1
        elif char in b']}':
            depth -= 1
            require(depth >= 0)
        elif char == comma and depth == 0:
            yield start, pos
            start = pos + 1
    require(depth == 0 and not quoted)
    yield start, right


def _selection(out, data):
    lines = out['framing'] == 'lines'
    spans = []
    try:
        for span in (_lines if lines else _array)(data):
            if len(spans) == views.MAX_PARTS:
                return 'limit'
            spans.append(span)
    except ValueError:
        return 'invalid'
    first, last = out['first'], out['last']
    require(last <= len(spans))
    selected = sum(end-start for start, end in spans[first-1:last])
    out.update(records=len(spans), start=spans[first-1][0], end=spans[last-1][1],
               selected_bytes=selected, unchecked_bodies=len(spans))
    if selected > views.MAX_BYTES:
        return 'limit'
    groups, fields, offsets = [], {}, array('I')
    entries = 0
    for number, (start, end) in enumerate(spans, 1):
        chosen = first <= number <= last
        # Lines are independent. Array members together form one document.
        if lines and not chosen:
            continue
        raw = data[start:end]
        status, parts, positions = views.extract('record.json', raw)
        if status != 'ok':
            return status
        if not chosen:
            continue
        group = json.loads(raw.decode('utf-8'))
        if isinstance(group, dict) and isinstance(group.get(out['layout']), (list, dict)):
            entries += len(group[out['layout']])
        if entries > 4096 or len(fields) + len(parts) > views.MAX_PARTS:
            return 'limit'
        root = f'line {number} ' if lines else f'/{number-1}'
        groups.append((group, root))
        # Each Part indexes decoded characters. Keep a disjoint offset table
        # for each record pointing back into the original, unmodified blob.
        base = len(offsets)
        offsets.extend(start + pos for pos in positions)
        for part in parts:
            fields[root + part.locator] = replace(part, start=base+part.start, end=base+part.end)
    out['unchecked_bodies'] -= len(groups)
    return groups, fields, offsets


def search(home, collection, revision, path, *, expected, framing, layout, first, last,
           term, limit=32, max_bytes=32768):
    """Select one inclusive, one-based interval. Completeness refers only to that interval."""
    require(type(revision) is int and revision > 0 and type(path) is str and path)
    require(type(framing) is str and framing in ('lines', 'array'))
    require(path.lower().endswith('.jsonl' if framing == 'lines' else '.json'))
    require(type(first) is type(last) is int and 1 <= first <= last <= views.MAX_PARTS
            and last-first < 128)
    require(type(layout) is str and layout in ('messages', 'mapping'))
    require(type(term) is str and 0 < len(term.encode()) <= 1024 and '\0' not in term)
    require(type(limit) is int and 1 <= limit <= 256 and type(max_bytes) is int and 1 <= max_bytes <= 524288)
    require(type(expected) is str and local.TOKEN.fullmatch(expected))
    with intake._catalog(home) as db:
        doc = intake._manifest(db, collection, revision)
        require(doc['receipt'] == expected)
        item, = (entry for entry in doc['files'] if entry['path'] == path)
        data = intake._blob(db, item['sha256'])
        require(len(data) == item['bytes'] <= intake.MAX_FILE)
    out = dict(profile=PROFILE, status='ok', layout=layout, term=term, collection=collection,
               revision=revision, path=path, receipt=expected, source_sha256=item['sha256'],
               source_bytes=len(data), framing=framing, first=first, last=last,
               scope='selected records', records=None, unchecked_bodies=None, selected_bytes=None,
               start=None, end=None, untrusted=True, freshness='unchecked', document_complete=False,
               conversations=0, unsupported_conversations=0, unresolved_conversations=0,
               messages=0, structural_nodes=0, unavailable_messages=0, label_issues=0, parts=0,
               unsupported_parts=0, matches=0, hits=[])
    selection = _selection(out, data)
    if isinstance(selection, str):
        out['status'] = selection
    else:
        chat._project(out, *selection, limit, max_bytes)
    return chat._bounded(out, max_bytes)


def main():
    try:
        home, collection, revision, path, pin, framing, layout, first, last, term = sys.argv[1:]
        result = search(Path(home), collection, int(revision), path, expected=pin, framing=framing,
                        layout=layout, first=int(first), last=int(last), term=term)
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable'))
        return 1
    memory.emit(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
