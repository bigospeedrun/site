"""Matrix multiplication, the full running time behind n^(9/4) (Nil, Ask 7fbff652, 2026-12-31): the importer's side of the bounds
of overhead.py, and the fixture that ties the TypeScript port (src/lib/overhead.ts) to that file."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import direct_import as d
import direct_refresh as refresh
import overhead as o

ROOT = Path(__file__).resolve().parents[1]
KEY = d.MATRIX
FIXTURE = ROOT / 'src/lib/fixtures/overhead.json'
SHA = 'a' * 40
NOW = '2026-12-31T12:00:00Z'
OPEN = patch.object(d, 'NOT_OPEN', set())
REFUSED = ['9/4', 'n^3', 'n^(9/4)', 'n^9/4 ', 'n^9/4\n', 'n^9/4 log', 'n^9/4 log^0', 'n^9/4 log^1.0', 'n^9/4 log^1.55', 'n^9/4 log^101',
           'n^9/4 log^10000', 'n^9/4 log^3/2', 'n^9/4 log^2+', 'n^9/4 2^(3 loglog)', 'n^9/4 2^(3 logloglog)', 'n^9/4 2^(3 log)',
           'n^9/4 logloglog^2', 'n^9/4 2^(3 log^2/4)', 'n^9/4 2^(3 log^1/2 loglog^0)', 'n^9/4 2^(3 loglog log^1/2)', 'n^9/4 2^(3 log*) x', '']


def sub(bound, problem=KEY):
    return {'schema_version': 1, 'problem': problem, 'bound': bound, 'repo_url': 'https://github.com/example/proof', 'commit': '1' * 40, 'authors': []}


def board():
    """The live board without its rows that have an overhead: the refresh runs these tests on live data, so a new row must not fail them."""
    data = json.loads((ROOT / 'data/matrix-multiplication.json').read_text())
    data['records'] = [r for r in data['records'] if 'overhead' not in r]
    return data


def with_rows(rows):
    """The present board with Lean Verified rows (id, overhead) or Claimed ones (id, overhead, False)."""
    data = board()
    base = next(r for r in data['records'] if r['id'].startswith('openai'))
    for rid, text, *lean in rows:
        row = dict(copy.deepcopy(base), id=rid, score='9/4', score_relation='attained', overhead=text, submission_url='https://example.org/' + rid)
        meta = copy.deepcopy(data['record_metadata'][base['id']])
        if lean == [False]:
            row['rerun_status'] = None
            meta['site_tier'] = 'claimed'
        data['records'].append(row)
        data['record_metadata'][rid] = meta
    return data


def gate(rows):
    return d.current_record_gate(KEY, json.dumps(with_rows(rows)).encode(), SHA, NOW)


class OverheadTests(unittest.TestCase):
    def test_the_typescript_fixture_is_what_overhead_py_gives(self):
        numbers = ['0+', '0.1', '1', '9.9', '10', '100', '9900']
        bounds = ['n^9/4', *(o.spell(KEY, (rank, Fraction(n.rstrip('+')))) for rank in range(1, 204) for n in numbers)]
        self.assertEqual([o.parse(KEY, b) for b in bounds], sorted(o.parse(KEY, b) for b in bounds))
        want = {'shapes': [name for name, _ in o.SHAPES], 'bounds_best_first': bounds, 'refused': REFUSED}
        self.assertEqual(json.loads(FIXTURE.read_text()), want)
        for text in REFUSED:
            with self.assertRaises(ValueError, msg=text):
                o.parse(KEY, text)

    def test_the_route_is_not_open(self):
        # Until the verifier takes the bound, an issue with this problem is no submission, so no row can come from it.
        with self.assertRaisesRegex(d.Rejected, 'not open yet'):
            d.normalize(sub('n^9/4 log^2'))

    @OPEN
    def test_normalize_and_the_row(self):
        for text in ['n^9/4', 'n^9/4 log^1.5', 'n^9/4 2^(0+ log^2/3 loglog^-1)']:
            value = d.normalize(sub(text))
            self.assertEqual(value['bound'], text)
            self.assertEqual((d.board_score(value), d.board_third(value)), (('9/4', 'attained', None), {'overhead': text}))
        for text in [*REFUSED, None, 9]:
            with self.assertRaises(d.Rejected, msg=repr(text)):
                d.normalize(sub(text))

    @OPEN
    def test_the_test_key_of_the_verifier_is_never_a_submission(self):
        # The maintainer smoke at the exponent 3 runs under its own problem key. It can never become a row or a post.
        self.assertIn('matrix-multiplication-cubic', o.EXPONENTS)
        self.assertNotIn('matrix-multiplication-cubic', d.PROBLEMS)
        for problem, bound in [('matrix-multiplication-cubic', 'n^3 log^2'), (KEY, 'n^3 log^2'), (KEY, 'n^3')]:
            with self.assertRaises(d.Rejected):
                d.normalize(sub(bound, problem))

    @OPEN
    def test_the_target(self):
        self.assertEqual(d.challenge_bytes(sub('n^9/4 log^1.5'), b'BASE\n').decode(),
                         'BASE\n\n-- Big O Speedrun exact-bound target; generated from the parsed bound.\n'
                         'open BigOSpeedrun.MatrixMultiplicationOverhead\n\n'
                         'theorem Race.bound : Bound ((9 : ℝ) / 4) (logPower ((0 : ℝ) / 1) ((1 : ℝ) / 1)) ((3 : ℝ) / 2) := by\n  sorry\n')

    def test_the_gate(self):
        present = gate([])
        self.assertEqual((present['score'], present['score_relation'], present['leader_ids']), ('9/4', 'attained', ['openai-matrix-nine-fourths-2026']))
        self.assertNotIn('overhead', present)
        rows = [('log3', 'n^9/4 log^3'), ('half', 'n^9/4 2^(2 log^1/2)'), ('claim', 'n^9/4 log^1', False)]
        best = gate(rows)
        self.assertEqual((best['overhead'], best['leader_ids'], best['score_relation']), ('n^9/4 log^3', ['log3'], 'attained'))
        for text, first, later in [('n^9/4', True, True), ('n^9/4 loglog^9900', True, True), ('n^9/4 log^2.9', True, True), ('n^9/4 log^0+', True, True),
                                   ('n^9/4 log^3', True, False), ('n^9/4 log^3.1', True, False), ('n^9/4 2^(0+ log/log*)', True, False)]:
            self.assertEqual((d.qualifies_for_run(sub(text), present), d.qualifies_for_run(sub(text), best)), (first, later), text)
        self.assertEqual(gate([('all', 'n^9/4')])['overhead'], 'n^9/4')
        self.assertFalse(d.qualifies_for_run(sub('n^9/4'), gate([('all', 'n^9/4')])))

    @OPEN
    def test_the_refresh_writes_a_valid_row(self):
        self.assertEqual(refresh.SLUGS[KEY], 'matrix-multiplication')
        item = {'number': 999, 'html_url': 'https://github.com/bigospeedrun/verifier/issues/999', 'created_at': NOW, 'user': {'login': 'someone', 'id': 1}}
        claim = {'route': 'issue', 'item': item, 'submission': d.normalize(sub('n^9/4 log^2')), 'observed_at': NOW}
        row, _, _ = refresh.row_for('direct-issue-999', claim, NOW)
        self.assertEqual((row['score'], row['score_relation'], row['overhead'], row['tier']), ('9/4', 'attained', 'n^9/4 log^2', 'claimed'))


if __name__ == '__main__':
    unittest.main()
