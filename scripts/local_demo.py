"""Disposable service, independent clients and mock-only local inference."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread, Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_demo, agent_memory as memory, local_inference as inference
from scripts import local_memory as local, local_transport as wire

# Target the child directly on Windows, including when running from a venv.
PYTHON = sys._base_executable if sys.platform == 'win32' else sys.executable
COMMAND = [PYTHON, '-IBS', str(ROOT / 'scripts/local_memory.py')]
QUERY = dict(op='recall', text='North tank', mode='exact', property_id='temperature-C',
             scope='live', max_items=4, max_bytes=2048)


def cli(*args, frames=()):
    packet = b''.join(memory.encode(frame).encode() + b'\n' for frame in frames)
    result = subprocess.run([*COMMAND, *map(str, args)], input=packet, capture_output=True, timeout=60)
    answers = [json.loads(line) for line in result.stdout.splitlines()]
    if result.returncode or not answers or any(r['status'] != 'ok' for r in answers):
        raise RuntimeError('client failed')
    return answers


@contextmanager
def running(home):
    process = subprocess.Popen([*COMMAND, 'start', '--home', str(home)], stdout=subprocess.PIPE,
                               stdin=subprocess.DEVNULL)
    port = None
    try:
        watchdog = Timer(30, process.kill)
        watchdog.start()
        try:
            line = process.stdout.readline(4096)
            if not line.endswith(b'\n'):
                raise RuntimeError('missing service startup receipt')
            ready = json.loads(line)
        finally:
            watchdog.cancel()
            watchdog.join()
        if ready['status'] != 'ok' or ready['host'] != wire.HOST:
            raise RuntimeError('startup failed')
        port = ready['port']
        yield port
    finally:
        try:
            if port and process.poll() is None:
                cli('stop', '--port', port, '--key-file', home / 'keys/operator.key')
            if process.wait(timeout=10):
                raise RuntimeError('abnormal shutdown')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()


@contextmanager
def mock(reply=None):
    records = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            length = int(self.headers['Content-Length'])
            if length > 32768:
                self.send_error(413)
                return
            records.append((self.path, dict(self.headers), json.loads(self.rfile.read(length))))
            message = dict(role='assistant', content='Simulated reading 31 [reading].')
            data = reply
            if data is None:
                data = (dict(message=message, done=True) if self.path == '/api/chat' else
                        dict(choices=[dict(finish_reason='stop', message=message)]))
            raw = memory.encode(data).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with HTTPServer((wire.HOST, 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield server.server_address[1], records
        finally:
            server.shutdown()
            thread.join()


def demonstrate(home, projector_version):
    cli('init', '--home', home, '--profile', 'compact', '--agent', 'sensor=' + projector_version,
        '--agent', 'independent=3')
    entries = agent_demo.submissions()
    batch = dict(op='submit_many', entries=[entries['label'], entries['reading']])
    keys = home / 'keys'
    with running(home) as port:
        write, = cli('call', '--port', port, '--key-file', keys / 'write-sensor.key',
                     frames=[dict(agent='sensor', session='morning', request=batch)])
        # The submitting client has exited. A separate read-only process has no writer key.
        evidence, = cli('call', '--port', port, '--key-file', keys / 'read-sensor.key',
                        frames=[dict(agent='sensor', session='evening', request=QUERY)])
        other = inference.Agent(port, local.keyfile(keys / 'read-independent.key'), 'independent', 'visit')
        if other.request(QUERY).get('tip') != 0:
            raise RuntimeError('unexpected evidence')
    with running(home) as port:
        later = inference.Agent(port, local.keyfile(keys / 'read-sensor.key'), 'sensor', 'evening')
        again = later.request(QUERY)
    support = json.loads(evidence['context'])['support'][0]
    if (again != evidence or support['session'] != 'morning'
            or support['event_hash'] != write['receipts'][1]['committed']['event_hash']):
        raise RuntimeError('restart lost provenance')
    with mock() as (port, records):
        replies = {}
        for provider in inference.ROUTES:
            config = dict(profile='compact', provider=provider, model='offline', port=port)
            replies[provider] = inference.ask(config, again, 'Which observation is available?')
            if records[-1][0] != inference.ROUTES[provider]:
                raise RuntimeError('unexpected inference route')
    return dict(projector_version=projector_version, restart_equal=True,
                evidence=again, mock_replies=replies)


def rehearse_recovery():
    """Compare two independently chosen recovery points. Always own the entire trial."""
    from io import BytesIO
    from scripts import local_check as check, local_recovery as recovery

    with TemporaryDirectory(prefix='nyx-rehearsal-') as tmp:
        root = Path(tmp)
        home = root / 'original'
        versions = {'east': '3', 'west': '4'}
        config = local.initialize(home, versions, 'compact')
        receipts = {agent: [] for agent in versions}
        backups = {}
        hashes = {agent: {} for agent in versions}

        def submit(agent, session, *ids):
            events = agent_demo.submissions()
            if agent == 'west':
                events['reading']['payload']['claims'][0]['value'] = '39'
                for entry in events.values():
                    entry['payload'] = '  ' + memory.encode(entry['payload'])
            frame = dict(agent=agent, session=session, request=dict(
                op='submit_many', entries=[events[eid] for eid in ids]))
            reply, = cli('stdio', '--home', home, '--key-file', home/'keys'/f'write-{agent}.key',
                         frames=[frame])
            for eid, item in zip(ids, reply['receipts'], strict=True):
                local.require(item['committed']['event_id'] == eid)
                hashes[agent][eid] = item['committed']['event_hash']
            receipts[agent].append(wire.encode(reply) + b'\n')

        def save(agent):
            with local.exclusive(home) as current:
                saved = local.offline(home, current, 'backup', agent, 'trial')
            backups[agent] = saved['sha256'], b''.join(receipts[agent])

        def compare(target, agent, raw):
            key = local.keyfile(target/'keys'/f'write-{agent}.key')
            return check.compare_receipts(target, key, BytesIO(raw), max_bytes=len(raw))

        # Identical IDs and names across agents. A later correction to east
        # deliberately falls outside its saved image, before west is copied.
        for agent in versions:
            submit(agent, 'morning', 'label', 'reading')
        save('east')
        submit('east', 'evening', 'other', 'fix')
        submit('west', 'evening', 'other', 'fix', 'expire')
        save('west')

        def key_hashes(settings):
            return {settings['operator']} | {record[role] for record in settings['agents'].values()
                                              for role in ('read', 'write')}

        issued = key_hashes(config)
        reports = {}
        for agent, version in versions.items():
            target = root / agent
            digest, at_copy = backups[agent]
            all_frames = b''.join(receipts[agent])
            expected = 2 if agent == 'east' else 5
            restored = recovery.restore_backup(home, agent, 'trial', target, max_db_bytes=64*1024*1024,
                                               expected_sha256=digest)
            local.require(restored['restored'] and restored['expected_sha256_checked']
                          and restored['tip'] == restored['published'] == expected)
            current = local.load(target)
            local.require(set(current['agents']) == {agent} and current['profile'] == config['profile']
                          and current['agents'][agent]['projector_version'] == version)
            fresh = key_hashes(current)
            local.require(issued.isdisjoint(fresh))
            issued.update(fresh)
            other = 'west' if agent == 'east' else 'east'
            local.require(compare(target, agent, backups[other][1]) == dict(status='denied'))
            selected = compare(target, agent, at_copy)
            local.require(selected['status'] == 'ok' and selected['matched'] == expected)
            latest = compare(target, agent, all_frames)
            missing = 2 if agent == 'east' else 0
            local.require(latest['status'] == ('attention' if missing else 'ok')
                          and latest['absent_at_tip'] == missing and latest['matched'] == expected)
            answer, = cli('stdio', '--home', target, '--key-file', target/'keys'/f'read-{agent}.key',
                          frames=[dict(agent=agent, session='after', request=dict(QUERY, scope='history'))])
            rows = [memory.parse(row) for row in answer['context'].split('\n') if row]
            wanted = ([('first', '31', 'live', 'reading', None)] if agent == 'east' else [
                ('first', '39', 'corrected', 'reading', 'fix'),
                ('revised', '13', 'live', 'fix', None),
                ('second', '14', 'expired', 'other', 'expire')])
            last = 'reading' if agent == 'east' else 'expire'
            local.require(answer['complete'] and answer['position'] == expected
                          and answer['prefix_hash'] == hashes[agent][last])
            for row, (cid, value, status, eid, end) in zip(rows, wanted, strict=True):
                support, = row['support']
                local.require((row['candidate_id'], row['value'], row['live_status']) == (cid, value, status)
                              and (row['ending'] is None if end is None else row['ending']['event_id'] == end)
                              and support['event_id'] == eid and support['event_hash'] == hashes[agent][eid])
            source = compare(home, agent, all_frames)
            local.require(source['status'] == 'ok' and source['tip'] == expected + missing)
            reports[agent] = dict(projector_version=version, restored=expected, source_tip=source['tip'],
                                  absent_from_copy=latest['absent_at_tip'], receipt_check=latest['status'],
                                  historical_rows=len(rows))
    return dict(status='ok', synchronized=False, agents=reports)


if __name__ == '__main__':
    # The fixed rehearsal has no selectable projector. Its only valid
    # invocation runs both versions with the predefined synthetic agents.
    if sys.argv[1:] == ['--recovery']:
        try:
            memory.emit(rehearse_recovery())
        except local.POSSIBLE + (subprocess.SubprocessError,):
            memory.emit(dict(status='unavailable'))
            sys.exit(1)
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     epilog='Run --recovery alone for a fixed two-agent rehearsal.')
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='nyx-local-') as tmp:
        print(json.dumps(demonstrate(Path(tmp) / 'trial', args.projector_version), indent=2))
