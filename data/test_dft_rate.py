"""Exact DFT rate rows (Nil, Ask 97536155, 2026-12-02; verifier#237): the bound "sqrtloglog:C" (direct_import.RATE).

The cases mirror the verifier's tests/test_dft_rate.py (verifier 3af188c8), so the site's gate gives the same answers.
"""
import json
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import direct_import as d
import direct_refresh

# The target of challenges/dft/Quant237.lean (verifier branch measure/dft-quant-237, b8246e77), after its comment line.
QUANT237_TARGET = '''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound :
    ∃ order solve W, DFTProgram order solve W ∧
      (fun n : ℕ => (W n : ℝ)) =O[atTop]
        (fun n : ℕ => (n : ℝ) * Real.sqrt (Real.log (n : ℝ)) *
          Real.exp (((168 : ℝ) / 25) * Real.sqrt (Real.log (Real.log (n : ℝ))))) := by
  sorry
'''
OPEN = [('halit-dft-routeb-228', '1/2', 'strict-upper-bound', None), ('ananasclassic-dft-frontier223', '1/2', 'strict-upper-bound', None)]


LONG = '5210722708630210502952804499851418771201/790042634436801239517618397987980435415'


def body(bound, problem='dft'):
    return f'### Problem\n\n{problem}\n\n### Repository URL\n\nhttps://github.com/example/proof\n\n### Commit SHA\n\n{"1" * 40}\n\n### Bound\n\n{bound}\n'


def board(rows):
    """A dft board: rows (id, score, relation, rate_constant or None), all Lean Verified."""
    records, meta = [], {}
    for rid, score, relation, rate in rows:
        r = {'id': rid, 'score': score, 'score_relation': relation, 'submission_url': f'https://example.org/{rid}',
             'rerun_status': {'state': 'passed', 'receipt_path': f'sources/{rid}.json'}}
        if rate is not None:
            r['rate_constant'] = rate
        records.append(r)
        meta[rid] = {'site_tier': 'verified'}
    return {'problem_id': d.PROBLEMS['dft'][0], 'score': {'direction': 'higher-is-better'}, 'records': records, 'record_metadata': meta}


def gate(rows):
    return d.current_record_gate('dft', json.dumps(board(rows)).encode(), 'a' * 40, '2026-12-02T00:00:00Z')


class RateBoundTest(unittest.TestCase):
    def test_the_spelling(self):
        for bound in ['sqrtloglog:168/25', 'sqrtloglog:6', 'sqrtloglog:1/3', 'sqrtloglog:' + '9' * 40]:
            self.assertEqual(d.parse_body(body(bound))['bound'], bound)
        for bound in ['sqrtloglog:0', 'sqrtloglog:-1', 'sqrtloglog:336/50', 'sqrtloglog:6/1', 'sqrtloglog:6.72',
                      'sqrtloglog: 168/25', 'sqrtloglog:168 / 25', 'sqrtloglog :6', 'sqrtloglog:', 'SQRTLOGLOG:6',
                      'sqrtloglog:0/5', 'sqrtloglog:06', 'sqrtloglog:' + '9' * 41, 'sqrtloglog:6/0']:
            with self.assertRaises(ValueError, msg=bound):
                d.parse_body(body(bound))
        for problem in ['3sum', 'apsp', 'catalan', 'heilbronn-triangle', '3sat', 'directed-sssp']:
            with self.assertRaises(ValueError, msg=problem):
                d.parse_body(body('sqrtloglog:6', problem))
        with self.assertRaises(ValueError):
            d.normalize(dict(d.parse_body(body('sqrtloglog:6')), entrypoint='dft233'))

    def test_the_challenge_is_the_verifier_target(self):
        base = b'-- base\n'
        sub = d.parse_body(body('sqrtloglog:168/25'))
        self.assertEqual(d.challenge_bytes(sub, base),
                         base + ('\n-- Big O Speedrun exact-bound target; generated from validated integers.\n' + QUANT237_TARGET).encode())
        self.assertIn('Real.exp (((6 : ℝ) / 1) * '.encode(), d.challenge_bytes(d.parse_body(body('sqrtloglog:6')), base))
        # Parity with the verifier (3af188c8, Integrations and Reviewer): on the reviewed dft base, the generated challenge
        # of 168/25 has the sha256 that the verifier's challenge_source gives.
        trust = json.loads((ROOT / 'direct-trust.json').read_text())
        profile = trust['profiles']['dft']
        real = (ROOT / 'direct-fixtures' / d.statement_fixture(trust, profile['challenge_file'])).read_bytes()
        self.assertEqual((profile['challenge_file'], d.sha(real)), ('challenges/dft/UniformFourier233.lean', profile['challenge_sha256']))
        self.assertEqual(d.sha(d.challenge_bytes(sub, real)), 'b28a25968d357ca066ebd5c7344af9afe5bba877a1b9ceb4ada4b19c62551ffc')

    def test_the_row_is_an_open_half_with_its_constant(self):
        self.assertEqual(d.board_score(d.parse_body(body('sqrtloglog:168/25'))), ('1/2', 'strict-upper-bound', '168/25'))
        self.assertEqual(d.board_score(d.parse_body(body('1/1000'))), ('1/1000', 'attained', None))
        claim = dict(route='issue', submission=d.parse_body(body('sqrtloglog:168/25')),
                     item=dict(number=237, html_url='https://github.com/bigospeedrun/verifier/issues/237', user=dict(login='someone'),
                               created_at='2026-12-01T00:00:00Z'))
        row, meta, _ = direct_refresh.row_for('direct-issue-237', claim, '2026-12-02T00:00:00Z')
        self.assertEqual((row['score'], row['score_relation'], row['rate_constant']), ('1/2', 'strict-upper-bound', '168/25'))
        plain, _, _ = direct_refresh.row_for('direct-issue-1', dict(claim, submission=d.parse_body(body('1/1000'))), '2026-12-02T00:00:00Z')
        self.assertNotIn('rate_constant', plain)

    def test_the_gate_order(self):
        # Today's Lean Verified leaders are open 1/2 rows: a rate row runs above them.
        record = gate(OPEN)
        self.assertNotIn('rate_constant', record)
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('sqrtloglog:168/25')), record))
        # No run against an attained 1/2 Lean Verified row.
        record = gate(OPEN + [('attained', '1/2', 'attained', None), ('rate', '1/2', 'strict-upper-bound', '6')])
        self.assertEqual((record['leader_ids'], record['score_relation']), (['attained'], 'attained'))
        self.assertNotIn('rate_constant', record)
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('sqrtloglog:1/1000')), record))
        # A rate leader: a smaller C runs; an equal C with a Lean Verified leader and a larger C do not.
        record = gate(OPEN + [('c6', '1/2', 'strict-upper-bound', '6'), ('c672', '1/2', 'strict-upper-bound', '168/25')])
        self.assertEqual((record['score'], record['score_relation'], record['leader_ids'], record['rate_constant']),
                         ('1/2', 'strict-upper-bound', ['c6'], '6'))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('sqrtloglog:59/10')), record))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('sqrtloglog:6')), record))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('sqrtloglog:6')), dict(record, any_lean_verified_at_bound=False)))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('sqrtloglog:168/25')), record))
        # A saving below 1/2 does not beat a rate row; an attained 1/2 does.
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('499/1000')), record))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('1/2')), record))
        # Equal C on two rows: both lead.
        self.assertEqual(gate(OPEN + [('a', '1/2', 'strict-upper-bound', '6'), ('b', '1/2', 'strict-upper-bound', '6')])['leader_ids'], ['a', 'b'])

    def test_the_key_is_c_rounded_up_to_4_places(self):
        # Nil, Ask 4e460e8c (2026-12-02): the rate key is C rounded up to 4 decimals; an equal rounded C is a tie.
        self.assertEqual(d.rate_rounded(Fraction(LONG)), Fraction(13191, 2000))
        self.assertEqual(d.rate_rounded(Fraction(168, 25)), Fraction(168, 25))
        self.assertEqual(d.rate_rounded(Fraction(65953000001, 10**10)), Fraction(32977, 5000))
        # #239's C leads: the gate states the rounded key, and 168/25 stays as it is.
        record = gate(OPEN + [('c672', '1/2', 'strict-upper-bound', '168/25'), ('long', '1/2', 'strict-upper-bound', LONG)])
        self.assertEqual((record['leader_ids'], record['rate_constant']), (['long'], '13191/2000'))
        # 6.5955 ties the Lean Verified 6.59549558657 (no run); 6.5954 beats it; 6.59541 rounds to 6.5955 (no run).
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('sqrtloglog:13191/2000')), record))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('sqrtloglog:13191/2000')), dict(record, any_lean_verified_at_bound=False)))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('sqrtloglog:32977/5000')), record))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('sqrtloglog:659541/100000')), record))
        # Two rows with the same rounded C both lead; the gate states the rounded key.
        tie = gate(OPEN + [('long', '1/2', 'strict-upper-bound', LONG), ('d', '1/2', 'strict-upper-bound', '13191/2000')])
        self.assertEqual((tie['leader_ids'], tie['rate_constant']), (['d', 'long'], '13191/2000'))

    def test_bad_rate_constant_on_the_board_fails(self):
        for rate in ['0', '336/50', '6.72', 6]:
            with self.assertRaises(ValueError, msg=rate):
                gate([('bad', '1/2', 'strict-upper-bound', rate)])

    def test_validate_refuses_rate_constant_off_the_dft_open_half(self):
        # validate.py is a script that checks the whole bundle when it runs; take its one check out of the source.
        import ast
        tree = ast.parse((ROOT / 'validate.py').read_text())
        code = ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'check_rate_constant'], [])
        scope = {'Fraction': Fraction}
        exec(compile(code, 'validate.py', 'exec'), scope)
        check = scope['check_rate_constant']
        row = dict(id='r', score='1/2', score_relation='strict-upper-bound', rate_constant='168/25')
        check('exact-dft', row)
        check('3sum', dict(id='plain', score='1/2'))
        for slug, bad in [('3sum', row), ('integer-multiplication', row), ('exact-dft', dict(row, score_relation='attained')),
                          ('exact-dft', dict(row, score='1/3')), ('exact-dft', dict(row, rate_constant='336/50')),
                          ('exact-dft', dict(row, rate_constant='0')), ('exact-dft', dict(row, rate_constant=6)),
                          ('exact-dft', dict(row, l_constant='1'))]:
            with self.assertRaises((AssertionError, ValueError, ZeroDivisionError), msg=(slug, bad)):
                check(slug, bad)


if __name__ == '__main__':
    unittest.main()
