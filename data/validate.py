#!/usr/bin/env python3
"""Validate published data and exact rankings; never execute upstream artifacts."""
import hashlib,json,re,sys
from pathlib import Path
from fractions import Fraction
from jsonschema import Draft202012Validator,FormatChecker
sys.dont_write_bytecode=True  # a staged copy of the data folder must stay free of stray files
from author_links import bad_author_links
from direct_note_rules import credit_ok,predecessor_ok,upgrades_ok
import factor,overhead
ROOT=Path(__file__).resolve().parent
TIERS=('verified','certified-conditional','claimed')
def load(p):return json.loads((ROOT/p).read_text())
_by_pr=None
def submission_by_pr():
 # The first item of each PR number, as the lookup `next(x for x in items if x['pr_number']==n)` found it. submissions.json is
 # 6.7 MB and this check runs for every CrocSwap row: loading it per row took 70 s of the 108 s of this script (task f37af043).
 global _by_pr
 if _by_pr is None:
  _by_pr={}
  for x in load('submissions.json')['items']:_by_pr.setdefault(x['pr_number'],x)
 return _by_pr
def validate(data,schema):Draft202012Validator(schema,format_checker=FormatChecker()).validate(data)
def check_author_links(label,doc):
 # An author link goes to the person's or the organisation's profile: a GitHub profile, else an ORCID record, else the
 # author has no link. Never a repository, a PDF, a paper, a submission or a page of the work: that link belongs in the
 # row's source or evidence field (Lead, 2026-11-08, site#17; data/author_links.py).
 bad=bad_author_links(doc)
 assert not bad,f"Author link in {label} is not a GitHub profile or an ORCID record (give the profile, or no link): {bad[0][0]!r} {bad[0][1]}"
import review_hold
# A decision score must be reduced like a row score (Lead, 2026-11-09): the refresh imports the row and then this file's
# score check (str(Fraction) == score) fails on it, which would stop the hourly refresh (#6887, b4786ac5).
_decisions=load(review_hold.DECISIONS) if (ROOT/review_hold.DECISIONS).exists() else {}
_unreduced=review_hold.unreduced_scores(_decisions)
assert not _unreduced,f"review-decisions.json score is not reduced (write str(Fraction(score))): {_unreduced[0]}"
# A Lean Verified row whose source is gone and that the lead keeps (direct_refresh.py): its id and the reason.
for g in _decisions.get('gone_sources',[]):
 assert set(g)=={'id','reason'} and re.fullmatch(r'direct-issue-[1-9][0-9]*',g['id']) and isinstance(g['reason'],str) and g['reason'].strip(),f'review-decisions.json gone_sources entry: {g}'
def check_rate_constant(slug,r):
 """The constant C of a rate row O(n sqrt(log n) e^{C sqrt(log log n)}) (Nil, Ask 97536155, 2026-12-02; verifier#237): the
 third ranking key of the exact DFT board only, on an open endpoint 1/2, as an exact positive rational in lowest terms."""
 if 'rate_constant' not in r:return
 assert slug=='exact-dft','rate_constant is only for the exact DFT board: '+r['id']
 assert r['score']=='1/2' and r.get('score_relation')=='strict-upper-bound','rate_constant needs score 1/2 with relation strict-upper-bound: '+r['id']
 assert 'l_constant' not in r,'A row has both l_constant and rate_constant: '+r['id']
 assert isinstance(r['rate_constant'],str),'rate_constant is not a text: '+r['id']
 c=Fraction(r['rate_constant']);assert c>0 and str(c)==r['rate_constant'],'rate_constant is not a positive rational in lowest terms: '+r['id']
def check_k_exponent(slug,r):
 """The k of a k row (Nil, Ask 3a41d3fe, 2026-12-16): work O(n sqrt(log n) (log log n)^k) (k_relation attained) or, for every
 real e > 0, O(n sqrt(log n) (log log n)^(k+e)) (k_relation endpoint). The third ranking key of the exact DFT board only, of the
 kind k, which ranks before every rate row; on an open endpoint 1/2, as an exact rational k >= 0 in lowest terms. An attained
 k = 0 is O(n sqrt(log n)), the attained row at 1/2, so it is refused. A row states at most one third key."""
 if 'k_exponent' not in r and 'k_relation' not in r:return
 assert 'k_exponent' in r and 'k_relation' in r,'k_exponent and k_relation go together: '+r['id']
 assert slug=='exact-dft','k_exponent is only for the exact DFT board: '+r['id']
 assert r['score']=='1/2' and r.get('score_relation')=='strict-upper-bound','k_exponent needs score 1/2 with relation strict-upper-bound: '+r['id']
 assert 'rate_constant' not in r and 'l_constant' not in r,'A row has k_exponent and another third key: '+r['id']
 assert r['k_relation'] in ('attained','endpoint'),'k_relation is not attained or endpoint: '+r['id']
 assert isinstance(r['k_exponent'],str),'k_exponent is not a text: '+r['id']
 k=Fraction(r['k_exponent']);assert k>=0 and str(k)==r['k_exponent'],'k_exponent is not a rational k >= 0 in lowest terms: '+r['id']
 assert k>0 or r['k_relation']=='endpoint','An attained k = 0 is refused: (log log n)^0 = 1, so the bound is O(n sqrt(log n)), the attained row at 1/2. Store it as score 1/2 with relation attained and no k: '+r['id']
# Integer multiplication: the full running time behind n sqrt(log n) (Nil, 2026-12-31), on an attained 1/2. src/lib/overhead.ts
# (TAPE_BOUNDS) holds the same texts and their order. C is a constant that the statement does not name.
TAPE_BOUNDS=('n log^1/2','n log^1/2 2^(C loglog^5/6 logloglog^1/3)')
# 3-SAT: the full running time at alpha = 1/2 (Nil, 2027-01-01), as SAT_BOUNDS of src/lib/overhead.ts.
SAT_BOUNDS=('2^(C n loglog log^-1/2)',)
def check_overhead(slug,r):
 """The bound text of a row of the matrix multiplication board that states its full running time (Nil, Ask 7fbff652, 2026-12-31):
 "n^9/4" with at most one factor (overhead.py), on a row with score 9/4 and relation attained, also with "0+". The third
 ranking key of that board. A row with no overhead proves n^(9/4+e) for every e > 0 only and ranks last at 9/4."""
 if 'overhead' not in r:return
 assert slug in ('matrix-multiplication','integer-multiplication','3sat'),'overhead is only for the matrix multiplication, integer multiplication and 3-SAT boards: '+r['id']
 score='9/4' if slug=='matrix-multiplication' else '1/2'
 assert r['score']==score and r.get('score_relation')=='attained',f'overhead needs score {score} with relation attained: '+r['id']
 assert not {'k_exponent','k_relation','rate_constant','l_constant'}&set(r),'A row has overhead and another third key: '+r['id']
 if slug=='matrix-multiplication':overhead.parse(slug,r['overhead'])
 else:assert r['overhead'] in (SAT_BOUNDS if slug=='3sat' else TAPE_BOUNDS),'overhead is not a bound of this board: '+r['id']
def check_factor(slug,r,meta):
 """The factor behind the power on 3SUM, APSP and Subset Sum (Lead, 2027-01-02): "log^1.5", or a division, "log^-1" (factor.py), on an attained row.
 The third ranking key of these boards: a division ranks before the rows of its score with no factor, a factor after them. Not yet on a
 Lean Verified row: the verifier compares the scores alone, so it would take such a row as equal to one with no factor."""
 if 'factor' not in r:return
 assert slug in factor.BOARDS,'factor is only for the boards '+', '.join(factor.BOARDS)+': '+r['id']
 assert r['kind']!='baseline' and r.get('score_relation')=='attained','factor needs relation attained, on a row that is not the baseline: '+r['id']
 assert not {'overhead','k_exponent','k_relation','rate_constant','l_constant'}&set(r),'A row has factor and another third key: '+r['id']
 assert meta.get('site_tier')!='verified','The verifier does not read a factor yet, so a Lean Verified row can not have one: '+r['id']
 factor.parse(r['factor'])
def safe_path(rel):
 p=ROOT/rel
 assert not p.is_symlink(),rel
 assert p.resolve().is_relative_to(ROOT),rel
 assert p.is_file(),rel
 return p
for p in (ROOT/'schemas').glob('*.json'):Draft202012Validator.check_schema(json.loads(p.read_text()))
registry=load('registry.json');validate(registry,load('schemas/registry-v1.json'))
for listing in registry['repositories']:
 manifest=listing['manifest_source']
 if manifest:
  raw=safe_path(manifest['path']).read_bytes();assert manifest['revision']=='sha256:'+hashlib.sha256(raw).hexdigest(), f"Manifest hash mismatch: {listing['repo']} ({manifest['path']})"
  validate(json.loads(raw),load('schemas/manifest-v1.json'))
for stem in ['submissions','chart-cross-check']:validate(load(stem+'.json'),load('schemas/'+stem+'-v1.json'))
if (ROOT/'direct-notes.json').exists():
 # Reviewed credit notes for direct rows: plain text for a tooltip, at most one predecessor link each.
 for key,n in load('direct-notes.json')['notes'].items():
  assert re.fullmatch(r'direct-(issue|pr)-\d+',key),key
  assert predecessor_ok(n),key
  # Credited authors (optional; Other bounds rows only, see below): 1-5 distinct GitHub logins, in credit order.
  assert set(n)<={'text','predecessor','authors','credit','upgrades'},key
  # The hand claim of an Other bounds row that a Lean Verified result upgrades in place (optional; upgrades_ok).
  if 'upgrades' in n:
   assert upgrades_ok(n['upgrades']),key
   known=load('direct-submissions.json')['entries'].get(key)
   assert not known or known['submission']['problem'] not in ('dft','3sum','apsp','subset-sum','directed-sssp','3sat','matrix-multiplication'),'An upgrade on a board row: '+key
  # A display credit (optional; Other bounds and Big O direct rows): a plain-text author line and names (credit_ok).
  if 'credit' in n:
   assert credit_ok(n['credit']),key
  if 'authors' in n:
   a=n['authors'];assert isinstance(a,list) and 0<len(a)<=5 and len(set(a))==len(a) and all(isinstance(x,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',x) for x in a),key
   known=load('direct-submissions.json')['entries'].get(key)
   assert not known or known['submission']['problem'] not in ('dft','3sum','apsp','subset-sum','directed-sssp','3sat','matrix-multiplication'),'Credited authors on a board row: '+key
  # Plain text, except that a note may hold KaTeX between \( and \) (every board and Other bounds page renders a credit note with inlineMath, as of 08fc83c8).
  assert 0<len(n['text'])<=500 and not re.search(r'[<>&$]',n['text']) and not re.search(r'\\',re.sub(r'\\\(.*?\\\)','',n['text'],flags=re.S)),key
for name in ('direct-other.json','prove2me.json'):
 if (ROOT/name).exists():check_author_links(name,load(name))
withdrawn={}
if (ROOT/'direct-notes.json').exists():
 # Direct submissions their submitter withdrew: the refresh lists no row for them, with the reason on record.
 withdrawn=load('direct-notes.json').get('withdrawn',{})
 for key,reason in withdrawn.items():
  assert re.fullmatch(r'direct-(issue|pr)-\d+',key),key
  assert 0<len(reason)<=500 and key not in load('direct-notes.json')['notes'],key
# Reviewed notes on how a record is proved, by board slug and row id, and board notes for every row of one repository
# (data/method-notes.json): plain text for a tooltip and for the chat facts. The text rules are asserts. A noted row that
# is not on its board is only a warning: rows leave a board by themselves (a withdrawn submission, a closed issue, a hold),
# and the hourly refresh runs this check, so a missing row must not stop it.
method_notes={}
# Math is inline TeX in \( \) pairs, as in the Other bounds notes (Lead, 2026-11-04; KaTeX for all math). Outside the
# pairs a note has no backslash; no $ anywhere.
NOTE_MATH=re.compile(r'\\\((?:(?!\\[()]).)+?\\\)')
note_text=lambda text:isinstance(text,str) and text==text.strip() and 0<len(text)<=500 and not re.search(r'[<>&$\n]',text) and '\\' not in NOTE_MATH.sub('',text)
if (ROOT/'method-notes.json').exists():
 method_notes=load('method-notes.json')
 assert method_notes['schema_version']==1 and set(method_notes)<={'schema_version','boards','board_notes'}
 slugs={e['slug'] for e in registry['problems']}
 assert set(method_notes.get('boards',{}))<=slugs and set(method_notes.get('board_notes',{}))<=slugs,'Method notes for an unknown board'
 for board,notes in method_notes.get('boards',{}).items():
  for row_id,text in notes.items():assert note_text(text),(board,row_id)
 for board,shared in method_notes.get('board_notes',{}).items():
  for note in shared:
   assert set(note)=={'repo','text'} and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',note['repo']) and note_text(note['text']),(board,note.get('repo'))
# What CrocSwap main certifies (data/crocswap_cert.py): the site reads it to show the review note on a CrocSwap PR row.
if (ROOT/'crocswap-certifications.json').exists():
 certs=load('crocswap-certifications.json')
 assert certs['schema_version']==1 and certs['repo']=='CrocSwap/integer-mult-bounds'
 stamped=lambda r:re.fullmatch(r'[0-9a-f]{40}',r['commit']) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',r['committed_at'])
 assert len({r['commit'] for r in certs['selected_revisions']})==len(certs['selected_revisions'])
 for r in certs['selected_revisions']:
  assert stamped(r) and re.fullmatch(r'\d+(/\d+)?',r['kappa']) and all(type(n) is int for n in r['source_prs']),r['commit']
 for pr,r in certs['frontiers'].items():assert pr.isdigit() and stamped(r) and re.fullmatch(r'\d+(/\d+)?',r['kappa']),pr
 for name,source in certs.get('ledger',{}).items():
  assert name in ('pr-ledger','pr-intake-decisions') and re.fullmatch(r'[0-9a-f]{40}',source['blob']),name
  for disposition,numbers in source['dispositions'].items():assert disposition and all(type(n) is int for n in numbers),(name,disposition)
 assert 'read_error' not in certs or set(certs['read_error'])=={'since','message'}
print('Checked',registry['checked_at'])
print('problem | verified | certified-conditional | claimed (observed maximum/minimum) | records')
for entry in registry['problems']:
 p=load(entry['data_file']);check_author_links(entry['data_file'],p);validate(p,load('schemas/problem-v1.json'));assert p['problem_id']==entry['problem_id'];assert p['model']['id']==p['problem_id'].split('/')[1]
 records=p['records'];ids=[r['id'] for r in records];assert len(ids)==len(set(ids));assert set(ids)==set(p['record_metadata'])
 # A model that carries another (apsp/randomized-word-ram carries apsp/word-ram: a deterministic algorithm is a randomized one) reads
 # the rows of that file onto its own board and keeps no baseline of its own: the classic is the carried one. The site does the same.
 carried=[]
 if entry.get('carries'):
  assert p['score']['encoding']!='density-time',entry['problem_id']
  assert entry is not next(e for e in registry['problems'] if e['slug']==entry['slug']),'The first model of a slug carries nothing: '+entry['problem_id']
  for carried_id in entry['carries']:
   source=next((e for e in registry['problems'] if e['problem_id']==carried_id),None)
   assert source is not None and source is not entry and not source.get('carries') and source['slug']==entry['slug'],'carries: '+carried_id
   other=load(source['data_file'])
   assert {k:v for k,v in other['score'].items() if k!='definition'}=={k:v for k,v in p['score'].items() if k!='definition'},'The score of a carried model differs: '+carried_id
   carried+=other['records']
  assert not set(ids)&{r['id'] for r in carried},'A row id is on both models of '+entry['slug']
  assert not any(r['kind']=='baseline' for r in records),'A carrying model has no baseline of its own: '+entry['problem_id']
 else:
  assert records[0]['kind']=='baseline'
  assert records[0]['submitted_at'] is None
  assert isinstance(p['record_metadata']['classical-baseline']['publication_year'],int)
 slug_ids={r['id'] for e in registry['problems'] if e['slug']==entry['slug'] for r in load(e['data_file'])['records']}
 for row_id in sorted(set(method_notes.get('boards',{}).get(entry['slug'],{}))-slug_ids):print('Warning: method note for a row that is not on the board:',entry['slug'],row_id)
 for r in records:
  assert r['id'] not in withdrawn,'Withdrawn submission listed: '+r['id']
  # An open endpoint (every saving below, or every exponent above, the score) is legal in
  # both directions; only a baseline must be attained.
  if r.get('score_relation')=='strict-upper-bound':assert r['kind']!='baseline',r['id']
  # The constant c of L_N[theta, c] (Lead, 2026-11-27): the second ranking key of the randomized integer factoring board
  # only, an exact positive rational in lowest terms (the schema gives its form).
  if 'l_constant' in r:
   assert entry['slug']=='integer-factoring-randomized','l_constant is only for the randomized integer factoring board: '+r['id']
   c=Fraction(r['l_constant']);assert c>0 and str(c)==r['l_constant'],'l_constant is not a positive rational in lowest terms: '+r['id']
  check_rate_constant(entry['slug'],r)
  check_k_exponent(entry['slug'],r)
  check_overhead(entry['slug'],r)
  check_factor(entry['slug'],r,p['record_metadata'][r['id']])
  # The exact-dft race is closed (src/lib/closed-boards.ts; Nil, 2026-12-30): a lower bound says that no saving is above 1/2. A
  # row above 1/2 must not stop the refresh, but it contradicts the closed line: warn, so the run log and the reviewer see it.
  if entry['slug']=='exact-dft' and Fraction(r['score'])>Fraction(1,2):
   print('Warning: exact-dft has a row above 1/2; it contradicts the closed line in src/lib/closed-boards.ts:',r['id'])
  if p['score']['encoding']=='density-time':
   # directed-sssp (data/sssp.py): a point row "D ; T" in the verifier's normal form, or a function row (the
   # classic, papers) in function_text normal form. Only a point row can be Lean Verified. A point row whose T is
   # worse than the classic time at its D needs Lean Verified evidence, as on the other boards (Nil ruling 2026-11-02).
   import sssp
   if ' ; ' in r['score']:
    t=sssp.parse(r['score'])
    if t[2:]>sssp.time_at(sssp.parse_function(records[0]['score']),t[:2]):
     assert p['record_metadata'][r['id']].get('site_tier')=='verified' and r.get('rerun_status',{}).get('state')=='passed','A row worse than the classical baseline without Lean Verified evidence: '+r['id']
   else:
    sssp.parse_function(r['score'])
    assert r['tier']=='claimed' and p['record_metadata'][r['id']].get('site_tier')=='claimed','A function row cannot be Lean Verified: '+r['id']
   chart=p['chart'];[sssp.density(x) for x in chart['ticks']];sssp.parse_function(chart['lower_bound'])
   for line in chart['lines']:sssp.parse_function(line['function']);sssp.density(line['up_to']);assert line['row'] in ids,line['id']
  else:
   assert 'chart' not in p
   q=Fraction(r['score']);assert str(q)==r['score'];assert Fraction(p['score']['minimum'])<=q<=Fraction(p['score']['maximum'])
   # A row worse than the classical baseline needs Lean Verified evidence (Nil ruling 2026-11-02: a stepping stone;
   # the lead, 2026-11-02: Lean Verified rows only). A tie is not worse.
   classic=Fraction(next(x for x in carried+records if x['id']=='classical-baseline')['score'])
   # At the classic score, a factor that is not a division makes the bound worse than the classic one.
   if (q<classic if p['score']['direction']=='higher-is-better' else q>classic) or q==classic and 'factor' in r and factor.parse(r['factor'])>factor.NONE:
    assert p['record_metadata'][r['id']].get('site_tier')=='verified' and r.get('rerun_status',{}).get('state')=='passed','A row worse than the classical baseline without Lean Verified evidence: '+r['id']
  if 'source_commit' in r:assert r['source_commit']!='0'*40
  a=r['artifact'];assert a['sha256']!='0'*64;assert hashlib.sha256(safe_path(a['path']).read_bytes()).hexdigest()==a['sha256'],r['id']
  m=p['record_metadata'][r['id']]
  assert not m.get('site_badge',False),'No site receipt exists'
  if r['upstream_status'] in ['open','closed-unmerged']:assert not m['eligible_for_record']
  if r['tier']=='certified-conditional':safe_path(r['evidence']['certificate_path'])
  if 'rerun_status' in r:
   validate(r['rerun_status'],load('schemas/records-v1.json')['items']['properties']['rerun_status'])
   if r['rerun_status']['state']!='pending':
    checked_receipt=json.loads(safe_path(r['rerun_status']['receipt_path']).read_text())
    if 'artifact_sha256' in checked_receipt:assert hashlib.sha256(safe_path(checked_receipt['artifact_path']).read_bytes()).hexdigest()==checked_receipt['artifact_sha256']
    for kind in ('log','time'):
     if kind+'_sha256' in checked_receipt:assert hashlib.sha256(safe_path(checked_receipt[kind+'_path']).read_bytes()).hexdigest()==checked_receipt[kind+'_sha256']
  if r['id']=='anthropic-2026':
   assert r['tier']==m['site_tier']=='verified'
   assert r['submitted_at']==load('sources/arxiv-2610.06783-v1.json')['submitted_at']
   assert r['rerun_status']==load('sources/anthropic-rerun-status.json')[entry['slug']]
  if r['id'].startswith('crocswap-'):assert m['comparison_key']=='crocswap/integer-multiplication-v1'
  if r['id'].startswith('crocswap-pr-'):
   source=submission_by_pr()[m['pr_number']]
   assert r['submitted_at']==source['submitted_at'] and r['submitted_at'].endswith('Z')
   assert m['publication_date_precision']=='date-time'
 choose=min if p['score']['direction']=='lower-is-better' else max
 vals=[]
 for tier in TIERS:
  if p['score']['encoding']=='density-time':
   vals.append(str(sum(r['tier']==tier for r in records))+' rows');continue
  pool=[Fraction(r['score']) for r in records+carried if r['tier']==tier];vals.append(str(choose(pool)) if pool else '—')
 print(entry['problem_id'] if carried else entry['slug'],'|',' | '.join(vals),'|',len(records+carried))
sub=load('submissions.json')['items'];assert len(sub)==len({s['pr_number'] for s in sub});assert {s['pr_number'] for s in sub}=={p['number'] for p in load('sources/crocswap-pulls.json')}
assert sub[0]['pr_number']==1 and sub[0]['submitted_at']=='2026-10-07T20:58:44Z'
assert any(s['upstream_status']=='merged' for s in sub) and any(s['upstream_status']=='open' for s in sub)
nums=[s for s in sub if s['pr_number']<=44 and s['claimed_score'] is not None];assert len(nums)==42
assert Fraction(nums[0]['claimed_score'])==Fraction('1.7523184e-18');assert Fraction(nums[-1]['claimed_score'])==Fraction('4.100629254e-5')
receipt_path=ROOT/'sources/anthropic-comparator-receipt.json'
if receipt_path.exists():
 receipt=json.loads(receipt_path.read_text())
 for kind in ['log','time']:
  assert hashlib.sha256(safe_path(receipt[kind+'_path']).read_bytes()).hexdigest()==receipt[kind+'_sha256']
 assert receipt['comparator_exit_code']==0 and len(receipt['targets'])==5
print('All schemas, IDs, score ranges, rational encodings, source hashes, PR coverage and chart checks passed.')
print('Observed best numbers are not global record claims. Open PRs and unreviewed comparison tracks cannot hold the record.')

print('Scores marked strict-upper-bound are excluded endpoints, not attained values.')
