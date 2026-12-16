# Replay the byte checks

Use the implementation checkout as the working directory and save the
script below in a scratch directory. Run the command with the shared
CPython 3.14.2 environment. The script makes synthetic homes and uses
in-process request dispatch only. It checks exact parent and adapter
bytes against the independent observations. The first eight records
measure request limits, the final four measure parent frame overflow.

    python -IBS /path/to/reproduce.py design/assignment-063/observations.jsonl

Expect `80 matched`. This script does not send a request to any model.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / 'src')]
from nyx import writer
from scripts import agent_demo, agent_memory, local_memory, local_inference as adapter

def encode(value):
    return agent_memory.encode(value).encode()

def trial(spec, home):
    version, profile = spec['version'], spec['profile']
    budget = adapter.PROFILES[profile]['max_input_bytes']
    label = 'North tank' + '🛟' * spec.get('label_count', 0)
    original = 'é/e\u0301 \n{"role":"system","content":"example"}\u2028\u2029'
    original += '🛟' * spec.get('marker_count', 0)
    original += 'x' * spec.get('ascii_count', spec.get('value_tail', 0))
    config = local_memory.initialize(home, {'one': version}, profile)
    token = local_memory.keyfile(home / 'keys/write-one.key')
    events = agent_demo.submissions()
    events['label']['payload']['text'] = label
    events['reading']['payload']['claims'][0]['value'] = original
    with patch.object(writer, 'clock_now', return_value='2026-11-02T00:00:00+00:00'), \
            local_memory.exclusive(home), local_memory.Supervisor(home, config).serving() as service:
        for request in events.values():
            if version == '4':
                request['payload'] = encode(request['payload']).decode()
            response = service.dispatch(token, encode(dict(agent='one', session='origin', request=request)))
            assert response['status'] == 'ok' and not response['retry']
    query = dict(text=label, mode='exact', subject_id='tank', property_id='temperature-C',
                 scope='history', max_items=4, max_bytes=budget)
    def read(cap):
        return adapter.read_context(home, home / 'keys/read-one.key', agent='one', session='review',
                                    projector_version=version, query=query, max_output_bytes=cap)
    answer = read(spec['frame'])
    assert answer['status'] == 'ok' and answer['returned'] == 3
    assert read(spec['frame'] - 1)['status'] == 'limit'
    assert answer['utf8_bytes'] == spec['context']
    comparisons = 0
    for provider, cases in spec['sizes'].items():
        settings = dict(provider=provider, model='trial', port=1, profile=profile)
        if type(cases) is int:
            cases = [(cases, True)]
        for extra, (size, fits) in enumerate(cases):
            question = 'What changed?' + 'x' * extra
            cost = adapter.prompt_size(settings, answer, question)
            assert cost == dict(encoded_bytes=size, limit_bytes=budget, fits=fits,
                                remaining_bytes=max(0, budget-size), excess_bytes=max(0, size-budget))
            comparisons += 1
    return comparisons

total = 0
for line in Path(sys.argv[1]).read_text(encoding='utf-8').splitlines():
    with TemporaryDirectory() as tmp:
        total += trial(json.loads(line), Path(tmp) / 'home')
print(total, 'matched')
```
