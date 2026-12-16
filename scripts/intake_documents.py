"""Selected body text from staged documents. No office application, rendering or macros."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.parsers import expat
from zipfile import BadZipFile, ZIP_STORED, ZIP_DEFLATED, ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import intake
from scripts.intake import memory, require

WORD = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
OFFICE = 'urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
TEXT = 'urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
MIME = b'application/vnd.oasis.opendocument.text'
WHEEL = '3a424a03c8eb7fee05a7224b74db97f117b2fadb1627bfdee0cf5b27561492e9'
MAX_MEMBER = 2 * 1024 * 1024
MAX_UNITS = 2048
MAX_TEXT = 256 * 1024


def _reject(*args):
    raise ValueError('unsupported document structure')


def _paragraphs(xml, word):
    root = [WORD+'document', WORD+'body'] if word else [
        OFFICE+'document-content', OFFICE+'body', OFFICE+'text']
    paragraphs = {WORD+'p'} if word else {TEXT+'p', TEXT+'h'}
    stack, units = [], []
    current = None
    count = length = bodies = 0

    def data(value):
        nonlocal length
        if current is not None and (not word or stack[-1] == WORD+'t'):
            length += len(value.encode())
            require(length <= MAX_TEXT)
            current.append(value)

    def start(tag, attrs):
        nonlocal count, current, bodies
        count += 1
        require(count <= 50000 and len(stack) < 64)
        stack.append(tag)
        require(stack[0] == root[0])
        if stack == root:
            bodies += 1
        if stack[:len(root)] != root:
            return
        if tag in paragraphs:
            require(current is None and len(units) < MAX_UNITS)
            current = []
        elif tag in (WORD+'del', WORD+'ins', WORD+'moveFrom', WORD+'moveTo', WORD+'fldSimple',
                     WORD+'fldChar', WORD+'vanish', WORD+'altChunk', TEXT+'tracked-changes', OFFICE+'annotation'):
            _reject()
        elif current is not None:
            if tag in (WORD+'tab', WORD+'br', WORD+'cr'):
                current.append('\t' if tag == WORD+'tab' else '\n')
            elif tag == TEXT+'s':
                repeats = int(attrs.get(TEXT+'c', '1'))
                require(1 <= repeats <= 1024)
                data(' '*repeats)
            elif tag in (TEXT+'tab', TEXT+'line-break'):
                data('\t' if tag == TEXT+'tab' else '\n')

    def end(tag):
        nonlocal current
        if tag in paragraphs and current is not None:
            units.append(''.join(current))
            current = None
        stack.pop()

    _xml(xml, start, end, data)
    require(bodies == 1 and not stack)
    return units


def _member(package, raw, name, limit):
    # ZipExtFile alone trusts the central directory's original size. Check
    # the selected compressed slice and limit actual output independently.
    info = package.getinfo(name)
    require(not info.is_dir() and info.file_size <= limit)
    with package.open(info):
        pass  # local name, encryption and overlap checks
    position = info.header_offset
    flags, method = struct.unpack_from('<HH', raw, position+6)
    require(flags == info.flag_bits and flags & ~0x080e == 0)
    declared = struct.unpack_from('<III', raw, position+14)
    expected = (info.CRC, info.compress_size, info.file_size)
    names, extra = struct.unpack_from('<HH',raw,position+26)
    start = position+30+names+extra
    data = raw[start:start+info.compress_size]
    require(len(data) == info.compress_size and method == info.compress_type)
    if flags & 8:
        require(declared == (0,0,0))
        end = start + info.compress_size
        if raw.startswith(b'PK\x07\x08', end):
            end += 4
        require(struct.unpack_from('<III', raw, end) == expected)
    else:
        require(declared == expected)
    if method == ZIP_DEFLATED:
        decoder = zlib.decompressobj(-15)
        data = decoder.decompress(data, limit+1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail)
    require(len(data) == info.file_size and zlib.crc32(data) == info.CRC)
    return data


def _xml(xml, start, end=None, data=None):
    require(b'\0' not in xml)
    xml.decode('utf-8')
    parser = expat.ParserCreate(encoding='UTF-8',namespace_separator='}')
    parser.XmlDeclHandler = lambda _, encoding, __: require(
        not encoding or encoding.lower() == 'utf-8')
    parser.StartDoctypeDeclHandler = _reject
    parser.EntityDeclHandler = _reject
    parser.ExternalEntityRefHandler = _reject
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = data
    parser.Parse(xml, True)


def _declaration(xml, root, child, selector, expected):
    depth = count = 0
    found = []

    def start(tag, attrs):
        nonlocal depth, count
        depth += 1
        count += 1
        require(depth <= 32 and count <= 4096)
        if depth == 1:
            require(tag == root)
        if depth == 2 and tag == child and selector(attrs):
            require(attrs.get('TargetMode', 'Internal') == 'Internal')
            require(all(attrs.get(key) == value for key, value in expected.items()))
            found.append(tag)

    def end(tag):
        nonlocal depth
        depth -= 1

    _xml(xml, start, end)
    require(len(found) == 1)


def _package_type(package, raw, word):
    def meta(name):
        return _member(package, raw, name, 256*1024)

    if word:
        types = 'http://schemas.openxmlformats.org/package/2006/content-types}'
        rels = 'http://schemas.openxmlformats.org/package/2006/relationships}'
        main = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument'
        _declaration(meta('[Content_Types].xml'), types+'Types', types+'Override',
                     lambda a: a.get('PartName') == '/word/document.xml',
                     {'ContentType':'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'})
        _declaration(meta('_rels/.rels'), rels+'Relationships', rels+'Relationship',
                     lambda a: a.get('Type') == main, {'Target':'word/document.xml'})
    else:
        require(_member(package,raw,'mimetype',len(MIME)) == MIME)
        ns = 'urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}'
        _declaration(meta('META-INF/manifest.xml'), ns+'manifest', ns+'file-entry',
                     lambda a: a.get(ns+'full-path') == '/', {ns+'media-type':MIME.decode()})


def _office(raw, word):
    member = 'word/document.xml' if word else 'content.xml'
    require(raw.startswith(b'PK\x03\x04'))
    with ZipFile(BytesIO(raw)) as package:
        items = package.infolist()
        require(1 <= len(items) <= 128)
        seen = set()
        for item in items:
            name = item.filename
            key = name.removesuffix('/').casefold()
            require(name == item.orig_filename and len(name) <= 256 and key not in seen)
            require('\\' not in name and ':' not in name and not key.endswith('vbaproject.bin'))
            require(all(piece not in ('', '.', '..') for piece in name.removesuffix('/').split('/')))
            kind = stat.S_IFDIR if item.is_dir() else stat.S_IFREG
            require(stat.S_IFMT(item.external_attr >> 16) in (0,kind))
            require(item.compress_type in (ZIP_STORED, ZIP_DEFLATED) and not item.flag_bits & 1)
            require(item.file_size <= MAX_MEMBER)
            seen.add(key)
        require(sum(item.file_size for item in items) <= 4*MAX_MEMBER)
        _package_type(package,raw,word)
        xml = _member(package,raw,member,MAX_MEMBER)
    return dict(member=member, member_sha256=sha256(xml).hexdigest(),
                unit='paragraph', units=_paragraphs(xml, word))


def _valid_units(units, maximum):
    require(type(units) is list and len(units) <= maximum)
    require(all(type(s) is str and '\0' not in s for s in units))
    require(sum(len(s.encode()) for s in units) <= MAX_TEXT)


def _pdf_worker(wheel):
    # Only this short-lived Linux worker imports the optional decoder.
    import resource
    for kind, bound in ((resource.RLIMIT_AS, 384 * 1024**2), (resource.RLIMIT_CPU, 6)):
        soft, hard = resource.getrlimit(kind)
        value = min([bound] + [n for n in (soft,hard) if n != resource.RLIM_INFINITY])
        resource.setrlimit(kind, (value, value))
    require(sha256(wheel.read_bytes()).hexdigest() == WHEEL)
    sys.path.insert(0, str(wheel))
    import pypdf
    require(pypdf.__version__ == '7.4.0')
    data = sys.stdin.buffer.read(intake.MAX_FILE+1)
    require(len(data) <= intake.MAX_FILE and data.startswith(b'%PDF-'))
    reader = pypdf.PdfReader(BytesIO(data), strict=True)
    require(not reader.is_encrypted and 1 <= len(reader.pages) <= 64)
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text())
        _valid_units(pages, 64)
    memory.emit(pages)


def _pdf(data, wheel):
    if sys.platform != 'linux' or wheel is None:
        return None
    intake._parents(wheel)
    verified = intake._read(wheel, intake.MAX_FILE)
    if sha256(verified).hexdigest() != WHEEL:
        return None
    with TemporaryDirectory() as folder:
        copy = Path(folder) / 'reader.whl'
        copy.write_bytes(verified)
        command = [sys.executable, '-IBS', str(Path(__file__).resolve()), '_pdf_worker', str(copy)]
        result = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                cwd=folder, env={}, timeout=10)
    if result.returncode != 0:
        return None
    pages = json.loads(result.stdout)
    _valid_units(pages, 64)
    if not pages or any(not page.strip() for page in pages):
        return None
    return dict(unit='page', units=pages, decoder='pypdf-7.4.0', wheel_sha256=WHEEL)


def extract(path, data, *, pdf_wheel=None):
    """Return body text only. The original digest and derived coordinates are distinct."""
    require(type(data) is bytes and len(data) <= intake.MAX_FILE)
    ext = Path(path).suffix.lower()
    base = dict(untrusted=True, document_complete=False, profile='document-body/1',
                source_sha256=sha256(data).hexdigest())
    try:
        if ext in ('.docx', '.odt'):
            result = _office(data, ext == '.docx')
        elif ext == '.pdf':
            result = _pdf(data, pdf_wheel)
        else:
            return dict(base, status='unsupported')
        if result:
            _valid_units(result['units'], MAX_UNITS)
            if any(s.strip() for s in result['units']):
                return dict(base, status='ok', **result)
        return dict(base, status='unavailable')
    except (ValueError, RuntimeError, LookupError, struct.error, BadZipFile, expat.ExpatError, zlib.error, EOFError):
        return dict(base, status='invalid')
    except (OSError, subprocess.TimeoutExpired):
        return dict(base, status='unavailable')


def read(home, collection, revision, path, *, expected=None, pdf_wheel=None):
    with intake._catalog(home) as db:
        doc = intake._manifest(db, collection, revision)
        require(expected is None or doc['receipt'] == expected)
        item = next((item for item in doc['files'] if item['path'] == path), None)
        require(item is not None)
        data = intake._blob(db, item['sha256'])
    # A separate decoder never holds the read transaction open.
    return dict(extract(path, data, pdf_wheel=pdf_wheel), collection=collection,
                revision=doc['revision'], receipt=doc['receipt'], path=path)


def find(result, term, *, limit=32):
    """Refuse an overflowing selection. Offsets address rendered UTF-8, never the archive."""
    require(result['status'] == 'ok' and type(term) is str and 0 < len(term.encode()) <= 1024)
    require(type(limit) is int and 1 <= limit <= 256)
    needle = term.encode()
    rows = []
    for i, text in enumerate(result['units'], 1):
        data = text.encode()
        pos = 0
        while (start := data.find(needle, pos)) != -1:
            require(len(rows) < limit)
            pos = start + len(needle)
            rows.append(dict(number=i, rendered_start=start, rendered_end=pos,
                             rendered_sha256=sha256(data).hexdigest()))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('home', type=Path)
    parser.add_argument('collection')
    parser.add_argument('revision', type=int)
    parser.add_argument('path')
    parser.add_argument('--pdf-wheel', type=Path)
    parser.add_argument('--expected')
    args = parser.parse_args()
    try:
        result = read(args.home, args.collection, args.revision, args.path, expected=args.expected,
                      pdf_wheel=args.pdf_wheel)
    except intake.local.POSSIBLE:
        result = dict(status='unavailable', document_complete=False)
    memory.emit(result)
    return int(result['status'] != 'ok')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '_pdf_worker' and sys.platform == 'linux':
        _pdf_worker(Path(sys.argv[2]))
    else:
        sys.exit(main())
