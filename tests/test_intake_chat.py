from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from scripts import intake, intake_chat as chat, intake_recovery, intake_views


CASES = json.loads(Path(__file__).with_name('chat_exports.json').read_bytes())


def stage(tmp_path,value,filename='chat.json'):
    home, path = tmp_path/'catalog',tmp_path/filename
    raw = value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=True).encode()
    path.write_bytes(raw)
    intake.initialize(home)
    receipt = intake.scan(home,'case',path)['receipt']
    return home,path,raw,receipt


def read(home,pin,layout='messages',term='rim',revision=1,path='chat.json',**kwargs):
    return chat.search(home,'case',revision,path,layout=layout,expected=pin,term=term,**kwargs)


def test_linear_labels_content_parts_and_original_byte_citations(tmp_path):
    home, _, data, pin = stage(tmp_path,CASES['simple'])
    result = read(home,pin)
    assert result['source_sha256']==sha256(data).hexdigest()
    assert result['revision']==1 and result['receipt']==pin and result['collection']=='case'
    assert result['untrusted'] and result['freshness']=='unchecked' and not result['document_complete']
    assert result['messages']==result['matches']==len(result['hits'])==5
    assert result['complete'] and result['conversations']==2
    assert [h['conversation'] for h in result['hits']]==['/0','/0','/1','/1','/1']
    assert [h['role']['value'] for h in result['hits']]==['user','assistant','assistant','user','assistant']
    first, second, other, cleared, last = result['hits']
    assert other['session']['value']=='south' and cleared['session']['status']=='null'
    assert cleared['session']['locator']=='/1/messages/1/session'
    assert second['unit']=='field' and b'\\u00e9' in data[second['start']:second['end']]
    assert last['locator']=='/1/messages/2/content/0/text'
    assert last['session']['locator']=='/1/session'
    for hit in result['hits']:
        assert hit['branch']=='linear'
        for label in ('role','session'):
            item = hit[label]
            if item['status']=='text':
                assert data[item['start']:item['end']].decode()==item['value']
        if hit['unit']=='span':
            assert data[hit['start']:hit['end']]==b'rim'
    assert 'comparisons' not in result


@pytest.mark.parametrize('name',['labels','titles'])
def test_metadata_is_never_a_message(tmp_path,name):
    home,_,_,pin = stage(tmp_path,CASES[name])
    result = read(home,pin,term='project:')
    assert result['matches']==0 and not result['hits'] and result['complete']
    assert intake_views.search(home,{'case':1},'project:')['matches']>0


def test_both_branches_visible_across_revisions_restart_and_restore(tmp_path):
    home,path,old,first = stage(tmp_path,CASES['branches'])
    path.write_bytes(json.dumps(CASES['swapped']).encode())
    second = intake.scan(home,'case',path)['receipt']
    path.unlink()
    pins = {'case':second}
    archive, copy = tmp_path/'archive',tmp_path/'restored'
    digest = intake_recovery.backup(home,archive,expected=pins)['sha256']
    intake_recovery.restore(archive,copy,expected=pins,sha256=digest)
    for revision,pin,states in [(1,first,['ancestor','alternative','reported','reported']),
                                (2,second,['ancestor','reported','alternative','reported'])]:
        current = read(home,pin,'mapping',revision=revision)
        assert read(copy,pin,'mapping',revision=revision)==current
        assert current['matches']==4 and current['complete']
        rows = current['hits']
        assert [h['branch'] for h in rows]==states
        assert [h['node'] for h in rows]==['root','pick/1','pick/2~x','root']
        assert [h['conversation_id']['value'] for h in rows]==['pine','pine','pine','elm']
        assert rows[1]['parent']['value']=='root'
        assert rows[2]['role']['locator']=='/0/mapping/pick~12~0x/message/author/role'
        assert rows[2]['locator']=='/0/mapping/pick~12~0x/message/content/parts/0'
        assert rows[2]['current_node']['locator']=='/0/current_node'
        assert rows[3]['role']['value']=='system' and rows[3]['conversation']=='/1'
        assert rows[3]['node']==rows[0]['node'] and rows[3]['message']!=rows[0]['message']
    assert intake.original(copy,'case',1,'chat.json')==old
    with pytest.raises(ValueError):
        read(copy,second,'mapping',revision=1)


@pytest.mark.parametrize('fault',['unknown','cycle','absent','two-roots','missing-parent',
                                  'children','duplicate-child','id','invalid-parent','current'])
def test_no_inferred_branch_on_ambiguous_links(tmp_path,fault):
    data = deepcopy(CASES['branches'])
    group = data[0]
    nodes = group['mapping']
    child = nodes['pick/1']
    if fault=='unknown':
        child['parent'] = 'elsewhere'
    if fault=='cycle':
        child['parent'] = 'pick/2~x'
        nodes['pick/2~x']['parent'] = 'pick/1'
        for node in nodes.values():
            del node['children']
    if fault=='absent':
        del group['current_node']
    if fault=='two-roots':
        child['parent'] = None
    if fault=='missing-parent':
        del child['parent']
    if fault=='children':
        nodes['root']['children'] = []
    if fault=='duplicate-child':
        nodes['root']['children'].append('pick/1')
    if fault=='id':
        child['id'] = 'root'
    if fault=='invalid-parent':
        child['parent'] = ['root']
    if fault=='current':
        group['current_node'] = 'not-a-node'
    home,_,_,pin = stage(tmp_path,data)
    result = read(home,pin,'mapping')
    assert [r['branch'] for r in result['hits']]==['unresolved']*3+['reported']
    assert result['unresolved_conversations']==1 and not result['complete']


def test_untrusted_roles_and_incomplete_parts(tmp_path):
    content = ['rim',{'type':'text','text':'rim'},{'type':'image','text':'rim'}]
    data = {'messages':[{'role':'system','author':{'role':'user'},'content':content},
                        {'role':'assistant','content':{'content_type':'code','parts':['rim']}},
                        {'role':'tool','content':None}]}
    home,_,_,pin = stage(tmp_path,data)
    result = read(home,pin)
    assert result['unsupported_parts']==2 and result['unavailable_messages']==2
    assert result['matches']==2 and not result['complete']
    assert all(h['role']['status']=='conflict' and h['session']['status']=='absent'
               for h in result['hits'])
    assert result['label_issues']==1
    result['hits'][0]['role']['status'] = 'altered'
    assert result['hits'][1]['role']['status']=='conflict'


def test_selection_and_byte_pressure_preserve_prefix(tmp_path):
    home,_,_,pin = stage(tmp_path,CASES['branches'])
    result = read(home,pin,'mapping')
    n = len(intake.wire.encode(result))
    assert read(home,pin,'mapping',max_bytes=n)==result
    for options in [dict(max_bytes=n-1),dict(limit=3)]:
        got = read(home,pin,'mapping',**options)
        assert got['hits']==result['hits'][:3]
        assert got['omitted']==1 and not got['complete']
        assert len(intake.wire.encode(got))<n
    for args in [dict(layout='auto'),dict(limit=True),dict(revision=None),dict(revision=True),
                 dict(max_bytes=1),dict(max_bytes=524289),dict(term=''),dict(path='../chat.json')]:
        with pytest.raises(ValueError):
            read(home,pin,**args)
    wrong = read(home,pin)
    assert not wrong['hits'] and not wrong['complete'] and wrong['unsupported_conversations']==2


@pytest.mark.parametrize('data,status',[
    (b'{"messages":[],"messages":[]}', 'invalid'),
    (b'{"messages":[{"content":"rim","content":"other"}]}','invalid'),
    (b'{"messages":[{"content":"rim"}]}'+b' '*(256*1024),'limit'),
    (b'{"messages": [NaN]}','invalid'),
    (b'{"messages":[{"content":"\\ud800"}]}','invalid'),
    (b'[[', 'invalid'),
])
def test_malformed_or_limited_input_is_preserved(tmp_path,data,status):
    home,_,_,pin = stage(tmp_path,data)
    output = read(home,pin)
    assert output['status']==status and not output['complete'] and not output['hits']
    assert intake.original(home,'case',1,'chat.json')==data


def test_cli_cannot_choose_a_filesystem_source(tmp_path):
    home,path,_,pin = stage(tmp_path,CASES['simple'])
    command = [sys.executable,'-IBS',str(Path(chat.__file__)),str(home),'case','1',path.name,
               pin,'messages','rim']
    assert json.loads(subprocess.check_output(command))==read(home,pin)
    command[6] = str(path)
    p = subprocess.run(command,capture_output=True)
    assert p.returncode and json.loads(p.stdout)==dict(status='unavailable') and not p.stderr
    archive, copy = tmp_path/'archive',tmp_path/'copy'
    pins = {'case':pin}
    ticket = intake_recovery.backup(home,archive,expected=pins)
    intake_recovery.restore(archive,copy,expected=pins,sha256=ticket['sha256'])
    with sqlite3.connect(copy/intake.DB) as db:
        db.execute("UPDATE blobs SET data=x'00'")
    db.close()
    with pytest.raises(ValueError):
        read(copy,pin)
    assert read(home,pin)['matches']==5


@pytest.mark.parametrize('message',[
    {'author':'assistant'},{'author':['user']},{'role':'  '},{'role':'x\nnext'},
    {'session':'a\x1bb'},{'author':{'role':'n'*129}},{'role':'q'*129},
])
def test_invalid_message_labels_cannot_appear_as_complete_attribution(tmp_path,message):
    data = dict(messages=[dict(message,content=['needle'])])
    home,_,_,pin = stage(tmp_path,data)
    result = read(home,pin,term='needle')
    assert result['matches']==1 and not result['complete'] and result['label_issues']==1


def test_text_part_with_nested_alternative_is_not_silently_selected(tmp_path):
    body = [{'type':'text','text':'rim','parts':['hidden rim']},'visible rim']
    home,_,_,pin = stage(tmp_path,dict(messages=[dict(content=body)]))
    result = read(home,pin)
    assert result['matches']==1 and result['hits'][0]['excerpt']=='visible rim'
    assert result['unsupported_parts']==1 and not result['complete']


def test_nonprinting_node_id_cannot_establish_reported_branch(tmp_path):
    name = 'note\nother'
    group = dict(mapping={name:dict(parent=None,message=dict(content='rim'))},current_node=name)
    home,_,_,pin = stage(tmp_path,group)
    result = read(home,pin,'mapping')
    assert result['matches']==1 and result['hits'][0]['branch']=='unresolved'
    assert not result['complete']


def test_counters_never_hide_truncated_coverage(tmp_path):
    data = dict(messages=[{'content':'x'*24000},{'content':'x'*13000}])
    home,_,_,pin = stage(tmp_path,data)
    result = read(home,pin,term='x',max_bytes=2048)
    assert result['matches']==37000 and 0<len(result['hits'])<5
    assert not result['complete'] and result['omitted']==37000-len(result['hits'])
    assert len(intake.wire.encode(result))<=2048


@pytest.mark.parametrize('body,status',[
    ([{'messages':[]}] * 128,'ok'),([{'messages':[]}] * 129,'limit'),
    ({'messages':[{}]*4096},'ok'),({'messages':[{}]*4097},'limit'),
    ({'messages':[{'role':'r','content':'rim'}]*2049},'invalid'),
])
def test_source_limits_do_not_yield_partial_evidence(tmp_path,body,status):
    home,_,_,pin = stage(tmp_path,body)
    result = read(home,pin)
    assert not result['hits'] and result['status']==status
    if status!='ok':
        assert not result['complete'] and result['matches']==0


def test_reported_path_through_structural_parent_and_utf8_offsets(tmp_path):
    data = {'conversation_id':'湖','current_node':'note/⭐','mapping':{
        'base':{'message':None,'parent':None},
        'note/⭐':{'parent':'base','message':{'author':{'role':'assistant'},
                    'content':{'content_type':'text','parts':['café 💬⭐💬']}}},
    }}
    home,_,raw,pin = stage(tmp_path,json.dumps(data,ensure_ascii=False).encode())
    answer = read(home,pin,'mapping','💬')
    assert answer['complete'] and answer['structural_nodes']==1 and answer['messages']==1
    assert [h['character'] for h in answer['hits']]==[5,7]
    for hit in answer['hits']:
        assert hit['branch']=='reported' and hit['unit']=='span'
        assert raw[hit['start']:hit['end']]=='💬'.encode()
        assert hit['locator']=='/mapping/note~1⭐/message/content/parts/0'
