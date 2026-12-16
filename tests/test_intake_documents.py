from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import pytest

import document_cases as cases
from scripts import intake, intake_documents as docs


@pytest.mark.parametrize('extension,maker,member,expected',[
    ('docx',cases.docx,'word/document.xml',cases.DOCX),
    ('odt',cases.odt,'content.xml',cases.ODT),
])
def test_body_paragraphs_and_derived_byte_citations(tmp_path,extension,maker,member,expected):
    home = tmp_path / 'stage'
    file = tmp_path / ('item.' + extension)
    data = maker()
    file.write_bytes(data)
    intake.initialize(home)
    prior = intake.scan(home, 'demo', file)
    file.write_bytes(b'damaged later')
    intake.scan(home, 'demo', file)
    result = docs.read(home, 'demo', 1, file.name, expected=prior['receipt'])
    assert result['untrusted'] and not result['document_complete'] and result['status']=='ok'
    assert result['units'] == list(expected) and result['unit']=='paragraph'
    assert result['source_sha256']==sha256(data).hexdigest() and result['member']==member
    with ZipFile(BytesIO(data)) as source:
        assert result['member_sha256']==sha256(source.read(member)).hexdigest()
    hits = docs.find(result,cases.TOPIC)
    assert len(hits)==2
    for i, hit in enumerate(hits):
        assert hit['number']==i+1
        raw = expected[i].encode()
        assert raw[hit['rendered_start']:hit['rendered_end']]==cases.TOPIC.encode()
        assert hit['rendered_sha256']==sha256(raw).hexdigest()
    bad = docs.read(home, 'demo', 2, file.name)
    assert bad['status']=='invalid' and 'units' not in bad
    with pytest.raises(ValueError):
        docs.find(bad,'x')
    with pytest.raises(ValueError):
        docs.read(home, 'demo', 2, file.name, expected=prior['receipt'])


def replace_body(text):
    with ZipFile(BytesIO(cases.docx())) as src:
        return cases.archive([(n, text if n == 'word/document.xml' else src.read(n).decode()) for n in src.namelist()])


@pytest.mark.parametrize('body',[
    '<no-document/>', '<!DOCTYPE foo><broken/>',
    f'<!DOCTYPE w:document [<!ENTITY x "hidden">]><w:document xmlns:w="{cases.W}">'
    '<w:body><w:p><w:r><w:t>&x;</w:t></w:r></w:p></w:body></w:document>',
    f'<w:document xmlns:w="{cases.W}"><w:body><w:p><w:t>early</w:t></w:p></w:body><bad',
])
def test_unsafe_or_incomplete_office_body_produces_no_evidence(body):
    result = docs.extract('item.docx', replace_body(body))
    assert result['status']=='invalid' and 'units' not in result


@pytest.mark.parametrize('member',[
    '../other','/abs','./a','name\\outside','C:/file','a//b','word/vbaProject.bin',
])
def test_unsafe_member_even_after_selected_body(member):
    with ZipFile(BytesIO(cases.docx())) as src:
        items = [(n,src.read(n).decode()) for n in src.namelist()]
    # Windows normalizes backslashes in ZipInfo before writing. Insert
    # the intended bytes in both headers only after creating the archive.
    placeholder = 'x' * len(member)
    raw = cases.archive([*items,(placeholder,'other')])
    assert raw.count(placeholder.encode())==2
    data = raw.replace(placeholder.encode(),member.encode())
    result = docs.extract('x.docx',data)
    assert result['status']=='invalid' and 'units' not in result


def test_no_fallback_for_false_signatures_or_unpinned_pdf_dependency(tmp_path):
    for name, data in [('a.docx',cases.odt()), ('b.odt',cases.docx()),('a.docx', b'PK\x03\x04')]:
        assert docs.extract(name,data)['status']=='invalid'
    assert docs.extract('img.bin',cases.pdf())['status']=='unsupported'
    assert docs.extract('scan.pdf',cases.pdf())['status']=='unavailable'
    bad = tmp_path/'wrong.whl'
    bad.write_bytes(b'not a package')
    result = docs.extract('scan.pdf',cases.pdf(),pdf_wheel=bad)
    assert result['status']=='unavailable' and 'units' not in result


def test_office_size_limits_and_zero_visible_evidence(monkeypatch):
    with monkeypatch.context() as guard:
        guard.setattr(docs, 'MAX_MEMBER', 10)
        assert docs.extract('x.odt', cases.odt())['status']=='invalid'
    with monkeypatch.context() as guard:
        guard.setattr(docs, 'MAX_UNITS', 1)
        assert docs.extract('x.docx', cases.docx())['status']=='invalid'
    raw = replace_body(f'<w:document xmlns:w="{cases.W}"><w:body/></w:document>')
    assert docs.extract('x.docx',raw)['status']=='unavailable'


def rebuild(source, change):
    with ZipFile(BytesIO(source)) as original:
        contents = {n:original.read(n).decode() for n in original.namelist()}
    change(contents)
    return cases.archive(contents.items())


@pytest.mark.parametrize('encoding',['not-a-charset','windows-1252','base64_codec'])
def test_no_implicit_codec_selection_or_traceback(encoding):
    member = 'word/document.xml'
    def replace(items):
        items[member] = f'<?xml version="1.0" encoding="{encoding}"?>' + items[member]
    result = docs.extract('file.docx', rebuild(cases.docx(),replace))
    assert result['status']=='invalid' and 'units' not in result


@pytest.mark.parametrize('member', ['[Content_Types].xml', '_rels/.rels', 'META-INF/manifest.xml'])
def test_package_metadata_required(member):
    odt = member.startswith('META')
    make, name = (cases.odt, 'a.odt') if odt else (cases.docx,'a.docx')
    for change in [lambda items: items.pop(member), lambda items: items.update({member:'<other/>'})]:
        assert docs.extract(name,rebuild(make(),change))['status']=='invalid'


def test_regular_body_and_bounded_deflate():
    from zipfile import ZIP_DEFLATED, ZipInfo
    from stat import S_IFDIR
    for directory in [False,True]:
        output = BytesIO()
        with ZipFile(BytesIO(cases.docx())) as source, ZipFile(output,'w') as result:
            for name in source.namelist():
                entry = ZipInfo(name)
                if name=='word/document.xml' and directory:
                    entry.external_attr = (S_IFDIR|0o755)<<16
                result.writestr(entry, source.read(name), compress_type=ZIP_DEFLATED)
        answer = docs.extract('item.docx',output.getvalue())
        assert answer['status']==('invalid' if directory else 'ok')


@pytest.mark.parametrize('offset', [6,14,18,22])
def test_refuse_conflicting_local_header(offset):
    source = bytearray(cases.docx())
    with ZipFile(BytesIO(source)) as package:
        pos = package.getinfo('word/document.xml').header_offset
    source[pos+offset] ^= 1
    assert docs.extract('broken.docx',bytes(source))['status']=='invalid'
