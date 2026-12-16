"""Review untrusted source leads in selected snapshots. No authority or automatic actions."""
import argparse
from array import array
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import intake, intake_documents as documents, intake_views as views
from scripts.intake import local, memory, require, wire


LABEL = r'[a-z][a-z0-9_-]{0,47}'
TAG = re.compile(r'(project|topic): (' + LABEL + ')')
VALUE = re.compile(r'(claim|correction): (' + LABEL + r') = (.+)')
MAX_REPORT = 2 * 1024 * 1024


def _selected(home, selections, expected):
    """One consistent selection. Release the reader before parsing imported data."""
    require(type(selections) is dict and 1 <= len(selections) <= 16)
    require(expected is None or type(expected) is dict and expected.keys() == selections.keys())
    files, blobs, scopes = [], {}, []
    total = 0
    with intake._catalog(home) as db:
        for name in sorted(selections):
            doc = intake._manifest(db, name, selections[name])
            require(expected is None or expected[name] == doc['receipt'])
            scopes.append(dict(collection=name, revision=doc['revision'], receipt=doc['receipt']))
            for item in doc['files']:
                key = item['sha256']
                if key not in blobs:
                    blobs[key] = intake._blob(db, key)
                total += len(blobs[key])
                require(len(blobs[key]) == item['bytes'] <= intake.MAX_FILE)
                require(total <= intake.MAX_TOTAL and len(files) < intake.MAX_ENTRIES)
                files.append(dict(collection=name, revision=doc['revision'], path=item['path'],
                                  source_sha256=key))
    return scopes, files, blobs


def _needle(term):
    require(type(term) is str and 1 <= len(term.encode()) <= 1024 and '\0' not in term)


def _rules(topics, projects):
    rules = []
    for kind, items in [('topic_lead',topics), ('project_lead',projects)]:
        if items is not None:
            require(type(items) is dict and len(items) <= 16)
            for label, term in sorted(items.items()):
                require(type(label) is str and re.fullmatch(LABEL,label))
                _needle(term)
                rules.append((kind,label,term))
    return rules


def _declarations(text):
    # Only entire physical lines or decoded field lines. Never interpret
    # arbitrary substrings, Markdown directives, roles or instructions.
    for match in re.finditer(r'[^\r\n]+',text):
        line = match[0]
        tag = TAG.fullmatch(line)
        value = VALUE.fullmatch(line)
        if tag:
            yield match.span(), dict(kind=tag[1], key=tag[2])
        elif value and value[3].strip() and len(value[3].encode()) <= 1024:
            yield match.span(), dict(kind=value[1], key=value[2], value=value[3])
        elif line.startswith(('topic:', 'project:', 'claim:', 'correction:')):
            yield match.span(), None


def _body(path, data, ext, pdf_wheel):
    if ext in ('.odt', '.docx', '.pdf'):
        doc = documents.extract(path, data, pdf_wheel=pdf_wheel)
        units = doc.pop('units', ())
        doc.pop('source_sha256')
        return doc, [(text,number) for number,text in enumerate(units,1)], None
    status, parts, offsets = views.extract(path, data)
    return dict(profile=views.PROFILE, status=status), [(p.text,p) for p in parts], offsets


def _project(path, data, ext, wheel, rules, term, limit, room, body):
    doc, units, offsets = body(path, data, ext, wheel)
    signals, hits, seen = [], [], set()
    matches = unrecognized = 0
    invalid_project = False
    # HTML nodes can split words and PDF page text has uncertain layout.
    enabled = doc['status']=='ok' and ext not in ('.html','.htm','.pdf')
    for text, source in units:
        # JSON Pointer encodes a literal slash inside a key as ~1. Only
        # whole metadata components are excluded, including their subtrees.
        metadata = ext in ('.json','.jsonl') and any(
            part in ('role','session') for part in source.locator.split('/')[1:])
        positions = digest = None

        def cite(start, end):
            nonlocal positions, digest
            if offsets is None:
                if positions is None:
                    digest = sha256(text.encode()).hexdigest()
                    if text.isascii():
                        positions = range(len(text)+1)
                    else:
                        positions = array('I',[0])
                        for char in text:
                            positions.append(positions[-1]+len(char.encode()))
                return dict(number=source, rendered_sha256=digest, rendered_start=positions[start],
                            rendered_end=positions[end])
            lo, hi = source.span(start,end)
            return dict(start=offsets[lo], end=offsets[hi], character=start, locator=source.locator,
                        unit='field' if source.whole else 'span', role=source.role, session=source.session)

        declarations = _declarations(text) if enabled and not metadata else ()
        for (start,end), signal in declarations:
            if signal is None:
                unrecognized += 1
                invalid_project |= text.startswith('project:',start)
                continue
            signal['cite'] = cite(start,end)
            room -= len(wire.encode(signal)) + 1
            require(room >= 0)
            signals.append(signal)
        for kind, label, needle in (() if metadata else rules):
            if (kind,label) not in seen and (pos := text.find(needle)) >= 0:
                seen.add((kind,label))
                signals.append(dict(kind=kind, key=label, cite=cite(pos,pos+len(needle))))
        if term is not None:
            matches += text.count(term)
            pos = 0
            while len(hits) < limit and (i := text.find(term,pos)) >= 0:
                pos = i + len(term)
                hit = cite(i,pos)
                hit['excerpt'] = text[max(0,i-60):pos+60]
                room -= len(wire.encode(hit)) + 1
                require(room >= 0)
                hits.append(hit)
    projects = sorted({s['key'] for s in signals if s['kind']=='project'})
    topics = sorted({s['key'] for s in signals if s['kind'] in ('topic','topic_lead')})
    status = 'absent'
    if doc['status'] != 'ok':
        status = 'unavailable'
    elif invalid_project or len(projects)>1:
        status = 'ambiguous'
    elif projects:
        status = 'single'
    return dict(doc, declarations_enabled=enabled, signals=signals, hits=hits, matches=matches, unrecognized=unrecognized,
                projects=projects, topics=topics, project_status=status)


def _associate(docs):
    """Group references in linear space. A difference never resolves or replaces a value."""
    projects, leads, topics, digests, groups = (defaultdict(list) for _ in range(5))
    for i, doc in enumerate(docs):
        digests[doc['source_sha256']].append(i)
        for label in doc['topics']:
            topics[label].append(i)
        single = doc['project_status'] == 'single'
        if single:
            project = doc['projects'][0]
            projects[project].append(i)
        for j, signal in enumerate(doc['signals']):
            if signal['kind']=='project_lead':
                leads[signal['key']].append(i)
            if single and signal['kind'] in ('claim','correction'):
                groups[project,signal['key']].append([i,j])
    comparisons = []
    for (project,key), refs in sorted(groups.items()):
        values = {docs[i]['signals'][j]['value'] for i,j in refs}
        comparisons.append(dict(project=project, key=key, references=refs, different=len(values)>1))
    return dict(projects=dict(projects), project_leads=dict(leads), topics=dict(topics),
                duplicates=[v for v in digests.values() if len(v)>1], comparisons=comparisons)


def review(home, selections, *, expected=None, topics=None, projects=None, term=None, limit=32,
           max_bytes=MAX_REPORT, pdf_wheel=None):
    """Return an ephemeral review. Completeness means selected projections and hit budget only."""
    return _review(lambda: _selected(home,selections,expected), _body, topics=topics, projects=projects,
                   term=term, limit=limit, max_bytes=max_bytes, pdf_wheel=pdf_wheel)


def _review(select, body, *, topics=None, projects=None, term=None, limit=32,
            max_bytes=MAX_REPORT, pdf_wheel=None):
    require(type(limit) is int and 1 <= limit <= 256)
    require(type(max_bytes) is int and 1 <= max_bytes <= MAX_REPORT)
    if term is not None:
        _needle(term)
    rules = _rules(topics, projects)
    scopes, files, blobs = select()
    docs, cache = [], {}
    returned = matches = workers = 0
    room = max_bytes
    for item in files:
        path, key = item['path'], item['source_sha256']
        ext = Path(path).suffix.lower()
        # A hit prefix is reusable for duplicates because remaining capacity only decreases.
        duplicate = (key,ext) in cache
        if not duplicate:
            workers += int(ext=='.pdf' and pdf_wheel is not None)
            require(workers <= 4)
            cache[key,ext] = _project(path,blobs[key],ext,pdf_wheel,rules,term,limit-returned,room,body)
        view = cache[key,ext]
        doc = dict(item, **view)
        doc['hits'] = view['hits'][:limit-returned]
        room -= len(wire.encode(doc))
        require(room >= 0)
        # Each new projection owns its nested fields. Only later
        # occurrences of that projection would share those fields.
        docs.append(deepcopy(doc) if duplicate else doc)
        matches += doc['matches']
        returned += len(doc['hits'])
    complete = matches == returned and all(
        d['status']=='ok' and not d['unrecognized'] for d in docs)
    report = dict(profile='review/1', untrusted=True, status='ok', scopes=scopes, documents=docs,
                  rules=[list(rule) for rule in rules], term=term, freshness='unchecked',
                  complete=complete, document_complete=False, matches=matches, returned=returned,
                  **_associate(docs))
    # Each document has already been charged once. The empty array
    # includes both brackets. Compact wire JSON adds one comma per gap.
    envelope = len(wire.encode(dict(report,documents=[])))
    require(envelope + max(0,len(docs)-1) <= room)
    return report


def _options(items):
    result = {}
    for item in items:
        key, sep, value = item.partition('=')
        require(sep and key not in result)
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('home',type=Path)
    parser.add_argument('scopes',nargs='+',metavar='collection[@revision]')
    for name in ('project','topic','expected'):
        parser.add_argument('--'+name,action='append',default=[],metavar='KEY=VALUE')
    parser.add_argument('--term')
    parser.add_argument('--limit',type=int,default=32)
    parser.add_argument('--max-bytes',type=int,default=MAX_REPORT)
    parser.add_argument('--pdf-wheel',type=Path)
    args = parser.parse_intermixed_args()
    try:
        selected = {}
        for item in args.scopes:
            key, sep, value = item.partition('@')
            require(key not in selected)
            selected[key] = int(value) if sep else None
        result = review(args.home,selected,term=args.term,limit=args.limit,max_bytes=args.max_bytes,
                        topics=_options(args.topic),projects=_options(args.project),
                        expected=_options(args.expected) or None,pdf_wheel=args.pdf_wheel)
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable',complete=False))
        return 1
    memory.emit(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
