"""Bounded single-request HTTP/1.1 on literal loopback and JSON Lines over pipes."""
import http.client
import json
import re
import socket
import socketserver
import sys
import time

from scripts import agent_memory as memory

HOST = '127.0.0.1'
INPUT = 32768
OUTPUT = 524288
HEAD = 4096
TIMEOUT = 3
CODES = {'ok': 200, 'error': 400, 'denied': 403, 'limit': 413, 'unavailable': 503}


def refusal(status):
    return dict(status=status, complete=False)


def encode(obj):
    return json.dumps(obj, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')


def _remaining(value, room):
    """Count compact ASCII JSON without assembling a discarded response."""
    if type(value) is str:
        room -= 2  # one pair of quotes
        if len(value) > room:
            return -1
        # Escaping is independent per Unicode code point. Count the same
        # encoder's output in bounded slices, excluding each slice's quotes.
        for start in range(0, len(value), 4096):
            room -= len(json.encoder.encode_basestring_ascii(value[start:start + 4096])) - 2
            if room < 0:
                break
        return room
    if isinstance(value, (dict, list, tuple)):
        room -= 2 + max(0, len(value) - 1)  # delimiters and commas
        if isinstance(value, dict):  # includes the sessions defaultdict
            for key, item in value.items():
                if type(key) is not str:
                    raise TypeError('non-text key requires the ordinary encoder')
                room = _remaining(key, room)
                room = _remaining(item, room - 1)  # colon
        else:
            for item in value:
                room = _remaining(item, room)
        return room
    if value is None or value is True:
        return room - 4
    if value is False:
        return room - 5
    if type(value) is int:
        return room - len(str(value))
    # Preserve serialization errors even beyond the first over-budget field.
    return room - len(encode(value))


def response(obj):
    try:
        over = _remaining(obj, OUTPUT) < 0
    except (TypeError, ValueError, RecursionError):
        # Delegate non-text keys, invalid types, cycles and depth to the encoder.
        over = False
    body = None if over else encode(obj)
    if body is None or len(body) > OUTPUT:
        # A write may have committed before its receipts exceed the reply cap.
        limited = dict(**refusal('limit'), retain_requests=True)
        index, receipts = obj.get('uncertain_index'), obj.get('receipts')
        if (obj.get('retain_requests') is True and type(index) is int
                and isinstance(receipts, list) and index == len(receipts)):
            limited['uncertain_index'] = index
        obj = limited
        body = encode(obj)
    return CODES[obj['status']], body


def stream(dispatch, *, stop=lambda: False):
    failed = False
    while not stop():
        line = sys.stdin.buffer.readline(INPUT + 2)
        if not line:
            break
        raw = line.removesuffix(b'\n').removesuffix(b'\r')
        if len(raw) > INPUT or len(line) == INPUT + 2 and not line.endswith(b'\n'):
            print(encode(refusal('limit')).decode(), flush=True)
            return 1
        code, body = response(dispatch(raw))
        failed |= code != 200
        print(body.decode(), flush=True)
    return int(failed)


def read_json(result, limit):
    lengths = result.headers.get_all('Content-Length', [])
    if (len(lengths) != 1 or not re.fullmatch('[0-9]{1,8}', lengths[0])
            or int(lengths[0]) > limit or 'Transfer-Encoding' in result.headers
            or 'Content-Encoding' in result.headers
            or result.headers.get_content_type() != 'application/json'):
        raise ValueError('unexpected response framing')
    raw = result.read(int(lengths[0]))
    if len(raw) != int(lengths[0]):
        raise ValueError('incomplete response')
    return memory.parse(raw.decode('utf-8'))


def call(port, token, raw):
    if type(port) is not int or not 1 <= port <= 65535 or not re.fullmatch('[a-f0-9]{64}', token):
        return refusal('error')
    if len(raw) > INPUT:
        return refusal('limit')
    connection = http.client.HTTPConnection(HOST, port, timeout=30)
    try:
        connection.request('POST', '/v1/memory', body=raw,
                           headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
        result = connection.getresponse()
        answer = read_json(result, OUTPUT)
        if CODES.get(answer.get('status')) == result.status:
            return answer
    except (OSError, http.client.HTTPException, ValueError, TypeError, RecursionError):
        pass
    finally:
        connection.close()
    return dict(**refusal('unavailable'), retain_requests=True)


def receive(sock, port):
    deadline = time.monotonic() + TIMEOUT

    def take(length):
        sock.settimeout(max(0.001, deadline - time.monotonic()))
        data = sock.recv(length)
        if not data or time.monotonic() > deadline:
            raise ValueError()
        return data

    packet = bytearray()
    while b'\r\n\r\n' not in packet:
        if len(packet) >= HEAD:
            raise ValueError()
        packet.extend(take(HEAD - len(packet)))
    head, _, data = packet.partition(b'\r\n\r\n')
    first, *lines = head.decode('ascii').split('\r\n')
    if first != 'POST /v1/memory HTTP/1.1':
        raise ValueError()
    headers = {}
    for line in lines:
        key, sep, value = line.partition(':')
        key = key.lower()
        if not sep or key in headers or not re.fullmatch('[a-z0-9-]+', key) or not value.isprintable():
            raise ValueError()
        headers[key] = value.strip(' ')
    if (headers.get('host') != f'{HOST}:{port}' or headers.get('content-type') != 'application/json'
            or {'transfer-encoding', 'expect', 'origin', 'content-encoding', 'upgrade'} & headers.keys()
            or not re.fullmatch('[1-9][0-9]{0,7}', headers.get('content-length', ''))):
        raise ValueError()
    length = int(headers['content-length'])
    if length > INPUT:
        raise OverflowError()
    if len(data) > length:
        raise ValueError()
    auth = re.fullmatch('Bearer ([a-f0-9]{64})', headers.get('authorization', ''))
    if auth is None:
        raise PermissionError()
    while len(data) < length:
        data.extend(take(length - len(data)))
    return auth[1], bytes(data)


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            token, data = receive(self.request, self.server.server_address[1])
            answer = self.server.app.dispatch(token, data)
        except PermissionError:
            answer = refusal('denied')
        except OverflowError:
            answer = refusal('limit')
        except (OSError, ValueError):
            answer = refusal('error')
        except Exception:
            # A malformed client must not print store contents or kill the owner.
            answer = refusal('unavailable')
        code, body = response(answer)
        try:
            self.request.settimeout(TIMEOUT)
            self.request.sendall((
                f'HTTP/1.1 {code} {http.client.responses[code]}\r\n'
                'Content-Type: application/json\r\nCache-Control: no-store\r\n'
                f'Content-Length: {len(body)}\r\nConnection: close\r\n\r\n').encode() + body)
        except OSError:
            pass


class Loopback(socketserver.TCPServer):
    request_queue_size = 8

    def __init__(self, app):
        self.app = app
        super().__init__((HOST, 0), Handler)


def serve(app):
    with Loopback(app) as server:
        print(encode(dict(status='ok', host=HOST, port=server.server_address[1])).decode(), flush=True)
        while not app.stopping:
            server.handle_request()
    return 0
