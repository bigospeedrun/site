#!/usr/bin/env python3
"""Import reviewed prove2.me campaign results, with read requests only.

prove2.me (https://prove2.me) checks Lean proofs on its server. Its API needs an
account for every read (checked 2026-10-17), so this importer reads two public
sources instead:
  - the campaign web page https://prove2.me/campaigns/<slug>, which holds the
    entry timeline (mission, attested value, proved flag, solved time);
  - the daily export github.com/prove2me/formalpedia (Apache-2.0), which holds
    each statement, definition and accepted solution.
The page is an anonymous GET. The files of the export come from the GitHub API with GITHUB_TOKEN: every listed
file of one commit in one or two GraphQL queries (a POST that only reads), and one GET for each file over 512 kB.
raw.githubusercontent.com refused some of about 80 single reads from the GitHub runners (2026-12-25), and the
export is too large for an archive or a git fetch (105 GB, 3.5 million files). Every pass checks every file in full.

prove2me-trust.json is the hand-reviewed list of campaign entries per board. A
board imports only when every check passes: the campaign rules, every proved
entry, and the sha256 of every listed file are as reviewed. On any difference
the board is held: its last imported rows and links stay as they were, and
prove2me.json records the reason. The script exits with code 0, and the
dead-man check (prove2me-import item in ~/nil/bigospeedrun-data/deadman.py)
alerts the lead with the reason.

A temporary read error (HTTP 429 or 5xx, a timeout, a lost connection) is no difference: the board keeps its last
import with the status "unread", which alerts nobody. When it lasts more than UNREAD_HOURS, the board is held.
A board that is already held stays held with its reason until a pass can read everything.

An entry with action "link" adds a prove2.me link to an existing board row
(data/prove2me.json, read by the site). A link needs the same proof: the
reviewer records the evidence in "same_proof" (the prove2.me entry names the
row's source, or the proof content matches). An entry with action "row" adds a
row when the result was the best on the board at its solved time, or when it beats the baseline and every
Lean Verified row of the board at its solved time (a better Claimed or Human Verified row does not block it). A board row
with the same value but another proof must be listed in "same_value_rows".
An Other bounds row takes its direction (higher or lower is better) from its family. A new claim with the
same bound as a claim already on the row (as the page ranks them) holds the board, unless the
reviewer lists that claim in "same_value_claims": a port of a Human Verified result would else outrank
the original, because the Lean Verified row ranks first on an equal bound.
A proved entry that the trust file does not list holds the board, unless it was proved after
the newest export snapshot (MANIFEST.json generated_at): its goal cannot be in the export yet, so
it waits for the next export and the board still imports. If the export has no goal for it
UNEXPORTED_DAYS days after the proof, the board holds, so the dead-man item alerts.
A page layout or file format change makes the parse fail, which holds the board.
"""
import argparse
import copy
import functools
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from http.client import HTTPException
from pathlib import Path

from author_links import author_entry
from direct_github import NoRedirect

ROOT = Path(__file__).resolve().parent
# Imported rows get Lean Verified when this is True, else Claimed. Nil ruling
# 2026-10-14 (restated 2026-10-17): a matching verified prove2.me result counts as
# Lean Verified.
LEAN_VERIFIED = True
CAMPAIGN_URL = 'https://prove2.me/campaigns/'
API_URL = 'https://api.github.com/'
USER_AGENT = 'bigospeedrun-refresh (+https://bigospeedrun.com)'
RULE_KEYS = ('id', 'slug', 'status', 'value_type', 'bound_type', 'value_direction')
# A proved entry that the newest export snapshot predates waits this long for the next export.
UNEXPORTED_DAYS = 3
MAX_BYTES = 5 * 1024 * 1024
# Files in one GraphQL query. GitHub cuts the text of a file at 512,000 bytes, so an answer stays under the limit.
QUERY_FILES = 40
MAX_ANSWER_BYTES = 32 * 1024 * 1024
# How long a temporary read error may last before the board is held (Lead, 2026-12-25).
UNREAD_HOURS = 6
# No new read starts after this time, so slow servers end as "unread" and not at the 4 minute limit of the step.
READ_SECONDS = 180
REASON_CAP = 200
PUSH = 'self.__next_f.push('


class Hold(Exception):
    """A difference from the reviewed trust file. The board keeps its last import."""


class Unread(Hold):
    """A temporary read error. It says nothing about the content, so it is no difference from the trust file."""


def require(condition, reason):
    if not condition:
        raise Hold(reason)


def safe_text(value, cap=REASON_CAP):
    """Hold reasons quote prove2.me and GitHub text. Escape it to ASCII on one line and
    cap it, so it cannot form a workflow command or a long log or state entry."""
    text = ascii(str(value))[1:-1]
    text = ' '.join(text.replace('\\n', ' ').replace('\\r', ' ').replace('\\t', ' ').split())
    return text if len(text) <= cap else text[:cap - 3] + '...'


def read_error(url, error):
    """Unread for a temporary error, Hold for any other. Both name the HTTP status."""
    if not isinstance(error, urllib.error.HTTPError):
        return Unread(f'cannot read {url}: {type(error).__name__}')
    headers = error.headers or {}
    # GitHub also answers 403 when a rate limit is used up.
    limited = error.code == 403 and (headers.get('Retry-After') or headers.get('X-RateLimit-Remaining') == '0')
    temporary = error.code == 429 or error.code >= 500 or limited
    return (Unread if temporary else Hold)(f'cannot read {url}: HTTP {error.code}')


def read(request, opener, limit, deadline=None):
    """The body of the answer. Only a temporary error is tried again, at most 3 times in all."""
    url = request.full_url
    for attempt in range(3):
        if deadline is not None and time.monotonic() > deadline:
            raise Unread(f'cannot read {url}: no time left in this pass')
        try:
            with opener(request, timeout=30) as response:
                raw = response.read(limit + 1)
        except (OSError, HTTPException) as error:
            problem = read_error(url, error)
            if attempt == 2 or not isinstance(problem, Unread):
                raise problem from None
            time.sleep(2 * (attempt + 1))
            continue
        require(len(raw) <= limit, f'{url} is over {limit} bytes')
        return raw


def fetch(url, deadline=None):
    return read(urllib.request.Request(url, headers={'User-Agent': USER_AGENT}), urllib.request.urlopen, MAX_BYTES, deadline)


def blob_id(raw):
    """The git object id of a file with these bytes."""
    return hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest()


class Export:
    """Reads files of one commit of the export through the GitHub API: export(paths) gives {path: bytes, or None when
    the commit has no such file}. The first call resolves the ref; every later call reads the same commit. The bytes
    of each file must give the git object id that GitHub names for it."""

    def __init__(self, repo, ref, deadline=None):
        self.repo, self.ref, self.deadline = repo, ref, deadline
        self.commit = None

    def request(self, path, body=None, accept='application/vnd.github+json', limit=MAX_ANSWER_BYTES):
        token = os.environ.get('GITHUB_TOKEN')
        require(token, 'GITHUB_TOKEN is not set')
        request = urllib.request.Request(API_URL + path, data=body, headers={
            'Accept': accept, 'Authorization': 'Bearer ' + token, 'User-Agent': USER_AGENT, 'X-GitHub-Api-Version': '2022-11-28'})
        # No redirect: the token must not go to another host.
        return read(request, urllib.request.build_opener(NoRedirect).open, limit, self.deadline)

    def query(self, fields):
        """The repository object of one GraphQL query."""
        owner, name = self.repo.split('/')
        # A JSON string is a GraphQL string.
        text = '{repository(owner:%s,name:%s){%s}}' % (json.dumps(owner), json.dumps(name), ' '.join(fields))
        try:
            answer = json.loads(self.request('graphql', json.dumps(dict(query=text)).encode()))
        except ValueError:
            raise Unread('the GitHub GraphQL answer is not JSON')
        errors = answer.get('errors')
        if errors:
            # GitHub answers 200 with an error list, also for a rate limit or a query that took too long.
            types = sorted({str(e.get('type')) for e in errors})
            raise (Hold if 'NOT_FOUND' in types else Unread)('GitHub GraphQL error ' + ', '.join(types))
        return answer['data']['repository']

    def __call__(self, paths):
        if self.commit is None:
            found = self.query(['commit:object(expression:%s){... on Commit{oid}}' % json.dumps(self.ref)])['commit']
            require(found and found.get('oid'), f'{self.repo} has no commit {self.ref}')
            self.commit = found['oid']
        out = {}
        for start in range(0, len(paths), QUERY_FILES):
            part = paths[start:start + QUERY_FILES]
            found = self.query(['f%d:object(expression:%s){... on Blob{oid byteSize text}}' % (i, json.dumps(self.commit + ':' + path))
                                for i, path in enumerate(part)])
            for i, path in enumerate(part):
                out[path] = self.content(path, found['f%d' % i])
        return out

    def content(self, path, blob):
        if not blob or not blob.get('oid'):
            return None
        raw = (blob.get('text') or '').encode('utf-8', 'surrogatepass')
        if blob_id(raw) != blob['oid']:
            # GitHub cut a long text (over 512,000 bytes), or the file is not UTF-8 text: read its bytes.
            require(blob['byteSize'] <= MAX_BYTES, f'{path} is over {MAX_BYTES} bytes')
            raw = self.request(f'repos/{self.repo}/git/blobs/{blob["oid"]}', accept='application/vnd.github.raw+json', limit=MAX_BYTES)
            require(blob_id(raw) == blob['oid'], f'{path} does not match its git object id')
        return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode()


def campaign_data(html):
    """Return (rules, entries) from the Next.js payload of a campaign page."""
    # Plain string search keeps the scan linear in the page size.
    chunks, position = [], 0
    while True:
        start = html.find(PUSH, position)
        end = html.find(')</script>', start) if start >= 0 else -1
        if end < 0:
            break
        chunks.append(html[start + len(PUSH):end])
        position = end + 1
    payload = ''
    for chunk in chunks:
        try:
            item = json.loads(chunk)
        except ValueError:
            continue
        if len(item) > 1 and isinstance(item[1], str):
            payload += item[1]
    decoder = json.JSONDecoder()
    start = payload.find('"entries":[{')
    require(start >= 0, 'campaign page has no entry list')
    entries, _ = decoder.raw_decode(payload, start + len('"entries":'))
    start = payload.find('"rules":{')
    require(start >= 0, 'campaign page has no rules')
    rules, _ = decoder.raw_decode(payload, start + len('"rules":'))
    require(isinstance(entries, list) and isinstance(rules, dict), 'campaign page has an unknown shape')
    for entry in entries:
        require(isinstance(entry, dict) and all(k in entry for k in ('mission_id', 'attested_value', 'proved', 'solved_at')),
                'campaign entry has an unknown shape')
    return rules, entries


def split_header(raw):
    """Formalpedia files start with '--' header lines and one blank line. Its index
    hashes the bytes after them, so the reviewed hashes cover the same bytes."""
    lines = raw.split(b'\n')
    i = 0
    header = {}
    while i < len(lines) and lines[i].startswith(b'--'):
        match = re.match(r'--\s*(\w+)\s*:\s*(.*)$', lines[i].decode('utf-8', 'replace'))
        if match and match[1] not in header:
            header[match[1]] = match[2].strip()
        i += 1
    if i < len(lines) and lines[i] == b'':
        i += 1
    return header, b'\n'.join(lines[i:])


# Since snapshot 82697708 (2026-11-30) Formalpedia keeps each file in a bucket of two directories,
# hex_XX/hex_YY/, from the first four hex digits of a UUID: its own prove2.me UUID for a definition or a
# theorem, the UUID of its theorem for a solution. Its import lines then name the bucket module
# (import Definitions.hex_64.hex_1a.Def_X). A path without a bucket is the layout before that snapshot.
BUCKET = r'(?:hex_[0-9a-f]{2}/hex_[0-9a-f]{2}/)?'
BUCKET_IMPORT = re.compile(rb'(?m)^(import[ \t]+(?:Definitions|Theorems)\.)hex_[0-9a-f]{2}\.hex_[0-9a-f]{2}\.')


def module_name(path):
    match = re.fullmatch(r'envs/[0-9a-f]+/(Definitions|Theorems)/(' + BUCKET + r'[A-Za-z0-9_]+)\.lean', path)
    require(match, 'invalid Formalpedia path ' + path)
    return match[1] + '.' + match[2].replace('/', '.')


def pinned_sha(body):
    """The reviewed hash of a file body: the sha256 of the bytes after the Formalpedia header, with the bucket
    removed from each Definitions or Theorems import line (import Definitions.hex_64.hex_1a.Def_X hashes as
    import Definitions.Def_X). A file without buckets hashes as before, so a bucket move keeps every
    reviewed hash; any other change of the body changes it. The import check below still uses the full names."""
    return sha(BUCKET_IMPORT.sub(rb'\1', body))


def utc(stamp):
    return datetime.fromisoformat(stamp.replace('Z', '+00:00')).astimezone(timezone.utc)


def zulu(stamp):
    return utc(stamp).strftime('%Y-%m-%dT%H:%M:%SZ')


def record_time(record, meta):
    stamp = meta.get('publication_date') or record.get('submitted_at') or record.get('site_observed_at')
    if record.get('kind') == 'baseline' or not stamp:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        return utc(stamp)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


def lean_verified_time(record, meta):
    """When a verified row became Lean Verified: its passed rerun, else its record time."""
    rerun = record.get('rerun_status') or {}
    if rerun.get('state') == 'passed' and rerun.get('checked_at'):
        try:
            return utc(rerun['checked_at'])
        except ValueError:
            pass
    return record_time(record, meta)


def beats_all(value, earlier, better):
    return all(better(value, score) for score in earlier)


class Files:
    """Formalpedia files, read once per run. export(paths) gives {path: bytes or None} (Export). The first read gets
    all of `paths` at once. When it fails, every later read fails the same way and asks nothing again."""

    def __init__(self, export, paths=()):
        self.export = export
        self.paths = set(paths)
        self.cache = {}
        self.failed = None

    def raw(self, path):
        if self.failed:
            raise self.failed
        if path not in self.cache:
            try:
                self.cache.update(self.export(sorted((self.paths | {path}) - set(self.cache))))
            except Exception as error:
                self.failed = error
                raise
        require(self.cache[path] is not None, f'{path} is not in the Formalpedia export')
        return self.cache[path]

    def read(self, path):
        return split_header(self.raw(path))

    def generated_at(self):
        """The time of the export snapshot (MANIFEST.json), as a datetime."""
        raw = self.raw('MANIFEST.json')
        try:
            return utc(json.loads(raw)['generated_at'])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise Hold('the Formalpedia MANIFEST.json has an unknown shape')


def listed_paths(trust):
    """Every file of the export that a run can read."""
    paths = {'MANIFEST.json'}
    for board in trust['boards'].values():
        paths.update(board['definitions'])
        for entry in board['entries']:
            if entry['action'] not in ('wait', 'skip'):
                paths.update([entry['theorem']['statement_path'], entry['solution']['path']])
    return paths


def unexported(entry, files, today):
    """An unreviewed proved entry. If it was proved after the newest export snapshot, its goal cannot be in the
    export yet: it waits, for UNEXPORTED_DAYS days after it was proved. An entry that the export could hold
    (proved before the snapshot) holds the board, as does a wait that ran out."""
    label = f'unreviewed proved entry {entry["attested_value"]} (mission {entry["mission_id"]})'
    proved = max(utc(entry[key]) for key in ('solved_at', 'recorded_at') if entry.get(key))
    # A time in the future could keep an entry waiting for ever, so it holds the board.
    require(proved.strftime('%Y-%m-%d') <= today, f'{label} is dated in the future')
    if proved <= files.generated_at():
        raise Hold(label)
    require(today <= (proved + timedelta(days=UNEXPORTED_DAYS)).strftime('%Y-%m-%d'),
            f'{label} is still not in the Formalpedia export {UNEXPORTED_DAYS} days after it was proved')


def verify_campaign(board, files, get, today):
    """Check the campaign page and the reviewed definitions against the trust file."""
    html = get(CAMPAIGN_URL + board['campaign']['slug']).decode('utf-8', 'replace')
    rules, live = campaign_data(html)
    for key in RULE_KEYS:
        require(rules.get(key) == board['campaign'][key], f'campaign {key} is {rules.get(key)!r}, reviewed {board["campaign"][key]!r}')
    reviewed = {e['mission_id']: e for e in board['entries']}
    by_mission = {e['mission_id']: e for e in live}
    for entry in live:
        if entry['proved'] is True and entry['mission_id'] not in reviewed:
            unexported(entry, files, today)
    for entry in board['entries']:
        now = by_mission.get(entry['mission_id'])
        require(now, f'reviewed entry {entry["value"]} is no longer in the campaign')
        require(now['proved'] is True, f'entry {entry["value"]} is no longer proved')
        require(now['attested_value'] == entry['value'], f'entry {entry["value"]} now has value {now["attested_value"]}')
        require(now['solved_at'] == entry['solved_at'], f'entry {entry["value"]} has a new solved time')
        # A "wait" entry is proved on prove2.me but not in the Formalpedia export yet. It may wait
        # until its wait_until date; after that the board holds, so it cannot wait unnoticed.
        if entry['action'] == 'wait':
            require(today <= entry['wait_until'], f'entry {entry["value"]} is still not reviewable after {entry["wait_until"]}')
    for path, digest in board['definitions'].items():
        header, body = files.read(path)
        require(header.get('status') == 'Definition', f'{path} status is {header.get("status")!r}')
        require(pinned_sha(body) == digest, f'{path} changed')


def verify_entry(entry, board, files, higher_is_better=False):
    """Check one reviewed goal and its accepted solution against the pinned hashes."""
    theorem, solution = entry['theorem'], entry['solution']
    header, body = files.read(theorem['statement_path'])
    require(header.get('status') == 'Proved', f'{theorem["name"]} status is {header.get("status")!r}')
    require(header.get('url') == theorem['url'], f'{theorem["name"]} has a new theorem URL')
    require(pinned_sha(body) == theorem['statement_sha256'], f'{theorem["name"]} statement changed')
    # theorem['definitions'] is the reviewed import closure of the statement.
    require(all(p in board['definitions'] for p in theorem['definitions']), f'{theorem["name"]} uses an unreviewed definition file')
    closure = {module_name(p).encode() for p in theorem['definitions']} | {m.encode() for m in theorem.get('allowed_imports', [])}
    for text in [body] + [files.read(p)[1] for p in theorem['definitions']]:
        imports = set(re.findall(rb'(?m)^import\s+(\S+)', text))
        # Mathlib itself (also a Mathlib.* module) is trusted; any other import must be in the reviewed closure.
        require(all(i in closure or i == b'Mathlib' or i.startswith(b'Mathlib.') for i in imports), f'{theorem["name"]} imports changed')
    # An entry whose goal states its value another way (a log ratio, a power) carries its own reviewed pattern.
    pattern = entry.get('statement_pattern', board.get('statement_pattern', r'SolvedInTime \(?{value}\b'))
    if '{value}' not in pattern:
        # The pattern no longer ties the statement to the value, so the reviewer states the number the goal
        # has: an exact fraction equal to the value or, on a board where higher is better, the decimal of a goal
        # like log A / log B, of which the value is the start (the goal then proves at least the value).
        number = entry.get('statement_value')
        require(isinstance(number, str) and number, f'entry {entry["value"]} has its own statement pattern but no statement_value')
        try:
            same = Fraction(number) == Fraction(entry['value'])
        except (ValueError, ZeroDivisionError):
            same = False
        require(same or (higher_is_better and re.fullmatch(r'\d+\.\d+', number) and number.startswith(entry['value'])),
                f'entry {entry["value"]}: statement_value {safe_text(number, 60)} does not match the value')
    require(re.search(pattern.replace('{value}', re.escape(entry['value'])).encode(), body), f'{theorem["name"]} does not state {entry["value"]}')
    header, body = files.read(solution['path'])
    require(header.get('status', '').startswith('ACCEPTED'), f'{solution["path"]} status is {header.get("status")!r}')
    require(pinned_sha(body) == solution['sha256'], f'{solution["path"]} changed')


def check_board(slug, board, doc, files, get, today='9999-12-31'):
    """Return the import plan for one board, or raise Hold."""
    verify_campaign(board, files, get, today)
    records = [r for r in doc['records'] if not doc['record_metadata'][r['id']].get('prove2me')]
    meta = doc['record_metadata']
    better = (lambda a, b: a < b) if doc['score']['direction'] == 'lower-is-better' else (lambda a, b: a > b)
    known = [(record_time(r, meta[r['id']]), Fraction(r['score'])) for r in records
             if not meta[r['id']].get('reproduction_of') and r.get('upstream_status') != 'closed-unmerged']
    # The baseline and the Lean Verified rows, with the time each became Lean Verified. A result that is
    # not the best overall still gets a Lean Verified row when it beats all of these at its solved time.
    known_lv = [(datetime.min.replace(tzinfo=timezone.utc) if r.get('kind') == 'baseline' else lean_verified_time(r, meta[r['id']]), Fraction(r['score']))
                for r in records if (r.get('kind') == 'baseline' or r.get('tier') == 'verified')
                and not meta[r['id']].get('reproduction_of') and r.get('upstream_status') != 'closed-unmerged']
    plan = dict(links={}, rows=[], upgrades=[])
    for entry in sorted(board['entries'], key=lambda e: utc(e['solved_at'])):
        value = Fraction(entry['value'])
        if entry['action'] == 'wait':
            continue
        if entry['action'] == 'skip':
            # A skipped result still counts for best-at-its-time, unless review found it unsound.
            if not entry.get('unsound'):
                known.append((utc(entry['solved_at']), value))
            continue
        theorem = entry['theorem']
        verify_entry(entry, board, files, doc['score']['direction'] == 'higher-is-better')
        solved = utc(entry['solved_at'])
        same = [r for r in records if Fraction(r['score']) == value]
        if entry['action'] in ('link', 'upgrade'):
            require(entry.get('same_proof'), f'{entry["action"]} for entry {entry["value"]} has no same-proof evidence')
            require(any(r['id'] == entry['record_id'] for r in same), f'board row {entry["record_id"]} with value {entry["value"]} is missing')
            plan['links'][entry['record_id']] = theorem['url']
            # An upgrade makes that row Lean Verified (the row has the same value, source and statement).
            if entry['action'] == 'upgrade':
                plan.setdefault('upgrades', []).append(entry)
        else:
            require(entry['action'] == 'row', f'unknown action {entry["action"]!r}')
            other = sorted(r['id'] for r in same if r['id'] not in entry.get('same_value_rows', []))
            require(not other, f'entry {entry["value"]} now has the same value as board row {", ".join(other)}; review it as a link or list it in same_value_rows')
            earlier = [score for at, score in known if at <= solved]
            earlier_lv = [score for at, score in known_lv if at <= solved]
            require(beats_all(value, earlier, better) or beats_all(value, earlier_lv, better),
                    f'entry {entry["value"]} was not the best result at its solved time, and not the best Lean Verified result either')
            plan['rows'].append(entry)
        if entry['action'] in ('row', 'upgrade'):
            known_lv.append((solved, value))
        known.append((solved, value))
    return plan


# A number read from the display of a hand claim or the baseline ("\approx2.000252", "\ge 2.032083") is that
# claim's bound only to its shown digits, so a new entry must beat it by more than OTHER_EPSILON. The value of a
# reviewed prove2.me entry is the exact number its goal states, so a new entry beats it by any strict gain
# (Lead, 2026-12-19: 2.144005376634 over 2.144 is a record; the margin only keeps the shown numbers honest).
OTHER_EPSILON = Fraction(1, 100000)
# Two numbers that the Other bounds page ranks as one bound (same() in src/lib/other-rank.ts).
SAME_BOUND = Fraction(1, 10 ** 9)


def claim_number(claim):
    """The number of an Other bounds claim: the first decimal in its display, else an exact fraction."""
    match = re.search(r'\d+\.\d+', claim.get('display', ''))
    if match:
        return Fraction(match[0])
    match = re.fullmatch(r'\s*(\d+)/(\d+)\s*', claim.get('value', ''))
    return Fraction(int(match[1]), int(match[2])) if match else None


def decimals(text):
    """The decimal places of the first decimal in a text, or None when it has none."""
    match = re.search(r'\d+\.(\d+)', text)
    return len(match[1]) if match else None


def other_known(root, board):
    """(time, number, margin) of the baseline and the claims already on the Other bounds row, and (handle, number) of
    each claim. The margin is OTHER_EPSILON: each number is read from a display."""
    data = json.loads((root / board['existing_claims_file']).read_text())
    family = next(f for f in data['families'] if f['slug'] == board['family'])
    known, known_lv = [], []
    claims = [(c['handle'], claim_number(c)) for c in family['claims'] if claim_number(c) is not None]
    baseline = dict(family['baseline'], display=family['baseline'].get('display', family['baseline']['value']))
    for claim in [baseline, *family['claims']]:
        number = claim_number(claim)
        if number is not None:
            # The baseline counts at any date. The Lean Verified claims are what a new Lean Verified result must beat.
            at = datetime.min.replace(tzinfo=timezone.utc) if claim is baseline else utc(claim['date'])
            known.append((at, number, OTHER_EPSILON))
            if claim is baseline or claim.get('evidence') == 'lean-verified':
                known_lv.append((at, number, OTHER_EPSILON))
    return family, known, known_lv, claims


def shown_number(entry, higher):
    """The number the page shows for an entry. The page shows a bound, so a long value may be shown rounded
    toward the weaker bound (cut off when higher is better, rounded up when lower is better), never the other way."""
    shown = entry.get('display_value', entry['value'])
    ok = re.fullmatch(r'\d+\.\d+', shown)
    if ok and higher:
        ok = entry['value'].startswith(shown)
    elif ok:
        value, number = Fraction(entry['value']), Fraction(shown)
        ok = value <= number < value + Fraction(1, 10 ** decimals(shown))
    require(ok, f'entry {entry["value"]}: display_value {shown!r} is not the value ' + ('cut off' if higher else 'rounded up'))
    return shown


def other_higher(board, family):
    """True when higher is better on the row. The campaign must agree with the row."""
    direction = family.get('direction')
    require(direction in ('higher', 'lower'), f'row {board["family"]} has no direction')
    require(board['campaign']['value_direction'] == direction, f'campaign direction {board["campaign"]["value_direction"]!r} is not the row direction {direction!r}')
    return direction == 'higher'


def check_other(slug, board, root, files, get, today):
    """Return the import plan for an Other bounds row, or raise Hold."""
    verify_campaign(board, files, get, today)
    family, known, known_lv, claims = other_known(root, board)
    higher = other_higher(board, family)
    beats = (lambda a, b: a > b[0] + b[1]) if higher else (lambda a, b: a < b[0] - b[1])
    plan = dict(links={}, rows=[], claims=[], higher=higher)
    for entry in sorted(board['entries'], key=lambda e: utc(e['solved_at'])):
        value = Fraction(entry['value'])
        if entry['action'] == 'wait':
            continue
        if entry['action'] == 'skip':
            if not entry.get('unsound'):
                known.append((utc(entry['solved_at']), value, 0))
            continue
        require(entry['action'] == 'row', f'unknown action {entry["action"]!r}')
        verify_entry(entry, board, files, higher)
        solved = utc(entry['solved_at'])
        earlier = [(number, margin) for at, number, margin in known if at <= solved]
        earlier_lv = [(number, margin) for at, number, margin in known_lv if at <= solved]
        # The page ranks by the number it shows, so the shown (rounded) number must win the same way as the value.
        shown = Fraction(shown_number(entry, higher))
        # A claim that the page ranks as the same bound (other-rank.ts: the numbers agree to 1e-9 of their size) holds the
        # board: the reviewer lists it in same_value_claims when the new row credits its authors first.
        same = sorted(handle for handle, number in claims if abs(shown - number) <= SAME_BOUND * max(abs(shown), abs(number))
                      and handle not in entry.get('same_value_claims', []))
        require(not same, f'entry {entry["value"]} has the same value as claim {", ".join(same)}; review it and list it in same_value_claims')
        for label, number in (('value', value), ('shown number', shown)):
            require(all(beats(number, other) for other in earlier) or all(beats(number, other) for other in earlier_lv),
                    f'entry {entry["value"]} was not the best result at its solved time, and not the best Lean Verified result either'
                    + ('' if label == 'value' else ' (as shown on the page)'))
        plan['claims'].append(entry)
        known_lv.append((solved, value, 0))
        known.append((solved, value, 0))
    return plan


def claim_for(slug, board, entry, trust, higher=True):
    """An Other bounds claim (the shape of src/lib/other-bounds.json) for one reviewed entry, and its receipt."""
    theorem, solution = entry['theorem'], entry['solution']
    # The site writes these texts as HTML after its math step (set:html with inlineMath), which
    # escapes only math. Plain text with <, > or & would be HTML, so the board holds instead.
    for label, text in [('note', entry.get('note', '')), ('theorem name', theorem['name']), *[('author name', a['name']) for a in entry['authors']]]:
        require(not re.search(r'[<>&]', text), f'entry {entry["value"]}: the {label} has a character (< > &) that the page cannot show as text')
    # A port of another author's proof (Nil, 2026-11-09): the authors are the source proof's authors alone, and the
    # porters show only on the "Ported by" line (defined on the About page, #ported), never as authors.
    ported = entry.get('ported_by')
    require(ported is None or (isinstance(ported, str) and re.fullmatch(r'Ported by [^<>&\r\n]{1,100}', ported)),
            f'entry {entry["value"]}: ported_by must be one line "Ported by ..." without < > &')
    mission_url = 'https://prove2.me/missions/' + entry['mission_id']
    key = 'prove2me-' + board['family'] + '-' + entry['value'].replace('.', '-')
    shown = shown_number(entry, higher)
    receipt = dict(schema_version=1, source='prove2.me', reviewed_at=trust['reviewed_at'], reviewed_by=trust['reviewed_by'],
                   campaign=board['campaign'], mission_id=entry['mission_id'], mission_url=mission_url,
                   attested_value=entry['value'], solved_at=entry['solved_at'], statement_form=board['statement_form'],
                   formalpedia=trust['formalpedia'], theorem=theorem, solution=solution,
                   definitions={p: board['definitions'][p] for p in theorem['definitions']}, lean_verified=LEAN_VERIFIED)
    raw = json_bytes(receipt)
    path = 'sources/' + key + '.json'
    names = [author_entry(a['name'], a.get('url')) for a in entry['authors']]
    claim = dict(author=names[0]['name'], handle='prove2me-' + entry['value'].replace('.', '-'), value=entry['value'],
                 display=('\\ge ' if higher else '\\le ') + shown, date=zulu(entry['solved_at']), dateSource=theorem['url'], dateKind='first-stated',
                 url=theorem['url'], lean=True,
                 leanNote='Yes: proved on prove2.me, which checks each Lean proof on its server. We reviewed that its Lean statement is this statement.',
                 evidence='lean-verified' if LEAN_VERIFIED else 'claimed', note=entry['note'], authors=names,
                 proofScope='The Lean theorem ' + theorem['name'] + ' on prove2.me states this ' + board.get('quantity_word', 'exponent') + ('. Its accepted proof is a port of the proof by ' if ported else '. Its accepted proof is by ') + ', '.join(n['name'] for n in names) + '.',
                 bound=board['bound_template'].replace('{value}', shown), prove2me=True, receiptSha256=sha(raw),
                 **({'refiledBy': ported} if ported else {}))
    return claim, {path: raw}


def row_for(slug, doc, board, entry, trust, previous):
    value = Fraction(entry['value'])
    theorem, solution = entry['theorem'], entry['solution']
    key = 'prove2me-' + slug + '-' + entry['value'].replace('.', '-')
    mission_url = 'https://prove2.me/missions/' + entry['mission_id']
    receipt = dict(schema_version=1, source='prove2.me', reviewed_at=trust['reviewed_at'], reviewed_by=trust['reviewed_by'],
                   campaign=board['campaign'], mission_id=entry['mission_id'], mission_url=mission_url,
                   attested_value=entry['value'], solved_at=entry['solved_at'], statement_form=board['statement_form'],
                   formalpedia=trust['formalpedia'], theorem=theorem, solution=solution,
                   definitions={p: board['definitions'][p] for p in theorem['definitions']}, lean_verified=LEAN_VERIFIED)
    raw = json_bytes(receipt)
    path = 'sources/' + key + '.json'
    tier = 'verified' if LEAN_VERIFIED else 'claimed'
    names = ', '.join(a['name'] for a in entry['authors'])
    old = previous.get(key, {}).get('record', {})
    record = dict(id=key, kind='improvement', score=str(value), score_relation='attained', tier=tier,
                  submitted_at=zulu(entry['solved_at']), spec_version=doc['model']['version'],
                  title=f'{names} prove2.me {slug} result', authors=[author_entry(a['name'], a.get('url')) for a in entry['authors']], predecessors=[],
                  submission_url=theorem['url'], artifact=dict(path=path, sha256=sha(raw)),
                  evidence=dict(paper_url=mission_url, theorem=theorem['name'], certificate_path=None), dependencies=[],
                  upstream_status='not-applicable', upstream_status_at=zulu(entry['solved_at']),
                  site_observed_at=old.get('site_observed_at') or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                  source=dict(kind='paper', url=theorem['url']))
    if LEAN_VERIFIED:
        record['rerun_status'] = dict(state='passed', checked_at=zulu(entry['solved_at']), receipt_path=path)
    meta = dict(checked_at=trust['reviewed_at'], eligible_for_record=True,
                proof_status='Proved on prove2.me, which checks each proof with Lean on its server. We reviewed that its statement is our problem statement.',
                upstream_tier='verified', site_tier=tier, comparison_key=doc['problem_id'] + '/v' + doc['model']['version'],
                source_url=theorem['url'], publication_date=zulu(entry['solved_at']), publication_date_precision='date-time',
                publication_date_role='prove2.me goal proved', publication_source_url=mission_url, prove2me=True)
    return record, meta, {path: raw}


def upgrade_for(slug, board, entry, trust):
    """The receipt for an upgrade of an existing row to Lean Verified, by its prove2.me theorem."""
    theorem = entry['theorem']
    receipt = dict(schema_version=1, source='prove2.me', reviewed_at=trust['reviewed_at'], reviewed_by=trust['reviewed_by'],
                   campaign=board['campaign'], mission_id=entry['mission_id'], mission_url='https://prove2.me/missions/' + entry['mission_id'],
                   attested_value=entry['value'], solved_at=entry['solved_at'], statement_form=board['statement_form'], same_proof=entry['same_proof'],
                   formalpedia=trust['formalpedia'], theorem=theorem, solution=entry['solution'], record_id=entry['record_id'],
                   definitions={p: board['definitions'][p] for p in theorem['definitions']}, lean_verified=LEAN_VERIFIED)
    raw = json_bytes(receipt)
    return dict(record_id=entry['record_id'], path='sources/prove2me-' + slug + '-' + entry['record_id'] + '.json', raw=raw,
                theorem=theorem['name'], url=theorem['url'], checked_at=zulu(entry['solved_at']))


UPGRADE_NOTE = 'Proved on prove2.me, which checks each proof with Lean on its server; we reviewed that its Lean statement is this row\'s statement (same value, same source).'
# The platypii note (data/platypii_lean.py) says 'we have not rerun it' about another Lean proof. It goes
# after the prove2.me sentence and starts with 'Separately, a Lean proof', so the two do not contradict.
PLATYPII_START = re.compile(r'(?:Separately, a|A) Lean proof of ')


def with_upgrade_note(text):
    # A row upgraded before this order (17:17Z run, 2026-10-19) has the sentence at the end: move it.
    text = text.replace(' ' + UPGRADE_NOTE, '').replace(UPGRADE_NOTE, '')
    match = PLATYPII_START.search(text)
    if not match:
        return text.rstrip() + ' ' + UPGRADE_NOTE
    return text[:match.start()] + UPGRADE_NOTE + ' Separately, a Lean proof of ' + text[match.end():]


def apply_upgrades(doc, upgrades):
    """Make each upgraded row Lean Verified. The row stays where it is. A later hold leaves it as it is;
    removing an upgrade from the trust file does not undo it (a person edits the row)."""
    if not LEAN_VERIFIED or not upgrades:
        return doc
    doc = copy.deepcopy(doc)
    for up in upgrades:
        row = next(r for r in doc['records'] if r['id'] == up['record_id'])
        meta = doc['record_metadata'][row['id']]
        row['tier'] = 'verified'
        # The proof on prove2.me is complete, so the assumptions of the source (a verified row has none) are discharged.
        row['dependencies'] = []
        row['evidence']['theorem'] = up['theorem']
        row['rerun_status'] = dict(state='passed', checked_at=up['checked_at'], receipt_path=up['path'])
        meta.update(site_tier='verified', receipt_url=up['url'], prove2me_upgrade=True)
        meta['proof_status'] = with_upgrade_note(meta.get('proof_status', ''))
    return doc


def apply_rows(doc, rows):
    """Put the imported rows in the document. A row keeps its place, so an unchanged
    import leaves the file byte for byte the same."""
    doc = copy.deepcopy(doc)
    wanted = {record['id']: (record, meta) for record, meta in rows}
    kept = []
    for record in doc['records']:
        meta = doc['record_metadata'][record['id']]
        if meta.get('prove2me'):
            if record['id'] in wanted:
                kept.append(wanted[record['id']][0])
                doc['record_metadata'][record['id']] = wanted[record['id']][1]
            else:
                del doc['record_metadata'][record['id']]
            continue
        kept.append(record)
    present = {r['id'] for r in kept}
    for key, (record, meta) in wanted.items():
        if key not in present:
            kept.append(record)
            doc['record_metadata'][key] = meta
    doc['records'] = kept
    return doc


def set_aside(prior, error, now):
    """The status, reason and since of a board that this pass did not import."""
    reason = safe_text(error if isinstance(error, Hold) else f'unexpected error ({type(error).__name__}: {error})')
    if not isinstance(error, Unread):
        same = prior.get('status') == 'held' and prior.get('reason') == reason
        return dict(status='held', reason=reason, since=prior['since'] if same else now)
    if prior.get('status') == 'held':
        # No new knowledge: the difference (or the long read error) that holds the board stays as it was.
        print('prove2.me import: a held board could not be read in this pass: ' + reason, file=sys.stderr)
        return {key: prior[key] for key in ('status', 'reason', 'since')}
    since = prior['since'] if prior.get('status') == 'unread' else now
    if utc(now) - utc(since) <= timedelta(hours=UNREAD_HOURS):
        return dict(status='unread', reason=reason, since=since)
    return dict(status='held', reason=safe_text(f'not readable for more than {UNREAD_HOURS} h: {reason}'), since=since)


def run(root, get=fetch, now=None, export=None, deadline=None):
    """Return (changed files, state, held boards)."""
    now = now or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    trust = json.loads((root / 'prove2me-trust.json').read_text())
    state_path = root / 'prove2me.json'
    previous = json.loads(state_path.read_text()) if state_path.exists() else {'boards': {}}
    files = Files((export or Export)(trust['formalpedia']['repo'], trust['formalpedia']['ref'], deadline), listed_paths(trust))
    state = dict(schema_version=1, lean_verified=LEAN_VERIFIED, boards={})
    out, held = {}, {}
    registry = json.loads((root / 'registry.json').read_text())
    # A slug with a second model (apsp/randomized-word-ram) keeps its first entry: prove2.me rows go to the default model.
    data_files = {}
    for p in registry['problems']:
        data_files.setdefault(p['slug'], p['data_file'])
    for slug, board in trust['boards'].items():
        prior = previous['boards'].get(slug, {})
        if board.get('kind') == 'other':
            try:
                plan = check_other(slug, board, root, files, get, now[:10])
                claims, sources = [], {}
                for entry in plan['claims']:
                    claim, receipt = claim_for(slug, board, entry, trust, plan['higher'])
                    claims.append(claim)
                    sources.update(receipt)
                state['boards'][slug] = dict(status='ok', kind='other', family=board['family'], links={}, rows=[], claims=claims)
                out.update(sources)
            except Exception as error:
                aside = set_aside(prior, error, now)
                state['boards'][slug] = dict(aside, kind='other', family=board['family'], links={}, rows=[], claims=prior.get('claims', []))
                if aside['status'] == 'held':
                    held[slug] = aside['reason']
            continue
        doc = json.loads((root / data_files[slug]).read_text())
        prior_rows = {row['record']['id']: row for row in prior.get('rows', [])}
        upgrades = []
        try:
            plan = check_board(slug, board, doc, files, get, now[:10])
            rows, board_sources = [], {}
            for entry in plan['upgrades']:
                up = upgrade_for(slug, board, entry, trust)
                upgrades.append(up)
                board_sources[up['path']] = up['raw']
            for entry in plan['rows']:
                record, meta, sources = row_for(slug, doc, board, entry, trust, prior_rows)
                rows.append((record, meta))
                board_sources.update(sources)
            entry_state = dict(status='ok', links=plan['links'], rows=[dict(record=r, meta=m) for r, m in rows])
            # Receipts join the output only for a board that passed.
            out.update(board_sources)
        except Exception as error:
            # One board's failure, even a crash, holds only that board.
            aside = set_aside(prior, error, now)
            if aside['status'] == 'held':
                held[slug] = aside['reason']
            rows = [(row['record'], row['meta']) for row in prior.get('rows', [])]
            entry_state = dict(aside, links=prior.get('links', {}), rows=prior.get('rows', []))
        state['boards'][slug] = entry_state
        updated = apply_upgrades(apply_rows(doc, rows), upgrades if state['boards'][slug]['status'] == 'ok' else [])
        if updated != doc:
            updated['updated_at'] = now
            updated['checked_at'] = now[:10]
            out[data_files[slug]] = json_bytes(updated)
    if any(name in out for name in data_files.values()):
        registry['updated_at'] = now
        registry['checked_at'] = now[:10]
        out['registry.json'] = json_bytes(registry)
    out['prove2me.json'] = json_bytes(state)
    changed = {p: raw for p, raw in out.items() if not (root / p).exists() or (root / p).read_bytes() != raw}
    return changed, state, held


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check-only', action='store_true', help='validate the staged result and write nothing')
    args = parser.parse_args()
    from direct_refresh import transaction
    try:
        deadline = time.monotonic() + READ_SECONDS
        changed, state, held = run(ROOT, functools.partial(fetch, deadline=deadline), deadline=deadline)
        transaction(ROOT, changed, args.check_only)
    except Exception as error:
        # Print no traceback: its text can quote fetched data.
        print('prove2.me import failed: ' + safe_text(f'{type(error).__name__}: {error}', 500), file=sys.stderr)
        sys.exit(1)
    lines = []
    for slug, board in state['boards'].items():
        lines.append(f'{safe_text(slug, 40)}: {board["status"]}, {len(board["links"])} links, {len(board["rows"])} rows, {len(board.get("claims", []))} claims'
                     + (f'; {board["status"]} since {board["since"]}: {safe_text(board["reason"])}' if board['status'] != 'ok' else ''))
    lines.append(f'{len(changed)} changed files; lean_verified={LEAN_VERIFIED}; check_only={args.check_only}')
    # Every line starts with this prefix, so no line can start with '::'.
    print('\n'.join('prove2.me import: ' + line for line in lines))
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a') as handle:
            handle.write('### prove2.me import\n\n' + '\n'.join('- ' + line for line in lines) + '\n')
    if held:
        # A hold is state in data/prove2me.json, not a failed run: exit 0. The dead-man
        # check (prove2me-import) alerts the lead from that file on main.
        print('prove2.me import: held for ' + ', '.join(safe_text(slug, 40) for slug in held) + '. Review data/prove2me-trust.json.', file=sys.stderr)


if __name__ == '__main__':
    main()
