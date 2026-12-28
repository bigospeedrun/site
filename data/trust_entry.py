#!/usr/bin/env python3
"""The trust commit of a verifier push, written by one command (task 37ae245e).

python3 data/trust_entry.py VERIFIER_CLONE COMMIT [--profile NAME]... [--write]

It computes the controller blob set of the verifier COMMIT exactly as the importer does (git ls-tree -r -z, without the
untrusted_path() files: submissions/ and auto-research*), and compares it with data/direct-trust.json:

- Without --write it only checks. It prints EQUAL, DIFFERS or none for the entry of COMMIT, and for each --profile NAME
  whether profiles[NAME] equals the verifier's profile of the same name at COMMIT (profiles/direct.json), or equals it except
  the execution keys (EXECUTION_KEYS of direct_import), which the importer ignores. It also lists the profiles that differ. The
  exit code is 0 only when every asked check is equal. A profile whose challenge_sha256 or challenge_file changes gets a WARNING (the statement file in
  data/direct-fixtures must change with it). A reviewer runs this on the pushed commit to check the entry of someone else.
- With --write it adds the entry of COMMIT at the end of previous_controller_blobs (push order) and replaces
  profiles[NAME] by the verifier's profile of that name (not a profile that is equal except the execution keys). It never changes an existing entry: if the entry of COMMIT
  exists and differs, it stops. It prints the draft of the commit message: the parent, the number of files, and the files that
  changed, are new or are removed since the parent's entry (when the trust file has it).

The trust file is written as json.dumps(indent=2, ensure_ascii=False) and a newline, the format of every entry so far."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from direct_import import same_profile, statement_fixture
from direct_refresh import untrusted_path

TRUST = Path(__file__).with_name('direct-trust.json')
PROFILES_PATH = 'profiles/direct.json'


class Stop(Exception):
    pass


def git(clone, *args):
    out = subprocess.run(['git', '-C', str(clone), *args], capture_output=True, check=False)
    if out.returncode:
        raise Stop(f'git {args[0]} failed: ' + out.stderr.decode(errors='replace').strip()[:200])
    return out.stdout


def full_commit(clone, commit):
    if not re.fullmatch('[0-9a-f]{40}', commit):
        out = git(clone, 'rev-parse', '--verify', '-q', commit + '^{commit}').decode().strip()
        if not re.fullmatch('[0-9a-f]{40}', out):
            raise Stop(f'unknown commit: {commit}')
        return out
    git(clone, 'cat-file', '-e', commit + '^{commit}')
    return commit


def blob_set(clone, commit):
    """{path: {sha, mode}} of the commit's tree, in git's path order, without the untrusted paths."""
    entry = {}
    for record in git(clone, 'ls-tree', '-r', '-z', commit).split(b'\0'):
        if not record:
            continue
        meta, path = record.split(b'\t', 1)
        mode, kind, sha = meta.decode().split(' ')
        path = path.decode()
        if kind == 'tree' or untrusted_path(path):
            continue
        entry[path] = {'sha': sha, 'mode': mode}
    return entry


def verifier_profiles(clone, commit):
    raw = git(clone, 'show', f'{commit}:{PROFILES_PATH}')
    data = json.loads(raw)
    return data.get('profiles', data)


def profile_state(ours, theirs):
    """equal, execution (the importer's same_profile accepts the trust profile: only EXECUTION_KEYS differ, and the check chain
    is not switched on or off), nanoda (as execution, but nanoda is switched on or off) or differs. The importer's rule is the
    rule here, so the two cannot drift. nanoda is an execution key for the receipt, but the importer admits a receipt with
    nanoda not run by profile only when the trust profile also says nanoda false (direct_import.nanoda_off, task 8a7e3fa9)."""
    if ours == theirs:
        return 'equal'
    if not same_profile(theirs, ours):
        return 'differs'
    return 'nanoda' if ours.get('nanoda', True) != theirs.get('nanoda', True) else 'execution'


def statement_warning(trust, name, theirs, fixtures):
    """A warning when the verifier's profile changes challenge_sha256: direct_refresh reads the vendored statement from
    data/direct-fixtures and stops with 'Reviewed statement hash mismatch' when its bytes do not have the profile's hash
    (task 8bc66e6b, Reviewer note c). Says whether the fixture file already has the new bytes."""
    old, new = trust['profiles'][name].get('challenge_sha256'), theirs.get('challenge_sha256')
    old_path, path = trust['profiles'][name].get('challenge_file') or '', theirs.get('challenge_file') or ''
    if old == new and old_path == path:
        return None
    file = fixtures / statement_fixture(trust, path)
    if not file.is_file():
        state = f'{file.name} does not exist'
    else:
        state = (f'{file.name} has the new bytes' if hashlib.sha256(file.read_bytes()).hexdigest() == new
                 else f'{file.name} has other bytes')
    what = [f'challenge_sha256 changes ({str(old)[:12]} -> {str(new)[:12]})'] if old != new else []
    if old_path != path:  # the fixture is looked up by path: a moved statement can need a statement_fixtures entry
        what.append(f'challenge_file changes ({old_path} -> {path}; statement_fixtures names a copy by this path)')
    text = f'WARNING profile {name}: ' + ' and '.join(what) + f'; direct-fixtures: {state}.'
    if not state.endswith('has the new bytes'):
        text += (f' Update data/direct-fixtures/{file.name} to the new statement in the same commit, or direct_refresh stops with '
                 f'"Reviewed statement hash mismatch".')
    return text


def profile_differences(trust, clone, commit):
    """Names that differ from the trust file, names equal except for the execution keys, names only the verifier has, and names
    only the trust file has (a site-only profile such as dft233)."""
    theirs = verifier_profiles(clone, commit)
    states = {name: profile_state(trust['profiles'][name], theirs[name]) for name in theirs if name in trust['profiles']}
    return ([n for n, s in states.items() if s in ('differs', 'nanoda')], [n for n, s in states.items() if s == 'execution'],
            [n for n in theirs if n not in trust['profiles']], [n for n in trust['profiles'] if n not in theirs])


def pinned_lines(trust, clone, commit):
    """One line per pinned source of the verifier (profiles/pinned.json, task 752c443d): equal, differs, or not in the trust
    file. The importer refuses a chain receipt of a source that is not pinned here with the same keys (direct_import.reviewed_profile),
    so only a smoke source (test_only, never imported) may be absent. It prints only: a pin is added by hand, reviewed."""
    if not git(clone, 'ls-tree', commit, '--', 'profiles/pinned.json'):
        return []
    ours, lines = trust.get('pinned_profiles', []), []
    for pin in json.loads(git(clone, 'show', f'{commit}:profiles/pinned.json')):
        same = [p for p in ours if all(p[k] == pin[k] for k in ('problem', 'repo_url', 'commit'))]
        state = 'equal' if same == [pin] else 'DIFFERS' if same else 'not in the trust file (right only for a smoke: its receipts are refused)'
        lines.append(f"pinned {pin['problem']} {pin['repo_url']}@{pin['commit'][:7]}: {state}")
    return lines


def compare(trust, clone, commit, names):
    """(entry, state, parent, profile states): state is none, equal or differs."""
    entry = blob_set(clone, commit)
    old = trust['previous_controller_blobs'].get(commit)
    state = 'none' if old is None else 'equal' if old == entry and list(old) == list(entry) else 'differs'
    parents = git(clone, 'rev-list', '--parents', '-n1', commit).decode().split()[1:]
    profiles = {}
    if names:
        theirs = verifier_profiles(clone, commit)
        for name in names:
            if name not in theirs:
                if name in trust['profiles']:
                    raise Stop(f'profile {name} is only in the trust file (a site-only profile, not in the verifier\'s {PROFILES_PATH}): '
                               f'nothing to compare or write')
                raise Stop(f'the verifier has no profile {name} at {commit[:7]}')
            if name not in trust['profiles']:
                raise Stop(f'the trust file has no profile {name}')
            profiles[name] = (profile_state(trust['profiles'][name], theirs[name]), theirs[name])
    return entry, state, (parents[0] if parents else None), profiles


def message_facts(trust, clone, entry, commit, parent):
    lines = [f'Verifier {commit}' + (f' (child of {parent[:7]})' if parent else ''),
             f'previous_controller_blobs gets one entry (git ls-tree -r -z, without submissions/ and auto-research*): '
             f'{commit[:7]}, {len(entry)} files.']
    before = trust['previous_controller_blobs'].get(parent) if parent else None
    if before is None:
        lines.append(f'The parent {parent[:7] if parent else "(none)"} has no entry in the trust file: no list of changed files.')
    else:
        changed = [p for p in entry if p in before and before[p] != entry[p]]
        new = [p for p in entry if p not in before]
        gone = [p for p in before if p not in entry]
        lines.append(f'Its parent {parent[:7]} has its set. Changed since that set ({len(changed)}): ' + (', '.join(changed) or 'none')
                     + f'. New: {", ".join(new) or "none"}. Removed: {", ".join(gone) or "none"}.')
        if PROFILES_PATH in changed + new:
            differ, execution, only_verifier, only_trust = profile_differences(trust, clone, commit)
            lines.append(f'{PROFILES_PATH} changed. Profiles that differ from the trust file (pass --profile NAME): '
                         + (', '.join(differ) or 'none') + '.'
                         + (f' Equal except execution keys (not written): {", ".join(execution)}.' if execution else '')
                         + (f' Only in the verifier: {", ".join(only_verifier)}.' if only_verifier else '')
                         + (f' Only in the trust file: {", ".join(only_trust)}.' if only_trust else ''))
        if any(p.startswith('.github/') for p in changed + new + gone):
            lines.append('A workflow file changed.')
        else:
            lines.append('No workflow changed.')
    return lines


def main(argv=None, trust_path=TRUST):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('clone')
    parser.add_argument('commit')
    parser.add_argument('--profile', action='append', default=[], metavar='NAME')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--trust', default=str(trust_path), help='the trust file (default: data/direct-trust.json next to this script)')
    args = parser.parse_args(argv)
    trust_path = args.trust
    try:
        trust = json.loads(Path(trust_path).read_text())
        commit = full_commit(args.clone, args.commit)
        entry, state, parent, profiles = compare(trust, args.clone, commit, args.profile)
        print(f'{commit} {len(entry)} files; entry: {state}')
        for name, (state_of, theirs) in profiles.items():
            print(f'profile {name}: ' + {'execution': 'equal except execution keys',
                                         'nanoda': 'equal except execution keys, but nanoda is switched on or off'}.get(state_of, state_of))
            warning = statement_warning(trust, name, theirs, Path(trust_path).parent / 'direct-fixtures') if state_of == 'differs' else None
            if warning:
                print(warning)
        for line in pinned_lines(trust, args.clone, commit):
            print(line)
        if not args.write:
            differ = profile_differences(trust, args.clone, commit)[0]
            if differ:
                print('profiles that differ from the trust file: ' + ', '.join(differ))
            return 0 if state == 'equal' and all(s in ('equal', 'execution') for s, _ in profiles.values()) else 1
        if state == 'differs':
            raise Stop('the trust file has a different entry for this commit; an existing entry is never changed')
        if state == 'none':
            trust['previous_controller_blobs'][commit] = entry
        for name, (state_of, theirs) in profiles.items():
            if state_of == 'nanoda':  # the trust file keeps its other execution keys, and takes the verifier's nanoda key alone
                kept = {k: v for k, v in trust['profiles'][name].items() if k != 'nanoda'}
                trust['profiles'][name] = {**kept, **({'nanoda': theirs['nanoda']} if 'nanoda' in theirs else {})}
            elif state_of != 'execution':  # the importer ignores the execution keys: the trust file keeps its own (Lead, 2026-11-02)
                trust['profiles'][name] = theirs
        Path(trust_path).write_text(json.dumps(trust, indent=2, ensure_ascii=False) + '\n')
        written = [n + (' (nanoda key only)' if s_ == 'nanoda' else '') for n, (s_, _) in profiles.items() if s_ != 'execution']
        print('written: ' + ('entry' if state == 'none' else 'no new entry (equal)') + (f', profiles {", ".join(written)}' if written else ''))
        print('--- commit message facts ---')
        print('\n'.join(message_facts(trust, args.clone, entry, commit, parent)))
        return 0
    except Stop as error:
        print(f'STOP: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
