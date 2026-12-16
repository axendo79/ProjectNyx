"""Opt-in adapters. The Nyx server never imports this module or contacts a model."""
import argparse
import http.client
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_demo, agent_memory as memory, local_transport as wire

CHAT = '/v1/chat/completions'
ROUTES = {'lm-studio': CHAT, 'llama.cpp': CHAT, 'openai': CHAT, 'ollama': '/api/chat'}
PROFILES = {
    'compact': dict(max_input_bytes=8192, generation_tokens=128, max_response_bytes=16384),
    'standard': dict(max_input_bytes=32768, generation_tokens=512, max_response_bytes=65536),
}


def configuration(data):
    if (not isinstance(data, dict) or set(data) != {'provider', 'model', 'port', 'profile'}
            or not isinstance(data['provider'], str) or data['provider'] not in ROUTES
            or not isinstance(data['profile'], str) or data['profile'] not in PROFILES
            or not isinstance(data['model'], str) or not data['model'].strip()
            or len(data['model']) > 128 or not data['model'].isprintable()
            or type(data['port']) is not int or not 1 <= data['port'] <= 65535):
        raise ValueError('invalid local adapter configuration')
    return data.copy()


class Agent:
    """A parent holds a single capability and creates a new client per session."""

    def __init__(self, port, token, agent, session):
        self.port, self.token = port, token
        self.agent, self.session = agent, session

    def request(self, request):
        frame = dict(agent=self.agent, session=self.session, request=request)
        return wire.call(self.port, self.token, memory.encode(frame).encode())


def _encode_prompt(config, result, question):
    config = configuration(config)
    if not isinstance(question, str) or not question.strip():
        raise ValueError('question required')
    limits = PROFILES[config['profile']]
    protocol = 'ollama' if config['provider'] == 'ollama' else 'openai'
    data = agent_demo.chat_request(result, model=config['model'], protocol=protocol, question=question)
    if protocol == 'ollama':
        data['options'] = dict(num_predict=limits['generation_tokens'])
    else:
        data['max_tokens'] = limits['generation_tokens']
    return memory.encode(data).encode(), limits['max_input_bytes']


def prompt_size(config, result, question):
    """Count the exact request body for a trusted parent's recall, without transport.

    The caller keeps the evidence and selector. This does not estimate tokens
    or certify that the provider will accept the prompt.
    """
    encoded, limit = _encode_prompt(config, result, question)
    size = len(encoded)
    return dict(encoded_bytes=size, limit_bytes=limit, remaining_bytes=max(0, limit - size),
                excess_bytes=max(0, size - limit), fits=size <= limit)


def body(config, result, question):
    encoded, limit = _encode_prompt(config, result, question)
    if len(encoded) > limit:
        raise ValueError('encoded prompt exceeds local budget')
    return encoded


def ask(config, result, question):
    """Send only a validated recall to an operator-configured loopback chat route."""
    config = configuration(config)
    payload = body(config, result, question)
    limit = PROFILES[config['profile']]['max_response_bytes']
    provider = config['provider']
    connection = http.client.HTTPConnection(wire.HOST, config['port'], timeout=15)
    try:
        connection.request('POST', ROUTES[provider], payload, {'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200 or response.headers.get_content_type() != 'application/json':
            raise ValueError('local inference failed')
        decoded = wire.read_json(response, limit)
        if provider == 'ollama':
            if decoded.get('done') is not True or decoded.get('done_reason', 'stop') != 'stop':
                raise ValueError('incomplete reply')
            message = decoded['message']
        else:
            choice, = decoded['choices']
            if choice.get('finish_reason') != 'stop':
                raise ValueError('incomplete reply')
            message = choice['message']
        if ('error' in decoded or not isinstance(message, dict) or message.get('role') != 'assistant'
                or set(message) - {'role', 'content'} or not isinstance(message.get('content'), str)
                or not message['content'].strip()):
            raise ValueError('only complete plain assistant text supported')
        return message['content']
    except (OSError, http.client.HTTPException, KeyError, TypeError, AttributeError, RecursionError) as exc:
        raise ValueError('invalid local inference exchange') from exc
    finally:
        connection.close()


# Reserve space for a fixed, redacted refusal and include one LF in every frame.
MIN_OUTPUT = 64


def read_context(home, key_file, *, agent, session, projector_version, query, max_output_bytes,
                 expected_prefix=None):
    """One complete recall for a trusted parent. No writer, listener, model or automatic follow-up."""
    from scripts import context_packet as display, local_memory as local

    try:
        owner = memory.identity(local.name(agent), projector_version)
        local.name(session)
        local.require(type(max_output_bytes) is int and MIN_OUTPUT <= max_output_bytes <= wire.OUTPUT)
        local.require(expected_prefix is None or display.valid_digest(expected_prefix))
        local.require(isinstance(query, dict))
        required = {'mode', 'text', 'property_id', 'scope', 'max_bytes', 'max_items'}
        local.require(required <= query.keys() <= required | {'subject_id', 'as_of'})
        local.require(query['mode'] in ('exact', 'prefix') and query['scope'] in ('live', 'history'))
        for field in ('text', 'property_id', 'subject_id', 'as_of'):
            if field in query:
                memory.label(query[field])
        request = dict(query, op='recall')
        raw = memory.encode(dict(agent=agent, session=session, request=request)).encode()
        if len(raw) > wire.INPUT:
            return wire.refusal('limit')
        config = local.load(home)
        token = local.keyfile(key_file)
        supervisor = local.Supervisor(home, config)
        if (supervisor.authorize(token) != (agent, 'read')
                or config['agents'][agent]['projector_version'] != projector_version):
            return wire.refusal('denied')
        local.bounded('recall', request, local.PROFILES[config['profile']])
        # Deliberately do not enter serving(), which would open writers.
        answer = supervisor.dispatch(token, raw)
        if answer.get('status') != 'ok':
            return wire.refusal('unavailable')
        local.require(all(answer.get(k) == v for k, v in dict(owner, session=session).items()))
        local.require(answer['scope'] == request['scope'] and answer['order'] == 'index'
                      and answer['as_of'] == request.get('as_of')
                      and answer['source'] == ('replay' if 'as_of' in request else 'published'))
        if answer['stale'] is True:
            return wire.refusal('stale')
        if answer['truncated'] is True or answer['complete'] is False:
            return wire.refusal('incomplete')
        origin, rows = display.normalize(answer)
        if expected_prefix is not None and expected_prefix != origin['prefix_hash']:
            return wire.refusal('changed')
        local.require(answer['utf8_bytes'] <= request['max_bytes'] and len(rows) <= request['max_items'])
        for row in rows:
            name = row['text']
            local.require(name == request['text'] if request['mode'] == 'exact'
                          else name.startswith(request['text']))
            local.require(row['property_id'] == request['property_id'])
            if 'subject_id' in request:
                local.require(row['subject_id'] == request['subject_id'])
        if not rows:
            return wire.refusal('empty')
        # Copy only the validated fields into the parent's result. Keep disclosures
        # and the exact selector alongside the evidence, outside the evidence text.
        result = dict(origin, session=session, format=owner['format'], query=dict(request),
                      status='ok', complete=True, stale=False, truncated=False, omitted=0,
                      context=answer['context'], utf8_bytes=answer['utf8_bytes'], returned=len(rows))
        if len(wire.encode(result)) + 1 > max_output_bytes:
            return wire.refusal('limit')
        return result
    except local.Limit:
        return wire.refusal('limit')
    except local.POSSIBLE + (LookupError, AttributeError):
        return wire.refusal('unavailable')


def main():
    parser = argparse.ArgumentParser(description='One local read-only evidence request on stdin. No model call.',
                                     allow_abbrev=False)
    parser.add_argument('--home', required=True, type=Path)
    parser.add_argument('--key-file', required=True, type=Path)
    parser.add_argument('--agent', required=True)
    parser.add_argument('--session', required=True)
    parser.add_argument('--projector-version', required=True, choices=['3', '4'])
    parser.add_argument('--max-output-bytes', type=int, required=True)
    parser.add_argument('--expected-prefix')
    args = parser.parse_args()
    if not MIN_OUTPUT <= args.max_output_bytes <= wire.OUTPUT:
        parser.error(f'--max-output-bytes must be in {MIN_OUTPUT}..{wire.OUTPUT}')
    try:
        data = sys.stdin.buffer.read(wire.INPUT + 3).removesuffix(b'\n').removesuffix(b'\r')
        if len(data) > wire.INPUT or b'\n' in data or b'\r' in data:
            raise ValueError()
        result = read_context(query=memory.parse(data.decode()), **vars(args))
    except (ValueError, TypeError, RecursionError, OSError):
        result = wire.refusal('unavailable')
    sys.stdout.buffer.write(wire.encode(result) + b'\n')
    return int(result['status'] != 'ok')


if __name__ == '__main__':
    sys.exit(main())
