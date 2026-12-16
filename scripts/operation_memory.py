"""Disposable operations-protocol adapter for explicit, invented test records only."""
import argparse
from contextlib import AbstractContextManager, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
from scripts import agent_memory as agent
from scripts.local_memory import require


def _check(condition):
    if not condition:
        raise agent.Unavailable('trial evidence or session unavailable')


@contextmanager
def _reply():
    try:
        yield
    except agent.Unavailable:
        raise
    except (ValueError,TypeError,LookupError,AttributeError) as exc:
        raise agent.Unavailable('invalid synthetic trial response') from exc


def _string(value):
    require(type(value) is str and len(value.encode())<=4096)
    return value


def _subject(key):
    return 'subject-'+sha256(_string(key).encode()).hexdigest()


def _record(item, record_type):
    require(type(item) is record_type and type(item.revision) is int and item.revision.bit_length()<=128)
    return agent.encode(dict(key=_string(item.key),value=_string(item.value),revision=item.revision))


class Operations(AbstractContextManager):
    """A single-use synthetic trial. The evaluator supplies its actual record class.

    Record the occurrence of each fixture write. Every version stays
    visible, including duplicate deliveries. The caller owns selection.
    """
    def __init__(self, record_type, *, projector_version):
        require(isinstance(record_type,type))
        self._type = record_type
        self._owner = agent.identity('synthetic-operations',projector_version)
        self._session = 1
        self._position = 0
        self._prefix = None
        self._receipts = {}
        self._usable = True
        self._temp = TemporaryDirectory(prefix='nyx-operations-')
        self._root = Path(self._temp.name)/'fixture'
        try:
            agent.administer(self._root,self._owner,'init')
            self._api = self._open()
        except BaseException:
            self._temp.cleanup()
            raise

    def _open(self):
        return agent.Service(self._root,self._owner,'session-'+str(self._session),writable=True)

    def __exit__(self,*exc):
        self._usable = False
        self._receipts.clear()
        self._prefix = None
        try:
            self._api.close()
        finally:
            self._temp.cleanup()

    def _current(self, result):
        with _reply():
            self._validate(result)

    def _validate(self, result):
        _check(type(result) is dict and type(result['unchecked']) is list)
        _check(result['complete'] is True and result['stale'] is False and result['source']=='published'
               and result['prefix_hash']==self._prefix and result['as_of'] is None)
        for key in ('position','tip','published'):
            _check(type(result[key]) is int and result[key]==self._position)

    def next_session(self):
        _check(self._usable)
        self._usable = False
        self._api.close()
        self._session += 1
        self._api = self._open()
        self._current(self._api.read('sessions'))
        self._usable = True

    def _submit(self, kind, subject, payload):
        number = self._position+1
        event = f'operation-{number:06}'
        reference = 'synthetic/'+event
        when = datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(seconds=number)
        fields = dict(event_type=kind,event_id=event,entity_refs=[subject],
                      occurred_at=when.isoformat(),payload=payload,reference=reference)
        pair = agent.prepare(self._owner,self._api.session,**fields)
        result = self._api.submit(fields)
        with _reply():
            committed = result['committed']
            _check(result['retry'] is False and committed['event_id']==event)
            _check(committed['event_type']==kind and committed['occurred_at']==when.isoformat()
                   and committed['prev_event_hash']==self._prefix)
            stamp = committed['recorded_at']
            _check(datetime.fromisoformat(stamp).utcoffset() is not None)
            if self._owner['projector_version']=='4':
                expected = agent.writer.assign_strict(pair,stamp,self._prefix,projector_version='4')
            else:
                expected = agent.writer.assign(pair,stamp,self._prefix)
            _check(agent.encode(asdict(expected[0]))==agent.encode(committed)
                   and agent.encode(asdict(expected[1]))==agent.encode(result['payload']))
            digest = committed['event_hash']
            publication = dict(
                stale=False, freshness_state='fresh', freshness_scope='log',
                derived_progress=dict(projector_version=self._owner['projector_version'],
                                      log_position=number,event_id=event),
                append_freshness=dict(log_position=number,event_id=event,event_hash=digest))
            _check(agent.encode(result['publication'])==agent.encode(publication))
            self._position, self._prefix = number,digest
        # Reopen the exact stored event through the independent read gate.
        check = self._api.read('event',event_id=event)
        self._current(check)
        with _reply():
            # SQLite reads the unredacted flag as integer zero. Allow
            # only this representation and the writer's Boolean false.
            flag = check['payload']['redacted']
            _check(type(flag) in (bool,int) and not flag)
            _check(agent.encode(check['envelope'])==agent.encode(committed)
                   and agent.encode(dict(check['payload'],redacted=False))==agent.encode(result['payload']))
        return dict(position=number,event_id=event,event_hash=self._prefix,source=reference,
                    session=self._api.session,recorded_at=committed['recorded_at'])

    def put(self, fact):
        _check(self._usable)
        value = _record(fact,self._type)
        subject = _subject(fact.key)
        require(self._position+1+int(subject not in self._receipts) <= 2048)
        self._current(self._api.read('sessions'))
        mention = 'mention-'+subject
        try:
            if subject not in self._receipts:
                self._submit('entity_mention_recorded',subject,dict(
                    subject_id=subject,mention_id=mention,text=subject,link_state='constitutive'))
            candidate = f'input-{self._position+1:06}'
            claim = dict(subject_id=subject,mention_id=mention,property_id='fixture-input',
                         belief_id='belief-'+subject,claim_candidate_id=candidate,value=value,
                         verifiability='externally_checkable')
            support = self._submit('observation_recorded',subject,dict(claims=[claim]))
            digest = sha256(value.encode()).hexdigest()
            self._receipts.setdefault(subject,[]).append((candidate,digest,support))
        except BaseException:
            # An ambiguous append or missing reply disqualifies this trial.
            # Never turn a retry into another synthetic write.
            self._usable = False
            raise

    def references(self,key):
        """Expose receipt provenance separately from the external tuple protocol."""
        _check(self._usable)
        return tuple(ref.copy() for _,_,ref in self._receipts.get(_subject(key),()))

    def lookup(self,key):
        _check(self._usable)
        subject = _subject(key)
        expected = self._receipts.get(subject,())
        result = self._api.read('recall',text=subject,property_id='fixture-input',
                                mode='exact',scope='history',max_items=2048,max_bytes=8*1024*1024)
        self._current(result)
        with _reply():
            return self._records(result,subject,key,expected)

    def _records(self,result,subject,key,expected):
        for field in ('returned','omitted','live','retained','mentions','beliefs','utf8_bytes'):
            _check(type(result[field]) is int)
        _check(result['scope']=='history' and result['order']=='index')
        _check(type(result['context']) is str and
               len(result['context'].encode())==result['utf8_bytes']<=8*1024*1024)
        _check(result['truncated'] is False and result['omitted']==result['retained']==0)
        _check(result['live']==result['returned']==len(expected))
        _check(result['mentions']==result['beliefs']==int(bool(expected)))
        lines = result['context'].split('\n')
        _check(lines[-1]=='' and len(lines)==len(expected)+1)
        records = []
        for line, (candidate,digest,support) in zip(lines[:-1],expected,strict=True):
            row = agent.parse(line)
            _check(row.keys()=={'candidate_id','belief_id','subject_id','mention_id','text',
                                'property_id','value','verification','support','live_status','ending'})
            _check(row['verification']=='verified')
            _check(row['candidate_id']==candidate and row['subject_id']==row['text']==subject
                   and row['belief_id']=='belief-'+subject and row['mention_id']=='mention-'+subject
                   and row['property_id']=='fixture-input' and row['live_status']=='live'
                   and row['ending'] is None and agent.encode(row['support'])==agent.encode([support]))
            _check(type(row['value']) is str and sha256(row['value'].encode()).hexdigest()==digest)
            values = agent.parse(row['value'])
            _check(values['key']==key)
            rebuilt = self._type(**values)
            _check(_record(rebuilt,self._type)==row['value'])
            records.append(rebuilt)
        return tuple(records)


@dataclass(frozen=True)
class Example:
    key: str
    value: str
    revision: int


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--projector-version',choices=('3','4'),required=True,action='append')
    args = parser.parse_args()
    if len(args.projector_version)!=1:
        parser.error('choose one projector version')
    version, = args.projector_version
    data = [Example('bench','east',1),Example('bench','west',2),
            Example('bench-b','east',1),Example('reminder','bench',1)]
    delivered = []
    with Operations(Example,projector_version=version) as trial:
        for item in data:
            trial.put(item)
        for _ in range(2):
            trial.next_session()
            rows = trial.lookup('bench')
            _check(type(rows) is tuple and rows==tuple(data[:2]))
            delivered.append(len(rows))
    agent.emit(dict(status='ok',projector=version,writes=4,returned=delivered,
                    verified=True,session_changes=2))


if __name__=='__main__':
    main()
