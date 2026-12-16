"""Search message bodies in a pinned public synthetic JSON export. No agent admission."""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
from scripts import intake, intake_views as views
from scripts.intake import local, memory, require, wire


PROFILE = 'conversation-text/1'


def _pointer(key):
    return key.replace('~','~0').replace('/','~1')


def _label_text(value, limit):
    return type(value) is str and len(value)<=limit and value.isprintable() and bool(value.strip())


def _branch(group):
    """Resolve only a complete reported parent tree within this mapping."""
    nodes = group['mapping']
    current = group.get('current_node')
    if type(current) is not str or current not in nodes:
        return None
    children = defaultdict(set)
    for name,node in nodes.items():
        if (not _label_text(name,256) or type(node) is not dict or 'parent' not in node
                or node.get('id',name)!=name):
            return None
        parent = node['parent']
        if parent is not None and (type(parent) is not str or parent not in nodes):
            return None
        children[parent].add(name)
    if len(children[None])!=1:
        return None
    for name,node in nodes.items():
        if 'children' in node:
            hints = node['children']
            if (type(hints) is not list or not all(type(h) is str for h in hints)
                    or len(hints)!=len(children[name]) or set(hints)!=children[name]):
                return None
    # Each node has one parent. Reaching every node from the sole
    # root excludes cycles even on a branch outside the reported path.
    todo = list(children[None])
    visited = 0
    while todo:
        name = todo.pop()
        todo.extend(children[name])
        visited += 1
    if visited!=len(nodes):
        return None
    result = {current:'reported'}
    while (current:=nodes[current]['parent']) is not None:
        result[current] = 'ancestor'
    return result


def _bodies(content, base):
    """Yield a pointer for each supported string and None for unsupported parts."""
    if type(content) is str:
        yield base
        return
    if type(content) is dict:
        types = [content[k] for k in ('type','content_type') if k in content]
        if not types or any(tag!='text' for tag in types) or 'text' in content:
            yield None
            return
        content = content.get('parts')
        base += '/parts'
    if type(content) is not list:
        if content is not None:
            yield None
        return
    for i,value in enumerate(content):
        pointer = f'{base}/{i}'
        if type(value) is str:
            yield pointer
        elif (type(value) is dict and 'parts' not in value and value.get('type')=='text'
              and value.get('content_type','text')=='text' and type(value.get('text')) is str):
            yield pointer+'/text'
        else:
            yield None


def _messages(group, root, layout, out):
    if type(group) is not dict or ('messages' in group and 'mapping' in group):
        out['unsupported_conversations'] += 1
        return
    messages = group.get(layout)
    if layout=='messages' and type(messages) is list:
        for i,message in enumerate(messages):
            yield message,f'{root}/messages/{i}',None,'linear',None
    elif layout=='mapping' and type(messages) is dict:
        branches = _branch(group)
        if branches is None:
            out['unresolved_conversations'] += 1
        for name,node in messages.items():
            pointer = root+'/mapping/'+_pointer(name)
            if type(node) is not dict or 'message' not in node:
                out['unavailable_messages'] += 1
                continue
            if node['message'] is None:
                out['structural_nodes'] += 1
                continue
            branch = 'unresolved' if branches is None else branches.get(name,'alternative')
            yield node['message'],pointer+'/message',name,branch,node
    else:
        out['unsupported_conversations'] += 1


def _project(out,groups,fields,offsets,limit,max_bytes):
    used = 0
    full = False

    def label(obj,key,base):
        if type(obj) is not dict or key not in obj:
            return dict(status='absent')
        value = obj[key]
        locator = base+'/'+key
        if value is not None and not _label_text(value,128 if key=='role' else 256):
            return dict(status='invalid',locator=locator)
        part = fields[locator]
        return dict(status='null' if value is None else 'text',value=value,locator=locator,
                    start=offsets[part.start],end=offsets[part.end])

    for group,root in groups:
        out['conversations'] += 1
        for message,ptr,name,branch,node in _messages(group,root,out['layout'],out):
            out['messages'] += 1
            if type(message) is not dict:
                out['unavailable_messages'] += 1
                continue
            role = label(message,'role',ptr)
            author = message.get('author')
            nested = label(author,'role',ptr+'/author')
            if author is not None and type(author) is not dict:
                nested = dict(status='invalid',locator=ptr+'/author')
            if role['status']=='absent':
                role = nested
            elif nested['status']!='absent':
                same = (role['status'],role.get('value'))==(nested['status'],nested.get('value'))
                role = dict(role,other=nested) if same else dict(status='conflict',reported=[role,nested])
            session = label(message,'session',ptr) if 'session' in message else label(group,'session',root)
            meta = dict(conversation=root,message=ptr,node=name,branch=branch,role=role,session=session,
                        conversation_id=label(group,'conversation_id',root))
            if node is not None:
                meta.update(parent=label(node,'parent',ptr.removesuffix('/message')),
                            current_node=label(group,'current_node',root))
            out['label_issues'] += sum(v['status'] in ('invalid','conflict') for v in meta.values()
                                       if type(v) is dict)
            available = False
            for locator in _bodies(message.get('content'),ptr+'/content'):
                if locator is None:
                    out['unsupported_parts'] += 1
                    continue
                available = True
                part = fields[locator]
                text = part.text
                out['parts'] += 1
                out['matches'] += text.count(out['term'])
                pos = 0
                while not full and len(out['hits'])<limit and (i:=text.find(out['term'],pos))>=0:
                    pos = i+len(out['term'])
                    lo,hi = part.span(i,pos)
                    hit = dict(deepcopy(meta),locator=locator,start=offsets[lo],end=offsets[hi],
                               character=i,unit='field' if part.whole else 'span',
                               excerpt=text[max(0,i-60):pos+60])
                    used += len(wire.encode(hit))+int(bool(out['hits']))
                    if used>max_bytes:
                        full = True
                    else:
                        out['hits'].append(hit)
            out['unavailable_messages'] += int(not available)


def _bounded(out,max_bytes):
    rows = out['hits']
    lengths = [len(wire.encode(row)) for row in rows]
    total = sum(lengths)
    complete = out['status']=='ok' and not any(out[k] for k in (
        'unsupported_conversations','unresolved_conversations','unavailable_messages',
        'unsupported_parts','label_issues'))
    while True:
        omitted = out['matches']-len(rows)
        result = dict(out,hits=[],complete=complete and not omitted,omitted=omitted)
        if len(wire.encode(result))+total+max(0,len(rows)-1)<=max_bytes:
            result['hits'] = rows
            return result
        require(rows)
        rows.pop()
        total -= lengths.pop()


def search(home, collection, revision, path, *, expected, layout, term, limit=32, max_bytes=32768):
    """Body-only hits from one named file at one exact, receipt-pinned revision."""
    require(type(revision) is int and revision>0 and type(path) is str and path)
    require(type(layout) is str and layout in ('messages','mapping'))
    require(type(term) is str and 0<len(term.encode())<=1024 and '\0' not in term)
    require(type(limit) is int and 1<=limit<=256 and type(max_bytes) is int and 1<=max_bytes<=524288)
    require(type(expected) is str and local.TOKEN.fullmatch(expected))
    with intake._catalog(home) as db:
        doc = intake._manifest(db,collection,revision)
        require(doc['receipt']==expected)
        item, = (item for item in doc['files'] if item['path']==path)
        data = intake._blob(db,item['sha256'])
        require(len(data)==item['bytes']<=intake.MAX_FILE)
    status,parts,offsets = views.extract(path,data) if path.lower().endswith('.json') else ('unsupported',[],())
    out = dict(profile=PROFILE,status=status,layout=layout,term=term,collection=collection,revision=revision,
               path=path,receipt=expected,source_sha256=item['sha256'],untrusted=True,freshness='unchecked',
               document_complete=False,conversations=0,unsupported_conversations=0,unresolved_conversations=0,
               messages=0,structural_nodes=0,unavailable_messages=0,label_issues=0,parts=0,
               unsupported_parts=0,matches=0,hits=[])
    if status=='ok':
        # The field decoder has already validated the complete JSON and
        # rejected repeated keys. Read structure only from those same bytes.
        value = json.loads(data.decode('utf8'))
        if type(value) is list:
            groups = [(group,f'/{i}') for i,group in enumerate(value)] if len(value)<=128 else None
        else:
            groups = [(value,'')]
        if groups is None or sum(len(g[layout]) for g,_ in groups if type(g) is dict
                                 and type(g.get(layout)) in (list,dict))>4096:
            out['status'] = 'limit'
        else:
            _project(out,groups,{p.locator:p for p in parts},offsets,limit,max_bytes)
    return _bounded(out,max_bytes)


def main():
    try:
        home, collection, revision, path, pin, layout, term = sys.argv[1:]
        result = search(Path(home),collection,int(revision),path,expected=pin,layout=layout,term=term)
    except local.POSSIBLE:
        memory.emit(dict(status='unavailable'))
        return 1
    memory.emit(result)
    return 0


if __name__=='__main__':
    sys.exit(main())
