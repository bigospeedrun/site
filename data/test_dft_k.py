"""Exact DFT k rows (Nil, Ask 3a41d3fe, 2026-12-16): the third key of the kind k on the open endpoint 1/2.

A k row states work O(n sqrt(log n) (log log n)^k) (k_relation attained) or, for every real e > 0,
O(n sqrt(log n) (log log n)^(k+e)) (k_relation endpoint). It ranks after an attained 1/2 and before every rate row;
a smaller EXACT k first (Lead, 2026-12-16), and at an equal k attained before endpoint. Submissions: "loglogpow:K"
(attained) and "loglogpow:K+" (endpoint), the form agreed with the verifier side (DP, 2026-12-16).
"""
import ast
import json
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import direct_import as d

OPEN = [('halit-dft-routeb-228', '1/2', 'strict-upper-bound', {}), ('ananasclassic-dft-frontier223', '1/2', 'strict-upper-bound', {})]


def k(value, relation):
    return {'k_exponent': value, 'k_relation': relation}


def gate(rows):
    """The record gate of a dft board: rows (id, score, relation, third-key fields), all Lean Verified."""
    records, meta = [], {}
    for rid, score, relation, extra in rows:
        records.append({'id': rid, 'score': score, 'score_relation': relation, 'submission_url': f'https://example.org/{rid}',
                        'rerun_status': {'state': 'passed', 'receipt_path': f'sources/{rid}.json'}, **extra})
        meta[rid] = {'site_tier': 'verified'}
    data = {'problem_id': d.PROBLEMS['dft'][0], 'score': {'direction': 'higher-is-better'}, 'records': records, 'record_metadata': meta}
    return d.current_record_gate('dft', json.dumps(data).encode(), 'a' * 40, '2026-12-16T00:00:00Z')


def parse(bound):
    return {'problem': 'dft', 'bound': bound}


class KKeyTest(unittest.TestCase):
    def test_kind_order_k_before_rate_before_none(self):
        # A k row leads over every rate row, even a large k over a tiny C.
        record = gate(OPEN + [('rate', '1/2', 'strict-upper-bound', {'rate_constant': '1/10000'}),
                              ('k1000', '1/2', 'strict-upper-bound', k('1000', 'endpoint'))])
        self.assertEqual((record['leader_ids'], record['score_relation'], record['k_exponent'], record['k_relation']),
                         (['k1000'], 'strict-upper-bound', '1000', 'endpoint'))
        self.assertNotIn('rate_constant', record)
        # An attained 1/2 still leads over every k row.
        record = gate(OPEN + [('k0', '1/2', 'strict-upper-bound', k('0', 'endpoint')), ('attained', '1/2', 'attained', {})])
        self.assertEqual((record['leader_ids'], record['score_relation']), (['attained'], 'attained'))
        self.assertNotIn('k_exponent', record)

    def test_smaller_k_then_attained_before_endpoint(self):
        rows = [('e52', '1/2', 'strict-upper-bound', k('5/2', 'endpoint')), ('a52', '1/2', 'strict-upper-bound', k('5/2', 'attained')),
                ('e2', '1/2', 'strict-upper-bound', k('2', 'endpoint'))]
        self.assertEqual(gate(OPEN + rows)['leader_ids'], ['e2'])
        record = gate(OPEN + rows[:2])
        self.assertEqual((record['leader_ids'], record['k_exponent'], record['k_relation']), (['a52'], '5/2', 'attained'))

    def test_the_key_is_the_exact_k(self):
        # Lead, 2026-12-16: no rounding for k. 2.00001 beats 2.0001, and the gate states the exact k.
        record = gate(OPEN + [('a', '1/2', 'strict-upper-bound', k('200001/100000', 'attained')),
                              ('b', '1/2', 'strict-upper-bound', k('20001/10000', 'attained'))])
        self.assertEqual((record['leader_ids'], record['k_exponent']), (['a'], '200001/100000'))
        # An endpoint 2.00001 is stronger than an attained 2.0001 (take e = 0.00004).
        record = gate(OPEN + [('e', '1/2', 'strict-upper-bound', k('200001/100000', 'endpoint')),
                              ('a', '1/2', 'strict-upper-bound', k('20001/10000', 'attained'))])
        self.assertEqual((record['leader_ids'], record['k_relation']), (['e'], 'endpoint'))
        # Only an exactly equal k and relation is a tie: both lead.
        record = gate(OPEN + [('a', '1/2', 'strict-upper-bound', k('5/2', 'endpoint')), ('b', '1/2', 'strict-upper-bound', k('5/2', 'endpoint'))])
        self.assertEqual(record['leader_ids'], ['a', 'b'])

    def test_the_submission_form(self):
        for bound, fields in [('loglogpow:5/2+', k('5/2', 'endpoint')), ('loglogpow:3', k('3', 'attained')),
                              ('loglogpow:7/3', k('7/3', 'attained')), ('loglogpow:0+', k('0', 'endpoint')),
                              ('loglogpow:' + '9' * 40 + '+', k('9' * 40, 'endpoint'))]:
            sub = d.parse_body(body(bound))
            self.assertEqual(sub['bound'], bound)
            self.assertEqual(d.board_score(sub), ('1/2', 'strict-upper-bound', None))
            self.assertEqual(d.board_third(sub), fields)
        for bound in ['loglogpow:0', 'loglogpow:-1', 'loglogpow:10/4', 'loglogpow:5/2++', 'loglogpow:+', 'loglogpow:',
                      'loglogpow:2.5', 'loglogpow: 5/2', 'loglogpow:5/2 +', 'loglogpow:5/1', 'loglogpow:05', 'LOGLOGPOW:3',
                      'loglogpow:0/5+', 'loglogpow:' + '9' * 41, 'loglogpow:5/2-', 'loglogpow:5/0']:
            with self.assertRaises(ValueError, msg=bound):
                d.parse_body(body(bound))
        # Not a dft bound elsewhere.
        with self.assertRaises(ValueError):
            d.parse_body(body('loglogpow:3').replace('\ndft\n', '\n3sum\n'))

    def test_the_lean_target_bytes(self):
        # The verifier's target bytes (DP, 2026-12-16, compiled on the dft profile): attained 3 and endpoint 5/2.
        head = b'BASE\n-- Big O Speedrun exact-bound target; generated from validated integers.\n'
        attained = (head + '''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound :
    \u2203 order solve W, DFTProgram order solve W \u2227
      (fun n : \u2115 => (W n : \u211d)) =O[atTop]
        (fun n : \u2115 => (n : \u211d) * Real.sqrt (Real.log (n : \u211d)) *
          Real.log (Real.log (n : \u211d)) ^ ((3 : \u211d) / 1)) := by
  sorry
'''.encode())
        endpoint = (head + '''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound :
    \u2203 order solve W, DFTProgram order solve W \u2227
      \u2200 e : \u211d, 0 < e \u2192
        (fun n : \u2115 => (W n : \u211d)) =O[atTop]
          (fun n : \u2115 => (n : \u211d) * Real.sqrt (Real.log (n : \u211d)) *
            Real.log (Real.log (n : \u211d)) ^ ((5 : \u211d) / 2 + e)) := by
  sorry
'''.encode())
        self.assertEqual(d.challenge_bytes(d.parse_body(body('loglogpow:3')), b'BASE'), attained)
        self.assertEqual(d.challenge_bytes(d.parse_body(body('loglogpow:5/2+')), b'BASE'), endpoint)
        self.assertIn(b'((0 : \xe2\x84\x9d) / 1 + e)', d.challenge_bytes(d.parse_body(body('loglogpow:0+')), b''))

    def test_submission_gate(self):
        # Over a rate leader: any k runs. Over a k leader: a smaller k, or attained at the same k, runs.
        rate = gate(OPEN + [('c6', '1/2', 'strict-upper-bound', {'rate_constant': '6'})])
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('loglogpow:1000+')), rate))
        lead = gate(OPEN + [('e52', '1/2', 'strict-upper-bound', k('5/2', 'endpoint'))])
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('loglogpow:5/2')), lead))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('loglogpow:249999/100000+')), lead))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('loglogpow:0+')), lead))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('loglogpow:5/2+')), lead))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('loglogpow:5/2+')), dict(lead, any_lean_verified_at_bound=False)))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('loglogpow:250001/100000')), lead))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('loglogpow:3')), lead))
        # An attained 2.0001 leader: an endpoint 2.00001 runs (exact k).
        attained = gate(OPEN + [('a', '1/2', 'strict-upper-bound', k('20001/10000', 'attained'))])
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('loglogpow:200001/100000+')), attained))

    def test_a_rate_or_plain_submission_does_not_beat_a_k_leader(self):
        record = gate(OPEN + [('e52', '1/2', 'strict-upper-bound', k('5/2', 'endpoint'))])
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('sqrtloglog:1/10000')), record))
        self.assertFalse(d.qualifies_for_run(d.parse_body(body('499/1000')), record))
        self.assertTrue(d.qualifies_for_run(d.parse_body(body('1/2')), record))

    def test_bad_k_on_the_board_fails(self):
        for extra in [k('5/2', 'open'), k('10/4', 'endpoint'), k('2.5', 'endpoint'), k(5, 'endpoint'), k('-1', 'endpoint'), k('0', 'attained'),
                      {'k_exponent': '5/2'}, {'k_relation': 'endpoint'}, dict(k('5/2', 'endpoint'), rate_constant='6')]:
            with self.assertRaises(ValueError, msg=extra):
                gate([('bad', '1/2', 'strict-upper-bound', extra)])

    def test_validate_refuses_k_off_the_dft_open_half(self):
        # validate.py is a script that checks the whole bundle when it runs; take its one check out of the source.
        tree = ast.parse((ROOT / 'validate.py').read_text())
        code = ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'check_k_exponent'], [])
        scope = {'Fraction': Fraction}
        exec(compile(code, 'validate.py', 'exec'), scope)
        check = scope['check_k_exponent']
        row = dict(id='r', score='1/2', score_relation='strict-upper-bound', k_exponent='5/2', k_relation='endpoint')
        check('exact-dft', row)
        check('exact-dft', dict(row, k_relation='attained'))
        check('exact-dft', dict(row, k_exponent='0'))
        check('3sum', dict(id='plain', score='1/2'))
        for slug, bad in [('3sum', row), ('integer-multiplication', row), ('exact-dft', dict(row, score_relation='attained')),
                          ('exact-dft', dict(row, score='1/3')), ('exact-dft', dict(row, k_exponent='10/4')),
                          ('exact-dft', dict(row, k_exponent='-1')), ('exact-dft', dict(row, k_exponent=2)),
                          ('exact-dft', dict(row, k_exponent='0', k_relation='attained')), ('exact-dft', dict(row, k_relation='open')),
                          ('exact-dft', dict(row, rate_constant='6')), ('exact-dft', dict(row, l_constant='1')),
                          ('exact-dft', {k: v for k, v in row.items() if k != 'k_relation'}),
                          ('exact-dft', {k: v for k, v in row.items() if k != 'k_exponent'})]:
            with self.assertRaises((AssertionError, ValueError, ZeroDivisionError), msg=(slug, bad)):
                check(slug, bad)


def body(bound):
    return f'### Problem\n\ndft\n\n### Repository URL\n\nhttps://github.com/example/proof\n\n### Commit SHA\n\n{"1" * 40}\n\n### Bound\n\n{bound}\n'


if __name__ == '__main__':
    unittest.main()
