"""Opt-in adapters. The Nyx server never imports this module or contacts a model."""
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


def body(config, result, question):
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
    encoded = memory.encode(data).encode()
    if len(encoded) > limits['max_input_bytes']:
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
