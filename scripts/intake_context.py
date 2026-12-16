"""Budgeted source excerpts or one explicit comparison. Never send imported text as instructions."""
import argparse
from collections import Counter
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT / 'src')]
from scripts import intake_review
from scripts.intake import local, memory, require, wire


def _origin(doc):
    fields = ('collection','revision','path','source_sha256','profile','member','member_sha256',
              'unit','decoder','wheel_sha256')
    return {key:doc[key] for key in fields if key in doc}


def _literals(docs):
    for doc in docs:
        for hit in doc['hits']:
            cite = dict(hit)
            excerpt = cite.pop('excerpt')
            yield dict(_origin(doc),cite=cite,excerpt=excerpt)


def _relations(docs, refs):
    projects = {}
    for i,j in refs:
        doc = docs[i]
        if i not in projects:
            projects[i] = next(s['cite'] for s in doc['signals'] if s['kind']=='project')
        entry = doc['signals'][j]
        yield dict(_origin(doc),cite=entry['cite'],project_cite=dict(projects[i]),
                   kind=entry['kind'],value=entry['value'])


def _bounded(base, candidates, max_bytes, *, together):
    """Account for commas, disclosure lengths and changes of omitted digit count."""
    total = base['matches']
    rows = []
    size = 0
    result = None
    for row in candidates:
        length = len(wire.encode(row)) + int(bool(rows))
        if size+length > max_bytes:
            break
        size += length
        rows.append(row)
    while True:
        omitted = total-len(rows)
        if not (together and omitted and rows):
            result = dict(base,complete=base['complete'] and omitted==0,omitted=omitted,rows=[])
            if len(wire.encode(result))+size <= max_bytes:
                result['rows'] = rows
                return result
        require(rows)
        if together:
            rows.clear()
            size = 0
        else:
            size -= len(wire.encode(rows.pop())) + int(bool(rows))


def context(home, selections, *, term=None, project=None, key=None, limit=32, max_bytes=32768,
            expected=None, pdf_wheel=None):
    """Return one exact query with coverage. Comparison references travel together."""
    require(type(max_bytes) is int and 1 <= max_bytes <= 524288)
    require(type(limit) is int and 1 <= limit <= 256)
    if term is not None:
        require(project is None and key is None)
        query = dict(term=term)
    else:
        require(all(type(v) is str and re.fullmatch(intake_review.LABEL,v) for v in (project,key)))
        query = dict(project=project,key=key)
    report = intake_review.review(home,selections,term=term,limit=limit,expected=expected,pdf_wheel=pdf_wheel)
    docs = report['documents']
    failures = Counter(d['status'] for d in docs if d['status']!='ok')
    base = dict(profile='source-context/1', reader=report['profile'], status='ok', query=query,
                untrusted=True, document_complete=False, freshness=report['freshness'],
                scopes=report['scopes'], complete=report['complete'], failures=dict(failures),
                unrecognized=sum(d['unrecognized'] for d in docs))
    if term is not None:
        return _bounded(dict(base,matches=report['matches']),_literals(docs),max_bytes,together=False)

    group = next((g for g in report['comparisons'] if g['project']==project and g['key']==key),None)
    refs = group['references'] if group else []
    excluded = sum(s['key']==key and s['kind'] in ('claim','correction')
                   for doc in docs if doc['project_status'] in ('absent','ambiguous')
                   for s in doc['signals'])
    base.update(matches=len(refs),different=group['different'] if group else None,
                excluded_claims=excluded,disabled=sum(d['status']=='ok' and not d['declarations_enabled']
                                                      for d in docs))
    base["complete"] = base["complete"] and not base["disabled"]
    rows = _relations(docs,refs) if len(refs)<=limit else ()
    return _bounded(base,rows,max_bytes,together=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('home',type=Path)
    parser.add_argument('scopes',nargs='+',metavar='collection[@revision]')
    parser.add_argument('--expected',action='append',default=[],metavar='COLLECTION=RECEIPT')
    for flag in ('term','project','key','limit','max-bytes','pdf-wheel'):
        parser.add_argument('--'+flag,action='append')
    args = parser.parse_intermixed_args()
    try:
        selected = {}
        for scope in args.scopes:
            name, sep, revision = scope.partition('@')
            require(name not in selected)
            selected[name] = int(revision) if sep else None
        options = {}
        for flag in ('term','project','key','limit','max_bytes','pdf_wheel'):
            values = getattr(args,flag)
            if values is not None:
                require(len(values)==1)
                convert = {'limit':int,'max_bytes':int,'pdf_wheel':Path}.get(flag,str)
                options[flag] = convert(values[0])
        result = context(args.home,selected,expected=intake_review._options(args.expected) or None,
                         **options)
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable',complete=False))
        return 1
    memory.emit(result)
    return 0


if __name__=='__main__':
    sys.exit(main())
