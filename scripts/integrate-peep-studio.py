#!/usr/bin/env python3
"""Validate and install the official browser export; never run code from the ZIP."""
import argparse, hashlib, json, pathlib, stat, tempfile, zipfile, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]

def install(archive, root=ROOT):
    with zipfile.ZipFile(archive) as z:
        members = [i for i in z.infolist() if not i.is_dir()]
        if len(members) > 2000 or sum(i.file_size for i in members) > 200 * 1024**2:
            raise ValueError('Export exceeds safety limits')
        names = set()
        for i in z.infolist():
            p = pathlib.PurePosixPath(i.filename)
            if (not p.parts or p.parts[0] != 'peep-studio' or '..' in p.parts
                    or '\\' in i.filename or p.is_absolute()
                    or stat.S_ISLNK(i.external_attr >> 16)):
                raise ValueError(f'Unsafe archive path: {i.filename}')
            if not i.is_dir():
                if i.filename in names:
                    raise ValueError('Duplicate archive entry')
                names.add(i.filename)
        manifest = json.loads(z.read('peep-studio/deployment.json'))
        if manifest.get('format') != 1 or manifest.get('base') != '/peep-studio/':
            raise ValueError('Expected deployment format 1 built for /peep-studio/')
        expected = {'peep-studio/deployment.json', 'peep-studio/.nojekyll'}
        for entry in manifest['files']:
            name = 'peep-studio/' + entry['path']
            if name in expected:
                raise ValueError('Duplicate manifest entry')
            expected.add(name)
            data = z.read(name)
            if len(data) != entry['bytes'] or hashlib.sha256(data).hexdigest() != entry['sha256']:
                raise ValueError(f'Checksum mismatch: {name}')
        if names != expected:
            raise ValueError('Archive files differ from deployment manifest')
        if 'peep-studio/index.html' not in names:
            raise ValueError('Missing entry point')
        # All checks finish before touching installed files. Keep old hashed
        # bundles/runtime revisions so already-open tabs keep working on update.
        target = root / 'peep-studio'
        if target.is_symlink():
            raise ValueError('Destination must not be a symlink')
        for name in sorted(names, key=lambda n: n.endswith('/index.html')):
            dest = root / name
            if any(p.is_symlink() for p in [dest, *dest.parents] if p != root.parent):
                raise ValueError('Destination contains a symlink')
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
                f.write(z.read(name)); tmp = pathlib.Path(f.name)
            tmp.replace(dest)
        (root / '.nojekyll').touch()
        print(f"Installed {len(names)} files at /peep-studio/ (Studio {manifest['studio_commit'][:12]})")
        return manifest

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', nargs='?', default=str(ROOT / 'to_integrate/peep-studio.zip'))
    args = parser.parse_args()
    install(pathlib.Path(args.archive))
