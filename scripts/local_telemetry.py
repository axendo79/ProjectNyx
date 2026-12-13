"""Opt-in, mock-only measurement surface for local agent integrators. No scoring."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_demo, agent_memory as memory, context_packet, local_demo, local_inference, local_memory


def observe(raw, field):
    """Read a literal top-level field. Treat every value as unauthenticated data."""
    if field is None:
        return {}
    memory.label(field)

    def record(status, value=None):
        return dict(memory_telemetry_status=status, memory_telemetry=value)

    if raw is None:
        return record('unavailable')
    try:
        if not isinstance(raw, bytes) or len(raw) > 65536:
            return record('invalid')
        body = memory.parse(raw.decode('utf-8'))
    except (ValueError, TypeError, RecursionError, OverflowError):
        return record('invalid')
    if field not in body:
        return record('missing')
    value = body[field]
    if not isinstance(value, dict) or any(
            entry is not None and type(entry) not in (int, str)
            and not (type(entry) is float and math.isfinite(entry)) for entry in value.values()):
        return record('invalid')
    return record('valid', value)


def measurements(answer, payload, *, config, question, elapsed_ns):
    """Account for the actual adapter's serialized evidence array and one timed read."""
    if type(elapsed_ns) is not int or elapsed_ns < 0:
        raise ValueError('invalid retrieval duration')
    _, rows = context_packet.normalize(answer)
    if not rows or payload != local_inference.body(config, answer, question):
        raise ValueError('expected the complete matching request')
    content = memory.parse(payload.decode())['messages'][-1]['content']
    # Check the actual user content before attributing an exact character count.
    array = json.dumps(rows)
    if not content.endswith('"evidence": ' + array + '}'):
        raise ValueError('unknown evidence serialization')
    return dict(extraction_calls=0, extraction_prompt_tokens=None, extraction_completion_tokens=None,
                extraction_seconds=None, facts_rejected=None, beliefs_injected=len({r['belief_id'] for r in rows}),
                injected_chars=len(array), nyx_retrieval_seconds=elapsed_ns/1e9, nyx_rows=len(rows),
                nyx_request_bytes=len(payload), nyx_context_bytes=answer['utf8_bytes'])


def mock_reply(protocol, metrics, *, field):
    """Create a new simulated provider response. Never rewrite a journaled body."""
    if protocol not in local_inference.ROUTES:
        raise ValueError('unknown local adapter')
    message = dict(role='assistant', content='Simulated response only.')
    body = (dict(message=message, done=True) if protocol == 'ollama' else
            dict(choices=[dict(finish_reason='stop', message=message)]))
    if field is not None:
        if memory.label(field) in {'choices', 'done', 'done_reason', 'message', 'error', 'usage',
                                   'model', 'id', 'object', 'created'}:
            raise ValueError('field collision')
        body[field] = metrics
    if field is not None and (not isinstance(metrics, dict) or not all(
            isinstance(key, str) for key in metrics)):
        raise ValueError('expected string keys')
    raw = memory.encode(body).encode()
    if field is not None and observe(raw, field)['memory_telemetry_status'] != 'valid':
        raise ValueError('expected flat telemetry')
    return raw


def sample(home, *, projector_version, field):
    local_memory.initialize(home, {'observer': projector_version}, 'compact')
    root = local_memory.store(home, 'observer')
    owner = memory.identity('observer', projector_version)
    with closing(memory.Service(root, owner, 'first', writable=True)) as writer:
        for request in agent_demo.submissions().values():
            writer.handle(memory.encode(request))
    question = 'What evidence remains after the correction?'
    report = {}
    with local_demo.running(home) as port:
        token = local_memory.keyfile(home / 'keys/read-observer.key')
        for provider in local_inference.ROUTES:
            reader = local_inference.Agent(port, token, 'observer', 'second')
            start = perf_counter_ns()
            answer = reader.request(dict(local_demo.QUERY, max_bytes=4096, scope='history'))
            elapsed = perf_counter_ns() - start
            config = dict(provider=provider, model='offline', profile='compact', port=1)
            payload = local_inference.body(config, answer, question)
            metrics = measurements(answer, payload, config=config, question=question, elapsed_ns=elapsed)
            raw = mock_reply(provider, metrics, field=field)
            with local_demo.mock(memory.parse(raw.decode())) as (mock_port, requests):
                reply = local_inference.ask(dict(config, port=mock_port), answer, question)
                if (reply != 'Simulated response only.' or len(requests) != 1
                        or memory.encode(requests[0][2]).encode() != payload):
                    raise RuntimeError('unexpected exchange')
            report[provider] = observe(raw, field)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--projector-version', required=True, choices=['3', '4'])
    parser.add_argument('--field')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='nyx-telemetry-') as folder:
        print(memory.encode(sample(Path(folder) / 'trial', projector_version=args.projector_version,
                                   field=args.field)))
