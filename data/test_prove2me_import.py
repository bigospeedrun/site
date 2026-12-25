import contextlib
import copy
import email
import hashlib
import http.client
import io
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import urllib.response
from pathlib import Path
from unittest import mock

import prove2me_import as p2m

ROOT = Path(__file__).resolve().parent
ENV = 'envs/0df444a/'
DEF = ENV + 'Definitions/Def_Spec.lean'
DEF_BODY = b'namespace EndStatement\ndef APSP := 0\nend EndStatement\n'


def page(entries, rules):
    payload = '7:' + json.dumps({'entries': entries, 'rules': rules}, separators=(',', ':'))[1:-1]
    return ('<html><script>self.__next_f.push(' + json.dumps([1, payload]) + ')</script></html>').encode()


def statement(name, value):
    return ('import Definitions.Def_Spec\n\ntheorem ' + name + ' :\n    EndStatement.APSP.SolvedInTime ' + value + ' := by sorry\n').encode()


def formalpedia(header, body):
    return b''.join(b'-- ' + line.encode() + b'\n' for line in header) + b'\n' + body


class Fixture:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.rules = dict(id='c1', slug='apsp-exponent', name='APSP', status='active', value_type='real', bound_type='upper', value_direction='lower')
        self.live = []
        self.reads = []
        self.files = {}
        self.export_at = '2026-10-17T00:00:00+00:00'
        entries = []
        # A link to an existing row, then a new best result, then a result that is not the best.
        for mission, value, solved, action in [('m1', '2.99942', '2026-10-06T10:00:00+00:00', 'link'),
                                               ('m2', '2.9983', '2026-10-06T17:00:00+00:00', 'row')]:
            name = 'Goal' + mission
            st = ENV + 'Theorems/Thm_' + name + '.lean'
            so = ENV + 'Solutions/Sol_' + name + '.lean'
            url = 'https://prove2.me/theorems/t-' + mission
            sbody = statement(name, value)
            solbody = b'theorem solution : True := trivial\n'
            self.files[st] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : ' + url], sbody)
            self.files[so] = formalpedia(['Prove2me | solution 1', 'status  : ACCEPTED   (prove)'], solbody)
            entry = dict(mission_id=mission, value=value, solved_at=solved, action=action,
                         theorem=dict(name=name, url=url, statement_path=st, statement_sha256=hashlib.sha256(sbody).hexdigest(), definitions=[DEF]),
                         solution=dict(path=so, sha256=hashlib.sha256(solbody).hexdigest(), author='@a'))
            if action == 'link':
                entry['record_id'] = 'anthropic-2026'
                entry['same_proof'] = 'The statement header names the row source.'
            else:
                entry['authors'] = [dict(name='wurtle', url='https://prove2.me/users/u1')]
            entries.append(entry)
            self.live.append(dict(id='e' + mission, mission_id=mission, attested_value=value, proved=True, solved_at=solved, recorded_at=solved))
        self.files[DEF] = formalpedia(['Prove2me | d', 'status  : Definition'], DEF_BODY)
        self.trust = dict(schema_version=1, reviewed_at='2026-10-17', reviewed_by='test', review_rule='test',
                          formalpedia=dict(repo='prove2me/formalpedia', ref='main', env='0df444a'),
                          boards=dict(apsp=dict(campaign={k: self.rules[k] for k in p2m.RULE_KEYS}, statement_form='test',
                                                definitions={DEF: hashlib.sha256(DEF_BODY).hexdigest()}, entries=entries)))
        doc = dict(schema_version=1, problem_id='apsp/word-ram', model=dict(id='word-ram', version='1'),
                   score=dict(direction='lower-is-better'), checked_at='2026-10-16', updated_at='2026-10-16T00:00:00Z',
                   records=[dict(id='classical-baseline', kind='baseline', score='3', submitted_at=None, site_observed_at='2026-10-08T00:00:00Z'),
                            dict(id='anthropic-2026', kind='improvement', score='149971/50000', submitted_at='2026-10-05T17:44:29Z', site_observed_at='2026-10-08T00:00:00Z')],
                   record_metadata={'classical-baseline': {}, 'anthropic-2026': {}})
        self.write('apsp.json', doc)
        self.write('registry.json', dict(updated_at='2026-10-16T00:00:00Z', checked_at='2026-10-16', problems=[dict(slug='apsp', data_file='apsp.json')]))
        self.save_trust()

    def write(self, name, value):
        (self.root / name).write_text(json.dumps(value, indent=2) + '\n')

    def save_trust(self):
        self.write('prove2me-trust.json', self.trust)

    def add_second_board(self):
        """A 3sum board with one new best result, on its own campaign page."""
        self.rules3 = dict(self.rules, id='c3', slug='3sum-exponent')
        name, value, solved = 'Goal3', '1.9991', '2026-10-06T18:00:00+00:00'
        st, so = ENV + 'Theorems/Thm_' + name + '.lean', ENV + 'Solutions/Sol_' + name + '.lean'
        url = 'https://prove2.me/theorems/t-3'
        sbody, solbody = statement(name, value), b'theorem solution : True := trivial\n'
        self.files[st] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : ' + url], sbody)
        self.files[so] = formalpedia(['Prove2me | solution 1', 'status  : ACCEPTED   (prove)'], solbody)
        self.live3 = [dict(mission_id='m3', attested_value=value, proved=True, solved_at=solved)]
        self.trust['boards']['3sum'] = dict(campaign={k: self.rules3[k] for k in p2m.RULE_KEYS}, statement_form='test',
            definitions={DEF: hashlib.sha256(DEF_BODY).hexdigest()},
            entries=[dict(mission_id='m3', value=value, solved_at=solved, action='row', authors=[dict(name='marwahaha', url='https://prove2.me/users/u2')],
                          theorem=dict(name=name, url=url, statement_path=st, statement_sha256=hashlib.sha256(sbody).hexdigest(), definitions=[DEF]),
                          solution=dict(path=so, sha256=hashlib.sha256(solbody).hexdigest(), author='@b'))])
        doc = self.doc()
        doc['problem_id'] = '3sum/word-ram'
        doc['records'][1]['score'] = '2499/1250'
        self.write('3sum.json', doc)
        registry = json.loads((self.root / 'registry.json').read_text())
        registry['problems'].append(dict(slug='3sum', data_file='3sum.json'))
        self.write('registry.json', registry)
        self.save_trust()

    def get(self, url, deadline=None):
        if url == p2m.CAMPAIGN_URL + 'apsp-exponent':
            return page(self.live, self.rules)
        if url == p2m.CAMPAIGN_URL + '3sum-exponent':
            return page(self.live3, self.rules3)
        raise p2m.Hold('cannot read ' + url)

    def export(self, repo, ref, deadline=None):
        assert (repo, ref) == ('prove2me/formalpedia', 'main')
        def read(paths):
            self.reads.append(paths)
            manifest = json.dumps(dict(generated_at=self.export_at)).encode()
            return {path: self.files.get(path, manifest if path == 'MANIFEST.json' else None) for path in paths}
        return read

    def run(self, now='2026-10-17T01:00:00Z'):
        changed, state, held = p2m.run(self.root, self.get, now=now, export=self.export)
        for path, raw in changed.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        return changed, state, held

    def doc(self, name='apsp.json'):
        return json.loads((self.root / name).read_text())


class Prove2meImportTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()
        self.addCleanup(self.f.temp.cleanup)

    @mock.patch.object(p2m, 'LEAN_VERIFIED', False)
    def test_reviewed_entries_give_links_and_best_rows_and_rerun_is_unchanged(self):
        changed, state, held = self.f.run()
        self.assertEqual(held, {})
        board = state['boards']['apsp']
        self.assertEqual(board['status'], 'ok')
        self.assertEqual(board['links'], {'anthropic-2026': 'https://prove2.me/theorems/t-m1'})
        rows = [r for r in self.f.doc()['records'] if r['id'].startswith('prove2me-')]
        self.assertEqual([r['id'] for r in rows], ['prove2me-apsp-2-9983'])
        row = rows[0]
        meta = self.f.doc()['record_metadata'][row['id']]
        self.assertEqual((row['score'], row['tier'], row['submitted_at']), ('29983/10000', 'claimed', '2026-10-06T17:00:00Z'))
        # The reviewed entry carries the prove2.me user page, but an author links only a GitHub profile or an ORCID record
        # (Lead, 2026-11-08, site#17): the row has the name alone.
        self.assertEqual(row['authors'], [dict(name='wurtle')])
        self.assertTrue(meta['prove2me'])
        self.assertEqual(meta['site_tier'], 'claimed')
        self.assertNotIn('rerun_status', row)
        self.assertEqual(hashlib.sha256((self.f.root / row['artifact']['path']).read_bytes()).hexdigest(), row['artifact']['sha256'])
        again, _, held = self.f.run()
        self.assertEqual((again, held), ({}, {}))

    def test_the_switch_gives_lean_verified_rows_with_a_receipt(self):
        with mock.patch.object(p2m, 'LEAN_VERIFIED', True):
            self.f.run()
        row = next(r for r in self.f.doc()['records'] if r['id'] == 'prove2me-apsp-2-9983')
        self.assertEqual(row['tier'], 'verified')
        self.assertEqual(row['rerun_status'], dict(state='passed', checked_at='2026-10-06T17:00:00Z', receipt_path=row['artifact']['path']))
        receipt = json.loads((self.f.root / row['artifact']['path']).read_text())
        self.assertTrue(receipt['lean_verified'])

    def make_upgrade(self):
        doc = self.f.doc()
        row = doc['records'][1]
        row.update(tier='claimed', evidence=dict(paper_url='https://example.org/p', theorem=None, certificate_path=None),
                   dependencies=[dict(id='framework', statement='The source framework holds.', source_url='https://example.org/p', status='unverified')])
        doc['record_metadata']['anthropic-2026'] = dict(proof_status='Source claim.', site_tier='claimed')
        self.f.write('apsp.json', doc)
        self.f.trust['boards']['apsp']['entries'][0]['action'] = 'upgrade'
        self.f.save_trust()

    @mock.patch.object(p2m, 'LEAN_VERIFIED', True)
    def test_an_upgrade_makes_the_row_lean_verified_with_a_receipt_and_is_stable(self):
        self.make_upgrade()
        changed, state, held = self.f.run()
        self.assertEqual(held, {})
        row = self.f.doc()['records'][1]
        meta = self.f.doc()['record_metadata']['anthropic-2026']
        self.assertEqual((row['tier'], row['evidence']['theorem'], row['rerun_status']['state']), ('verified', 'Goalm1', 'passed'))
        self.assertEqual(row['dependencies'], [], 'a verified row has no open assumption')
        self.assertEqual(row['rerun_status']['receipt_path'], 'sources/prove2me-apsp-anthropic-2026.json')
        self.assertTrue((self.f.root / row['rerun_status']['receipt_path']).exists())
        self.assertEqual((meta['site_tier'], meta['receipt_url'], meta['prove2me_upgrade']), ('verified', 'https://prove2.me/theorems/t-m1', True))
        self.assertTrue(meta['proof_status'].startswith('Source claim. Proved on prove2.me'))
        self.assertEqual(state['boards']['apsp']['links'], {'anthropic-2026': 'https://prove2.me/theorems/t-m1'})
        self.assertEqual(self.f.run()[0], {}, 'a second run changes nothing')

    def test_the_prove2me_sentence_goes_before_the_platypii_note_which_starts_with_separately(self):
        old = 'Source claim; not independently rerun by bigOspeedrun. A Lean proof of a stronger saving, kappa = 1/2^31 (about 4.66e-10), by K (platypii), exists on M; it is not our exact multitape statement and we have not rerun it.'
        new = p2m.with_upgrade_note(old)
        self.assertEqual(new, 'Source claim; not independently rerun by bigOspeedrun. ' + p2m.UPGRADE_NOTE + ' Separately, a Lean proof of a stronger saving, kappa = 1/2^31 (about 4.66e-10), by K (platypii), exists on M; it is not our exact multitape statement and we have not rerun it.')
        self.assertEqual(p2m.with_upgrade_note(new), new, 'a second pass changes nothing')
        # The 17:17Z run of 2026-10-19 put the sentence after the platypii note: the next run moves it.
        self.assertEqual(p2m.with_upgrade_note(old + ' ' + p2m.UPGRADE_NOTE), new)
        self.assertEqual(p2m.with_upgrade_note('Source claim.'), 'Source claim. ' + p2m.UPGRADE_NOTE)

    @mock.patch.object(p2m, 'LEAN_VERIFIED', False)
    def test_an_upgrade_with_the_switch_off_only_links(self):
        self.make_upgrade()
        self.f.run()
        self.assertEqual(self.f.doc()['records'][1]['tier'], 'claimed')

    @mock.patch.object(p2m, 'LEAN_VERIFIED', True)
    def test_a_held_board_leaves_an_upgraded_row_as_it_is(self):
        self.make_upgrade()
        self.f.run()
        before = self.f.doc()['records'][1]
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-08T00:00:00+00:00'))
        self.assertIn('apsp', self.f.run()[2])
        self.assertEqual(self.f.doc()['records'][1], before)

    def held_after(self, change):
        self.f.run()
        before = self.f.doc()
        change()
        changed, state, held = self.f.run()
        self.assertIn('apsp', held)
        board = state['boards']['apsp']
        self.assertEqual(board['status'], 'held')
        self.assertEqual(board['links'], {'anthropic-2026': 'https://prove2.me/theorems/t-m1'})
        self.assertEqual(self.f.doc()['records'], before['records'], 'a held board keeps its last import')
        return board['reason']

    def test_an_unreviewed_proved_entry_holds_the_board(self):
        reason = self.held_after(lambda: self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-08T00:00:00+00:00')))
        self.assertIn('unreviewed proved entry 2.99', reason)

    def test_an_unreviewed_proved_entry_newer_than_the_export_waits_three_days_and_then_holds(self):
        self.f.run()
        before = self.f.doc()
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-17T05:00:00+00:00', recorded_at='2026-10-17T05:00:00+00:00'))
        _, state, held = self.f.run()
        self.assertEqual((held, state['boards']['apsp']['status']), ({}, 'ok'))
        self.assertEqual(self.f.doc()['records'], before['records'])
        for now, expect_hold in [('2026-10-20T23:59:00Z', False), ('2026-10-21T00:00:00Z', True)]:
            _, _, held = p2m.run(self.f.root, self.f.get, now=now, export=self.f.export)
            self.assertEqual('apsp' in held, expect_hold, now)
        self.assertIn('3 days after it was proved', held['apsp'])

    def test_the_wait_counts_from_the_later_of_the_solved_and_recorded_times(self):
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-16T05:00:00+00:00', recorded_at='2026-10-17T05:00:00+00:00'))
        self.assertEqual(self.f.run()[2], {})
        self.assertIn('apsp', p2m.run(self.f.root, self.f.get, now='2026-10-21T00:00:00Z', export=self.f.export)[2])
        self.assertEqual(p2m.run(self.f.root, self.f.get, now='2026-10-20T00:00:00Z', export=self.f.export)[2], {})
        self.f.live[-1]['recorded_at'] = '2026-10-16T05:00:00+00:00'
        self.assertIn('unreviewed proved entry 2.99', self.f.run()[2]['apsp'])

    def test_an_unreviewed_proved_entry_dated_in_the_future_or_at_the_export_time_holds(self):
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-16T05:00:00+00:00', recorded_at='2099-01-01T00:00:00+00:00'))
        self.assertIn('dated in the future', self.f.run()[2]['apsp'])
        self.f.live[-1]['recorded_at'] = self.f.live[-1]['solved_at'] = self.f.export_at
        self.assertIn('unreviewed proved entry 2.99', self.f.run()[2]['apsp'])

    def test_a_malformed_export_time_holds(self):
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-17T05:00:00+00:00'))
        self.f.files['MANIFEST.json'] = b'{"generated_at": null}'
        self.assertIn('MANIFEST.json has an unknown shape', self.f.run()[2]['apsp'])

    def test_an_unreviewed_proved_entry_older_than_the_export_holds(self):
        self.f.export_at = '2026-10-17T06:00:00+00:00'
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-17T05:00:00+00:00', recorded_at='2026-10-17T05:00:00+00:00'))
        self.assertIn('unreviewed proved entry 2.99', self.f.run()[2]['apsp'])

    def test_an_unreadable_export_manifest_holds_an_unreviewed_proved_entry(self):
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-17T05:00:00+00:00'))
        for broken in (b'not json', b'{}'):
            self.f.files['MANIFEST.json'] = broken
            self.assertIn('MANIFEST.json has an unknown shape', self.f.run()[2]['apsp'])

    def test_an_open_unreviewed_entry_does_not_hold(self):
        self.f.run()
        self.f.live.append(dict(mission_id='m9', attested_value='2.9', proved=False, solved_at=None))
        _, _, held = self.f.run()
        self.assertEqual(held, {})

    def test_an_entry_pattern_replaces_the_board_pattern(self):
        entry = self.f.trust['boards']['apsp']['entries'][1]
        path = entry['theorem']['statement_path']
        body = statement('Goalm2', '2.9983').replace(b'APSP.SolvedInTime 2.9983', b'APSP.SolvedInTime (Real.log 3 / Real.log 2)')
        self.f.files[path] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : https://prove2.me/theorems/t-m2'], body)
        entry['theorem']['statement_sha256'] = hashlib.sha256(body).hexdigest()
        self.f.save_trust()
        self.assertIn('does not state 2.9983', self.f.run()[2]['apsp'])
        entry['statement_pattern'] = r'SolvedInTime \(Real\.log 3 / Real\.log 2\)'
        self.f.save_trust()
        # A pattern without {value} needs the number the goal has.
        self.assertIn('no statement_value', self.f.run()[2]['apsp'])
        for number in ('2.99', '3/2', 'x'):
            entry['statement_value'] = number
            self.f.save_trust()
            self.assertIn('does not match the value', self.f.run()[2]['apsp'], number)
        # An exact fraction equal to the value is fine. A decimal that starts with the value is a goal that proves a
        # weaker bound on a lower-is-better board (APSP), so it holds there.
        entry['statement_value'] = '2.99830000001'
        self.f.save_trust()
        self.assertIn('does not match the value', self.f.run()[2]['apsp'])
        entry['statement_value'] = '29983/10000'
        self.f.save_trust()
        self.assertEqual(self.f.run()[2], {})
        entry['statement_pattern'] = r'SolvedInTime \(Real\.log 5 / Real\.log 2\)'
        self.f.save_trust()
        self.assertIn('does not state 2.9983', self.f.run()[2]['apsp'])

    def test_changed_statement_bytes_hold_the_board(self):
        path = self.f.trust['boards']['apsp']['entries'][1]['theorem']['statement_path']
        reason = self.held_after(lambda: self.f.files.__setitem__(path, self.f.files[path].replace(b'by sorry', b' := by sorry -- x')))
        self.assertIn('statement changed', reason)

    def test_mathlib_modules_are_trusted_imports_but_other_modules_are_not(self):
        entry = self.f.trust['boards']['apsp']['entries'][1]
        path = entry['theorem']['statement_path']
        for line, reason in [(b'import Mathlib.Data.Complex.Basic\n', None), (b'import Mathlibx.Evil\n', 'imports changed'), (b'import Other.Module\n', 'imports changed')]:
            with self.subTest(line=line):
                _, body = p2m.split_header(self.f.files[path])
                header = b''.join(l + b'\n' for l in self.f.files[path].split(b'\n') if l.startswith(b'--'))
                new = body.replace(b'import Definitions.Def_Spec\n', b'import Definitions.Def_Spec\n' + line)
                self.f.files[path] = header + b'\n' + new
                entry['theorem']['statement_sha256'] = hashlib.sha256(new).hexdigest()
                self.f.save_trust()
                held = self.f.run()[2]
                if reason:
                    self.assertIn(reason, held['apsp'])
                else:
                    self.assertEqual(held, {})

    def move_to_buckets(self, import_bucket=b'hex_ab.hex_cd'):
        """The Formalpedia bucket move (snapshot 82697708): every file moves to hex_XX/hex_YY/, and import
        lines name the bucket module. The trust file gets the new paths and keeps its hashes."""
        moved = {}
        for path, raw in list(self.f.files.items()):
            kind, name = path[len(ENV):].split('/')
            target = ENV + kind + '/hex_ab/hex_cd/' + name
            moved[path] = target
            self.f.files[target] = raw.replace(b'import Definitions.Def_Spec', b'import Definitions.' + import_bucket + b'.Def_Spec')
        for path in moved:
            del self.f.files[path]
        board = self.f.trust['boards']['apsp']
        board['definitions'] = {moved[p]: h for p, h in board['definitions'].items()}
        for entry in board['entries']:
            entry['theorem']['statement_path'] = moved[entry['theorem']['statement_path']]
            entry['theorem']['definitions'] = [moved[p] for p in entry['theorem']['definitions']]
            entry['solution']['path'] = moved[entry['solution']['path']]
        self.f.save_trust()

    def test_a_bucket_move_keeps_the_reviewed_hashes_and_the_import(self):
        before = self.f.run()[1]
        self.move_to_buckets()
        changed, state, held = self.f.run()
        self.assertEqual(held, {})
        self.assertEqual(state['boards']['apsp']['links'], before['boards']['apsp']['links'])
        self.assertEqual([r['record']['score'] for r in state['boards']['apsp']['rows']], [r['record']['score'] for r in before['boards']['apsp']['rows']])
        self.assertEqual(p2m.module_name(ENV + 'Definitions/hex_ab/hex_cd/Def_Spec.lean'), 'Definitions.hex_ab.hex_cd.Def_Spec')
        # The same body with flat import lines hashes the same; an old file keeps its raw sha256.
        body = statement('x', '2.9')
        self.assertEqual(p2m.pinned_sha(body.replace(b'Definitions.Def_Spec', b'Definitions.hex_ab.hex_cd.Def_Spec')), p2m.sha(body))
        self.assertEqual(p2m.pinned_sha(body), p2m.sha(body))

    def test_after_a_bucket_move_an_import_of_another_bucket_or_another_change_holds(self):
        self.move_to_buckets(import_bucket=b'hex_00.hex_00')
        self.assertIn('imports changed', self.f.run()[2]['apsp'])
        self.f = Fixture()
        self.addCleanup(self.f.temp.cleanup)
        self.move_to_buckets()
        path = self.f.trust['boards']['apsp']['entries'][1]['theorem']['statement_path']
        reason = self.held_after(lambda: self.f.files.__setitem__(path, self.f.files[path].replace(b'by sorry', b' := by sorry -- x')))
        self.assertIn('statement changed', reason)
        # A bucket is removed only from an import line: the same text elsewhere in a body still changes the hash.
        self.assertNotEqual(p2m.pinned_sha(b'-- import Definitions.hex_ab.hex_cd.Def_Spec\n'), p2m.pinned_sha(b'-- import Definitions.Def_Spec\n'))
        self.assertEqual(p2m.pinned_sha(b'import Mathlib.hex_ab.hex_cd.X\n'), p2m.sha(b'import Mathlib.hex_ab.hex_cd.X\n'))

    def test_a_changed_definition_holds_the_board(self):
        reason = self.held_after(lambda: self.f.files.__setitem__(DEF, self.f.files[DEF] + b'instance : True := trivial\n'))
        self.assertIn('changed', reason)

    def test_header_text_edits_do_not_hold_but_status_changes_do(self):
        path = self.f.trust['boards']['apsp']['entries'][0]['theorem']['statement_path']
        self.f.files[path] = self.f.files[path].replace(b'-- Prove2me | x', b'-- Prove2me | x\n-- title: edited description')
        _, _, held = self.f.run()
        self.assertEqual(held, {})
        reason = self.held_after(lambda: self.f.files.__setitem__(path, self.f.files[path].replace(b'status  : Proved', b'status  : Open')))
        self.assertIn("status is 'Open'", reason)

    def test_new_value_or_lost_proof_or_rules_hold_the_board(self):
        def value():
            self.f.live[1]['attested_value'] = '2.9984'
        self.assertIn('now has value', self.held_after(value))
        self.f.live[1]['attested_value'] = '2.9983'
        self.f.live[0]['proved'] = False
        self.assertIn('no longer proved', self.f.run()[2]['apsp'])
        self.f.live[0]['proved'] = True
        self.f.rules['bound_type'] = 'lower'
        self.assertIn('campaign bound_type', self.f.run()[2]['apsp'])

    def test_a_missing_link_target_or_an_unreachable_page_holds_the_board(self):
        def drop():
            doc = self.f.doc()
            doc['records'] = [r for r in doc['records'] if r['id'] != 'anthropic-2026']
            del doc['record_metadata']['anthropic-2026']
            self.f.write('apsp.json', doc)
        self.f.run()
        drop()
        self.assertIn('board row anthropic-2026', self.f.run()[2]['apsp'])
        with mock.patch.object(self.f, 'get', side_effect=p2m.Hold('cannot read x')):
            self.assertIn('cannot read', p2m.run(self.f.root, self.f.get, export=self.f.export)[2]['apsp'])

    def test_a_row_must_be_the_best_result_at_its_solved_time(self):
        doc = self.f.doc()
        doc['records'].append(dict(id='earlier', kind='improvement', score='2997/1000', submitted_at='2026-10-06T12:00:00Z', site_observed_at='2026-10-06T12:00:00Z'))
        doc['record_metadata']['earlier'] = {}
        self.f.write('apsp.json', doc)
        # A better Claimed row does not block a row that beats the best Lean Verified result.
        self.assertEqual(self.f.run()[2], {})
        doc['records'][-1]['tier'] = 'verified'
        self.f.write('apsp.json', doc)
        _, _, held = self.f.run()
        self.assertIn('not the best result', held['apsp'])
        self.assertIn('not the best Lean Verified result either', held['apsp'])
        # A Lean Verified row counts from the time of its passed rerun, not from its record time.
        doc['records'][-1]['rerun_status'] = dict(state='passed', checked_at='2026-10-06T19:00:00Z', receipt_path='x')
        self.f.write('apsp.json', doc)
        self.assertEqual(self.f.run()[2], {})
        del doc['records'][-1]['rerun_status']
        doc['records'][-1]['submitted_at'] = '2026-10-06T18:00:00Z'
        self.f.write('apsp.json', doc)
        _, _, held = self.f.run()
        self.assertEqual(held, {})

    def test_a_row_that_now_matches_a_board_row_needs_review_as_a_link(self):
        doc = self.f.doc()
        doc['records'].append(dict(id='same', kind='improvement', score='29983/10000', submitted_at='2026-10-07T00:00:00Z', site_observed_at='2026-10-07T00:00:00Z'))
        doc['record_metadata']['same'] = {}
        self.f.write('apsp.json', doc)
        self.assertIn('review it as a link', self.f.run()[2]['apsp'])
        # A reviewed row with another proof of the same value may stay.
        self.f.trust['boards']['apsp']['entries'][1]['same_value_rows'] = ['same']
        self.f.save_trust()
        self.assertEqual(self.f.run()[2], {})

    def test_a_link_without_same_proof_evidence_holds_the_board(self):
        del self.f.trust['boards']['apsp']['entries'][0]['same_proof']
        self.f.save_trust()
        self.assertIn('no same-proof evidence', self.f.run()[2]['apsp'])

    def test_a_new_page_layout_or_file_format_holds_the_board(self):
        self.f.run()
        real = self.f.get
        def layout(url):
            raw = real(url)
            return raw.replace(b'self.__next_f.push', b'window.__data.push') if url.startswith(p2m.CAMPAIGN_URL) else raw
        with mock.patch.object(self.f, 'get', side_effect=layout):
            self.assertIn('campaign page has no entry list', self.f.run()[2]['apsp'])
        def entry_shape(url):
            raw = real(url)
            return raw.replace(b'attested_value', b'value') if url.startswith(p2m.CAMPAIGN_URL) else raw
        with mock.patch.object(self.f, 'get', side_effect=entry_shape):
            self.assertIn('unknown shape', self.f.run()[2]['apsp'])
        self.f.files = {path: raw.replace(b'-- ', b'// ') for path, raw in self.f.files.items()}
        self.assertIn('status is None', self.f.run()[2]['apsp'])

    def test_removed_rows_leave_the_document_and_kept_rows_keep_their_place(self):
        self.f.run()
        doc = self.f.doc()
        doc['records'].append(dict(id='later', kind='improvement', score='2/1', submitted_at='2026-10-09T00:00:00Z', site_observed_at='2026-10-09T00:00:00Z'))
        doc['record_metadata']['later'] = {}
        self.f.write('apsp.json', doc)
        self.assertEqual(self.f.run()[0], {})
        self.f.trust['boards']['apsp']['entries'][1]['action'] = 'skip'
        self.f.save_trust()
        self.f.run()
        self.assertEqual([r['id'] for r in self.f.doc()['records']], ['classical-baseline', 'anthropic-2026', 'later'])

    def test_formalpedia_body_hash_matches_the_index_convention(self):
        header, body = p2m.split_header(b'-- Prove2me | s\n-- status  : ACCEPTED   (prove)\n\nimport A\n\ntheorem solution : True := trivial\n')
        self.assertEqual(header['status'], 'ACCEPTED   (prove)')
        self.assertEqual(body, b'import A\n\ntheorem solution : True := trivial\n')

    def test_one_held_board_does_not_stop_the_other_board(self):
        self.f.add_second_board()
        self.f.live.append(dict(mission_id='m9', attested_value='2.99', proved=True, solved_at='2026-10-08T00:00:00+00:00'))
        changed, state, held = self.f.run()
        self.assertEqual(list(held), ['apsp'])
        self.assertEqual(state['boards']['3sum']['status'], 'ok')
        self.assertIn('3sum.json', changed)
        self.assertEqual([r['id'] for r in self.f.doc('3sum.json')['records'] if r['id'].startswith('prove2me-')], ['prove2me-3sum-1-9991'])
        # The held board writes no rows and no receipts.
        self.assertNotIn('apsp.json', changed)
        self.assertEqual([p for p in changed if p.startswith('sources/')], ['sources/prove2me-3sum-1-9991.json'])

    def test_a_crash_in_one_board_holds_only_that_board(self):
        self.f.add_second_board()
        real = p2m.check_board
        def crash(slug, *args):
            if slug == 'apsp':
                raise RuntimeError('boom\n::error::injected')
            return real(slug, *args)
        with mock.patch.object(p2m, 'check_board', side_effect=crash):
            changed, state, held = self.f.run()
        self.assertEqual(list(held), ['apsp'])
        self.assertIn('unexpected error (RuntimeError', held['apsp'])
        self.assertEqual(state['boards']['3sum']['status'], 'ok')

    def test_a_row_must_beat_an_earlier_imported_row(self):
        entries = self.f.trust['boards']['apsp']['entries']
        later = copy.deepcopy(entries[1])
        later.update(mission_id='m3', value='2.999', solved_at='2026-10-06T20:00:00+00:00')
        later['theorem'] = dict(later['theorem'], name='Goalm3', url='https://prove2.me/theorems/t-m3',
                                statement_path=ENV + 'Theorems/Thm_Goalm3.lean', statement_sha256=hashlib.sha256(statement('Goalm3', '2.999')).hexdigest())
        self.f.files[later['theorem']['statement_path']] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : https://prove2.me/theorems/t-m3'], statement('Goalm3', '2.999'))
        entries.append(later)
        self.f.live.append(dict(mission_id='m3', attested_value='2.999', proved=True, solved_at='2026-10-06T20:00:00+00:00'))
        self.f.save_trust()
        self.assertIn('entry 2.999 was not the best', self.f.run()[2]['apsp'])
        # A skipped earlier result counts too, unless it is marked unsound.
        entries.pop()
        entries[1]['action'] = 'skip'
        entries.append(dict(later, value='2.9984'))
        entries[-1]['theorem'] = dict(later['theorem'], statement_sha256=hashlib.sha256(statement('Goalm3', '2.9984')).hexdigest())
        self.f.files[later['theorem']['statement_path']] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : https://prove2.me/theorems/t-m3'], statement('Goalm3', '2.9984'))
        self.f.live[-1]['attested_value'] = '2.9984'
        self.f.save_trust()
        # A skipped earlier result counts for the best overall, but it is no Lean Verified row: the 2.9984 row is
        # not the best overall and still beats the best Lean Verified result (the baseline).
        self.assertEqual(self.f.run()[2], {})
        doc = self.f.doc()
        doc['records'].append(dict(id='lv', kind='improvement', tier='verified', score='2998/1000', submitted_at='2026-10-06T12:00:00Z', site_observed_at='2026-10-06T12:00:00Z'))
        doc['record_metadata']['lv'] = {}
        self.f.write('apsp.json', doc)
        self.assertIn('entry 2.9984 was not the best', self.f.run()[2]['apsp'])
        doc['records'].pop()
        del doc['record_metadata']['lv']
        self.f.write('apsp.json', doc)
        entries[1]['unsound'] = True
        self.f.save_trust()
        self.assertEqual(self.f.run()[2], {})

    def test_hold_reasons_are_ascii_one_line_and_capped(self):
        self.f.run()
        self.f.live.append(dict(mission_id='m9\n::error::x', attested_value='\u00e9' + 'x' * 900, proved=True, solved_at=None))
        _, state, held = self.f.run()
        reason = held['apsp']
        self.assertEqual(reason, state['boards']['apsp']['reason'])
        self.assertTrue(reason.isascii())
        self.assertNotIn('\n', reason)
        self.assertLessEqual(len(reason), p2m.REASON_CAP)
        saved = json.loads((self.f.root / 'prove2me.json').read_text())['boards']['apsp']['reason']
        self.assertEqual(saved, reason)

    def test_main_exits_0_on_hold_and_writes_a_step_summary(self):
        self.f.live.append(dict(mission_id='m9\n::error::x', attested_value='2.99', proved=True, solved_at=None))
        summary = self.f.root / 'summary.md'
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(p2m, 'ROOT', self.f.root), mock.patch.object(p2m, 'fetch', self.f.get), mock.patch.object(p2m, 'Export', self.f.export), \
                mock.patch('direct_refresh.transaction') as transaction, mock.patch.object(sys, 'argv', ['prove2me_import.py']), \
                mock.patch.dict(os.environ, {'GITHUB_STEP_SUMMARY': str(summary)}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            p2m.main()  # A hold is state, not a failure: no SystemExit.
        transaction.assert_called_once()
        self.assertIn('apsp: held', summary.read_text())
        for line in (out.getvalue() + err.getvalue()).splitlines():
            self.assertFalse(line.startswith('::'), line)
            self.assertTrue(line.startswith('prove2.me import'), line)

    def test_oversized_fetch_holds_and_long_pages_parse_in_linear_time(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'x' * (p2m.MAX_BYTES + 1)
        with mock.patch('urllib.request.urlopen', return_value=response):
            with self.assertRaises(p2m.Hold):
                p2m.fetch('https://prove2.me/campaigns/x')
        html = p2m.PUSH * 20000 + '[1,"x"]'
        with self.assertRaises(p2m.Hold):
            p2m.campaign_data(html)

    def test_a_run_reads_all_listed_files_at_once(self):
        self.f.add_second_board()
        self.assertEqual(self.f.run()[2], {})
        self.assertEqual(self.f.reads, [sorted({'MANIFEST.json', *self.f.files})])

    def test_a_file_that_left_the_export_holds_the_board(self):
        del self.f.files[ENV + 'Solutions/Sol_Goalm2.lean']
        self.assertIn('Sol_Goalm2.lean is not in the Formalpedia export', self.f.run()[2]['apsp'])

    def test_a_temporary_read_error_keeps_the_last_import_and_holds_only_after_6_hours(self):
        self.f.add_second_board()
        self.f.run()
        good = json.loads((self.f.root / 'prove2me.json').read_text())['boards']
        docs = [(self.f.root / name).read_bytes() for name in ('apsp.json', '3sum.json')]
        down = mock.Mock(side_effect=p2m.Unread('cannot read https://api.github.com/graphql: HTTP 502'))
        with mock.patch.object(self.f, 'export', lambda *args: down):
            for now in ('2026-10-17T02:00:00Z', '2026-10-17T03:00:00Z', '2026-10-17T08:00:00Z'):
                down.reset_mock()
                changed, state, held = self.f.run(now)
                self.assertEqual((held, down.call_count), ({}, 1))  # one failed read, not one for each board
                self.assertLessEqual(set(changed), {'prove2me.json'})
                self.assertEqual(state['boards']['apsp'], dict(good['apsp'], status='unread', since='2026-10-17T02:00:00Z',
                                                               reason='cannot read https://api.github.com/graphql: HTTP 502'))
            held = self.f.run('2026-10-17T08:00:01Z')[2]
            self.assertEqual(set(held), {'apsp', '3sum'})
            self.assertEqual(held['apsp'], 'not readable for more than 6 h: cannot read https://api.github.com/graphql: HTTP 502')
            down.side_effect = p2m.Unread('another error')  # the alert text stays the same
            with contextlib.redirect_stderr(io.StringIO()) as err:
                _, state, again = self.f.run('2026-10-17T09:00:00Z')
            self.assertIn('another error', err.getvalue())
            self.assertEqual((again, state['boards']['apsp']['since']), (held, '2026-10-17T02:00:00Z'))
        self.assertEqual([(self.f.root / name).read_bytes() for name in ('apsp.json', '3sum.json')], docs)
        self.assertEqual(self.f.run('2026-10-17T10:00:00Z')[1]['boards'], good)

    def test_an_unreadable_page_leaves_a_reviewed_hold_and_the_other_board_as_they_are(self):
        self.f.add_second_board()
        self.f.run()
        self.f.rules['bound_type'] = 'lower'
        reason = self.f.run('2026-10-17T02:00:00Z')[2]['apsp']
        def get(url, real=self.f.get):
            if url.endswith('apsp-exponent'):
                raise p2m.Unread('cannot read page: HTTP 429')
            return real(url)
        with mock.patch.object(self.f, 'get', get), contextlib.redirect_stderr(io.StringIO()):
            _, state, held = self.f.run('2026-10-17T03:00:00Z')
        self.assertEqual(held, {'apsp': reason})
        self.assertEqual((state['boards']['apsp']['since'], state['boards']['3sum']['status']), ('2026-10-17T02:00:00Z', 'ok'))
        # A difference found while the board is unread holds it at once.
        self.f.rules['bound_type'] = 'upper'
        self.f.run('2026-10-17T04:00:00Z')
        with mock.patch.object(self.f, 'get', get):
            self.assertEqual(self.f.run('2026-10-17T05:00:00Z')[1]['boards']['apsp']['status'], 'unread')
        self.f.rules['bound_type'] = 'lower'
        self.assertEqual(self.f.run('2026-10-17T06:00:00Z')[1]['boards']['apsp']['since'], '2026-10-17T06:00:00Z')


def http_error(code, **headers):
    return urllib.error.HTTPError('https://x', code, 'SECRET BODY', {k.replace('_', '-'): v for k, v in headers.items()}, io.BytesIO(b''))


class ReadTest(unittest.TestCase):
    """The transport: which errors are temporary, and the GitHub API reader."""
    def setUp(self):
        self.sleep = self.enterContext(mock.patch.object(p2m.time, 'sleep'))
        self.enterContext(mock.patch.dict(os.environ, {'GITHUB_TOKEN': 'TOKEN'}))

    def fails(self, *errors):
        opener = mock.Mock(side_effect=errors)
        with mock.patch('urllib.request.urlopen', opener), self.assertRaises(p2m.Hold) as caught:
            p2m.fetch('https://prove2.me/campaigns/x')
        return type(caught.exception), str(caught.exception), opener.call_count

    def test_temporary_errors_are_tried_again_and_other_errors_hold_at_once(self):
        for error, text in ((lambda: http_error(429), 'HTTP 429'), (lambda: http_error(503), 'HTTP 503'), (lambda: http_error(403, Retry_After='60'), 'HTTP 403'),
                            (TimeoutError, 'TimeoutError'), (lambda: http.client.IncompleteRead(b''), 'IncompleteRead')):
            self.assertEqual(self.fails(error(), error(), error()), (p2m.Unread, 'cannot read https://prove2.me/campaigns/x: ' + text, 3))
        for code in (403, 404):
            self.assertEqual(self.fails(http_error(code)), (p2m.Hold, f'cannot read https://prove2.me/campaigns/x: HTTP {code}', 1))

    def test_no_read_starts_after_the_deadline(self):
        with mock.patch('urllib.request.urlopen') as opener, self.assertRaises(p2m.Unread):
            p2m.fetch('https://prove2.me/campaigns/x', deadline=p2m.time.monotonic() - 1)
        opener.assert_not_called()

    def export(self, files, ref='main', cut=512000):
        """An Export of a stand-in for the GitHub API, and the requests that it got."""
        requests = []
        by_id = {p2m.blob_id(raw): raw for raw in files.values()}
        def answer(request, timeout):
            requests.append(request)
            path = request.full_url.removeprefix('https://api.github.com/')
            if path != 'graphql':
                return io.BytesIO(by_id[path.removeprefix('repos/o/r/git/blobs/')])
            query = json.loads(request.data)['query']
            found = {}
            for name, expression in re.findall(r'(\w+):object\(expression:"([^"]*)"\)', query):
                raw = files.get(expression.removeprefix('c1:'))
                found[name] = dict(oid='c1') if name == 'commit' else None if raw is None else dict(
                    oid=p2m.blob_id(raw), byteSize=len(raw), text=raw[:cut].decode('utf-8', 'replace'))
            return io.BytesIO(json.dumps(dict(data=dict(repository=found))).encode())
        export = p2m.Export('o/r', ref)
        self.enterContext(mock.patch.object(urllib.request.OpenerDirector, 'open', side_effect=answer))
        return export, requests

    def test_the_export_gives_the_exact_bytes_of_one_commit(self):
        files = {f'f{i}': b'text %d' % i for i in range(p2m.QUERY_FILES + 5)}
        files |= {'long': b'x' * 600000, 'binary': b'\xff\xfe', 'unicode': '\u211d \u2264'.encode(), 'empty': b''}
        export, requests = self.export(files)
        paths = sorted(files) + ['missing']
        self.assertEqual(export(paths), files | {'missing': None})
        queries = [json.loads(r.data)['query'] for r in requests if r.data]
        self.assertEqual((len(queries), len(requests)), (3, 5))  # the commit, two parts, and a GET for the long and the binary file
        self.assertIn('object(expression:"main")', queries[0])
        self.assertTrue(all('expression:"main' not in q for q in queries[1:]))
        self.assertEqual({r.get_header('Authorization') for r in requests}, {'Bearer TOKEN'})

    def test_bytes_that_do_not_match_the_object_id_hold(self):
        export, _ = self.export({})
        export.request = lambda *args, **kwargs: b'other'
        with self.assertRaisesRegex(p2m.Hold, 'does not match its git object id'):
            export.content('p', dict(oid='a' * 40, byteSize=3, text='abc'))

    def test_graphql_errors(self):
        for errors, kind in (([dict(type='RATE_LIMITED')], p2m.Unread), ([dict(message='Something went wrong')], p2m.Unread), ([dict(type='NOT_FOUND')], p2m.Hold)):
            export = p2m.Export('o/r', 'main')
            export.request = lambda *args: json.dumps(dict(data=None, errors=errors)).encode()
            with self.assertRaises(p2m.Hold) as caught:
                export(['p'])
            self.assertIs(type(caught.exception), kind)

    def test_the_token_is_required_and_no_redirect_is_followed(self):
        def redirect(*args):
            headers = email.message_from_string('Location: https://evil.example/\n\n')
            response = urllib.response.addinfourl(io.BytesIO(b''), headers, 'https://api.github.com/graphql', 302)
            response.msg = 'Found'
            return response
        with mock.patch.object(urllib.request.HTTPSHandler, 'https_open', side_effect=redirect) as opened, \
                self.assertRaisesRegex(p2m.Hold, 'HTTP 302'):
            p2m.Export('o/r', 'main')(['p'])
        self.assertEqual(opened.call_count, 1)
        with mock.patch.dict(os.environ, {'GITHUB_TOKEN': ''}), self.assertRaisesRegex(p2m.Hold, 'GITHUB_TOKEN is not set'):
            p2m.Export('o/r', 'main')(['p'])


class OtherFixture:
    """An Other bounds row with one claim and four campaign entries: skip, row, row, wait."""
    DIRECTION = 'higher'
    BASELINE, CLAIM = '\\approx2.000', '\\approx2.00647'
    VALUES = ('2.001', '2.007', '2.02', '2.05')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.root = base / 'data'
        (self.root).mkdir()
        (base / 'src' / 'lib').mkdir(parents=True)
        (base / 'src' / 'lib' / 'other-bounds.json').write_text(json.dumps(dict(families=[dict(slug='row', direction=self.DIRECTION, baseline=dict(value=self.BASELINE, date='2026-10-06T00:00:00Z'),
            claims=[dict(handle='c1', display=self.CLAIM, value='x', date='2026-10-15T07:52:00Z')])])))
        self.rules = dict(id='c9', slug='camp', name='N', status='active', value_type='real', bound_type='lower' if self.DIRECTION == 'higher' else 'upper',
                          value_direction=self.DIRECTION)
        self.reads = []
        self.files = {DEF: formalpedia(['Prove2me | d', 'status  : Definition'], DEF_BODY)}
        self.export_at = '2026-10-19T12:00:00+00:00'
        self.live, entries = [], []
        for mission, value, solved, action in zip(('o1', 'o2', 'o3', 'o4'), self.VALUES, ('2026-10-15T10:00:00+00:00', '2026-10-15T21:00:00+00:00', '2026-10-16T01:00:00+00:00',
                                                                                 '2026-10-18T01:00:00+00:00'), ('skip', 'row', 'row', 'wait')):
            self.live.append(dict(mission_id=mission, attested_value=value, proved=True, solved_at=solved))
            entry = dict(mission_id=mission, value=value, solved_at=solved, action=action)
            if action == 'row':
                name, url = 'Goal' + mission, 'https://prove2.me/theorems/' + (mission * 12)[:36]
                st, so = ENV + 'Theorems/Thm_' + name + '.lean', ENV + 'Solutions/Sol_' + name + '.lean'
                sbody = ('import Definitions.Def_Spec\n\ntheorem ' + name + ' :\n    Camp.AchievesExponent (' + value + ' : R) := by sorry\n').encode()
                self.files[st] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : ' + url], sbody)
                self.files[so] = formalpedia(['Prove2me | s', 'status  : ACCEPTED   (prove)'], b'theorem solution : True := trivial\n')
                entry.update(theorem=dict(name=name, url=url, statement_path=st, statement_sha256=hashlib.sha256(sbody).hexdigest(), definitions=[DEF]),
                             solution=dict(path=so, sha256=hashlib.sha256(b'theorem solution : True := trivial\n').hexdigest(), author='@a'),
                             authors=[dict(name='abc', url='https://prove2.me/submissions/s1')], note='A note.')
            if action == 'wait':
                entry['wait_until'] = '2026-10-23'
            entries.append(entry)
        self.trust = dict(schema_version=1, reviewed_at='2026-10-19', reviewed_by='test', review_rule='t', formalpedia=dict(repo='prove2me/formalpedia', ref='main', env='0df444a'),
                          boards={'other-row': dict(kind='other', family='row', existing_claims_file='../src/lib/other-bounds.json', bound_template='b^{{value}}',
                                                   statement_pattern=r'Camp\.AchievesExponent \(\s*{value}\b', campaign={k: self.rules[k] for k in p2m.RULE_KEYS},
                                                   statement_form='t', definitions={DEF: hashlib.sha256(DEF_BODY).hexdigest()}, entries=entries)})
        (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
        (self.root / 'registry.json').write_text(json.dumps(dict(updated_at='x', checked_at='x', problems=[])))

    def get(self, url, deadline=None):
        if url == p2m.CAMPAIGN_URL + 'camp':
            return page(self.live, self.rules)
        raise p2m.Hold('cannot read ' + url)

    def export(self, repo, ref, deadline=None):
        assert (repo, ref) == ('prove2me/formalpedia', 'main')
        def read(paths):
            self.reads.append(paths)
            manifest = json.dumps(dict(generated_at=self.export_at)).encode()
            return {path: self.files.get(path, manifest if path == 'MANIFEST.json' else None) for path in paths}
        return read

    def go(self, now='2026-10-19T12:00:00Z'):
        return p2m.run(self.root, self.get, now=now, export=self.export)

    def save(self):
        (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))

    def edit_family(self, change):
        path = self.root.parent / 'src' / 'lib' / 'other-bounds.json'
        data = json.loads(path.read_text())
        change(data['families'][0])
        path.write_text(json.dumps(data))


class OtherBoundsImportTest(OtherFixture, unittest.TestCase):
    """An Other bounds row (higher is better): claims for the site, best at their solved time."""

    @mock.patch.object(p2m, 'LEAN_VERIFIED', True)
    def test_best_at_its_time_entries_become_lean_verified_claims_with_receipts(self):
        changed, state, held = self.go()
        self.assertEqual(held, {})
        board = state['boards']['other-row']
        self.assertEqual([c['value'] for c in board['claims']], ['2.007', '2.02'])
        claim = board['claims'][0]
        self.assertEqual((claim['evidence'], claim['handle'], claim['display'], claim['bound'], claim['author']), ('lean-verified', 'prove2me-2-007', '\\ge 2.007', 'b^{2.007}', 'abc'))
        self.assertEqual(claim['url'], 'https://prove2.me/theorems/' + ('o2' * 12)[:36])
        self.assertEqual(claim['date'], '2026-10-15T21:00:00Z')
        self.assertIn('sources/prove2me-row-2-007.json', changed)
        self.assertEqual(self.go()[0] and 0, 0)

    @mock.patch.object(p2m, 'LEAN_VERIFIED', False)
    def test_the_switch_off_gives_claimed_claims(self):
        self.assertEqual({c['evidence'] for c in self.go()[1]['boards']['other-row']['claims']}, {'claimed'})

    def test_a_result_not_better_than_the_row_at_its_time_holds_the_board(self):
        path = self.root.parent / 'src' / 'lib' / 'other-bounds.json'
        path.write_text(path.read_text().replace('2.00647', '2.01'))
        # A better Claimed claim does not block a row that beats the best Lean Verified claim.
        self.assertEqual(self.go()[2], {})
        data = json.loads(path.read_text())
        data['families'][0]['claims'][0]['evidence'] = 'lean-verified'
        path.write_text(json.dumps(data))
        self.assertIn('was not the best', self.go()[2]['other-row'])

    def test_a_result_must_also_beat_the_baseline(self):
        path = self.root.parent / 'src' / 'lib' / 'other-bounds.json'
        data = json.loads(path.read_text())
        data['families'][0]['baseline']['value'] = '\\approx2.5'
        path.write_text(json.dumps(data))
        self.assertIn('not the best Lean Verified result either', self.go()[2]['other-row'])

    def test_the_baseline_counts_whatever_its_date(self):
        path = self.root.parent / 'src' / 'lib' / 'other-bounds.json'
        data = json.loads(path.read_text())
        # A better Claimed claim blocks the best-overall way, and the baseline (dated after the entries) blocks the other way.
        data['families'][0]['baseline'].update(value='\\approx2.5', date='2026-10-17T00:00:00Z')
        data['families'][0]['claims'][0].update(display='\\approx2.6', date='2026-10-01T00:00:00Z')
        path.write_text(json.dumps(data))
        self.assertIn('not the best Lean Verified result either', self.go()[2]['other-row'])
        # Without the better Claimed claim, the baseline still blocks the best-overall way.
        data['families'][0]['claims'][0].update(display='\\approx2.0', date='2026-10-01T00:00:00Z')
        path.write_text(json.dumps(data))
        self.assertIn('was not the best', self.go()[2]['other-row'])

    def test_a_wait_entry_waits_until_its_date_and_then_holds(self):
        self.assertEqual(self.go('2026-10-23T00:00:00Z')[2], {})
        self.assertIn('still not reviewable after 2026-10-23', self.go('2026-10-24T00:00:00Z')[2]['other-row'])

    def test_an_unexported_unreviewed_entry_waits_on_an_other_bounds_board(self):
        self.live.append(dict(mission_id='o9', attested_value='2.5', proved=True, solved_at='2026-10-19T13:00:00+00:00'))
        self.assertEqual(self.go('2026-10-22T00:00:00Z')[2], {})
        self.assertIn('3 days after it was proved', self.go('2026-10-23T00:00:00Z')[2]['other-row'])

    def test_a_long_value_may_be_shown_cut_off_but_not_rounded_up(self):
        # Make room below 2.007 so that its cut-off form 2.00 still wins.
        path = self.root.parent / 'src' / 'lib' / 'other-bounds.json'
        data = json.loads(path.read_text())
        data['families'][0]['baseline']['value'] = '\\approx1.9'
        data['families'][0]['claims'][0]['display'] = '\\approx1.5'
        path.write_text(json.dumps(data))
        self.trust['boards']['other-row']['entries'][0]['unsound'] = True
        entry = self.trust['boards']['other-row']['entries'][1]
        entry['display_value'] = '2.00'
        (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
        claim = self.go()[1]['boards']['other-row']['claims'][0]
        self.assertEqual((claim['value'], claim['display'], claim['bound']), ('2.007', '\\ge 2.00', 'b^{2.00}'))
        for bad in ('2.01', '2.0070', '2'):
            entry['display_value'] = bad
            (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
            self.assertIn('is not the value cut off', self.go()[2]['other-row'])

    def test_a_decimal_statement_value_is_fine_on_a_higher_is_better_board(self):
        entry = self.trust['boards']['other-row']['entries'][1]
        entry['statement_pattern'] = r'AchievesExponent \(\s*2\.007\b'
        (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
        self.assertIn('no statement_value', self.go()[2]['other-row'])
        for number, ok in (('2.0070001', True), ('2.00', False), ('2.1', False)):
            entry['statement_value'] = number
            (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
            self.assertEqual('other-row' not in self.go()[2], ok, number)

    def test_a_row_beats_an_earlier_reviewed_entry_by_any_strict_gain_but_a_display_by_its_margin(self):
        # Block sensitivity, 2026-12-19 (Lead): 2.144005376634 over the reviewed 2.144 is a record. A reviewed entry's
        # value is exact, so any strict gain beats it; a number read from a display still needs OTHER_EPSILON.
        entry, live = self.trust['boards']['other-row']['entries'][2], self.live[2]

        def set_value(value):
            body = ('import Definitions.Def_Spec\n\ntheorem ' + entry['theorem']['name'] + ' :\n    Camp.AchievesExponent (' + value + ' : R) := by sorry\n').encode()
            self.files[entry['theorem']['statement_path']] = formalpedia(['Prove2me | x', 'status  : Proved', 'url     : ' + entry['theorem']['url']], body)
            entry.update(value=value)
            entry['theorem']['statement_sha256'] = hashlib.sha256(body).hexdigest()
            live['attested_value'] = value
            self.save()
        set_value('2.007000000001')
        changed, state, held = self.go()
        self.assertEqual(held, {})
        self.assertEqual([c['value'] for c in state['boards']['other-row']['claims']], ['2.007', '2.007000000001'])
        set_value('2.007')
        self.assertIn('was not the best', self.go()[2]['other-row'])
        # The hand claim \approx2.00647 still needs the margin of 0.00001: 2.006475 and 2.00648 are within it.
        # (Lean Verified, so that the best Lean Verified way must also beat it.)
        self.edit_family(lambda family: family['claims'][0].update(evidence='lean-verified'))
        for e in self.trust['boards']['other-row']['entries'][:2]:
            e.update(action='skip', unsound=True)
        for value, ok in (('2.006475', False), ('2.00648', False), ('2.0064801', True)):
            set_value(value)
            self.assertEqual('other-row' not in self.go()[2], ok, value)

    def test_the_shown_number_must_win_like_the_value(self):
        entry = self.trust['boards']['other-row']['entries'][2]
        entry['display_value'] = '2.0'
        (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
        self.assertIn('(as shown on the page)', self.go()[2]['other-row'])
        entry['display_value'] = '2.02'
        (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
        self.assertEqual(self.go()[2], {})

    def test_text_with_html_characters_holds_the_board(self):
        entry = self.trust['boards']['other-row']['entries'][1]
        for field, change in [('note', lambda: entry.__setitem__('note', 'a <b>bold</b> note')), ('author name', lambda: entry['authors'][0].__setitem__('name', 'a&b'))]:
            with self.subTest(field=field):
                change()
                (self.root / 'prove2me-trust.json').write_text(json.dumps(self.trust))
                self.assertIn(f'the {field} has a character', self.go()[2]['other-row'])
                entry['note'], entry['authors'][0]['name'] = 'A note.', 'abc'

    def test_an_unreviewed_proved_entry_or_a_changed_statement_holds_the_board(self):
        self.live.append(dict(mission_id='o9', attested_value='2.5', proved=True, solved_at='2026-10-19T01:00:00+00:00'))
        self.assertIn('unreviewed proved entry 2.5', self.go()[2]['other-row'])
        self.live.pop()
        path = self.trust['boards']['other-row']['entries'][1]['theorem']['statement_path']
        self.files[path] = self.files[path].replace(b'by sorry', b'by sorry -- changed')
        self.assertIn('statement changed', self.go()[2]['other-row'])

    def test_a_held_other_board_keeps_its_last_claims(self):
        _, state, _ = self.go()
        (self.root / 'prove2me.json').write_text(json.dumps(state))
        self.live.append(dict(mission_id='o9', attested_value='2.5', proved=True, solved_at='2026-10-19T01:00:00+00:00'))
        _, held_state, held = self.go()
        self.assertIn('other-row', held)
        self.assertEqual(len(held_state['boards']['other-row']['claims']), 2)


    def test_a_port_credits_the_source_authors_and_names_the_porters_apart(self):
        # Nil, 2026-11-09: a port credits the original authors alone; the porters show only as "Ported by".
        entry = self.trust['boards']['other-row']['entries'][1]
        entry.update(authors=[dict(name='lw56', url='https://github.com/LW56e2')], ported_by='Ported by abc on prove2.me')
        self.save()
        changed, state, held = self.go()
        self.assertEqual(held, {})
        claim = state['boards']['other-row']['claims'][0]
        self.assertEqual((claim['authors'], claim['author'], claim['refiledBy']),
                         ([dict(name='lw56', url='https://github.com/LW56e2')], 'lw56', 'Ported by abc on prove2.me'))
        self.assertTrue(claim['proofScope'].endswith('Its accepted proof is a port of the proof by lw56.'))
        self.assertNotIn('refiledBy', state['boards']['other-row']['claims'][1])
        for bad in ('Refiled by abc', 'Ported by a <b>', 'Ported by a\nb', 'Ported by ', 7):
            with self.subTest(bad=bad):
                entry['ported_by'] = bad
                self.save()
                self.assertIn('ported_by must be one line', self.go()[2]['other-row'])


class LowerOtherBoundsImportTest(OtherFixture, unittest.TestCase):
    """An Other bounds row where lower is better (the quasi-Riemann threshold)."""
    DIRECTION = 'lower'
    BASELINE, CLAIM = '\\approx0.875', '\\approx0.8749'
    VALUES = ('0.87495', '0.87481', '0.8745', '0.87')

    def test_lower_results_become_claims_that_show_an_upper_bound(self):
        changed, state, held = self.go()
        self.assertEqual(held, {})
        claims = state['boards']['other-row']['claims']
        self.assertEqual([(c['value'], c['display'], c['bound']) for c in claims], [('0.87481', '\\le 0.87481', 'b^{0.87481}'), ('0.8745', '\\le 0.8745', 'b^{0.8745}')])

    def test_a_result_above_the_best_lean_verified_claim_holds_the_board(self):
        def change(family):
            family['claims'][0].update(display='\\approx0.8740', evidence='lean-verified')
        self.edit_family(change)
        self.assertIn('not the best Lean Verified result either', self.go()[2]['other-row'])

    def test_a_long_value_may_be_shown_rounded_up_but_not_cut_off(self):
        entry = self.trust['boards']['other-row']['entries'][2]
        for shown, reason in (('0.874', 'is not the value rounded up'), ('0.876', 'is not the value rounded up'), ('0.875', '(as shown on the page)')):
            entry['display_value'] = shown
            self.save()
            self.assertIn(reason, self.go()[2]['other-row'], shown)

    def test_a_claim_with_the_same_value_holds_the_board_until_the_reviewer_lists_it(self):
        # A Lean Verified port of a Human Verified result would rank above the original on the same bound.
        for display, value in (('\\approx0.87481', 'x'), ('87481/100000', '87481/100000'), ('\\approx0.874810000001', 'x')):
            with self.subTest(display=display):
                self.edit_family(lambda family: family['claims'][0].update(display=display, value=value, evidence='human-verified'))
                self.trust['boards']['other-row']['entries'][1].pop('same_value_claims', None)
                self.save()
                self.assertIn('has the same value as claim c1', self.go()[2]['other-row'])
                self.trust['boards']['other-row']['entries'][1]['same_value_claims'] = ['c1']
                self.save()
                self.assertEqual(self.go()[2], {})
        # A claim that the page ranks apart is another result.
        self.edit_family(lambda family: family['claims'][0].update(display='\\approx0.874811'))
        self.trust['boards']['other-row']['entries'][1].pop('same_value_claims')
        self.save()
        self.assertEqual(self.go()[2], {})

    def test_the_campaign_must_have_the_direction_of_the_row(self):
        self.rules['value_direction'] = 'higher'
        self.trust['boards']['other-row']['campaign']['value_direction'] = 'higher'
        self.save()
        self.assertIn('is not the row direction', self.go()[2]['other-row'])


class TrustFileTest(unittest.TestCase):
    def test_the_reviewed_trust_file_is_complete(self):
        trust = json.loads((ROOT / 'prove2me-trust.json').read_text())
        digest = re.compile(r'^[0-9a-f]{64}$')
        for slug, board in trust['boards'].items():
            self.assertEqual(set(board['campaign']), set(p2m.RULE_KEYS), slug)
            self.assertTrue(all(digest.match(v) for v in board['definitions'].values()))
            missions = [e['mission_id'] for e in board['entries']]
            self.assertEqual(len(missions), len(set(missions)))
            for entry in board['entries']:
                self.assertIn(entry['action'], ('link', 'upgrade', 'row', 'skip', 'wait'))
                p2m.utc(entry['solved_at'])
                if entry['action'] == 'wait':
                    self.assertTrue(entry['note'] and re.fullmatch(r'\d{4}-\d{2}-\d{2}', entry['wait_until']))
                    continue
                if entry['action'] == 'skip':
                    self.assertTrue(entry['note'])
                    continue
                theorem = entry['theorem']
                self.assertTrue(theorem['url'].startswith('https://prove2.me/theorems/'))
                self.assertTrue(digest.match(theorem['statement_sha256']) and digest.match(entry['solution']['sha256']))
                self.assertTrue(set(theorem['definitions']) <= set(board['definitions']))
                if entry['action'] in ('link', 'upgrade'):
                    self.assertTrue(entry['record_id'] and entry['same_proof'])
                else:
                    self.assertTrue(entry['authors'] and all(a['url'].startswith('https://') for a in entry['authors']))


if __name__ == '__main__':
    unittest.main()
