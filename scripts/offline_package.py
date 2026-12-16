"""Standalone launcher for pinned public synthetic checks. Never run an untrusted kit."""
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory, gettempdir


ROOT = Path(__file__).resolve().parents[1]
FORMAT = 'nyx-offline-source/1'
LIMIT = 2 * 1024 * 1024
MODULES = ('__init__ committed committed_storage contract_versions discovery discovery_index events '
           'forward hashing ids integrity joint_schema merkle projection raw_projection reducer '
           'report_policy storage strict_payload timestamps transition_dependencies writer').split()
SCRIPTS = ('agent_demo agent_memory context_packet intake intake_compare intake_context intake_documents '
           'intake_recovery intake_review intake_views local_check local_demo local_inference local_memory '
           'local_package local_recovery local_transport offline_checks offline_history operation_memory '
           'verify_store').split()
FILES = sorted(['schema.sql','src/nyx/discovery.sql','examples/memory.json','tests/intake_collection.json']
               + [f'src/nyx/{name}.py' for name in MODULES]
               + [f'scripts/{name}.py' for name in SCRIPTS]
               + [f'examples/local/{machine}-{provider}.json'
                  for machine in ('deck','workstation')
                  for provider in ('llama.cpp','lm-studio','ollama','openai')])
MARKERS = ('nyx-local.json','identity.json','nyx-runtime.json','nyx-intake.sqlite',
           'nyx-intake.pending.sqlite','offline.jsonl')


def require(condition):
    if not condition:
        raise ValueError('invalid offline kit or request')


def _hex(value, size):
    require(type(value) is str and len(value)==size and re.fullmatch('[0-9a-f]+',value))


def _stat(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode)
            and not getattr(info,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    return info


def location(path):
    require(path.is_absolute() and path!=path.parent and not path.as_posix().startswith('//'))
    require(path.name.casefold() not in MARKERS)
    require(not path.drive or re.fullmatch('[A-Za-z]:',path.drive))
    require(not any(part.casefold() in ('..','.git','.ssh','.aws','.env') for part in path.parts))
    if os.name=='nt':
        require(not any(os.path.isreserved(part) for part in path.parts[1:]))
    for parent in reversed(path.parents):
        require(stat.S_ISDIR(_stat(parent).st_mode))
        for marker in MARKERS:
            try:
                (parent/marker).lstat()
            except FileNotFoundError:
                continue
            raise ValueError('protected directory')
    return path


def read(path):
    before = _stat(location(path))
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<before.st_size<=LIMIT)
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        require(os.path.samestat(before,opened) and opened.st_nlink==1)
        data = stream.read(LIMIT+1)
    require(len(data)==before.st_size)
    return data


def source(commit):
    """Only the exact regular Git blobs at this commit, without replacement refs."""
    _hex(commit,40)

    env = {key:os.environ[key] for key in ('PATH','SystemRoot','WINDIR') if key in os.environ}
    env.update(GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',GIT_TERMINAL_PROMPT='0')

    def git(*args, data=None):
        return subprocess.run(['git','--no-replace-objects','-C',str(ROOT),*args],check=True,
                              env=env,input=data,capture_output=True).stdout

    require(git('cat-file','-t',commit)==b'commit\n')
    listing = git('ls-tree','-rlz',commit,'--',*FILES)
    sizes = {}
    for line in listing.rstrip(b'\0').split(b'\0'):
        meta, name = line.decode('ascii').split('\t')
        mode, kind, oid, count = meta.split()
        require(name in FILES and name not in sizes and mode in ('100644','100755') and kind=='blob')
        _hex(oid,40)
        sizes[name] = oid,int(count)
    require(sorted(sizes)==FILES and sum(size for _,size in sizes.values())<=LIMIT)
    query = b''.join(oid.encode()+b'\n' for oid,_ in sizes.values())
    stream = git('cat-file','--batch',data=query)
    entries = {}
    offset = 0
    for name,(oid,size) in sizes.items():
        head = f'{oid} blob {size}\n'.encode()
        require(stream.startswith(head,offset))
        offset += len(head)
        entries[name] = stream[offset:offset+size]
        # Reproduce Git's blob identifier. The external packet pin is SHA-256.
        header = f'blob {size}\0'.encode()
        require(sha1(header+entries[name],usedforsecurity=False).hexdigest()==oid)
        offset += size
        require(stream[offset:offset+1]==b'\n')
        offset += 1
    require(len(stream)==offset)
    return entries


def package(entries,commit):
    _hex(commit,40)
    require(type(entries) is dict and sorted(entries)==FILES)
    require(all(type(value) is bytes for value in entries.values()))
    files = {name:data.decode('utf8') for name,data in entries.items()}
    body = dict(format=FORMAT,commit=commit,files=files)
    data = (json.dumps(body,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
    require(len(data)<=LIMIT)
    return data


def verify(data,digest):
    _hex(digest,64)
    require(type(data) is bytes and len(data)<=LIMIT and sha256(data).hexdigest()==digest)
    body = json.loads(data.decode('ascii'))
    require(type(body) is dict and body.keys()=={'format','commit','files'} and body['format']==FORMAT)
    files = body['files']
    require(type(files) is dict and sorted(files)==FILES and all(type(x) is str for x in files.values()))
    entries = {name:files[name].encode('utf8') for name in FILES}
    require(package(entries,body['commit'])==data)
    return body['commit'],entries


def _info(data,digest):
    commit,entries = verify(data,digest)
    return dict(status='ok',sha256=digest,commit=commit,files=len(entries),bytes=len(data))


def build(commit,path):
    _hex(commit,40)
    location(path)
    data = package(source(commit),commit)
    digest = sha256(data).hexdigest()
    _info(data,digest)
    with path.open('xb') as out:
        require(out.write(data)==len(data))
    return _info(read(path),digest)


def execute(action,entries,args):
    """The caller has authenticated the packet and the launcher separately."""
    layout = {'run':'p','verify':'ph','recover':'php','compare':'phphn'}
    require(action in layout and len(args)==len(layout[action]))
    for value,kind in zip(args,layout[action],strict=True):
        if kind=='p':
            location(Path(value))
        elif kind=='h':
            _hex(value,64)
        else:
            require(re.fullmatch('[1-9][0-9]{0,3}',value) and int(value)<=1000)
    # tempfile probes writability before returning a path. Validate an
    # explicit operator choice without touching it and never fall back.
    scratch = Path(os.environ.get('TMPDIR') or os.environ.get('TEMP')
                   or os.environ.get('TMP') or gettempdir())
    location(scratch/'nyx-kit')
    with TemporaryDirectory(prefix='nyx-kit-',dir=scratch) as temp:
        root = location(Path(temp))
        for name in FILES:
            path = root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as out:
                require(out.write(entries[name])==len(entries[name]))
        env = {key:os.environ[key] for key in ('SystemRoot','WINDIR') if key in os.environ}
        env.update(TMP=temp,TEMP=temp,TMPDIR=temp)
        cmd = [sys.executable,'-IBS',str(root/'scripts'/'offline_history.py'),action,*args]
        result = subprocess.run(cmd,cwd=temp,env=env,stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        require(result.returncode in (0,1,2))
        return result.returncode


def main():
    try:
        action, *args = sys.argv[1:]
        if action=='build':
            commit, path = args
            info = build(commit,Path(path))
        else:
            path, digest, *other = args
            _hex(digest,64)
            data = read(Path(path))
            if action=='inspect':
                require(not other)
                info = _info(data,digest)
            else:
                _, entries = verify(data,digest)
                return execute(action,entries,other)
    except KeyboardInterrupt:
        print('{"status":"interrupted"}')
        return 130
    except (OSError,ValueError,RuntimeError,TypeError,ArithmeticError,subprocess.SubprocessError):
        print('{"status":"unavailable"}')
        return 2
    print(json.dumps(info,separators=(',',':')))
    return 0


if __name__=='__main__':
    sys.exit(main())
