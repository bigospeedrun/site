"""The factor behind the power of a race on one power (Lead, 2027-01-02): the field `factor` of a row.

A row of 3SUM, APSP or Subset Sum states time O(N^score). With the field it states O(N^score * factor). The factor is one of the 203 shapes of
overhead.py with one number, and a minus sign makes it a division:

    log^1.5               (log n)^1.5
    log^-1                1 / log n
    loglog^3              (log log n)^3
    2^(-0.5 log^1/2)      1 / 2^(0.5 (log n)^(1/2))
    log^0+                (log n)^C for every C > 0

Here n is the size N of the power. On Subset Sum N is 2^n, so "log^2" is n^2 and "loglog^2" is (log n)^2; the page shows these.

At one score the order is, the best first: the largest division, the smaller ones, no factor, the small factors, the large ones. An open
endpoint (every exponent above the score) comes after all of them. Each factor has one spelling. A division has no "0+": a bound for every
C > 0 is then better than every division of its shape. Round the number so that the bound stays true: up for
a factor, down for a division (a proof of n^2/(log n)^1.58 is "log^-1.5"). src/lib/overhead.ts (factorKey, factorOrder) is the port of this file. The claims of
src/lib/other-bounds.json have the same field; factor.test.ts checks them.
"""
import re
from fractions import Fraction

import overhead

# The boards whose rows can have a factor.
BOARDS = ('3sum', 'apsp', 'subset-sum')
FORM = re.compile(rf'(?P<base>loglog|log)\^(?P<minus>-?)(?P<power>{overhead.NUMBER})|2\^\((?P<under>-?)(?P<c>{overhead.NUMBER}) (?P<shape>[^()]+)\)')
NONE = (0, Fraction(0))


def parse(text):
    """The key of a factor, the smaller the better: (rank, C), both negative for a division. No factor is NONE, "0+" is C = 0."""
    match = FORM.fullmatch(text) if isinstance(text, str) and len(text) <= 60 else None
    if match is None:
        raise ValueError(f'not a factor such as "log^1.5", "log^-1" or "2^(3 log^1/2)": {text!r}')
    name, number = match['shape'] or overhead.POWER_OF[match['base']], match['c'] or match['power']
    if name not in overhead.RANK or match['shape'] in overhead.POWER_OF.values():
        raise ValueError(f'not one of the {len(overhead.SHAPES)} shapes, or not in its short spelling: {text!r}')
    sign = -1 if match['minus'] or match['under'] else 1
    if sign < 0 and number == '0+':
        raise ValueError(f'a division needs a number: {text!r}')
    return sign * overhead.RANK[name], sign * Fraction(number.rstrip('+'))


def spell(key):
    """The one spelling of a key: parse(spell(key)) == key. NONE has no text."""
    rank, value = key
    text = overhead.spell('matrix-multiplication', (abs(rank), abs(value))).split(' ', 1)[1]
    return text if rank > 0 else text.replace('2^(', '2^(-', 1) if text.startswith('2^(') else text.replace('^', '^-', 1)
