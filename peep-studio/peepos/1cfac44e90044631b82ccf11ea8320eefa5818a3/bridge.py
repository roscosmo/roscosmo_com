"""Browser file transport. Authoring and execution remain in AuthoringService."""
import base64
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import uuid
import zipfile
from peepshow_authoring.service import AuthoringService
from peepshow_authoring.protocol import parse_request, success_response, error_response, ProtocolError

SERVICE = AuthoringService()
ROOTS = set()
LIMIT = 64 * 1024 * 1024
MAX_FILES = 10000
WORK = Path('/work')

def new_root():
    WORK.mkdir(parents=True, exist_ok=True)
    root = str(WORK / (uuid.uuid4().hex + '.peepproj'))
    ROOTS.add(root)
    return root

def owned_root(root):
    if root not in ROOTS:
        raise ValueError('Unknown project root; allocate or import it first')
    return Path(root)

def relative_path(name):
    if not isinstance(name, str) or not name or any(ord(c) < 32 for c in name):
        raise ValueError('Invalid relative path')
    if '\\' in name or ':' in name or name.startswith('/') or any(x in ('', '.', '..') for x in name.split('/')):
        raise ValueError('Unsafe relative path')
    return PurePosixPath(name)

def decode(encoded):
    if not isinstance(encoded, str) or len(encoded) > ((LIMIT + 2) // 3) * 4:
        raise ValueError('File exceeds 64 MiB transport limit')
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > LIMIT:
        raise ValueError('File exceeds 64 MiB transport limit')
    return raw

def dispatch(message):
    request = None
    try:
        request = parse_request(message)
        if request.operation in ('project.create', 'project.load'):
            owned_root(request.params.get('path'))
        return json.dumps(success_response(request.request_id, SERVICE.handle(request)))
    except ProtocolError as exc:
        return json.dumps(error_response(exc))
    except (KeyError, OSError, TypeError, ValueError) as exc:
        return json.dumps(error_response(ProtocolError('SERVICE_OPERATION_FAILED', str(exc),
                         request_id=request.request_id if request else None)))

def transport(message):
    request = json.loads(message)
    operation = request['operation']
    if operation == 'project.allocate':
        return json.dumps({'root': new_root()})
    if operation == 'project.import':
        raw = decode(request['data_base64'])
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_FILES or sum(i.file_size for i in entries) > LIMIT:
                raise ValueError('Expanded archive exceeds transport limits')
            files = {}
            seen = set()
            for item in entries:
                if item.orig_filename != item.filename:
                    raise ValueError('Normalized or truncated archive filename')
                name = item.filename.rstrip('/') if item.is_dir() else item.filename
                path = relative_path(name)
                folded = str(path).casefold()
                mode = (item.external_attr >> 16) & 0o170000
                if folded in seen or mode not in (0, stat.S_IFREG, stat.S_IFDIR):
                    raise ValueError('Duplicate or nonregular archive entry')
                seen.add(folded)
                if not item.is_dir():
                    files[str(path)] = archive.read(item)
            if 'project.json' not in files:
                raise ValueError('project.json must be at archive root')
            for name in files:
                if any(str(parent).casefold() in {n.casefold() for n in files} for parent in PurePosixPath(name).parents if str(parent) != '.'):
                    raise ValueError('Archive file/directory conflict')
        root = new_root()
        try:
            for name, data in files.items():
                target = Path(root) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        except Exception:
            shutil.rmtree(root, ignore_errors=True)
            ROOTS.remove(root)
            raise
        return json.dumps({'root': root})
    root = owned_root(request['root'])
    if operation == 'project.export':
        # Explicit public project.save must precede this operation.
        paths = sorted(p for p in root.rglob('*') if p.is_file())
        if len(paths) > MAX_FILES or sum(p.stat().st_size for p in paths) > LIMIT:
            raise ValueError('Project exceeds archive limits')
        if not (root / 'project.json').is_file():
            raise ValueError('Project has not been saved')
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in paths:
                if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                    raise ValueError('Unsafe export entry')
                archive.write(path, path.relative_to(root).as_posix())
        return json.dumps({'data_base64': base64.b64encode(output.getvalue()).decode('ascii'), 'mime_type': 'application/zip'})
    path = relative_path(request['path'])
    target = root / path
    if operation == 'file.write':
        # Raw uploads cannot overwrite authored documents or existing imported assets.
        if path.parts[0] != 'imports' or len(path.parts) < 2 or target.exists():
            raise ValueError('Upload to a new imports/ path; edit source through public commands')
        data = decode(request['data_base64'])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return json.dumps({'path': str(path), 'bytes': len(data)})
    if operation == 'file.read':
        if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):
            raise ValueError('Unsafe asset path')
        if target.stat().st_size > LIMIT:
            raise ValueError('File exceeds transport limit')
        return json.dumps({'path': str(path), 'data_base64': base64.b64encode(target.read_bytes()).decode('ascii')})
    raise ValueError('Unknown transport operation')
