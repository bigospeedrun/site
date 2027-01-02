"""The factor behind the power on 3SUM, APSP and Subset Sum (factor.py), the check of its field (validate.py), and the fixture that ties the TypeScript
port (src/lib/overhead.ts factorKey, factorOrder) to factor.py."""
import ast
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import factor
import overhead

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'src/lib/fixtures/factor.json'
REFUSED = ['', 'log', 'log^0', 'log^-0', 'log^-0+', '2^(-0+ log^1/2)', 'log^--1', '-log^1', 'log^-1.0', 'log^- 1', 'log^1.55', 'log^3/2', ' log^1', 'log^1\n',
           '2^(3 loglog)', '2^(-3 logloglog)', '2^(-3 log)', 'logloglog^2', '2^(- 3 log^1/2)', '2^(3 -log^1/2)', 'n^9/4 log^1', 'log^1 loglog^1', '1/log']


def check_factor():
    """validate.py runs on import, so take only this function from its source."""
    tree = ast.parse((ROOT / 'data/validate.py').read_text())
    body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'check_factor']
    names = {'factor': factor}
    exec(compile(ast.Module(body, []), 'validate.py', 'exec'), names)
    return names['check_factor']


class FactorTests(unittest.TestCase):
    def test_the_typescript_fixture_is_what_factor_py_gives(self):
        numbers = [Fraction(n) for n in ('1/10', '1', '99/10', '10', '100', '9900')]
        ranks = range(1, len(overhead.SHAPES) + 1)
        keys = sorted([(-r, -n) for r in ranks for n in numbers] + [factor.NONE] + [(r, n) for r in ranks for n in [Fraction(0), *numbers]])
        texts = [None if key == factor.NONE else factor.spell(key) for key in keys]
        self.assertEqual([factor.NONE if text is None else factor.parse(text) for text in texts], keys)
        self.assertEqual(json.loads(FIXTURE.read_text()), {'factors_best_first': texts, 'refused': REFUSED})
        for text in REFUSED:
            with self.assertRaises(ValueError, msg=text):
                factor.parse(text)

    def test_the_order_by_example(self):
        order = ['2^(-0.5 log^1/2)', 'log^-2', 'log^-1', 'loglog^-3', None, 'loglog^0+', 'loglog^3', 'log^0.1', 'log^1.5', '2^(3 log^1/2)', '2^(1 log/log*)']
        keys = [factor.NONE if text is None else factor.parse(text) for text in order]
        self.assertEqual(keys, sorted(keys))

    def test_the_check_of_the_field(self):
        check, row, claimed = check_factor(), {'id': 'a', 'kind': 'improvement', 'score_relation': 'attained', 'factor': 'log^-1'}, {'site_tier': 'claimed'}
        check('3sum', row, claimed)
        check('apsp', row, claimed)
        check('subset-sum', row, claimed)
        check('exact-dft', {'id': 'a'}, claimed)
        for slug, change, meta in [('exact-dft', {}, claimed), ('matrix-multiplication', {}, claimed), ('3sum', {}, {'site_tier': 'verified'}), ('3sum', {'kind': 'baseline'}, claimed),
                                   ('3sum', {'score_relation': 'strict-upper-bound'}, claimed), ('3sum', {'overhead': 'n^9/4'}, claimed)]:
            with self.assertRaises(AssertionError, msg=(slug, change)):
                check(slug, {**row, **change}, meta)
        with self.assertRaises(ValueError):
            check('3sum', {**row, 'factor': 'log^-0+'}, claimed)


if __name__ == '__main__':
    unittest.main()
