"""Reviewed PR packages and reviewed issue ports can verify an existing author's row after receipt admission.

Null pins disable a binding. A reviewer must pin the PR, fork repository/head,
controller, and remapping_review (changed_files_sha256 and review text). The
changed-files digest covers every package path, blob, mode and size checked by
inspect_pr and by validate_pr_result. It binds the human upstream/remapping
review to exactly those bytes. This module never admits a receipt itself.

reviewed_issue_bindings (task 07840cc3, 2026-11-15: OpenAI's 3-SAT proof, ported to the verifier's statement by Big O
Speedrun) is the issue-route twin: the check chain runs on issues only, so a PR binding cannot carry such a port. A
binding pins the row, the problem and bound, the port's repository, commit and source_subdir, the login that files
the issue, the upstream repository and commit of the row, the "Ported by" line and a review text. It names no issue
number, so it can go live before the issue is filed: every issue claim with exactly these pins is suppressed (no
submitter row), and its Lean Verified result upgrades the row in place. The row keeps its authors (Nil, 2026-11-09:
a porter shows only as "Ported by"); meta.refiled_by holds the line while the row is verified.

reviewed_pr_issue_pairs (verifier #444, Lead 2026-12-27: Joseph Bebel's APSP proof is too long for the PR route, and the
check chain takes only issues) joins a PR and the issue of the same author with the same commit, so the files are the
same: one row, the PR's, with its id, author and date. See paired_issue and pair_results.
"""
import re
from direct_import import canonical, sha, PROBLEMS

# The boards whose direct results are rows of the board file (direct_refresh.py writes them).
SLUGS={'dft':'exact-dft','3sum':'3sum','apsp':'apsp','subset-sum':'subset-sum','directed-sssp':'directed-sssp','3sat':'3sat','matrix-multiplication':'matrix-multiplication'}

def hexpin(value, length=40):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{'+str(length)+'}',value) is not None

def active(binding):
    review=binding.get('remapping_review') or {}
    return (type(binding.get('pr_number')) is int and binding['pr_number']>0
        and isinstance(binding.get('package_repo'),str)
        and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',binding['package_repo'])
        and all(hexpin(binding.get(k)) for k in ('package_head','controller','upstream_commit'))
        and hexpin(review.get('changed_files_sha256'),64)
        and isinstance(review.get('review'),str) and bool(review['review'].strip()))

ISSUE_PINS={'row_id','problem','bound','repo_url','commit','source_subdir','submitter','upstream_repo','upstream_commit','ported_by','review'}

def active_issue(binding):
    """Every pin set, in its exact form. source_subdir is None or a relative folder."""
    return (isinstance(binding,dict) and set(binding)==ISSUE_PINS
        and isinstance(binding['row_id'],str) and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,80}',binding['row_id']) is not None
        and binding['problem'] in SLUGS and isinstance(binding['bound'],str)
        and isinstance(binding['repo_url'],str) and re.fullmatch(r'https://github\.com/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}',binding['repo_url']) is not None
        and hexpin(binding['commit']) and hexpin(binding['upstream_commit'])
        and (binding['source_subdir'] is None or (isinstance(binding['source_subdir'],str) and re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',binding['source_subdir']) is not None and '..' not in binding['source_subdir'].split('/')))
        and isinstance(binding['submitter'],str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',binding['submitter']) is not None
        and isinstance(binding['upstream_repo'],str) and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',binding['upstream_repo']) is not None
        and isinstance(binding['ported_by'],str) and re.fullmatch(r'Ported by [A-Za-z0-9][A-Za-z0-9 .,&()-]{0,79}',binding['ported_by']) is not None
        and isinstance(binding['review'],str) and bool(binding['review'].strip()))

def issue_claim_matches(binding,claim):
    sub=claim.get('submission') or {};item=claim.get('item') or {}
    return (claim.get('route')=='issue' and (item.get('user') or {}).get('login')==binding['submitter']
        and sub.get('problem')==binding['problem'] and sub.get('bound')==binding['bound']
        and sub.get('repo_url')==binding['repo_url'] and sub.get('commit')==binding['commit']
        and sub.get('source_subdir')==binding['source_subdir'] and sub.get('entrypoint','Race.bound')=='Race.bound')

def apply_bindings(documents,claims,final_states,config):
    suppressed=set()
    fingerprints={sha(canonical(tree).encode()) for tree in
        [config.get('controller_blobs',{}),*config.get('previous_controller_blobs',{}).values()]}
    # A deleted binding must also remove verification owned by this mechanism.
    for doc in documents.values():
        for row in doc['records']:
            meta=doc['record_metadata'][row['id']]
            if meta.pop('reviewed_pr_binding',None):
                row['tier']='claimed';row.pop('rerun_status',None)
                meta['site_tier']='claimed'
                for name in ('receipt_url','verification_source_commit'):meta.pop(name,None)
                meta['proof_status']='Reviewed package receipt is no longer applicable; claim retained.'
            # An issue binding keeps the row's own proof_status while unbound, to put it back.
            if meta.get('reviewed_issue_binding'):
                meta.pop('reviewed_issue_binding')
                row['tier']='claimed';row.pop('rerun_status',None)
                meta['site_tier']='claimed'
                for name in ('receipt_url','verification_source_commit','verification_source_url','refiled_by'):meta.pop(name,None)
                meta['proof_status']=meta.pop('unbound_proof_status',meta.get('proof_status'))
    for binding in config.get('reviewed_pr_bindings',[]):
        doc=documents.get(SLUGS.get(binding.get('problem')))
        if not doc:continue
        row=next((r for r in doc['records'] if r['id']==binding.get('row_id')),None)
        if not row:continue
        meta=doc['record_metadata'][row['id']]
        if not active(binding):continue
        key='direct-pr-'+str(binding['pr_number']);claim=claims.get(key)
        if not claim or claim.get('route')!='pull_request':continue
        sub=claim['submission'];item=claim['item']
        expected=dict(number=binding['pr_number'],head=binding['package_head'],
            changed_files_sha256=binding['remapping_review']['changed_files_sha256'],controller=binding['controller'])
        if not (item.get('number')==binding['pr_number']
            and item.get('head',{}).get('sha')==binding['package_head']
            and item.get('head',{}).get('repo',{}).get('full_name')==binding['package_repo']
            and sub.get('repo_url')=='https://github.com/bigospeedrun/verifier'
            and sub.get('commit')==binding['package_head']
            and sub.get('source_subdir')==binding['source_subdir']
            and sub.get('problem')==binding['problem'] and sub.get('bound')==binding['bound']
            and row.get('source_commit')==binding['upstream_commit'] and row.get('score')==binding['bound']
            and row.get('score_relation')=='attained'
            and row.get('source',{}).get('url','').startswith('https://github.com/'+binding['upstream_repo']+'/blob/'+binding['upstream_commit']+'/')
            and meta.get('comparison_key')==PROBLEMS[binding['problem']][0]+'/v1'):continue
        # Exact reviewed packages do not create a second submitter-owned row,
        # even while their proof is pending.
        suppressed.add(key)
        state=final_states.get(key+':'+sha(canonical(sub).encode()))
        proof=state.get('evidence') if state and state['decision']!='lean-verified' else claim.get('verification')
        if not proof or proof.get('pr_identity')!=expected or proof.get('controller_fingerprint') not in fingerprints:continue
        decision=state['decision'] if state and state['decision']!='lean-verified' else proof.get('decision')
        if decision not in ('lean-verified','blocked','pending'):continue
        passed=decision=='lean-verified'
        row['tier']='verified' if passed else 'claimed';meta['site_tier']=row['tier']
        row['rerun_status']=dict(state='passed' if passed else 'failed' if decision=='blocked' else 'pending',
            checked_at=proof['checked_at'],receipt_path=proof['receipt_path'])
        meta.update(reviewed_pr_binding=key,receipt_url=proof['receipt_url'],
            verification_source_commit=binding['package_head'],proof_status=proof['reason'])
    for binding in config.get('reviewed_issue_bindings',[]):
        if not active_issue(binding):continue
        doc=documents.get(SLUGS[binding['problem']])
        row=next((r for r in doc['records'] if r['id']==binding['row_id']),None) if doc else None
        if not row:continue
        meta=doc['record_metadata'][row['id']]
        if not (row.get('source_commit')==binding['upstream_commit'] and row.get('score')==binding['bound']
            and row.get('score_relation')=='attained'
            and row.get('source',{}).get('url','').startswith('https://github.com/'+binding['upstream_repo']+'/blob/'+binding['upstream_commit']+'/')
            and meta.get('comparison_key')==PROBLEMS[binding['problem']][0]+'/v1'):continue
        # Every matching issue: never a submitter-owned row, pending or not. The newest Lean Verified result upgrades.
        best=None
        for key,claim in sorted(claims.items()):
            if not key.startswith('direct-issue-') or not issue_claim_matches(binding,claim):continue
            suppressed.add(key)
            state=final_states.get(key+':'+sha(canonical(claim['submission']).encode()))
            proof=state.get('evidence') if state and state['decision']!='lean-verified' else claim.get('verification')
            if not proof or proof.get('controller_fingerprint') not in fingerprints or proof.get('pr_identity') is not None:continue
            decision=state['decision'] if state and state['decision']!='lean-verified' else proof.get('decision')
            if decision=='lean-verified' and (best is None or proof['checked_at']>best[1]['checked_at']):best=(key,proof)
        if not best:continue
        key,proof=best
        meta.setdefault('unbound_proof_status',meta.get('proof_status'))
        row['tier']='verified';meta['site_tier']='verified'
        row['rerun_status']=dict(state='passed',checked_at=proof['checked_at'],receipt_path=proof['receipt_path'])
        meta.update(reviewed_issue_binding=key,receipt_url=proof['receipt_url'],verification_source_commit=binding['commit'],
            verification_source_url=binding['repo_url']+'/tree/'+binding['commit']+('/'+binding['source_subdir'] if binding['source_subdir'] else ''),
            proof_status=proof['reason'],refiled_by=binding['ported_by'])
    return suppressed

PAIR_PINS={'pr_number','problem','bound','source_subdir','issue_repo','commit','submitter','review'}

def active_pair(pair):
    """Every pin set, in its exact form. commit is the PR's head and the issue's commit; source_subdir the PR's folder."""
    return (isinstance(pair,dict) and set(pair)==PAIR_PINS
        and type(pair['pr_number']) is int and pair['pr_number']>0
        and pair['problem'] in SLUGS and isinstance(pair['bound'],str) and bool(pair['bound'])
        and isinstance(pair['source_subdir'],str) and re.fullmatch(r'submissions/'+re.escape(pair['problem'])+r'/[a-z0-9][a-z0-9-]{0,79}',pair['source_subdir']) is not None
        and isinstance(pair['issue_repo'],str) and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',pair['issue_repo']) is not None
        and hexpin(pair['commit'])
        and isinstance(pair['submitter'],str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',pair['submitter']) is not None
        and isinstance(pair['review'],str) and bool(pair['review'].strip()))

def paired_issue(key,claim,claims,config):
    """The key of the PR that this issue is paired with, or None. Every pin of the pair must match the issue and the PR, and
    the PR must be listed (open or merged). Anything else is a separate submission with its own row, as without a pair."""
    sub=claim.get('submission') or {};login=((claim.get('item') or {}).get('user') or {}).get('login')
    if claim.get('route')!='issue' or not key.startswith('direct-issue-'):return None
    for pair in config.get('reviewed_pr_issue_pairs',[]):
        if not active_pair(pair):continue
        if not (login==pair['submitter'] and sub.get('problem')==pair['problem'] and sub.get('bound')==pair['bound']
            and sub.get('repo_url')=='https://github.com/'+pair['issue_repo'] and sub.get('commit')==pair['commit']
            and sub.get('source_subdir') is None and sub.get('entrypoint','Race.bound')=='Race.bound'):continue
        pr=claims.get('direct-pr-'+str(pair['pr_number'])) or {};item=pr.get('item') or {};own=pr.get('submission') or {}
        if (pr.get('route')=='pull_request' and item.get('number')==pair['pr_number']
            and (item.get('user') or {}).get('login')==pair['submitter'] and (item.get('head') or {}).get('sha')==pair['commit']
            and own.get('commit')==pair['commit'] and own.get('problem')==pair['problem'] and own.get('bound')==pair['bound']
            and own.get('source_subdir')==pair['source_subdir'] and own.get('entrypoint','Race.bound')=='Race.bound'):
            return 'direct-pr-'+str(pair['pr_number'])
    return None

def pinned_folder(submission,config):
    """The folder that a check of this issue source reads (trust pinned_profiles, direct_import.reviewed_profile), or None."""
    found=[p for p in config.get('pinned_profiles',[]) if all(p.get(k)==submission[k] for k in ('problem','repo_url','commit'))]
    return (found[0].get('execution') or {}).get('source_subdir') if len(found)==1 else None

PAIR_WAITS='Submitted bound; the result of verifier issue #{number} waits for a review. The bound remains Claimed.'

def pair_results(claims,final_states,config,no_verdict):
    """(changed, suppressed): a copy of each paired PR claim with the result of its issues, and the issues' keys (no row of
    their own, checked or not). The claims themselves stay as they are, so each entry keeps its own receipt.

    The newest Lean Verified issue result verifies the PR row, when the check read the PR's folder. An issue result without
    a verdict (no_verdict: time, chain or setup stop) leaves the row Claimed with that status. A rejection of the PR or of an issue is
    never overruled by another pass, and any other end without a pass is shown: the row stays Claimed and its feed state is
    'held' (pair_review), so nothing posts before the lead has looked."""
    decided=lambda key,claim:(final_states.get(key+':'+sha(canonical(claim['submission']).encode())) or {}).get('decision')
    fingerprints={sha(canonical(tree).encode()) for tree in
        [config.get('controller_blobs',{}),*config.get('previous_controller_blobs',{}).values()]}
    groups={};changed={}
    for key,claim in claims.items():
        pr=paired_issue(key,claim,claims,config)
        if pr:groups.setdefault(pr,[]).append((claim['item']['number'],key,claim))
    for pr,issues in groups.items():
        own=claims[pr];state=decided(pr,own);row=dict(own);passed=[];ended=[]
        for number,key,claim in sorted(issues,key=lambda x:x[0]):
            decision=decided(key,claim);proof=claim.get('verification')
            if decision in (None,'lean-verified') and proof:
                if (proof.get('decision')=='lean-verified' and proof.get('pr_identity') is None and proof.get('controller_fingerprint') in fingerprints
                    and pinned_folder(claim['submission'],config)==own['submission']['source_subdir']):passed.append((proof['checked_at'],number,proof))
                else:ended.append((number,'unmatched',claim))
            elif decision not in (None,'lean-verified'):ended.append((number,decision,claim))
        rejected=[x for x in ended if x[1]=='blocked']
        if state in ('blocked','held') or rejected:
            row.pop('verification',None)
            if passed or rejected:row['pair_review']=True
            if state not in ('blocked','held'):row['review_note']=rejected[-1][2].get('review_note') or PAIR_WAITS.format(number=rejected[-1][0])
        elif own.get('verification'):pass  # The PR's own check passed: its receipt stays.
        elif passed:
            row['verification']=max(passed,key=lambda x:x[:2])[2];row.pop('review_note',None)
        elif ended:
            number,decision,claim=ended[-1]
            row['review_note']=claim.get('review_note') or PAIR_WAITS.format(number=number)
            if decision not in no_verdict:row['pair_review']=True
        changed[pr]=row
    return changed,{key for issues in groups.values() for _,key,_ in issues}
