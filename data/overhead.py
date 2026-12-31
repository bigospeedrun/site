"""The bounds of the matrix multiplication board: the full running time behind n^(9/4) (Nil, Ask 7fbff652, 2026-12-31).

A bound states work at most D * n^r * 2^(C * M(n)) for every size n, with one constant D. M is one of 203 fixed shapes, C a
positive number with two significant digits, or "0+" (the bound holds for every C > 0). A smaller shape is always better, then
a smaller C; "n^9/4" alone has no factor and is the best bound. All logarithms have base 2. Each bound has one spelling:

    n^9/4                          no factor
    n^9/4 2^(5 log*)               2^(5 log* n)
    n^9/4 loglog^3                 (log log n)^3
    n^9/4 log^1.5                  (log n)^1.5
    n^9/4 2^(0.7 log^1/2)          2^(0.7 (log n)^(1/2))
    n^9/4 2^(2 log^2/3 loglog^-1)  2^(2 (log n)^(2/3) / log log n)
    n^9/4 2^(1 log/logloglog)      n^(1 / log log log n)
    n^9/4 2^(0+ log/log*)          n^(C / log* n) for every C > 0

This file is the same in bigospeedrun/verifier (scripts/) and bigospeedrun/site (data/); the site's src/lib/overhead.ts is its
port. It uses no network and no file.
"""
import re
from fractions import Fraction

# The exponent r that each problem key accepts. The second key is closed and test-only: nobody has a proof at 9/4 yet, so the
# maintainer smoke tests the same parser, target and statement at the exponent 3 of the school method.
EXPONENTS = {'matrix-multiplication': Fraction(9, 4), 'matrix-multiplication-cubic': Fraction(3)}
LOG_POWERS = [Fraction(a) for a in ('0', '1/5', '1/4', '1/3', '1/2', '2/3', '3/4', '4/5', '1')]
LOGLOG_POWERS = sorted({Fraction(i, d) for d in (2, 3, 4) for i in range(-2 * d, 2 * d + 1)})
# Two significant digits: 0.1 to 9.9, 10 to 99, 100 to 990, 1000 to 9900. No second spelling (1.0, 0.10).
NUMBER = r'0\+|0\.[1-9]|[1-9](?:\.[1-9])?|[1-9][0-9]0{0,2}'
FORM = re.compile(rf'n\^(?P<r>[0-9/]+)(?: (?:(?P<base>loglog|log)\^(?P<power>{NUMBER})|2\^\((?P<c>{NUMBER}) (?P<shape>[^()]+)\)))?')


def _shapes():
    """(name, Lean term) of every shape, the best first."""
    result = [('log*', 'logStar'), ('logloglog', 'logLogLog')]
    for a in LOG_POWERS:
        for b in LOGLOG_POWERS:
            if (a == 0 and b <= 0) or (a == 1 and b >= 0):
                continue
            parts = [name if p == 1 else f'{name}^{p}' for name, p in (('log', a), ('loglog', b)) if p != 0]
            result.append((' '.join(parts), f'(logPower {_lean(a)} {_lean(b)})'))
    return result + [('log/logloglog', 'logOverLogLogLog'), ('log/log*', 'logOverLogStar')]


def _lean(value):
    return f'(({value.numerator} : ℝ) / {value.denominator})'


SHAPES = _shapes()
# The rank of a shape, from 1. Rank 0 is a bound with no factor.
RANK = {name: i for i, (name, _) in enumerate(SHAPES, 1)}
# 2^(C logloglog) is (log log n)^C and 2^(C loglog) is (log n)^C: these two shapes have only the short spelling.
POWER_OF = {'loglog': 'logloglog', 'log': 'loglog'}


def parse(problem, text):
    """The key (rank, C) of a bound text, a smaller key first: (0, 0) with no factor; "0+" is C = 0."""
    match = FORM.fullmatch(text) if isinstance(text, str) and len(text) <= 60 else None
    exponent = EXPONENTS[problem]
    if match is None or match['r'] != str(exponent):
        raise ValueError(f'a bound for {problem} is "n^{exponent}" or "n^{exponent}" with one factor, such as '
                         f'"n^{exponent} log^1.5" or "n^{exponent} 2^(3 log^1/2)"; the number has at most two significant digits')
    if match['base'] is None and match['shape'] is None:
        return 0, Fraction(0)
    name = match['shape'] or POWER_OF[match['base']]
    if name not in RANK:
        raise ValueError(f'"{name}" is not one of the {len(SHAPES)} shapes of this board')
    if match['shape'] in POWER_OF.values():
        short = next(base for base, shape in POWER_OF.items() if shape == name)
        raise ValueError(f'write "{short}^{match["c"]}" in place of "2^({match["c"]} {name})"')
    return RANK[name], Fraction((match['c'] or match['power']).rstrip('+'))


def spell(problem, key):
    """The one spelling of a key: parse(problem, spell(problem, key)) == key."""
    rank, value = key
    prefix = f'n^{EXPONENTS[problem]}'
    if rank == 0:
        return prefix
    name = SHAPES[rank - 1][0]
    number = '0+' if value == 0 else str(value) if value.denominator == 1 else str(float(value))
    base = next((base for base, shape in POWER_OF.items() if shape == name), None)
    return f'{prefix} {base}^{number}' if base else f'{prefix} 2^({number} {name})'


def target(problem, text):
    """The Lean target of a bound (challenges/matrix-multiplication/OverheadStatement.lean), from its parsed key only."""
    rank, value = parse(problem, text)
    exponent = _lean(EXPONENTS[problem])
    if rank == 0:
        claim = f'Attained {exponent}'
    elif value == 0:
        claim = f'BoundForEvery {exponent} {SHAPES[rank - 1][1]}'
    else:
        claim = f'Bound {exponent} {SHAPES[rank - 1][1]} {_lean(value)}'
    return f'open BigOSpeedrun.MatrixMultiplicationOverhead\n\ntheorem Race.bound : {claim} := by\n  sorry\n'


if __name__ == '__main__':
    import sys
    print(target('matrix-multiplication', sys.argv[1]), end='')
