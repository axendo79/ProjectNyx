"""Versioned, inert text views of a verified intake snapshot. No requests from source data."""
import argparse
from array import array
from bisect import bisect_left
import csv
from dataclasses import dataclass
from html import unescape
from html.entities import html5
from html.parser import HTMLParser
from io import StringIO
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import intake, local_memory as local
from scripts.intake import memory, require, wire

PROFILE = 'text-fields/1'
MAX_BYTES = 256 * 1024
MAX_PARTS = 4096


@dataclass(frozen=True)
class Part:
    text: str
    start: int
    end: int
    locator: str
    whole: bool = False
    role: str | None = None
    session: str | None = None
    mapping: tuple = ()

    def span(self, lo, hi):
        if self.whole:
            return self.start, self.end
        if self.mapping:
            return self._position(lo)[0], self._position(hi-1)[1]
        return self.start+lo, self.start+hi

    def _position(self, index):
        # Only entity substitutions need entries. Both characters of a
        # multi-character expansion refer to the same raw source token.
        pos = bisect_left(self.mapping, (index+1,)) - 1
        if pos < 0:
            offset = self.start + index
        else:
            _, after, lo, hi = self.mapping[pos]
            if index < after:
                return lo, hi
            offset = hi + index - after
        return offset, offset+1


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def _finite(raw):
    number = float(raw)
    require(math.isfinite(number))
    return number


def _json(source, origin=0, label=''):
    # Validate the entire grammar and all nested keys before selecting any scalar.
    value = json.loads(source, object_pairs_hook=_unique, parse_float=_finite, parse_constant=_finite)
    decoder = json.JSONDecoder()
    ws = re.compile(r'[ \t\r\n]*')
    parts = []

    def visit(node, start, pointer, depth, session=None, role=None):
        require(depth <= 48 and len(pointer) <= 1024)
        i = ws.match(source, start).end()
        if isinstance(node, (list, dict)):
            pos = i+1
            entries = node.items() if isinstance(node, dict) else enumerate(node)
            if isinstance(node, dict) and 'session' in node:
                session = node['session'] if isinstance(node['session'], str) else None
                if session is not None:
                    require(len(session) <= 256)
            for index, (key, child) in enumerate(entries):
                pos = ws.match(source, pos).end()
                if index:
                    require(source[pos] == ',')
                    pos = ws.match(source, pos+1).end()
                tag = None
                if isinstance(node, dict):
                    parsed, end = decoder.raw_decode(source, pos)
                    require(parsed == key)
                    require('\0' not in key)
                    key.encode()
                    pos = ws.match(source, end).end()+1
                    if key == 'content' and isinstance(child, str) and isinstance(node.get('role'), str):
                        tag = node['role']
                        require(len(tag) <= 128)
                        tag.encode()
                escaped = str(key).replace('~','~0').replace('/','~1')
                pos = visit(child, pos, pointer+'/'+escaped, depth+1, session, tag)
            return ws.match(source, pos).end()+1

        _, end = decoder.raw_decode(source, i)
        string = type(node) is str
        left, right = i+int(string), end-int(string)
        raw = source[left:right]
        text = node if string else raw
        require('\0' not in text)
        text.encode()
        require(len(parts) < MAX_PARTS)
        parts.append(Part(text, origin+left, origin+right, label+pointer, raw != text, role, session))
        return end

    try:
        end = visit(value, 0, '', 0)
        require(ws.match(source, end).end() == len(source))
        return parts
    finally:
        del visit  # Release the recursive closure and its document on both paths.


def _lines(text):
    start = 0
    parts = []
    for number, line in enumerate(StringIO(text, newline=''), 1):
        parts.extend(_json(line, start, f'line {number} '))
        start += len(line)
        require(number <= MAX_PARTS and len(parts) <= MAX_PARTS)
    require(start > 0)
    return parts


def _table(text):
    stream = StringIO(text, newline='')
    field = re.compile(r'"(?:[^"]|"")*"|[^,"\r\n]*')
    parts, pos = [], 0
    for row, values in enumerate(csv.reader(stream, strict=True), 1):
        require(row <= MAX_PARTS and len(parts) + len(values) <= MAX_PARTS)
        end = stream.tell()
        for column, value in enumerate(values, 1):
            token = field.match(text, pos)
            require(token is not None)
            raw = token.group()
            quoted = raw.startswith('"')
            require(value == (raw[1:-1].replace('""','"') if quoted else raw))
            parts.append(Part(value, pos, token.end(), f'record {row} field {column} including header', quoted))
            pos = token.end()
            if column < len(values):
                require(text[pos] == ',')
                pos += 1
        require(text[pos:end] in ('', '\n', '\r', '\r\n'))
        pos = end
    return parts


class _Markup(HTMLParser):
    """Text nodes only. Never dereference attributes, run scripts or interpret CSS."""
    hidden = {'script', 'style', 'head', 'template'}

    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0, *(i+1 for i, c in enumerate(source) if c == '\n')]
        self.stack = []
        self.parts = []
        self.paragraph = 0
        self.label = 'text'
        self.pending = []

    def flush_text(self):
        if not self.pending:
            return
        text = ''.join(piece for piece, _, _ in self.pending)
        start, end = self.pending[0][1], self.pending[-1][2]
        mapping = []
        if text != self.source[start:end]:
            offset = 0
            for piece, lo, hi in self.pending:
                if piece != self.source[lo:hi]:
                    mapping.append((offset, offset+len(piece), lo, hi))
                offset += len(piece)
        require(len(self.parts) < MAX_PARTS)
        self.parts.append(Part(text, start, end, self.label, mapping=tuple(mapping)))
        self.pending.clear()

    def handle_starttag(self, tag, attrs):
        self.flush_text()
        if tag in self.hidden:
            self.stack.append(tag)
        if not self.stack and tag == 'p':
            self.paragraph += 1
            self.label = f'paragraph {self.paragraph}'

    def handle_startendtag(self, tag, attrs):
        require(tag not in self.hidden)
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag):
        self.flush_text()
        if tag in self.hidden:
            require(self.stack and self.stack.pop() == tag)
        if not self.stack and tag == 'p':
            self.label = 'text'

    def _append(self, raw, text):
        if not self.stack:
            row, column = self.getpos()
            lo = self.lines[row-1] + column
            require(self.source.startswith(raw, lo))
            if self.pending and self.pending[-1][2] != lo:
                self.flush_text()
            self.pending.append((text, lo, lo+len(raw)))

    def handle_data(self, data):
        self._append(data, data)

    def handle_entityref(self, name):
        raw = '&'+name+';'
        require(name.startswith('#') or name+';' in html5)
        decoded = unescape(raw)
        require(decoded and '\ufffd' not in decoded)
        self._append(raw, decoded)

    def handle_charref(self, name):
        self.handle_entityref('#'+name)


def _html(text):
    parser = _Markup(text)
    parser.feed(text)
    require(not parser.rawdata)
    parser.close()
    parser.flush_text()
    require(not parser.stack)
    return parser.parts


def _plain(text):
    return [Part(text, 0, len(text), 'literal')]


READERS = {'.txt':_plain, '.md':_plain, '.markdown':_plain,
           '.json':_json, '.jsonl':_lines, '.html':_html, '.htm':_html, '.csv':_table}


def extract(path, data):
    reader = READERS.get(Path(path).suffix.lower())
    if reader is None:
        return 'unsupported', [], ()
    if len(data) > MAX_BYTES:
        return 'limit', [], ()
    try:
        text = data.decode('utf-8')
        require('\0' not in text)
        parts = reader(text)
        offsets = array('I', [0])
        for c in text:
            offsets.append(offsets[-1] + len(c.encode()))
        return 'ok', parts, offsets
    except (ValueError, RecursionError, csv.Error, IndexError):
        return 'invalid', [], ()


def search(home, selections, term, *, limit=32, max_bytes=32768, expected=None):
    """Lookup in the selected text fields. Source offsets are 0-based, end-exclusive."""
    require(type(selections) is dict and 1 <= len(selections) <= 16)
    require(type(term) is str and 0 < len(term.encode()) <= 1024)
    require(type(limit) is int and 1 <= limit <= 256 and type(max_bytes) is int and 1 <= max_bytes <= 524288)
    require(expected is None or type(expected) is dict and expected.keys() == selections.keys())
    hits, scopes, errors = [], [], []
    used = matches = skipped = 0
    full = False
    with intake._catalog(home) as db:
        for name in sorted(selections):
            doc = intake._manifest(db, name, selections[name])
            require(expected is None or expected[name] == doc['receipt'])
            scopes.append(dict(collection=name, revision=doc['revision'], receipt=doc['receipt']))
            for item, data in intake._checked(db, doc):
                state, parts, offsets = extract(item['path'], data)
                if state != 'ok':
                    skipped += 1
                    if len(errors) < 16:
                        errors.append(dict(collection=name, path=item['path'], reason=state))
                    continue
                for part in parts:
                    matches += part.text.count(term)
                    pos = 0
                    while not full and (i := part.text.find(term, pos)) != -1:
                        pos = i + len(term)
                        lo, hi = part.span(i, pos)
                        hit = dict(collection=name, revision=doc['revision'], path=item['path'],
                                   source_sha256=item['sha256'], start=offsets[lo], end=offsets[hi],
                                   unit='field' if part.whole else 'span', locator=part.locator,
                                   role=part.role, session=part.session,
                                   excerpt=part.text[max(0, i-80):pos+80], character=i)
                        size = len(wire.encode(hit)) + 1
                        if len(hits) == limit or used+size > max_bytes:
                            full = True
                            break
                        used += size
                        hits.append(hit)
    return dict(status='ok', profile=PROFILE, untrusted=True, scopes=scopes, freshness='unchecked',
                matches=matches, hits=hits, hit_bytes=used, skipped_files=skipped, failures=errors,
                complete=not skipped and matches==len(hits))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('home', type=Path)
    parser.add_argument('term')
    parser.add_argument('scopes', nargs='+', metavar='collection[@revision]')
    parser.add_argument('--limit', type=int, default=32)
    parser.add_argument('--max-bytes', type=int, default=32768)
    args = parser.parse_args()
    try:
        selected = {}
        for scope in args.scopes:
            name, sep, revision = scope.partition('@')
            require(name not in selected)
            selected[name] = int(revision) if sep else None
        result = search(args.home, selected, args.term, limit=args.limit, max_bytes=args.max_bytes)
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable', complete=False))
        return 1
    memory.emit(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
