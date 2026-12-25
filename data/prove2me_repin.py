#!/usr/bin/env python3
"""Move the pinned Formalpedia paths of prove2me-trust.json to the bucket layout, and prove the move.

Formalpedia snapshot 82697708 (2026-11-30) moved every file into envs/<env>/<Kind>/hex_XX/hex_YY/<same name>,
with the bucket from the first four hex digits of a UUID (prove2me_import.BUCKET). This script re-pins every
listed definition, statement and solution at one Formalpedia commit, and stops with no write when a check fails:
  - the old file (at --old, the commit before the move) has the reviewed hash, as raw bytes and as pinned_sha;
  - the new file (at --new) has the same prove2.me URL in its header and the same pinned_sha, so its body
    differs from the reviewed body only by the buckets in its import lines;
  - each differing body line is such an import line (printed, for the reviewer).
The reviewed hashes do not change. A theorem's allowed_imports take the bucket names of its own import lines.

Usage: GITHUB_TOKEN=... python3 data/prove2me_repin.py --old <commit> --new <commit> [--write]
"""

import argparse
import json
import re
import sys
from pathlib import Path

import prove2me_import as p2m

ROOT = Path(__file__).resolve().parent
UUID = re.compile(r'https://prove2\.me/(?:theorems|submissions)/([0-9a-f]{4})[0-9a-f]{4}-')
IMPORT = re.compile(rb'(?m)^import[ \t]+(\S+)')


def bucketed(path, uuid):
    match = re.fullmatch(r'(envs/[0-9a-f]+/(?:Definitions|Theorems|Solutions)/)([A-Za-z0-9_]+\.lean)', path)
    if not match:
        raise SystemExit('not a path of the old layout: ' + path)
    return f'{match[1]}hex_{uuid[:2]}/hex_{uuid[2:4]}/{match[2]}'


def theorem_uuid(url):
    match = UUID.match(url)
    if not match or not url.startswith('https://prove2.me/theorems/'):
        raise SystemExit('no theorem UUID in ' + url)
    return match[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--old', required=True)
    parser.add_argument('--new', required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    trust_path = ROOT / 'prove2me-trust.json'
    trust = json.loads(trust_path.read_text())
    repo = trust['formalpedia']['repo']
    old = p2m.Files(p2m.Export(repo, args.old))
    new = p2m.Files(p2m.Export(repo, args.new))
    moves = {}
    imports = {}

    def move(path, digest, uuid=None, url=None):
        """Check one pinned file and return its new path."""
        if path in moves:
            return moves[path]
        old_header, old_body = old.read(path)
        if p2m.sha(old_body) != digest or p2m.pinned_sha(old_body) != digest:
            raise SystemExit(f'{path}: the old file does not have the reviewed hash')
        if uuid is None:
            match = UUID.match(old_header.get('url', ''))
            if not match:
                raise SystemExit(f'{path}: no prove2.me URL in the old header')
            uuid = match[1]
        target = bucketed(path, uuid)
        new_header, new_body = new.read(target)
        if url is not None and new_header.get('url') != url or new_header.get('url') != old_header.get('url'):
            raise SystemExit(f'{target}: the header URL changed')
        if p2m.pinned_sha(new_body) != digest:
            raise SystemExit(f'{target}: the body differs by more than the import buckets')
        old_lines, new_lines = old_body.split(b'\n'), new_body.split(b'\n')
        if len(old_lines) != len(new_lines):
            raise SystemExit(f'{target}: the number of lines changed')
        changed = [(a, b) for a, b in zip(old_lines, new_lines) if a != b]
        for a, b in changed:
            if not (a.startswith(b'import ') and p2m.BUCKET_IMPORT.sub(rb'\1', b) == a):
                raise SystemExit(f'{target}: a line other than an import bucket changed')
            print(f'  {target}: {a.decode()}  ->  {b.decode()}')
        for name in IMPORT.findall(new_body):
            imports[p2m.BUCKET_IMPORT.sub(rb'\1', b'import ' + name)[7:].decode()] = name.decode()
        print(f'ok {path} -> {target} ({len(changed)} import lines)')
        moves[path] = target
        return target

    for slug, board in trust['boards'].items():
        board['definitions'] = {move(path, digest): digest for path, digest in board['definitions'].items()}
        for entry in board['entries']:
            theorem, solution = entry.get('theorem'), entry.get('solution')
            if not theorem:
                continue
            uuid = theorem_uuid(theorem['url'])
            theorem['statement_path'] = move(theorem['statement_path'], theorem['statement_sha256'], uuid, theorem['url'])
            theorem['definitions'] = [moves[path] for path in theorem['definitions']]
            if solution:
                solution['path'] = move(solution['path'], solution['sha256'], uuid)
            if 'allowed_imports' in theorem:
                kept = [name for name in theorem['allowed_imports'] if name not in imports and name.split('.')[0] in ('Definitions', 'Theorems')]
                if kept:
                    print(f'  {theorem["name"]}: {len(kept)} allowed imports are not imported by its checked files and keep their name')
                theorem['allowed_imports'] = [imports.get(name, name) for name in theorem['allowed_imports']]
    print(f'{len(moves)} files moved: ' + ', '.join(f'{kind} {sum(f"/{kind}/" in p for p in moves)}' for kind in ('Definitions', 'Theorems', 'Solutions')))
    if args.write:
        trust_path.write_text(json.dumps(trust, indent=1, ensure_ascii=False) + '\n')
        print('wrote ' + str(trust_path))
    return 0


if __name__ == '__main__':
    sys.exit(main())
