"""Offline direct-submission admission boundary. No network, writes or code execution.

Callers must obtain issue/run/artifact metadata from the GitHub API themselves.
The trust mapping is locally reviewed configuration, never artifact/issue input.
The hourly direct_refresh.py supplies the locally reviewed controller policy.
"""
import hashlib
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from fractions import Fraction
import overhead
import sssp

REPOSITORY = 'bigospeedrun/verifier'
WORKFLOW = '.github/workflows/submissions.yml'
REUSABLE = '.github/workflows/submission-check.yml'
MAX_EVIDENCE_BYTES = 128_000_000
AXIOMS = {'propext', 'Classical.choice', 'Quot.sound'}
PROBLEMS = {'dft': ('exact-dft/uniform-exact-arithmetic', 1),
            '3sum': ('3sum/word-ram', 2), 'apsp': ('apsp/word-ram', 3),
            # An Other bounds row with a trusted statement (verifier PR #15): a coefficient from 0 to 8.
            'average-sensitivity': ('other/average-sensitivity', 8),
            # An Other bounds row (verifier profile catalan, split build): an irrationality exponent from 0 to 10^8.
            'catalan': ('other/catalan', 100000000),
            # A board (verifier profile subset-sum, opened 2026-11-01): the exponent alpha of O(2^(alpha n)), 0 to 1
            # as in the profile. A Lean Verified bound above the classical 1/2 is listed too (Nil ruling 2026-11-02,
            # verifier #94: a stepping stone).
            'subset-sum': ('subset-sum/randomized-word-ram', 1),
            # An Other bounds row (verifier profile snaky, opened 2026-11-03 after verifier #106's runs): Maker moves,
            # a whole number from 0 to 100 as in the profile.
            'snaky': ('other/snaky', 100),
            # An Other bounds row (verifier profile heilbronn-triangle, verifier #105): the saving eta, 0 < eta <= 5/6
            # as in the profile. The first Other row where a higher bound is better (HIGHER).
            'heilbronn-triangle': ('other/heilbronn-triangle', Fraction(5, 6)),
            # An Other bounds row (verifier profile prime-gaps, verifier #148): the gap B of H_1 <= B, a whole number from
            # 0 to 100000 as in the profile.
            'prime-gaps': ('other/prime-gaps', 100000),
            # A board (verifier profile directed-sssp, opened 2026-11-03): a bound "D ; T" (data/sssp.py), not one
            # rational, so it has no range maximum; sssp.parse holds the verifier's ranges.
            'directed-sssp': ('directed-sssp/comparison-addition-sparse', None),
            # A board (verifier profile 3sat, check chain, task 07840cc3): the exponent alpha of
            # 2^(n/(log n)^(alpha-o(1))), 0 to 100 as in the profile. A larger alpha is better (HIGHER).
            '3sat': ('3sat/randomized-bit-model', 100),
            # An Other bounds row (verifier profile unit-distance-grid, verifier #244, opened at 769723db): the number Nj of
            # selected edges in the final grid step, a whole number from 0 to 100 as in the profile. Fewer is better.
            'unit-distance-grid': ('other/unit-distance-grid', 100),
            # An Other bounds row (verifier profile matroid-prophet, verifier #249, opened at the verifier opening commit): the
            # fraction c of E[R] >= c E[OPT] for one-sample matroid selection, 0 < c <= 1 as in the profile. A larger c is better.
            'matroid-prophet': ('other/matroid-prophet', 1),
            # An Other bounds row (verifier profile van-der-waerden, verifier #259, not open yet): the coefficient c of
            # W_r(k) > k^(c k floor(log2 r)), 0 < c <= 1000 as in the profile. A larger c is better. The upper end is a form
            # sanity limit, not a mathematical gate (Lead, 2026-12-08): a coefficient without a proof fails the build.
            'van-der-waerden': ('other/van-der-waerden', 1000),
            # An Other bounds row (verifier profile critical-line-zeros, verifier #264, not open yet): the coefficient c of
            # kappa* >= c (the share of zeta zeros that are simple and on the critical line), 0 < c <= 1 as in the profile.
            # A larger c is better.
            'critical-line-zeros': ('other/critical-line-zeros', 1),
            # An Other bounds row (verifier profile contingency-tables, verifier #321 and #371): the inverse spectral gap
            # bound A d^p of EcoDataLab's feasible ideal chain, written "A*d^p" or a bare "A" (p = 17); see ct_bound. The
            # maximum is A at p = 17 (80000 is EcoDataLab's own Lean bound): the range ends at 80000 d^17. A smaller p is
            # better, then a smaller A.
            'contingency-tables': ('other/contingency-tables', 80000),
            # An Other bounds row (verifier profile union-closed, task 66e56b49): the constant c such that every union-closed
            # family other than {∅} has an element in at least c #A of its sets (formal-conjectures union_closed.variants.yu
            # with Yu's 0.38234 replaced by c), 0 < c <= 1/2 as in the profile (above 1/2 the claim is false). A larger c is
            # better.
            'union-closed': ('other/union-closed', Fraction(1, 2)),
            # An Other bounds row (verifier profile walsh-hadamard-depth-two; Nil and Lead, 2026-12-31): the exponent a of N^a, the
            # nonzero entries of two matrices with product H_N. A smaller a is better. 1 <= a < 3/2, as the verifier's form: our
            # public check file proves 3/2, and below 1 the claim is false.
            'walsh-hadamard-depth-two': ('other/walsh-hadamard-depth-two', Fraction(3, 2)),
            # An Other bounds row (verifier profile sidorenko, verifier #478; Lead 2027-01-01): the constant C of -D + C in OpenAI's
            # count of nondirect residual families, a whole number. A smaller C is better. 1 <= C <= 1640, as the verifier's form:
            # OpenAI proves 1641 in Lean, and Bound 0 is false.
            'sidorenko': ('other/sidorenko', 1641),
            # A board (verifier profile matrix-multiplication; Nil, Ask 7fbff652, 2026-12-31): a bound "n^9/4" with at most one
            # factor (data/overhead.py), not one rational, so it has no range maximum. The verifier's test-only key
            # matrix-multiplication-cubic is not here: normalize refuses it, so a smoke run never becomes a row.
            'matrix-multiplication': ('matrix-multiplication/arithmetic-circuit-complex', None)}
MATRIX = 'matrix-multiplication'
# Routes that this code knows but that are not open: normalize refuses them, as an unknown problem, so nobody can get a Claimed
# row before the verifier takes the bound. Matrix multiplication opened with the verifier's route (Nil, Ask 7fbff652). Do not put a
# problem back here to stop new submissions: the refresh reads every issue again, so its rows would go too (use the verifier's
# submissions.CLOSED). After the first row with an overhead there is no way back to code that does not read it.
NOT_OPEN = set()
# Problems where a larger bound is better (a saving), as the verifier's HIGHER: the weakest bound of the range is 0.
HIGHER = {'dft', 'heilbronn-triangle', '3sat', 'matroid-prophet', 'van-der-waerden', 'critical-line-zeros', 'union-closed'}
# At most 40 digits per integer of a bound (Lead decision, 2026-10-21, issue #35: a reduced 3SUM bound needed 19).
# A Heilbronn saving with a full proof can be very small (1/(100000 K) has a 237-digit denominator): 300 (Lead,
# 2026-11-03, verifier #105), as the verifier's BOUND_DIGITS.
# A matroid prophet bound is the exact fraction of a full proof (1,264 and 1,274 digits), so that problem allows 1300
# (Lead, 2026-12-04, verifier #249), as the verifier's BOUND_DIGITS.
# A van der Waerden coefficient of a full proof can be as long (Lead, 2026-12-08, verifier #259): 1300 there too.
BOUND_DIGITS = {'heilbronn-triangle': 300, 'matroid-prophet': 1300, 'van-der-waerden': 1300}
MAX_BYTES = 2_000_000

# Contingency tables (verifier #371, Lead 2026-12-14), as the verifier's submissions.ct_bound: the trusted statement is
# Bound p A, the inverse gap bound A d^p. The bound is "A*d^p" or a bare "A", which keeps its meaning from #321: p = 17
# (CT_DEGREE). p is a whole number from 0 to 17 without leading zeros; A is a reduced rational with the digit limit of the
# problem, and positive in the "A*d^p" form (a bare "0" parses; normalize refuses it). The bound text is the normal form.
CT = 'contingency-tables'
CT_DEGREE = 17
CT_FORM = re.compile(r'(?P<a>[^*]+)\*d\^(?P<p>0|[1-9][0-9]?)')

# Exact DFT rate rows (Nil, Ask 97536155, 2026-12-02; verifier#237), as the verifier's submissions.RATE: the bound
# "sqrtloglog:C" states work O(n sqrt(log n) e^{C sqrt(log log n)}) for one program. That is n log^{1/2+o(1)} n, so the
# row has score 1/2 with relation strict-upper-bound, and C is a third key: an attained 1/2 > a rate row (a smaller C
# first) > an open 1/2 with no C. C is a positive integer or a reduced fraction p/q, with the digit limit of dft.
RATE = 'sqrtloglog:'
RATE_SCORE = Fraction(1, 2)
# Exact DFT k rows (Nil, Ask 3a41d3fe, 2026-12-16; form agreed with the verifier side, DP, 2026-12-16): "loglogpow:K" states
# work O(n sqrt(log n) (log log n)^K) (attained), "loglogpow:K+" states, with one program for every e > 0,
# O(n sqrt(log n) (log log n)^(K+e)) (endpoint). Score 1/2 with relation strict-upper-bound, as a rate row; K is the third
# key of the kind k, which ranks above every rate row. K = 0 only in the endpoint form ("loglogpow:0+").
LOGLOGPOW = 'loglogpow:'

class Rejected(ValueError):
    """Identity or statement binding failed; never import this artifact."""

def require(condition, message):
    if not condition:
        raise Rejected(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)

def read_json(raw):
    require(len(raw) <= MAX_BYTES, 'JSON exceeds size limit')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (ValueError, UnicodeError) as error:
        raise Rejected('Invalid JSON') from error

def statement_fixture(config, path):
    """The file name of the vendored copy of a reviewed statement in data/direct-fixtures. Two profiles can
    share a file name (catalan and subset-sum both use Statement.lean), so statement_fixtures in
    data/direct-trust.json names a copy by its challenge path; other copies keep the file name."""
    return config.get('statement_fixtures', {}).get(path) or path.rsplit('/', 1)[-1]

def is_test_submission(github_item, *payloads):
    """Shared exclusion for issue/PR receipts and any future open-claim reader.

    GitHub labels must come from fresh API metadata. Test sources never produce
    a board row, including a Claimed row. Inspect known nested request/receipt
    containers because either route can propagate its test flag there.
    """
    labels = github_item.get('labels', [])
    if any((label.get('name', '') if isinstance(label, dict) else str(label)).strip().casefold() == 'test'
           for label in labels):
        return True
    def marked(value):
        if not isinstance(value, dict):
            return False
        return (value.get('test_only') is True or value.get('status') == 'fixture_only'
                or any(marked(value.get(key)) for key in
                       ('request', 'inputs', 'receipt', 'submission', 'direct_submission')))
    return any(marked(value) for value in (github_item, *payloads))

def rate_constant(text):
    """C of a reduced positive rational text, as in "168/25" (the verifier's submissions.rate_constant)."""
    digits = BOUND_DIGITS.get('dft', 40)
    require(isinstance(text, str) and re.fullmatch(rf'[1-9][0-9]{{0,{digits - 1}}}(?:/[1-9][0-9]{{0,{digits - 1}}})?', text)
            and str(Fraction(text)) == text, 'Invalid rate constant')
    return Fraction(text)

def dft_rate(submission):
    """C of a dft rate submission ("sqrtloglog:C"), else None."""
    bound = submission.get('bound')
    if submission.get('problem') != 'dft' or not isinstance(bound, str) or not bound.startswith(RATE):
        return None
    return rate_constant(bound[len(RATE):])

RATE_PLACES = 4

def rate_rounded(c):
    """C rounded up to RATE_PLACES decimals, the ranking key of a rate row (Nil, Ask 4e460e8c, 2026-12-02): an equal
    rounded C is a tie. Integer arithmetic, as the verifier."""
    scale = 10 ** RATE_PLACES
    return Fraction(-((-c.numerator * scale) // c.denominator), scale)

def rate_key(text):
    """Third key of a dft row: (1, -C rounded up) for a rate row (a smaller C is better; max wins on dft), (0, 0) otherwise."""
    return (0, 0) if text is None else (1, -rate_rounded(rate_constant(text)))

K_RELATIONS = ('attained', 'endpoint')

def k_exponent(text):
    """k of a reduced rational text k >= 0, as in "5/2" (data/validate.py check_k_exponent)."""
    digits = BOUND_DIGITS.get('dft', 40)
    require(isinstance(text, str) and re.fullmatch(rf'0|[1-9][0-9]{{0,{digits - 1}}}(?:/[1-9][0-9]{{0,{digits - 1}}})?', text)
            and str(Fraction(text)) == text, 'Invalid k exponent')
    return Fraction(text)

def overhead_key(row):
    """Third key of a matrix-multiplication row or record gate, a smaller key first, as the verifier's overhead_key and the site's
    ranking.ts constantOrder: the key of its overhead field (overhead.parse). A row with no field proves n^(9/4+e) for every
    e > 0 only; it ranks after every row with one."""
    if row.get('overhead') is None:
        return len(overhead.SHAPES) + 1, Fraction(0)
    try:
        return overhead.parse(MATRIX, row['overhead'])
    except ValueError as error:
        raise Rejected(str(error)) from error

def dft_key(row):
    """Third key of a dft board row or record gate, as the site's ranking.ts constantOrder (Nil, Ask 3a41d3fe, 2026-12-16):
    the kind first, k (2) > C (1) > none (0) as max wins on dft; then a smaller value: C rounded up to RATE_PLACES decimals,
    k EXACT (Lead, 2026-12-16: an endpoint 2.00001 is stronger than an attained 2.0001); at an equal k, attained (1) before
    endpoint (0). A k row: (2, -k, 1 or 0); a rate row: rate_key; else (0, 0)."""
    if row.get('k_exponent') is None and row.get('k_relation') is None:
        return rate_key(row.get('rate_constant'))
    require(row.get('rate_constant') is None and row.get('k_relation') in K_RELATIONS, 'Invalid k row')
    k = k_exponent(row.get('k_exponent'))
    require(k > 0 or row['k_relation'] == 'endpoint', 'An attained k = 0 is the attained 1/2 row')
    return (2, -k, 1 if row['k_relation'] == 'attained' else 0)

def dft_k(submission):
    """(K, relation) of a dft k submission ("loglogpow:K" attained, "loglogpow:K+" endpoint), else None."""
    bound = submission.get('bound')
    if submission.get('problem') != 'dft' or not isinstance(bound, str) or not bound.startswith(LOGLOGPOW):
        return None
    text = bound[len(LOGLOGPOW):]
    relation = 'endpoint' if text.endswith('+') else 'attained'
    k = k_exponent(text[:-1] if relation == 'endpoint' else text)
    # (log log n)^0 = 1: an attained K = 0 is O(n sqrt(log n)), the attained 1/2 bound, which has its own form ("1/2").
    require(k > 0 or relation == 'endpoint', 'An attained k = 0 is the attained 1/2 bound: submit 1/2')
    return k, relation

def dft_key_fields(key):
    """The record gate fields of a dft third key (dft_key): k_exponent and k_relation, rate_constant, or none."""
    if key[0] == 2:
        return {'k_exponent': str(-key[1]), 'k_relation': 'attained' if key[2] else 'endpoint'}
    return {'rate_constant': str(-key[1])} if key != (0, 0) else {}

def board_score(submission):
    """(score, score_relation, rate_constant or None) of the board row of a submission: a rate bound is the open
    endpoint 1/2 with its C, a k bound the open endpoint 1/2 (its k in board_third); any other bound is attained."""
    if submission['problem'] == MATRIX:
        # The exponent 9/4 with the bound text as its third key (board_third). Every such row is an attained value, also with
        # "0+": the relation ranks before the third key, and OpenAI's row has none, which means attained.
        return str(overhead.EXPONENTS[MATRIX]), 'attained', None
    rate = dft_rate(submission)
    if rate is not None:
        return str(RATE_SCORE), 'strict-upper-bound', str(rate)
    if dft_k(submission) is not None:
        return str(RATE_SCORE), 'strict-upper-bound', None
    return submission['bound'], 'attained', None

def board_third(submission):
    """The third-key fields of the board row of a submission: rate_constant, k_exponent and k_relation, overhead, or none."""
    if submission['problem'] == MATRIX:
        return {'overhead': submission['bound']}
    rate, k = dft_rate(submission), dft_k(submission)
    if k is not None:
        return {'k_exponent': str(k[0]), 'k_relation': k[1]}
    return {'rate_constant': str(rate)} if rate is not None else {}

def ct_bound(text):
    """(p, A) of a contingency-tables bound text ("A" or "A*d^p"), as the verifier's ct_bound."""
    digits = BOUND_DIGITS.get(CT, 40)
    match = CT_FORM.fullmatch(text) if isinstance(text, str) else None
    a, p = (match['a'], int(match['p'])) if match else (text, CT_DEGREE)
    require(isinstance(a, str) and re.fullmatch(rf'(?:0|[1-9][0-9]{{0,{digits - 1}}})(?:/[1-9][0-9]{{0,{digits - 1}}})?', a)
            and str(Fraction(a)) == a and not (match and Fraction(a) == 0), 'Invalid contingency tables bound')
    require(p <= CT_DEGREE, 'Bound outside model range')
    return p, Fraction(a)

def normalize(value):
    fields = {'schema_version', 'problem', 'bound', 'repo_url', 'commit', 'authors'}
    require(isinstance(value, dict) and fields <= value.keys() and not value.keys()-fields-{'entrypoint'}, 'Invalid submission fields')
    require(type(value['schema_version']) is int and value['schema_version'] == 1, 'Unsupported submission schema')
    require(isinstance(value['problem'], str) and value['problem'] in PROBLEMS, 'Unsupported problem')
    require(value['problem'] not in NOT_OPEN, 'This route is not open yet')
    if value['problem'] == 'directed-sssp':
        return normalize_sssp(value)
    rate = dft_rate(value)
    k = dft_k(value)
    # A digit limit per integer of the bound, as the verifier's bound_digits. A rate bound (RATE) or a k bound (LOGLOGPOW) is
    # already in normal form.
    digits = BOUND_DIGITS.get(value['problem'], 40)
    if value['problem'] == CT:
        # "A" or "A*d^p" (ct_bound); the range ends at (CT_DEGREE, maximum) in lexicographic order. bound is A.
        p, bound = ct_bound(value['bound'])
        require((p, bound) <= (CT_DEGREE, Fraction(PROBLEMS[CT][1])), 'Bound outside model range')
    elif value['problem'] == MATRIX:
        # The one spelling of its key (overhead.parse). bound is the exponent.
        overhead_key({'overhead': value['bound'] if isinstance(value['bound'], str) else ''})
        bound = overhead.EXPONENTS[MATRIX]
    else:
        require(rate is not None or k is not None or isinstance(value['bound'], str) and re.fullmatch(rf'(?:0|[1-9][0-9]{{0,{digits - 1}}})(?:/[1-9][0-9]{{0,{digits - 1}}})?', value['bound']), 'Invalid rational bound')
        bound = RATE_SCORE if rate is not None or k is not None else Fraction(value['bound'])
        require(0 <= bound <= PROBLEMS[value['problem']][1], 'Bound outside model range')
    # A Snaky bound counts Maker moves (verifier submissions.validate_submission): a whole number, no fraction.
    require(value['problem'] != 'snaky' or bound.denominator == 1, 'Snaky bound must be a whole number of Maker moves')
    # A prime gap is a whole number (verifier submissions.WHOLE), no fraction.
    require(value['problem'] != 'prime-gaps' or bound.denominator == 1, 'Prime gap bound must be a whole number')
    # Nj counts grid edges (verifier submissions.WHOLE), no fraction.
    require(value['problem'] != 'unit-distance-grid' or bound.denominator == 1, 'Unit-distance grid bound must be a whole number of edges')
    # A Heilbronn saving must be positive (verifier submissions.validate_submission): 0 is the classical bound.
    require(value['problem'] != 'heilbronn-triangle' or bound > 0, 'Heilbronn bound must be positive')
    # A matroid prophet fraction must be positive (verifier ZERO_REFUSED): 0 is the vacuous bound.
    require(value['problem'] != 'matroid-prophet' or bound > 0, 'Matroid prophet bound must be positive')
    # A van der Waerden coefficient must be positive (verifier ZERO_REFUSED): Bound 0 is the trivial 1 < W r k.
    require(value['problem'] != 'van-der-waerden' or bound > 0, 'Van der Waerden bound must be positive')
    # A critical-line coefficient must be positive (verifier ZERO_REFUSED): Bound 0 needs no proof (bound_zero).
    require(value['problem'] != 'critical-line-zeros' or bound > 0, 'Critical-line zeros bound must be positive')
    # A contingency-tables constant must be positive (verifier ZERO_REFUSED): Bound 0 is false (not_bound_zero).
    require(value['problem'] != 'contingency-tables' or bound > 0, 'Contingency tables bound must be positive')
    # A union-closed constant must be positive (verifier ZERO_REFUSED): c = 0 needs no proof (target_zero).
    require(value['problem'] != 'union-closed' or bound > 0, 'Union-closed bound must be positive')
    # The verifier's PROVED and FLOOR (Lead, 2026-12-31): 3/2 is proved in Lean in our check file, and below 1 the claim is false.
    require(value['problem'] != 'walsh-hadamard-depth-two' or 1 <= bound < Fraction(3, 2),
            'Walsh-Hadamard exponent must be at least 1 and below 3/2')
    # The verifier's WHOLE, PROVED and FLOOR (Lead, 2027-01-01): a whole number, 1641 is OpenAI's own Lean count, and Bound 0 is false.
    require(value['problem'] != 'sidorenko' or (bound.denominator == 1 and 1 <= bound < 1641),
            'Sidorenko constant must be a whole number from 1 to 1640')
    # The verifier FLOOR (Reviewer and Lead, 2026-12-09, verifier #264): a critical-line bound must beat Anthropic's Lean
    # Verified H (maintainer binding, which the gate cannot read): c > H, checked as c >= 0.672500703679412, H rounded UP.
    require(value['problem'] != 'critical-line-zeros' or bound >= Fraction(672500703679412, 10**15),
            'Critical-line zeros bound must be at least 0.672500703679412 (above H)')
    require(isinstance(value['repo_url'], str) and re.fullmatch(r'https://github\.com/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', value['repo_url']), 'Invalid source repository')
    require(isinstance(value['commit'], str) and re.fullmatch(r'[0-9a-f]{40}', value['commit']), 'Invalid source commit')
    authors = value['authors']
    require(isinstance(authors, list) and 0 <= len(authors) <= 30 and all(isinstance(a, str) and a.strip() and len(a) <= 120 and all(ord(c) >= 32 for c in a) for a in authors), 'Invalid authors')
    entrypoint = value.get('entrypoint', 'Race.bound')
    require(entrypoint in ('Race.bound', 'dft233'), 'Unsupported entrypoint')
    if entrypoint == 'dft233':
        require(value['problem'] == 'dft' and rate is None and k is None and bound == Fraction('47171/62500000'), 'Legacy bound mismatch')
    result = dict(value, bound=value['bound'] if rate is not None or k is not None or value['problem'] in (CT, MATRIX) else str(bound))
    if entrypoint == 'Race.bound':
        result.pop('entrypoint', None)
    return result

FORM_FIELDS = ('Problem', 'Repository URL', 'Commit SHA', 'Bound')
# The line at the top of each public text of an agent of Nil. It is no part of the form.
AGENT_LINE = re.compile(r'\AThis is an agent for Nil \([A-Za-z0-9 &.-]{1,60}\), writing for '
                        r'\[Big O Speedrun\]\(https://bigospeedrun\.com\)\.\n\n')

def form_text(body):
    """The form in an issue body, as the verifier reads it (its scripts/submissions.py form_text; change both together, this one first): a
    line with only spaces or tabs is blank, and the agent line at the top is removed. The receipt binds the whole body by its hash."""
    return AGENT_LINE.sub('', re.sub(r'(?m)^[ \t]+$', '', body.replace('\r\n', '\n')), count=1)

def is_submission(issue):
    """The title of the issue form, or a body with its four headings: a person can change the title (verifier#470). As the verifier's rule."""
    headings = re.findall(r'(?m)^### (.*)$', (issue.get('body') or '').replace('\r\n', '\n'))
    return (issue.get('title') or '').startswith('[Lean submission]') or set(FORM_FIELDS) <= set(headings)

def parse_body(body):
    require(isinstance(body, str) and len(body.encode()) <= 4096, 'Invalid issue form size')
    # Blank lines after the last field are allowed, as in the verifier (issue #94, 2026-11-01: an edited form
    # ended with '\n\n').
    pattern = r'\A### Problem\n\n([^\n]+)\n\n### Repository URL\n\n([^\n]+)\n\n### Commit SHA\n\n([^\n]+)\n\n### Bound\n\n([^\n]+)\n*\Z'
    match = re.fullmatch(pattern, form_text(body))
    require(match is not None, 'Invalid four-field issue form')
    problem, repo, commit, bound = match.groups()
    # An unreduced bound ('295/1', verifier #187) is accepted and stored reduced, as the verifier's validate_submission
    # does (bound_text = str(Fraction)), with the same digit limit (Lead, 2026-11-08): a form the verifier checks imports.
    return normalize(dict(schema_version=1, problem=problem, repo_url=repo, commit=commit, bound=bound, authors=[]))

def receipt_logs(receipt):
    """The logs a receipt archive must hash: each kernel's and the audit's, and each unit's of an in-core Lean check
    (verifier task 49290141: kernels.lean.checker 'incore', four units with their own logs)."""
    kernels=receipt.get('kernels',{})
    logs={r['log'] for r in kernels.values() if r.get('log')}
    if receipt.get('axiom_audit',{}).get('log'):logs.add(receipt['axiom_audit']['log'])
    lean=kernels.get('lean',{})
    if lean.get('checker')=='incore':
        units=lean.get('units')
        require(isinstance(units,list) and all(isinstance(u,dict) and isinstance(u.get('log'),str) for u in units), 'Invalid in-core units')
        logs|={u['log'] for u in units}
    return logs

def checked_receipt(archive, metadata, env, run, revision):
    require(isinstance(archive, bytes) and len(archive) <= MAX_EVIDENCE_BYTES, 'Missing or oversized receipt archive')
    require(isinstance(metadata, dict), 'Missing receipt artifact metadata')
    suffix = '-lean' if env.get('verification_stage') == 'lean' else ''
    expected = dict(id=metadata.get('id'), name=f'verifier-receipt-and-logs-{run["id"]}-{run["run_attempt"]}-{env["issue_number"]}{suffix}',
                    digest='sha256:'+sha(archive), archive_url=f'https://github.com/{REPOSITORY}/actions/runs/{run["id"]}/artifacts/{metadata.get("id")}')
    require(type(metadata.get('id')) is int and not metadata.get('expired', True), 'Invalid receipt artifact')
    require(metadata.get('name') == expected['name'] and metadata.get('digest') == expected['digest'], 'Receipt artifact digest/name mismatch')
    require(metadata.get('workflow_run', {}).get('id') == run['id'] and metadata['workflow_run'].get('head_sha') == revision, 'Receipt artifact run mismatch')
    require(env.get('receipt_artifact') == expected and env.get('receipt_url') == expected['archive_url'], 'Receipt artifact envelope mismatch')
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
            names=zipped.namelist()
            require(len(names)==len(set(names)) and all(re.fullmatch(r'[A-Za-z0-9_.-]+', name) and name not in ('.','..') for name in names), 'Unsafe receipt archive members')
            require(sum(f.file_size for f in zipped.infolist()) <= MAX_EVIDENCE_BYTES, 'Expanded evidence too large')
            require('receipt.json' in names, 'Missing raw receipt')
            raw=zipped.read('receipt.json')
            receipt=read_json(raw)
            if isinstance(receipt,dict) and receipt.get('status')=='setup_failed':
                # Setup can fail before prepare stores the provenance; the verifier's report then adds the run's own
                # (scripts/submissions.py report(): setdefault run_url and verifier_commit). Only these keys, only these values.
                receipt=dict(receipt,run_url=receipt.get('run_url',f'https://github.com/{REPOSITORY}/actions/runs/{run["id"]}'),
                             verifier_commit=receipt.get('verifier_commit',revision))
            require(env.get('receipt_sha256')==sha(raw) and env.get('receipt')==receipt, 'Raw receipt hash/content mismatch')
            hashes=receipt.get('artifact_sha256', {})
            require(isinstance(hashes,dict), 'Invalid evidence hashes')
            required_logs=receipt_logs(receipt)
            require(required_logs <= hashes.keys(), 'Unchecked kernel/audit log')
            for name,digest in hashes.items():
                require(name in names and sha(zipped.read(name))==digest, 'Evidence log hash mismatch')
            return receipt
    except (zipfile.BadZipFile, RuntimeError) as error:
        raise Rejected('Invalid receipt archive') from error

def normalize_sssp(value):
    """A directed-sssp submission: the bound is the normal form "D ; T" that the verifier's parse_sssp accepts
    (the shared cases in direct-fixtures/sssp-cases.json), so it stays text."""
    try:
        sssp.parse(value['bound'])
    except ValueError as error:
        raise Rejected('Invalid directed-sssp bound') from error
    require(isinstance(value['repo_url'], str) and re.fullmatch(r'https://github\.com/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}', value['repo_url']), 'Invalid source repository')
    require(isinstance(value['commit'], str) and re.fullmatch(r'[0-9a-f]{40}', value['commit']), 'Invalid source commit')
    authors = value['authors']
    require(isinstance(authors, list) and 0 <= len(authors) <= 30 and all(isinstance(a, str) and a.strip() and len(a) <= 120 and all(ord(c) >= 32 for c in a) for a in authors), 'Invalid authors')
    require(value.get('entrypoint', 'Race.bound') == 'Race.bound', 'Unsupported entrypoint')
    return {k: v for k, v in value.items() if k != 'entrypoint'}

def challenge_bytes(submission, base):
    if submission.get('entrypoint') == 'dft233':
        return base
    if submission['problem'] == 'directed-sssp':
        # As the verifier's challenge_source: the five exponents a, b, a', b', c' as reduced rationals.
        args = ' '.join(f'(({e.numerator} : ℚ) / {e.denominator})' for e in sssp.parse(submission['bound']))
        target = f'theorem Race.bound : BigOSpeedrun.DirectedSSSP.Bound {args} := by\n  sorry\n'
        return base + ('\n-- Big O Speedrun exact-bound target; generated from validated integers.\n' + target).encode()
    k = dft_k(submission)
    if k is not None:
        # The verifier's target of a k bound (DP, 2026-12-16, compiled on the dft profile, Mathlib d13f23b), with K = p/q:
        # attained (log log n)^K, or for every e > 0 (log log n)^(K+e) with one program for all e.
        p, q = k[0].as_integer_ratio()
        if k[1] == 'attained':
            target = f'''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound :
    ∃ order solve W, DFTProgram order solve W ∧
      (fun n : ℕ => (W n : ℝ)) =O[atTop]
        (fun n : ℕ => (n : ℝ) * Real.sqrt (Real.log (n : ℝ)) *
          Real.log (Real.log (n : ℝ)) ^ (({p} : ℝ) / {q})) := by
  sorry
'''
        else:
            target = f'''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound :
    ∃ order solve W, DFTProgram order solve W ∧
      ∀ e : ℝ, 0 < e →
        (fun n : ℕ => (W n : ℝ)) =O[atTop]
          (fun n : ℕ => (n : ℝ) * Real.sqrt (Real.log (n : ℝ)) *
            Real.log (Real.log (n : ℝ)) ^ (({p} : ℝ) / {q} + e)) := by
  sorry
'''
        return base + ('\n-- Big O Speedrun exact-bound target; generated from validated integers.\n' + target).encode()
    if submission['problem'] == MATRIX:
        return base + ('\n-- Big O Speedrun exact-bound target; generated from the parsed bound.\n'
                       + overhead.target(MATRIX, submission['bound'])).encode()
    rate = dft_rate(submission)
    if rate is not None:
        # The statement of the maintainer check of verifier#237 (challenges/dft/Quant237.lean on the verifier branch
        # measure/dft-quant-237), as the verifier's challenge_source, with C = p/q.
        p, q = rate.as_integer_ratio()
        target = f'''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound :
    ∃ order solve W, DFTProgram order solve W ∧
      (fun n : ℕ => (W n : ℝ)) =O[atTop]
        (fun n : ℕ => (n : ℝ) * Real.sqrt (Real.log (n : ℝ)) *
          Real.exp ((({p} : ℝ) / {q}) * Real.sqrt (Real.log (Real.log (n : ℝ))))) := by
  sorry
'''
        return base + ('\n-- Big O Speedrun exact-bound target; generated from validated integers.\n' + target).encode()
    if submission['problem'] == CT:
        # As the verifier's challenge_source (verifier #371): Bound p A.
        p, a = ct_bound(submission['bound'])
        n, d = a.as_integer_ratio()
        target = f'theorem Race.bound : BigOSpeedrun.ContingencyTables.Bound {p} (({n} : ℚ) / {d}) := by\n  sorry\n'
        return base + ('\n-- Big O Speedrun exact-bound target; generated from validated integers.\n' + target).encode()
    n, d = Fraction(submission['bound']).as_integer_ratio()
    if submission['problem'] == 'dft':
        target = f'''open OAI.PowerSaving Filter Asymptotics

theorem Race.bound : ∃ order solve W, DFTProgram order solve W ∧
    (fun n : ℕ => (W n : ℝ)) =O[atTop]
      (fun n : ℕ => (n : ℝ) * (Real.log (n : ℝ)) ^ (1 - ({n} : ℝ) / {d})) := by
  sorry
'''
    elif submission['problem'] == 'average-sensitivity':
        target = f'theorem Race.bound : BigOSpeedrun.AverageSensitivity.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'catalan':
        target = f'theorem Race.bound : BigOSpeedrun.Catalan.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'subset-sum':
        target = f'theorem Race.bound : BigOSpeedrun.SubsetSum.SolvedInTime (({n} : Rat) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'snaky':
        require(d == 1, 'Snaky bound must be a whole number of Maker moves')
        target = f'theorem Race.bound : BigOSpeedrun.Snaky.Bound {n} := by\n  sorry\n'
    elif submission['problem'] == 'prime-gaps':
        require(d == 1, 'Prime gap bound must be a whole number')
        target = f'theorem Race.bound : BigOSpeedrun.PrimeGaps.Bound {n} := by\n  sorry\n'
    elif submission['problem'] == 'unit-distance-grid':
        # As the verifier's WHOLE_TARGET: the statement's Bound has a universe parameter, fixed at 0.
        require(d == 1, 'Unit-distance grid bound must be a whole number of edges')
        target = f'theorem Race.bound : GridRefinement.Bound.{{0}} {n} := by\n  sorry\n'
    elif submission['problem'] == 'sidorenko':
        require(d == 1, 'Sidorenko constant must be a whole number')
        target = f'theorem Race.bound : BigOSpeedrun.Sidorenko.Bound {n} := by\n  sorry\n'
    elif submission['problem'] == 'matroid-prophet':
        target = f'theorem Race.bound : OAI.MatroidProphet.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'van-der-waerden':
        target = f'theorem Race.bound : BigOSpeedrun.VanDerWaerden.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'critical-line-zeros':
        target = f'theorem Race.bound : BigOSpeedrun.CriticalLineZeros.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'union-closed':
        # As the verifier's challenge_source: formal-conjectures' union_closed.variants.yu with 0.38234 replaced by c = n/d
        # and IsUnionClosed in our namespace; the statement file gives the variables {n} [DecidableEq n] {A}.
        target = f'''theorem Race.bound
    [Nonempty n]
    (h_ne_singleton_empty : A ≠ {{∅}})
    (h_union_closed : BigOSpeedrun.UnionClosed.IsUnionClosed A) :
    ∃ i : n, (({n} : ℚ) / {d}) * #A ≤ #{{x ∈ A | i ∈ x}} := by
  sorry
'''
    elif submission['problem'] == 'walsh-hadamard-depth-two':
        target = f'theorem Race.bound : BigOSpeedrun.WalshHadamard.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == 'heilbronn-triangle':
        target = f'theorem Race.bound : BigOSpeedrun.HeilbronnTriangle.Bound (({n} : ℚ) / {d}) := by\n  sorry\n'
    elif submission['problem'] == '3sat':
        target = f'theorem Race.bound : BigOSpeedrun.ThreeSat.SolvedInTime (({n} : ℚ) / {d}) := by\n  sorry\n'
    else:
        problem = 'ThreeSum' if submission['problem'] == '3sum' else 'APSP'
        target = f'theorem Race.bound : EndStatement.{problem}.SolvedInTime (({n} : Rat) / {d}) := by\n  sorry\n'
    return base + ('\n-- Big O Speedrun exact-bound target; generated from validated integers.\n' + target).encode()

# A job of a submissions run, named after its matrix entry (issue number, submitter login, route, and true for a split
# build or a check chain): a job of the reusable check workflow, or the report job of submissions.yml (verifier#190: before
# 6872df1, report ran inside the reusable workflow as "check (...) / report"). A check chain (runner github-chain, verifier
# task b1457f08) runs the jobs chain_build1-4, chain_export, chain_check1-6 and chain_final instead of build and verify
# (check5 and check6 since verifier 2049039; the importer and the workflow name the same jobs).
MATRIX_ENTRY = r'\(([1-9][0-9]*), [A-Za-z0-9][A-Za-z0-9-]{0,38}, (issue|pull_request)(?:, true)?\)'
CHAIN_JOBS = r'chain_build[1-4]|chain_export|chain_check[1-6]|chain_final'
CHECK_JOB = re.compile(r'check ' + MATRIX_ENTRY + r' / (build|verify|report|pr_verify|' + CHAIN_JOBS + r')|(report) ' + MATRIX_ENTRY)

def own_jobs_finished(jobs, run, number):
    """A final issue result while other jobs of its run still run (lead, 2026-11-02: run 41393097953 checked #94 and
    #99 as a matrix; #94 was finished, the split build of #99 runs for up to 350 min). Every job of this issue in the run
    attempt has completed with success or skipped, and its verify and report jobs succeeded. A running, failed or
    cancelled job of this issue rejects; the result is then read again when the whole run has completed. In a check
    chain, chain_final writes the receipt in place of verify: its chain_final and report jobs must succeed, and each
    other leg must have succeeded or been skipped."""
    require(isinstance(jobs, list) and jobs, 'Missing run jobs')
    own = {}
    for job in jobs:
        require(isinstance(job, dict) and job.get('run_id') == run['id'] and job.get('run_attempt') == run['run_attempt']
                and job.get('head_sha') == run['head_sha'], 'Job run mismatch')
        match = CHECK_JOB.fullmatch(job.get('name') or '')
        if match:
            issue, route, kind = match.group(1, 2, 3) if match[1] else match.group(5, 6, 4)
            if int(issue) == number and route == 'issue':
                require(kind not in own, 'Duplicate job of the issue')
                own[kind] = job
    # A check chain runs chain_build1; every other run lists the chain_* jobs too, as skipped (Reviewer, 2026-12-14: run
    # 49357724016, a passed split run, was refused here because its skipped chain_* jobs made it a chain).
    chain = any(name.startswith('chain_') and job.get('conclusion') != 'skipped' for name, job in own.items())
    required = {'chain_final', 'report'} if chain else {'verify', 'report'}
    require(required <= own.keys(), 'Missing job of the issue')
    for name, job in own.items():
        require(job.get('status') == 'completed', 'A job of the issue has not finished')
        require(job.get('conclusion') in (('success',) if name in required else ('success', 'skipped')), 'A job of the issue did not succeed')
    return True

def validate_result(archive, issue, run, artifact, trusted_revisions, *, receipt_archive=None, receipt_artifact=None, publisher=None, jobs=None):
    """Return a review candidate; even a pass does not establish credit or priority. jobs: the jobs of the run
    attempt, for a final result while the run is still in progress (own_jobs_finished)."""
    require(not is_test_submission(issue), 'Test-labeled submission stays off the board')
    require(len(archive) <= MAX_BYTES, 'Artifact exceeds size limit')
    require(artifact.get('digest') == 'sha256:' + sha(archive), 'Artifact digest mismatch')
    require(type(artifact.get('id')) is int and not artifact.get('expired', True), 'Invalid artifact identity')
    require(run.get('repository', {}).get('full_name') == REPOSITORY and run.get('head_repository', {}).get('full_name') == REPOSITORY, 'Untrusted run repository')
    revision = run.get('head_sha')
    require(revision in trusted_revisions, 'Unreviewed verifier revision')
    trust = trusted_revisions[revision]
    require(run.get('path') == WORKFLOW and run.get('workflow_id') == trust['workflow_id'], 'Workflow identity mismatch')
    early = publisher is not None
    require(run.get('head_branch') == trust['branch'] and run.get('event') in ('issues', 'schedule', 'workflow_dispatch'), 'Untrusted or unfinished run')
    if early or run.get('status') == 'completed':
        require(run.get('status') in (('in_progress', 'completed') if early else ('completed',)), 'Untrusted or unfinished run')
    else:
        require(run.get('status') == 'in_progress' and jobs is not None, 'Untrusted or unfinished run')
        own_jobs_finished(jobs, run, issue['number'])
    require(any(ref.get('path','').split('@')[0] == REPOSITORY+'/'+REUSABLE and ref.get('sha') == revision for ref in run.get('referenced_workflows', [])), 'Reusable workflow revision mismatch')
    run_id, attempt = str(run['id']), str(run['run_attempt'])
    run_url = f'https://github.com/{REPOSITORY}/actions/runs/{run_id}'
    require(run.get('html_url') == run_url, 'Run URL mismatch')
    if not early:
        require(artifact.get('name') == f'direct-submission-{run_id}-{attempt}-{issue["number"]}', 'Artifact attempt mismatch')
        require(artifact.get('workflow_run', {}).get('id') == run['id'] and artifact['workflow_run'].get('head_sha') == revision, 'Artifact run mismatch')
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
            name = f'direct-submission-{issue["number"]}-lean.json' if early else 'direct-submission.json'
            require(name in zipped.namelist() and len(zipped.namelist()) == len(set(zipped.namelist())), 'Unexpected artifact members')
            if not early: require(zipped.namelist() == [name], 'Unexpected artifact members')
            require(sum(x.file_size for x in zipped.infolist()) <= MAX_BYTES, 'Expanded artifact exceeds size limit')
            env = read_json(zipped.read(name))
    except (zipfile.BadZipFile, RuntimeError) as error:
        raise Rejected('Invalid artifact archive') from error
    require(isinstance(env, dict) and type(env.get('schema_version')) is int and env['schema_version'] == 1, 'Unsupported envelope')
    require(not is_test_submission(issue, env), 'Test submission stays off the board at every evidence level')
    if early:
        from direct_pr import validate_publisher_artifact
        validate_publisher_artifact(env, artifact, run, publisher, trusted_revisions)
        require(env.get('verification_stage') == 'lean' and env.get('receipt',{}).get('verification_stage') == 'lean', 'Missing early stage binding')
    else:
        require(env.get('verification_stage', 'final') == 'final' and env.get('receipt',{}).get('verification_stage', 'final') == 'final', 'Final artifact has early stage')
    receipt = env.get('receipt', {})
    held = derivation_hold(env.get('derivation'))
    # A derivation hold is the only non-importable envelope admitted: direct_refresh.py keeps it
    # off the board as Lean Verified until the lead approves it (review-decisions.json derivations).
    require(isinstance(receipt, dict) and env.get('test_only') is False and env.get('importable') is (not held) and env.get('status') != 'fixture_only' and not receipt.get('test_only'), 'Test replay is not importable')
    receipt = checked_receipt(receipt_archive, receipt_artifact, env, run, revision)
    require(env.get('run_id') == run_id and env.get('run_attempt') == attempt and env.get('run_url') == run_url and env.get('verifier_commit') == revision, 'Envelope run mismatch')
    # A closed issue keeps its result: the verifier closes an issue after its final
    # comment (Nil rule 2026-10-17). The body hash and identity below bind the input.
    require('pull_request' not in issue and issue.get('state') in ('open', 'closed') and is_submission(issue), 'Issue is not a submission')
    require(env.get('issue_number') == issue.get('number') and env.get('issue_url') == issue.get('html_url') == f'https://github.com/{REPOSITORY}/issues/{issue["number"]}', 'Issue identity mismatch')
    body = issue.get('body')
    require(isinstance(body, str) and len(body.encode()) <= 16000, 'Invalid issue body')
    require(env.get('issue_body_sha256') == sha(body.encode()), 'Exact issue body hash mismatch')
    require(env.get('issue_submitter_login') == issue.get('user', {}).get('login') and bool(env.get('issue_submitter_login')), 'Issue submitter mismatch')
    require(env.get('issue_created_at') == issue.get('created_at'), 'Issue creation identity mismatch')
    # Comments can change updated_at without changing the bound or source.
    # The raw body hash and normalized request below bind the actual input.
    submission = parse_body(body)
    # Reviewed legacy DFT profile proves the same fixed bound. The public form
    # cannot select it; only an authenticated trusted receipt can supply it.
    if env.get('submission', {}).get('entrypoint') == 'dft233':
        submission = normalize(dict(submission, entrypoint='dft233'))
    require(env.get('submission') == submission and env.get('submission_sha256') == sha(canonical(submission).encode()), 'Normalized submission mismatch')
    require(env.get('problem_id') == PROBLEMS[submission['problem']][0] and env.get('score_relation') == 'attained', 'Envelope model/relation mismatch')
    require(env.get('source_published_at') is None, 'Publication date needs independent review')
    require(env.get('workflow_conclusion') in (None, run.get('conclusion')) if early else env.get('workflow_conclusion') is None, 'Workflow conclusion mismatch')
    profile = reviewed_profile(trust, submission)
    base = trust['statements'][profile['challenge_file']]
    require(env.get('model_revision') == profile['upstream_commit'] and env.get('model_sha256') == profile['challenge_sha256'], 'Envelope model pin mismatch')
    require(env.get('theorem_names') == profile['theorem_names'], 'Envelope targets mismatch')
    generated = sha(challenge_bytes(submission, base))
    if not early and setup_failed(receipt) and 'generated_challenge_sha256' not in receipt:
        generated = None  # prepare did not write the challenge; the request and issue bindings above still apply
    require(env.get('challenge') == dict(file=profile['challenge_file'], sha256=profile['challenge_sha256'], upstream_commit=profile['upstream_commit'], generated_sha256=generated), 'Envelope challenge mismatch')
    decision, reason, checked_at = validate_proof(submission, receipt, trust, revision, run_url, allow_timeout=not early)
    require(env.get('checked_at') == checked_at, 'Envelope completion timestamp mismatch')
    return dict(decision=decision, reason=reason, id=f'direct-{issue["number"]}-{env["submission_sha256"]}',
                problem_id=PROBLEMS[submission['problem']][0], score=board_score(submission)[0], score_relation=board_score(submission)[1],
                **board_third(submission),
                source_commit=submission['commit'], source_url=submission['repo_url'], authors=submission['authors'],
                workflow_conclusion=run.get('conclusion'), issue_submitter=env['issue_submitter_login'], receipt_url=run_url, checked_at=checked_at,
                issue_created_at=issue.get('created_at'),
                issue_updated_at_at_verification=env.get('issue_updated_at'),
                issue_updated_at_at_import=issue.get('updated_at'), derivation_hold=held,
                review_required=['authorship', 'first publication date', 'historical record eligibility'])


def derivation_hold(report):
    """The verifier's derivation report (scripts/derivation.py, marker bos-derivation-v1) found a
    constants-only change of another author's verified submission. Results from verifiers before
    the report have no such field: no hold."""
    require(report is None or (isinstance(report, dict) and type(report.get('hold', False)) is bool), 'Invalid derivation report')
    return bool(report and report.get('hold'))


TIMEOUT_REASON = 'The proof check ran out of time; this is not a verdict on the proof'
# A check chain (runner github-chain, verifier task b1457f08) stops with the Lean kernel incomplete for one of these
# reasons (scripts/chain.py). Lead, 2026-11-14: each is the same state as a timeout, no verdict on the proof; the issue
# stays open and the row stays Claimed. CHAIN_CAP_REASONS: the build or the kernel check did not finish within the job and
# hour limits of the chain (decision 'timeout'). CHAIN_FAULT_REASONS (Reviewer, 2026-11-14): a verifier problem, not a
# time stop (decision 'chain'): the segments do not cover the proof once, in order (chain_coverage); the export and the
# audit passed but no segment record exists (no_segment_record); a segment unit ended with no receipt, for example a
# Comparator crash or a start past the end of the walk (no_segment_receipt); the export job wrote no export record
# (export_not_run). out_of_memory and disk_limit of a segment keep the policy of a single job.
CHAIN_CAP_REASONS = ('build_chain_cap', 'check_chain_cap')
CHAIN_FAULT_REASONS = ('chain_coverage', 'no_segment_record', 'no_segment_receipt', 'export_not_run')
CHAIN_REASON = 'The verifier\'s check chain stopped before a verdict; this is not a verdict on the proof'

def chain_receipt(receipt):
    """A receipt of a check chain: its profile has runner github-chain (same_profile binds it to a reviewed chain profile)."""
    profile = receipt.get('profile')
    return isinstance(profile, dict) and profile.get('runner') == 'github-chain'

def nanoda_off(receipt, reviewed):
    """The receipt's profile and the reviewed profile both turn the advisory nanoda pass off ('nanoda': false): the
    verifier then writes nanoda incomplete (not_run_profile) and starts no nanoda unit (verifier task 8a7e3fa9)."""
    actual = receipt.get('profile')
    return isinstance(actual, dict) and actual.get('nanoda') is False and isinstance(reviewed, dict) and reviewed.get('nanoda') is False

def proof_verdict(receipt):
    """A kernel rejected the proof, or the audit reported a forbidden axiom: a verdict, never a time or chain stop."""
    kernels = receipt.get('kernels') if isinstance(receipt.get('kernels'), dict) else {}
    lean = kernels.get('lean') if isinstance(kernels.get('lean'), dict) else {}
    audit = receipt.get('axiom_audit') if isinstance(receipt.get('axiom_audit'), dict) else {}
    reported = audit.get('reported_axioms') if isinstance(audit.get('reported_axioms'), dict) else {}
    theorems = receipt.get('theorems') if isinstance(receipt.get('theorems'), dict) else {}
    rejected = (lean.get('status') == 'rejected' or (kernels.get('nanoda') or {}).get('status') == 'rejected'
                or any(isinstance(t, dict) and 'rejected' in (t.get('lean_kernel'), t.get('nanoda_kernel')) for t in theorems.values()))
    forbidden = any(not isinstance(axioms, list) or any(not isinstance(a, str) or a not in AXIOMS for a in axioms) for axioms in reported.values())
    return rejected or forbidden

def chain_lean_stop(receipt, reasons):
    """A chain receipt whose Lean kernel is incomplete for one of reasons, and whose audit (it runs in the export job,
    before the kernel check) passed or did not start."""
    kernels = receipt.get('kernels') if isinstance(receipt.get('kernels'), dict) else {}
    lean = kernels.get('lean') if isinstance(kernels.get('lean'), dict) else {}
    audit = receipt.get('axiom_audit') if isinstance(receipt.get('axiom_audit'), dict) else {}
    return (chain_receipt(receipt) and lean.get('status') == 'incomplete' and lean.get('reason') in reasons
            and audit.get('status', 'not_started') in ('passed', 'not_started'))

def chain_stopped(receipt):
    """A check chain stopped for a verifier problem (CHAIN_FAULT_REASONS) before a verdict: no verdict, decision 'chain'."""
    return chain_lean_stop(receipt, CHAIN_FAULT_REASONS) and not proof_verdict(receipt)

def timed_out(receipt):
    """The verifier stopped the check for time (Lead, 2026-11-02, verifier #99: the 3SUM proof ran 5 h 20 min): the receipt's
    status is 'timeout' (the total deadline, scripts/verifier.py), or the Lean kernel is incomplete with the reason
    'timeout' (its systemd time limit). Also after Lean passed, when the permitted-axiom audit stopped for time (Lead,
    2026-11-02): its systemd result is 'timeout' (the verifier records no reason for the audit), or the total deadline
    came before it started. In a check chain, also when the Lean kernel is incomplete for a CHAIN_CAP_REASONS reason and the
    audit (which runs in the export job, before the kernel check) passed or did not start. Also in a chain, when the export
    passed and the audit stopped for time before any kernel check (Lead, 2026-11-14): its systemd result is 'timeout', or the
    total deadline came before it started; the chain then ends with the Lean kernel not_started. Never when a kernel
    rejected the proof or the audit reported a forbidden axiom."""
    kernels = receipt.get('kernels') if isinstance(receipt.get('kernels'), dict) else {}
    lean = kernels.get('lean') if isinstance(kernels.get('lean'), dict) else {}
    audit = receipt.get('axiom_audit') if isinstance(receipt.get('axiom_audit'), dict) else {}
    if lean.get('status') == 'passed':
        stopped = ((audit.get('status') == 'not_completed_or_rejected' and audit.get('systemd_result') == 'timeout' and not audit.get('guard_stop'))
                   or (audit.get('status') == 'not_started' and receipt.get('status') == 'timeout'))
    else:
        stopped = receipt.get('status') == 'timeout' or (lean.get('status') == 'incomplete' and lean.get('reason') == 'timeout')
        if chain_receipt(receipt) and lean.get('status') == 'incomplete' and lean.get('reason') in CHAIN_CAP_REASONS:
            stopped = chain_lean_stop(receipt, CHAIN_CAP_REASONS)
        export = receipt.get('chain_export') if isinstance(receipt.get('chain_export'), dict) else {}
        if chain_receipt(receipt) and lean.get('status') == 'not_started' and export.get('status') == 'passed':
            stopped = ((audit.get('status') == 'not_completed_or_rejected' and audit.get('systemd_result') == 'timeout'
                        and not audit.get('guard_stop')) or audit.get('status') == 'not_started')
    return stopped and not proof_verdict(receipt)

SETUP_REASON = 'The verifier setup failed before the proof check; this is not a verdict on the proof'
# The setup errors that the verifier reports as the submission's own fault (scripts/verdicts.py SETUP_ERRORS at
# 7dade77, Lead 2026-10-31 after issue #89): the result is final and the row drops. A new key there that is not
# copied here keeps such a row Claimed, never the reverse.
DETERMINISTIC_SETUP_ERRORS = frozenset({
    'solution module is missing', 'unclosed block comment in source', 'cyclic submission imports',
    'unsupported import header', 'submission imports a reserved verifier module', 'build order has an unmet local dependency',
    'only regular Lean source files with ordinary module names are admitted', 'individual Lean source exceeds 20 MB',
    'Lean source input exceeds 150 MB',  # before verifier #495 (2027-01-01)
    'Lean source input exceeds 160 MB',
    'the theorem writes the bound in another form than the submission'})  # scripts/statement_form.py UNREDUCED (#473)

def setup_failed(receipt):
    """The verifier failed before any proof check (Lead, 2026-11-02, verifier #99 rerun 41494392206: a verifier bug failed
    its unit tests): our failure, not a verdict. The receipt's status is 'setup_failed' (scripts/verifier.py finalize), its
    error is not one of the submission's own setup faults, and no Lean check and no axiom audit started."""
    kernels = receipt.get('kernels') if isinstance(receipt.get('kernels'), dict) else {}
    lean = kernels.get('lean') if isinstance(kernels.get('lean'), dict) else {}
    nanoda = kernels.get('nanoda') if isinstance(kernels.get('nanoda'), dict) else {}
    audit = receipt.get('axiom_audit') if isinstance(receipt.get('axiom_audit'), dict) else {}
    return (receipt.get('status') == 'setup_failed' and receipt.get('error') not in DETERMINISTIC_SETUP_ERRORS
            and lean.get('status', 'not_started') == 'not_started' and audit.get('status', 'not_started') == 'not_started'
            and nanoda.get('status', 'not_started') in ('not_started', 'pending'))

def completion_time(receipt):
    finished = receipt.get('finished_unix')
    require(type(finished) in (int, float), 'Missing completion timestamp')
    try:
        checked_at = datetime.fromtimestamp(finished, timezone.utc).isoformat().replace('+00:00', 'Z')
    except (ValueError, OverflowError, OSError) as error:
        raise Rejected('Invalid completion timestamp') from error
    require(receipt.get('checked_at') == checked_at, 'Completion timestamp mismatch')
    return checked_at

# The receipt's copy of the profile may differ from the reviewed one only in the execution key "runner" (Lead,
# 2026-11-02): 3SUM issues run split since verifier issue #99, so newer 3SUM receipts carry "runner": "github-split" and
# older ones carry none. The runner changes how the solution is built, not the statement, targets or toolchain:
# Comparator checks the exported theorem against the trusted challenge in both modes. Every other key must match.
# A check chain (runner github-chain, verifier task b1457f08) runs no nanoda pass and has its own stop reasons
# (validate_kernel_receipt, timed_out): a chain receipt matches only a reviewed chain profile, and the reverse.
RUNNERS = ('github', 'github-split', 'github-chain')
# The Lake worker count of the first build attempt is an execution key too (verifier 7158429, task b1457f08: Catalan
# starts at 1 since verifier c141043, older Catalan receipts carry none). It changes how many Lake workers build the
# solution, not what is checked. Its values are the verifier's LAKE_WORKERS.
# The check chain caps ('chain': how many build and check jobs may run, max_hours, segment_parts) and the first nanoda
# thread count ('nanoda_threads_start', verifier 674be94) are execution keys too (Lead 2026-12-02, verifier 2049039: Catalan
# 4 -> 6 check jobs). They set how many jobs run and how many threads the advisory nanoda pass starts with, not what is
# checked: the statement, toolchain, axioms, tools and theorem names must still match, the chain's coverage rule and the
# caps' ranges stay in the trusted verifier code that the controller blobs pin, and a chain receipt still matches only a
# chain profile (same_profile). Receipts made before and after a cap change then match one reviewed profile.
# The swap size of a split check job ('large_check_swap', verifier f8820f1, Lead 2026-12-09: critical-line zeros smoke v2
# was OOM-killed with the 16 GiB swap full) is an execution key too: it sets how much disk the check units may page to,
# not what is checked.
# The nanoda switch ('nanoda': false, verifier task 8a7e3fa9, Lead 2026-12-13: critical-line zeros) is an execution key
# too: it turns the advisory nanoda pass off, not a check that Lean Verified needs. Receipts made before it (nanoda ran)
# and after it then match one reviewed profile. Its only value is false (same_profile), and a receipt's nanoda counts as
# not run only when the reviewed profile has it as well (nanoda_off).
EXECUTION_KEYS = ('runner', 'lake_workers_start', 'chain', 'nanoda_threads_start', 'large_check_swap', 'nanoda')
LAKE_WORKERS = (4, 3, 2, 1)

def same_profile(actual, reviewed):
    if not isinstance(actual, dict) or actual.get('runner', 'github') not in RUNNERS:
        return False
    if 'lake_workers_start' in actual and (type(actual['lake_workers_start']) is not int or actual['lake_workers_start'] not in LAKE_WORKERS):
        return False
    if 'nanoda' in actual and actual['nanoda'] is not False:
        return False
    if (actual.get('runner') == 'github-chain') != (reviewed.get('runner') == 'github-chain'):
        return False
    strip = lambda p: {k: v for k, v in p.items() if k not in EXECUTION_KEYS}
    return strip(actual) == strip(reviewed)

# A pinned source (trust 'pinned_profiles', the verifier's profiles/pinned.json; task 752c443d, verifier #444, Lead 2026-12-27):
# one reviewed issue-route source, by problem, repository and full commit, that the verifier runs on a check chain with
# another tools file than its board. The pin changes only these keys, all about how the check runs, and optionally
# source_subdir, the folder of the proof in a fork of the verifier (submissions/<problem>/<name>). The statement, targets,
# toolchain and manifest stay those of the board's profile. Every other submission is held to its board's profile as before.
PINNED_KEYS = {'runner', 'tools_file', 'lake_workers_start', 'chain'}

def reviewed_profile(trust, submission):
    key = 'dft233' if submission.get('entrypoint') == 'dft233' else submission['problem']
    require(key in trust['profiles'], 'Unreviewed challenge profile')
    profile = trust['profiles'][key]
    if 'entrypoint' in submission or 'source_subdir' in submission:
        return profile  # Never for a pull request or another entrypoint, as the verifier's pinned_execution.
    found = [pin for pin in trust.get('pinned_profiles', [])
             if all(pin.get(k) == submission[k] for k in ('problem', 'repo_url', 'commit'))]
    require(len(found) <= 1, 'Two pinned profiles for one source')
    if not found:
        return profile
    execution = found[0].get('execution')
    require(isinstance(execution, dict) and set(execution) - {'source_subdir'} == PINNED_KEYS and execution['runner'] == 'github-chain'
            and ('source_subdir' not in execution or re.fullmatch(rf"submissions/{re.escape(submission['problem'])}/[a-z0-9][a-z0-9-]{{0,79}}",
                                                                  str(execution['source_subdir']))), 'Invalid pinned profile')
    return {**profile, **execution}

def expected_request(submission, profile):
    expected = dict(direct_submission=submission, repo_url=submission['repo_url'], commit=submission['commit'], challenge_file=profile['challenge_file'], theorem_names=','.join(profile['theorem_names']), lean_toolchain=profile['lean_toolchain'])
    if 'source_subdir' in submission:
        expected['source_subdir'] = submission['source_subdir']
    return expected

def validate_proof(submission, receipt, trust, revision, run_url, allow_timeout=False):
    """allow_timeout (the issue route only): a receipt whose check stopped for time (timed_out) gives the decision
    'timeout' instead of a rejection, one whose check chain stopped for a verifier problem (chain_stopped) the decision
    'chain', and one whose setup failed before any check (setup_failed) the decision 'setup'. A passing receipt can also give the decision
    'tools' (waits_for_tools).
    The request, provenance and statement bindings apply as always; before prepare, only the provenance exists."""
    profile = reviewed_profile(trust, submission)
    base = trust['statements'][profile['challenge_file']]
    require(sha(base) == profile['challenge_sha256'], 'Trusted statement bytes mismatch')
    if allow_timeout and setup_failed(receipt):
        return setup_outcome(submission, receipt, profile, base, revision, run_url)
    require(same_profile(receipt.get('profile'), profile), 'Trusted profile mismatch')
    names = profile['theorem_names']
    require(receipt.get('request') == expected_request(submission, profile), 'Receipt request mismatch')
    require(receipt.get('verifier_commit') == revision and receipt.get('run_url') == run_url, 'Receipt provenance mismatch')
    require(receipt.get('generated_challenge_sha256') == sha(challenge_bytes(submission, base)), 'Exact bound statement mismatch')
    if allow_timeout and timed_out(receipt):
        require(receipt.get('theorem_names') == names and set(receipt.get('theorems', {})) == set(names), 'Missing or unexpected theorem targets')
        return 'timeout', TIMEOUT_REASON, completion_time(receipt)
    if allow_timeout and chain_stopped(receipt):
        require(receipt.get('theorem_names') == names and set(receipt.get('theorems', {})) == set(names), 'Missing or unexpected theorem targets')
        return 'chain', CHAIN_REASON, completion_time(receipt)
    return validate_kernel_receipt(receipt, names, profile)


def setup_outcome(submission, receipt, profile, base, revision, run_url):
    """A setup failure (setup_failed) can stop prepare at any step. Each binding that prepare wrote must match, and the
    provenance always; before prepare, the run's provenance is the only one (checked_receipt), and the envelope binds the input."""
    names = profile['theorem_names']
    if {'request', 'profile', 'theorem_names'} & receipt.keys():
        require(same_profile(receipt.get('profile'), profile), 'Trusted profile mismatch')
        require(receipt.get('request') == expected_request(submission, profile), 'Receipt request mismatch')
        require(receipt.get('theorem_names') == names and set(receipt.get('theorems', {})) == set(names), 'Missing or unexpected theorem targets')
    else:
        require(receipt.get('theorems') == {}, 'Missing or unexpected theorem targets')
    if 'generated_challenge_sha256' in receipt:
        require(receipt['generated_challenge_sha256'] == sha(challenge_bytes(submission, base)), 'Exact bound statement mismatch')
    require(receipt.get('verifier_commit') == revision and receipt.get('run_url') == run_url, 'Receipt provenance mismatch')
    return 'setup', SETUP_REASON, completion_time(receipt)


# A board whose Lean release waits for an update of the Lean tools (Lead, 2027-01-01): a receipt that ends at or after the time
# gives Lean Verified only when its kernel check names the release here (kernels.lean.check_tools, which the verifier's check chain
# writes). Otherwise it is no verdict (decision 'tools', the row stays Claimed). Earlier receipts keep their result.
CHECK_RELEASE = {'leanprover/lean4:v4.33.0-rc2': ('leanprover/lean4:v4.33.1', '2027-01-02T03:00:00Z')}
TOOLS_REASON = 'The check waits for an update of the Lean tools'

def waits_for_tools(receipt, checked_at):
    request = receipt.get('request') if isinstance(receipt.get('request'), dict) else {}
    release, since = CHECK_RELEASE.get(request.get('lean_toolchain'), (None, ''))
    tools = receipt['kernels']['lean'].get('check_tools')
    return release is not None and checked_at >= since and (tools.get('lean_toolchain') if isinstance(tools, dict) else None) != release

def validate_kernel_receipt(receipt, names, reviewed=None):
    """Shared Lean, permitted-axiom and advisory-kernel evidence policy. reviewed: the reviewed profile, which must turn
    nanoda off too before a nanoda that did not run (not_run_profile) is admitted."""
    require(receipt.get('theorem_names') == names and set(receipt.get('theorems', {})) == set(names), 'Missing or unexpected theorem targets')
    checked_at = completion_time(receipt)
    audit = receipt.get('axiom_audit', {})
    reported = audit.get('reported_axioms', {})
    require(set(reported) == set(names), 'Incomplete axiom audit')
    for name in names:
        axioms = reported[name]
        require(isinstance(axioms, list) and all(isinstance(a, str) for a in axioms) and set(axioms) <= AXIOMS, 'Unpermitted axioms')
        require(receipt['theorems'][name].get('reported_axioms') == axioms, 'Per-theorem axiom mismatch')
    kernels = receipt.get('kernels', {})
    lean = kernels.get('lean', {})
    nanoda = kernels.get('nanoda', {})
    nanoda_state = nanoda.get('status')
    # not_run_chain: a check chain runs no nanoda pass (verifier scripts/chain.py); admitted only for a chain receipt.
    # not_run_profile: a profile with 'nanoda': false runs no nanoda pass; admitted only when the reviewed profile has it too.
    incomplete = ('out_of_memory', 'timeout', 'disk_limit', 'total_deadline') + (('not_run_chain',) if chain_receipt(receipt) else ()) \
        + (('not_run_profile',) if nanoda_off(receipt, reviewed) else ())
    decision, reason = 'pending', 'Verification incomplete or ambiguous'
    if nanoda_state == 'rejected' or any(receipt['theorems'][name].get('nanoda_kernel') == 'rejected' for name in names):
        decision, reason = 'blocked', 'Nanoda rejected the proof; escalate to Lead'
    elif lean.get('status') == 'passed' and audit.get('status') == 'passed' and all(receipt['theorems'][name].get('lean_kernel') == 'passed' for name in names):
        if waits_for_tools(receipt, checked_at):
            decision, reason = 'tools', TOOLS_REASON
        elif receipt.get('verification_stage') == 'lean' and nanoda_state == 'pending' and nanoda.get('reason') == 'advisory_queued' and all(receipt['theorems'][name].get('nanoda_kernel') == 'pending' for name in names):
            decision, reason = 'lean-verified', 'Lean and permitted-axiom audit passed; nanoda advisory check pending'
        elif nanoda_state == 'passed' and all(receipt['theorems'][name].get('nanoda_kernel') == 'passed' for name in names):
            decision, reason = 'lean-verified', 'Lean and nanoda passed; permitted-axiom audit passed'
        elif nanoda_state == 'incomplete' and nanoda.get('reason') in incomplete and all(receipt['theorems'][name].get('nanoda_kernel') == 'incomplete' for name in names):
            decision, reason = 'lean-verified', 'Lean and permitted-axiom audit passed; ' + (
                'nanoda not run (profile)' if nanoda['reason'] == 'not_run_profile' else 'nanoda incomplete: ' + nanoda['reason'])
    return decision, reason, checked_at


def range_end(problem):
    """The weakest bound of a problem's range, as the verifier's range_end: the gate while its board has no
    Lean Verified row. The range maximum, or 0 where a higher saving is better (HIGHER)."""
    if problem == MATRIX:
        return overhead.EXPONENTS[MATRIX]  # with no overhead: below every bound that the form takes (overhead_key)
    return Fraction(0) if problem in HIGHER else Fraction(PROBLEMS[problem][1])

def open_rank(problem):
    """Second key of an open endpoint: below an attained score where a higher bound is better, above it elsewhere."""
    return -1 if problem in HIGHER else 1


def current_record_gate(problem, data_bytes, site_commit, checked_at, exclude_issue_url=None):
    """Pure reference selector matching the site's board, for reviewed API snapshots."""
    require(problem in PROBLEMS and re.fullmatch(r'[0-9a-f]{40}', site_commit), 'Invalid board identity')
    data = read_json(data_bytes)
    require(data.get('problem_id') == PROBLEMS[problem][0], 'Board model mismatch')
    direction = 'higher-is-better' if problem in HIGHER else 'lower-is-better'
    require(data.get('score', {}).get('direction') == direction, 'Board score direction mismatch')
    if problem == 'directed-sssp':
        return sssp_record_gate(data, data_bytes, site_commit, checked_at, exclude_issue_url)
    # Nil ruling 2026-10-20 (verifier 7f4f6bd): the gate is the best Lean Verified row; a Claimed
    # row never blocks a proof run. With no Lean Verified row, every bound in the
    # profile range runs (Nil ruling 2026-11-02, verifier 1b1af26): the gate is the end of the range.
    third = {'dft': dft_key, MATRIX: overhead_key}.get(problem, lambda record: (0, 0))
    candidates = []
    for record in data['records']:
        meta = data['record_metadata'][record['id']]
        if record['id'] == 'classical-baseline':
            continue
        if meta.get('reproduction_of'):
            continue
        if exclude_issue_url and record.get('submission_url') == exclude_issue_url:
            continue
        relation = record.get('score_relation', 'attained')
        require(relation in ('attained', 'strict-upper-bound'), 'Invalid board relation')
        # An open endpoint is weaker than an attained value at the same score: it sorts below on
        # the HIGHER problems (max wins) and above on the exponent boards (min wins).
        # On dft the third key (dft_key): a k row is better than a rate row (RATE), which is better than an open 1/2 with no
        # third key; then a smaller k or C is better, and at an equal k attained before endpoint.
        # On matrix-multiplication it is the overhead (overhead_key).
        key = (Fraction(record['score']), open_rank(problem) if relation == 'strict-upper-bound' else 0, third(record))
        verified = (meta.get('site_tier') == 'verified' and record.get('rerun_status', {}).get('state') == 'passed'
                    and bool(record['rerun_status'].get('receipt_path')))
        if verified:
            candidates.append((key, record['id'], verified))
    if not candidates:
        candidates = [((range_end(problem), 0, third({})), 'profile-range', False)]
    leader_key = (max if problem in HIGHER else min)(row[0] for row in candidates)
    leaders = [row for row in candidates if row[0] == leader_key]
    return dict(schema_version=1, problem_id=data['problem_id'], site_commit=site_commit,
                data_sha256=sha(data_bytes), checked_at=checked_at, direction=direction,
                score=str(leader_key[0]), score_relation='strict-upper-bound' if leader_key[1] != 0 else 'attained',
                **(dft_key_fields(leader_key[2]) if problem == 'dft' else {}),
                **({'overhead': overhead.spell(MATRIX, leader_key[2])} if problem == MATRIX and leader_key[2][0] <= len(overhead.SHAPES) else {}),
                leader_ids=sorted(row[1] for row in leaders), any_lean_verified_at_bound=any(row[2] for row in leaders))


def sssp_record_gate(data, data_bytes, site_commit, checked_at, exclude_issue_url):
    """As the verifier's sssp_record: the Lean Verified point rows "D ; T" and the chart lines of those rows (only
    Vals AI's Tchd, G2). Claimed rows, the function rows and the classic never gate."""
    def verified(record):
        meta = data['record_metadata'][record['id']]
        return (meta.get('site_tier') == 'verified' and (record.get('rerun_status') or {}).get('state') == 'passed'
                and bool(record['rerun_status'].get('receipt_path')))
    rows = [r for r in data['records'] if r['id'] != 'classical-baseline' and not data['record_metadata'][r['id']].get('reproduction_of')
            and not (exclude_issue_url and r.get('submission_url') == exclude_issue_url) and verified(r)]
    points = sorted((r['id'], r['score']) for r in rows if ' ; ' in r['score'])
    ids = {r['id'] for r in rows}
    lines = sorted((l['id'], l['row'], l['function'], l['up_to']) for l in data.get('chart', {}).get('lines', []) if l['row'] in ids)
    return dict(schema_version=1, problem_id=data['problem_id'], lean_verified=[dict(id=i, score=s) for i, s in points],
                lean_lines=[dict(id=i, row=row, function=f, up_to=u) for i, row, f, u in lines],
                site_commit=site_commit, data_sha256=sha(data_bytes), checked_at=checked_at)


def qualifies_for_run(submission, record_gate):
    """A tied bound qualifies until a matching leader is already Lean Verified."""
    require(record_gate.get('schema_version') == 1 and record_gate.get('problem_id') == PROBLEMS[submission['problem']][0], 'Record gate model mismatch')
    if submission['problem'] == 'directed-sssp':
        lines = [(sssp.parse_function(l['function']), sssp.density(l['up_to'])) for l in record_gate['lean_lines']]
        return sssp.qualifies(sssp.parse(submission['bound']), [sssp.parse(p['score']) for p in record_gate['lean_verified']], lines)
    require(type(record_gate.get('any_lean_verified_at_bound')) is bool, 'Missing leader evidence')
    if submission['problem'] == CT:
        # As the verifier (#371): (p, A) lexicographic; the record names the exponent of its best claim ('degree').
        require(re.fullmatch(r'0|[1-9][0-9]?', str(record_gate.get('degree'))), 'Current record has no exponent')
        candidate, current = ct_bound(submission['bound']), (int(record_gate['degree']), Fraction(record_gate['score']))
        return not record_gate['any_lean_verified_at_bound'] if candidate == current else candidate < current
    if submission['problem'] == MATRIX:
        # As the verifier: the exponent, then the overhead; every bound of this board is an attained value.
        require(record_gate['score_relation'] == 'attained', 'Current record has another relation')
        candidate = (overhead.EXPONENTS[MATRIX], overhead_key(board_third(submission)))
        current = (Fraction(record_gate['score']), overhead_key(record_gate))
        return not record_gate['any_lean_verified_at_bound'] if candidate == current else candidate < current
    rate, k = dft_rate(submission), dft_k(submission)
    candidate = ((RATE_SCORE, open_rank('dft'), dft_key(board_third(submission))) if rate is not None or k is not None
                 else (Fraction(submission['bound']), 0, (0, 0)))
    current = (Fraction(record_gate['score']), open_rank(submission['problem']) if record_gate['score_relation'] == 'strict-upper-bound' else 0,
               dft_key(record_gate) if submission['problem'] == 'dft' else (0, 0))
    if candidate == current:
        return not record_gate['any_lean_verified_at_bound']
    return candidate > current if submission['problem'] in HIGHER else candidate < current
