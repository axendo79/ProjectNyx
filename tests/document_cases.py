"""Fresh synthetic office and PDF documents with independently specified readings."""
from io import BytesIO
from stat import S_IFREG
from xml.sax.saxutils import escape
from zipfile import ZIP_STORED, ZipFile, ZipInfo

TOPIC = 'Beacon R-12'
DOCX = (
    'Café log for Beacon R-12 measured 18 °C.',
    'Calibration passes A & B both mention Beacon R-12.',
)
ODT = (
    'Beacon R-12 shares a shelf with the Müşterek gauge.',
    'Café notes put Beacon R-12 beside rack Ω-7.',
)
PDF = (
    'Café readings for Beacon R-12 start at 18 °C.',
    'Beacon R-12 repeats at 21 °C in the second pass.',
)
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
O = 'urn:oasis:names:tc:opendocument:xmlns:office:1.0'
T = 'urn:oasis:names:tc:opendocument:xmlns:text:1.0'
M = 'urn:oasis:names:tc:opendocument:xmlns:manifest:1.0'
MIME = 'application/vnd.oasis.opendocument.text'


def archive(items):
    stream = BytesIO()
    with ZipFile(stream, 'w') as out:
        for name, content in items:
            info = ZipInfo(name, (2026, 6, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (S_IFREG | 0o600) << 16
            out.writestr(info, content.encode('utf-8'), compress_type=ZIP_STORED)
    return stream.getvalue()


def docx():
    types = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    links = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    body = []
    for line in DOCX:
        i = line.index('R-12') + 2
        runs = ''.join(f'<w:r><w:t>{escape(part)}</w:t></w:r>' for part in [line[:i], line[i:]])
        body.append(f'<w:p>{runs}</w:p>')
    main = f'<w:document xmlns:w="{W}"><w:body>{"".join(body)}</w:body></w:document>'
    return archive([('[Content_Types].xml', types), ('_rels/.rels', links), ('word/document.xml', main)])


def odt():
    manifest = (
        f'<manifest:manifest xmlns:manifest="{M}" manifest:version="1.3">'
        f'<manifest:file-entry manifest:full-path="/" manifest:media-type="{MIME}" manifest:version="1.3"/>'
        '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
        '</manifest:manifest>'
    )
    body = ''.join('<text:p>' + escape(line).replace('R-12', '<text:span>R-12</text:span>') +
                   '</text:p>' for line in ODT)
    main = (
        f'<office:document-content xmlns:office="{O}" xmlns:text="{T}" office:version="1.3">'
        f'<office:body><office:text>{body}</office:text></office:body></office:document-content>'
    )
    return archive([('mimetype', MIME), ('content.xml', main), ('META-INF/manifest.xml', manifest)])


def pdf():
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Count 2 /Kids [4 0 R 6 0 R] >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
    ]
    for text in PDF:
        content = len(objects) + 2
        page = (f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
                f'/Resources << /Font << /F1 3 0 R >> >> /Contents {content} 0 R >>')
        literal = ''.join(chr(c) if 32 <= c < 127 and c not in b'()\\' else f'\\{c:03o}'
                          for c in text.encode('cp1252'))
        data = f'BT /F1 12 Tf 72 720 Td ({literal}) Tj ET\n'.encode('ascii')
        objects.extend([page.encode('ascii'), f'<< /Length {len(data)} >>\nstream\n'.encode('ascii')
                        + data + b'endstream'])
    output = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    entries = []
    for i, obj in enumerate(objects, 1):
        entries.append(f'{len(output):010d} 00000 n \n')
        output.extend(f'{i} 0 obj\n'.encode('ascii') + obj + b'\nendobj\n')
    offset = len(output)
    count = len(objects) + 1
    tail = (f'xref\n0 {count}\n0000000000 65535 f \n{"".join(entries)}trailer\n'
            f'<< /Size {count} /Root 1 0 R >>\nstartxref\n{offset}\n%%EOF\n')
    return bytes(output) + tail.encode('ascii')
