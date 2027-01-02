#!/usr/bin/env python3
"""Refresh verifier issues/PRs as data, staging a complete validated transaction."""
import argparse
import base64
import copy
import io
import json
import os
from pathlib import Path
import re
import sssp
from author_links import author_entry
from direct_note_rules import credit_ok,upgrades_ok
import shutil
import subprocess
import sys
import tempfile
import zipfile
from fractions import Fraction
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from direct_github import GitHub, GitHubError
from direct_import import (REPOSITORY, PROBLEMS, Rejected, require, read_json, sha,
    canonical, parse_body, is_test_submission, validate_result, statement_fixture, board_score, board_third, ct_bound)
from pr_record_binding import apply_bindings, pair_results, paired_issue, pinned_folder, SLUGS
from refresh import claim_date, is_silent_draft
from direct_pr import PREFIX, archive_members, inspect_pr, validate_pr_result

ROOT=Path(__file__).resolve().parent
# Source repositories that their owner merged into another one and deleted, so GitHub does not redirect the old name (Lead,
# 2026-12-27). An entry is added only after every pinned commit was found, with the same hash, in the new repository. The
# refresh reads the commit there, and a row links it there. The submission and its receipt keep the recorded repo_url. Without
# an entry the old name answers 404 and the row goes: verifier #94 and #104 left the Subset Sum board on 2026-11-27.
MOVED_REPOS={old.lower():new for old,new in json.loads((ROOT/'moved-repos.json').read_text())['moved'].items()}
def current_repo(repo_url):
    """owner/name of the repository that has the source of a submission now."""
    repo=repo_url.removeprefix('https://github.com/')
    return MOVED_REPOS.get(repo.lower(),repo)
# GitHub's answers for a source commit that is not there: 404 (no such repository, or a private one), 409 (the repository is
# empty) and 422 (the repository has no such commit). Any other error (403, a rate limit, 5xx, no connection) says nothing
# about the source: it stops the import, and the previous bundle stays.
SOURCE_MISSING={404,409,422}
# SLUGS (pr_record_binding.py): the boards whose direct results are rows of the board file.
# Other bounds rows with a trusted verifier statement: a Lean Verified result (from the Lean checkpoint
# on, as on the boards; a later nanoda rejection removes it) becomes a claim of the row in
# direct-other.json (merged by src/lib/other-merge.ts); an open, failed or held submission is not
# listed there, so nothing posts before the proof check passes (Nil, 2026-10-23). bound: the row's form.
OTHER={'average-sensitivity':dict(bound='\\mathrm{{AS}}(f)\\le {value}d\\sqrt n',
    statement='BigOSpeedrun.AverageSensitivity.Bound'),
    'catalan':dict(bound='\\mu(G)\\le {value}',statement='BigOSpeedrun.Catalan.Bound'),
    'snaky':dict(bound='\\text{{Maker moves}}\\le {value}',statement='BigOSpeedrun.Snaky.Bound'),
    # A higher saving is better: the shown value is rounded down (display_down), and the row form is a lower bound.
    'heilbronn-triangle':dict(bound='\\eta\\ge {value}',statement='BigOSpeedrun.HeilbronnTriangle.Bound',higher=True),
    'prime-gaps':dict(bound='H_1\\le {value}',statement='BigOSpeedrun.PrimeGaps.Bound'),
    # Verifier #244: Nj selected edges, a whole number; fewer is better (the row's form Nj\le value).
    'unit-distance-grid':dict(bound='Nj\\le {value}',statement='GridRefinement.Bound.{0}'),
    # Verifier #249: the fraction c of E[R] >= c E[OPT]; a larger fraction is better, so the shown value is rounded down.
    'matroid-prophet':dict(bound='\\mathbb{{E}}[R]\\ge {value}\\mathbb{{E}}[\\mathrm{{OPT}}]',statement='OAI.MatroidProphet.Bound',higher=True),
    # Verifier #259: the coefficient c of W_r(k) > k^{{c k \\lfloor\\log_2 r\\rfloor}}; a larger c is better, so the shown value is rounded down.
    # Verifier #259: the coefficient c of W_r(k) > k^{{c k floor(log2 r)}}; a larger c is better. The hand rows of this
    # board show the exact fraction (1/9, 1/25), so a short exact coefficient shows as it is (exact) and a long one
    # falls back to the rounded-down decimal, as on the other higher-is-better rows.
    'van-der-waerden':dict(bound='W_r(k)>k^{{({value})k\\lfloor\\log_2r\\rfloor}}',statement='BigOSpeedrun.VanDerWaerden.Bound',higher=True,exact=24),
    # Verifier #264: the coefficient c of kappa* >= c, 0 < c <= 1; a larger c is better. The rounded-down form
    # d.ddddd\cdot10^{-1} reads badly for a share below 1, so a short exact fraction shows as it is (exact, as van der
    # Waerden: 19/27), and a long one falls back to the rounded-down decimal.
    'critical-line-zeros':dict(bound='\\kappa^{{*}}\\ge {value}',statement='BigOSpeedrun.CriticalLineZeros.Bound',higher=True,exact=24),
    # Verifier #321 and #371: gap^{-1} <= A d^p, the bound "A*d^p" or a bare "A" (p = 17; direct_import.ct_bound); a
    # smaller A is better, so the shown value is rounded up. The row's claims have the form A d^p (80{,}000d^{17}), ranked
    # by p, then A (src/lib/other-rank.ts parseDegreeClaim), so the display is A in that form with the exponent of the bound.
    'contingency-tables':dict(bound='\\mathrm{{gap}}^{{-1}}\\le {value}',statement='BigOSpeedrun.ContingencyTables.Bound',degree=True),
    # Task 66e56b49: the constant c of formal-conjectures' union_closed.variants.yu (an element in at least c #A sets);
    # 0 < c <= 1/2, a larger c is better. The row's hand claims show c as a decimal (0.40420058200518), so the shown value
    # is c rounded down to at most 14 decimal places (places). The target has no Bound predicate, so the proof scope
    # names the formal-conjectures theorem (scope).
    'union-closed':dict(bound='c\\ge {value}',higher=True,places=14,
                        scope="Race.bound : formal-conjectures' union_closed.variants.yu with the constant c ({0})"),
    # Nil and Lead, 2026-12-31: the exponent a of N^a; a smaller a is better, so the shown value is rounded up. The hand claims of
    # the row have the same form (O(N^{1.377858}), display 1.377858).
    'walsh-hadamard-depth-two':dict(bound='O(N^{{{value}}})',statement='BigOSpeedrun.WalshHadamard.Bound'),
    # Verifier #478: the constant C, a whole number; a smaller C is better (the row's form C\le value).
    'sidorenko':dict(bound='C\\le {value}',statement='BigOSpeedrun.Sidorenko.Bound')}
# The contingency-tables statement of #321, def Bound (A : Q) with d ^ 17 (verifier #371 made it Bound p A). A result
# checked on it, or imported before results kept their statement hash, has the proof scope "Bound (A)"; every later
# bare A was checked as Bound 17 A (Reviewer and Lead, 2026-12-14).
CT_STATEMENT_321='bf346962bf677c8ec16a78c68966c3efbc1a12e97a903852349f9084b5f39b4e'
# These hosted smoke identities are permanently excluded, even after label edits.
SMOKE_NUMBERS={1,2}
# A 'Not verified' report with one of these texts is not the final result of this version: it belongs to an
# older or closed submission, or it ends a claimed-only submission that stays listed as Claimed.
# The verifier's fixed sentences that make a Not verified report NOT final (bigospeedrun/verifier scripts/submissions.py report()).
# One counts only at the end of a paragraph (Lead, 2026-11-26): the report quotes the submitter's compile error, so the
# sentence can also appear inside that quote. The quote is one line: from 2026-11-26 a paragraph of its own that ends with
# its code-span fence; before, the next fixed part of the report followed it on the same line, so the paragraph of an
# older report also ends with fixed text, never with the quote.
NOT_FINAL=('This result belongs to an older or closed submission. The current issue is not verified by this result.',
           'The issue or current record changed before compilation. This submission remains Claimed; no proof run started.')
def not_final(body):
    return any(paragraph.strip().endswith(text) for paragraph in re.split(r'\r?\n\s*\n',body) for text in NOT_FINAL)
CLAIMED_ONLY_NOTE='Submitted bound; it did not beat the best Lean Verified result, so no proof run started.'
# Lead, 2026-11-02 (verifier #99): a check that ran out of time is not a verdict. The row stays listed as Claimed with
# this status; its feed state is 'failed', so it never posts (records-feed.ts), also when it comes back after a refresh.
TIMEOUT_NOTE='Submitted bound; the verifier\'s proof check ran out of time, so the proof is neither verified nor rejected. The bound remains Claimed.'
# Lead, 2026-11-02 (verifier #99 rerun 41494392206): a verifier setup that failed before any proof check is our failure,
# not a verdict. As a timeout: listed as Claimed with this status, feed state 'failed', no post.
SETUP_NOTE='Submitted bound; the verifier setup failed before the proof check, so the proof is neither verified nor rejected. The bound remains Claimed.'
# Reviewer, 2026-11-14 (verifier task b1457f08): a check chain that stopped for a verifier problem before a verdict
# (direct_import.chain_stopped). As a timeout: listed as Claimed with this status, feed state 'failed', no post.
CHAIN_NOTE='Submitted bound; the verifier\'s check chain stopped before a verdict, so the proof is neither verified nor rejected. The bound remains Claimed.'
# Lead, 2027-01-01 (direct_import.waits_for_tools): the check must run again after an update of the Lean tools. As a timeout: listed as
# Claimed with this status, feed state 'failed', no post.
TOOLS_NOTE='Submitted bound; its proof check waits for an update of the verifier\'s Lean tools, so the proof is neither verified nor rejected. The bound remains Claimed.'
# The final outcomes that are not a verdict on the proof: the "Not verified" reply does not drop such a row.
NO_VERDICT={'timeout':TIMEOUT_NOTE,'setup':SETUP_NOTE,'chain':CHAIN_NOTE,'tools':TOOLS_NOTE}
NO_VERDICT_LINES={'timeout':'the proof check ran out of time','setup':'the verifier setup failed before the proof check',
                  'chain':'the verifier\'s check chain stopped before a verdict',
                  'tools':'the proof check waits for an update of the Lean tools'}
HELD_NOTE='Proof checks passed; held for a lead review of credit (derivation report). The submitted bound remains Claimed.'
# Lead, 2026-11-23 (verifier #212: "Ported from darkhipo/average-sensitivity-lean @ 78fe0e6" in the commit message; the record
# post went out credited to the porter): a submission that calls itself a port or refile is held for a human credit decision.
# Where it says so: the issue or PR body, the pinned commit's message (the PR's commit messages), the README of the pinned commit
# (an issue's repository). The hold ends when data/direct-notes.json has any note for the entry (a credit note, with or without
# refiledBy: #213 says "ported from" and is new work), or when review-decisions.json approves the digest (derivations).
# Lead, 2026-11-25 (verifier #223: "This submission ports that template to the challenge RAM"): any form of the word port or
# refile counts (port, ports, ported, porting, refile, refiles, refiled, refiling), as a whole word. Letters and a hyphen on
# either side do not count, so report, support, transport, import, portfolio, ported-from-x and re-filed do not match.
PORT_DECLARATION=re.compile(r'(?<![\w-])(?:port(?:s|ed|ing)?|refil(?:e|es|ed|ing))(?![\w-])',re.I)
PORT_NOTE='Proof checks passed; held for a credit note: the submission says it is a port or refile of another proof. The submitted bound remains Claimed.'
PORT_TEXT_LIMIT=200_000  # characters of a README that the declaration check reads
# Lead, 2027-01-02 (verifier #389: its README credits an earlier package that somebody else "ported"; the result is new work and
# waited 20 h): a README also tells the story of earlier work, so there the word alone is no declaration. It counts in the title,
# or in a phrase in which the submission speaks of itself: "is a (Lean compatibility) port", "we ported", "this submission ports",
# "port of", "ported from", "refiled as". A name before it ("Ann's port of X") makes it the work of another person. A word
# in a path or a file name (Submission/Port/Rate.lean, port-openai) never counts.
README_WORD=re.compile(r'(?<![\w/`.-])(?:port(?:s|ed|ing)?|refil(?:e|es|ed|ing))(?![\w/-])',re.I)
README_PHRASE=re.compile(r'(?<![\w-])(?:is|are|was)\s+(?:an?|the|our)\s+(?:[\w-]+(?:\.[\w-]+)*\s+){0,4}(?:port|refile)(?![\w/-])'
    r'|(?<![\w-])(?:we|i|this\s+[\w-]+)\s+(?:have\s+|has\s+|only\s+)?(?:port(?:s|ed)?|refil(?:e|es|ed))(?![\w/-])'
    r'|(?<![\w/`.-])(?:port|refile|porting|refiling)\s+of(?![\w-])'
    r'|(?<![\w/`.-])(?:ported|refiled)\s+(?:to\s+(?:[\w-]+(?:\.[\w-]+)*\s+){1,5})?(?:from|as)(?![\w-])'
    r'|(?<![\w/`.-])refil(?:es|ed|ing)\s+#[0-9]',re.I)
# Not another person: "It's a port of X", "this repository's port of X".
OTHERS_PORT=re.compile(r"(?<![\w-])(?!(?:it|that|this|here|repository|repo|submission|package|project|entry)['\u2019])[\w.-]+['\u2019]s\s+(?:[\w-]+(?:\.[\w-]+)*\s+){0,3}$",re.I)
MATCH_CONTEXT=60  # characters on each side of the matched words in the alert text

def quoted(text,match):
    """The matched words with their context, as one line of plain printable ASCII without a quotation mark: text of an author, only data for its reader."""
    line=' '.join(text[max(0,match.start()-MATCH_CONTEXT):match.end()+MATCH_CONTEXT].split())
    return re.sub(r'[^ -~]|[<>`"]','?',line)[:MATCH_CONTEXT*2+60]

def port_in(text):
    """The port or refile words of an issue body or a commit message, quoted, or ''."""
    match=PORT_DECLARATION.search(text or '')
    return quoted(text,match) if match else ''

def port_in_readme(text):
    """The words with which a README declares its submission a port or refile, quoted, or ''."""
    text=text[:PORT_TEXT_LIMIT]
    heading=re.search(r'^#\s+(.+)$',text,re.M)
    title=heading[1] if heading else next((line for line in text.splitlines() if line.strip()),'')
    match=README_WORD.search(title)
    if match:return quoted(title,match)
    others=lambda m:m[0][:4].lower() in ('port','refi') and OTHERS_PORT.search(text[max(0,m.start()-60):m.start()])
    return next((quoted(text,m) for m in README_PHRASE.finditer(text) if not others(m)),'')

def untrusted_path(path):
    # No verifier script or workflow reads submissions or auto-research notes
    # (checked at verifier c92b9b6), so changes there keep a snapshot valid.
    return path.startswith('submissions/') or path=='auto-research.md' or path.startswith('auto-research/')

def json_bytes(value):return (json.dumps(value,indent=2,ensure_ascii=False)+'\n').encode()

class Importer:
    def __init__(self, api, root=ROOT):
        self.api=api;self.root=Path(root);self.trust={};self.runs={};self.run_jobs={};self.files={};self.notes=[];self.final_states={}
        self.inspected={};self.fetched={}
        self.config=json.loads((self.root/'direct-trust.json').read_text())
        # claimed_only() verdicts by item: {number: {version, updated_at, claimed_only}}. A new comment, label
        # or edit changes updated_at and reads the comments again; an untouched closed item costs no read.
        state=self.root/'direct-submissions.json'
        saved=json.loads(state.read_text()) if state.exists() else {}
        self.claimed_seen=saved.get('claimed_only_cache',{})
        self.claimed_cache={}
        # Same idea for not_verified(): {number: {version, updated_at, not_verified}}.
        self.not_verified_seen=saved.get('not_verified_cache',{})
        self.not_verified_cache={}
        # The ready date of a PR that was a draft (claimed_at): {number: {ready_checked, ready_at}}, read once per updated_at.
        self.ready_seen=saved.get('ready_cache',{})
        self.ready_cache={}
        self.policy_hash=sha(canonical(self.config).encode())
        # The lead approves a held issue result (derivation report) for its exact submission bytes: the digest
        # is in the verifier's bos-direct-v1 result marker. A held PR is approved by merging it by hand.
        decisions=self.root/'review-decisions.json'
        listed=json.loads(decisions.read_text()).get('derivations',[]) if decisions.exists() else []
        self.approved={(d['id'],d['submission_sha256']) for d in listed if d.get('decision')=='approved'}
        # The lead's hold of one entry (Lead, 2026-12-17, verifier#393 a fork of the pending #390; #397): a passing result of a
        # listed id is 'held', and prepare() lists no row for the id at all (no Claimed row, no post) until the entry is
        # removed. An approval does not end it.
        self.holds={h['id']:h for h in (json.loads(decisions.read_text()).get('holds',[]) if decisions.exists() else [])}
        # Lean Verified rows whose source is gone and that the lead decided to keep (review-decisions.json gone_sources).
        self.kept_gone={g['id'] for g in (json.loads(decisions.read_text()).get('gone_sources',[]) if decisions.exists() else [])}
        # Entries with a reviewed note (credit decision) in data/direct-notes.json, and the port-declaration reads of this run.
        reviewed=self.root/'direct-notes.json'
        reviewed=json.loads(reviewed.read_text()) if reviewed.exists() else {}
        self.credited=set(reviewed.get('notes',{}))
        self.port_seen={}
        # The passing results that wait for a decision of the lead (held_results), and what the port check matched in this run.
        self.port_match={};self.held=[]
        # The lead has decided on these: a withdrawn submission, or a listed hold.
        self.settled=set(reviewed.get('withdrawn',{}))|set(self.holds)

    def trusted(self,revision):
        if revision not in self.trust:
            require(re.fullmatch('[0-9a-f]{40}',revision),'Invalid controller revision')
            tree=self.api.json(PREFIX+'git/trees/'+revision,{'recursive':1})
            require(not tree.get('truncated'),'Truncated controller tree')
            actual={e['path']:dict(sha=e['sha'],mode=e['mode']) for e in tree['tree'] if e['type']!='tree' and not untrusted_path(e['path'])}
            require(actual in [self.config['controller_blobs'], *self.config.get('previous_controller_blobs', {}).values()], 'Unreviewed controller content')
            policy=copy.deepcopy(self.config);policy['controller_blobs']=actual;policy['statements']={}
            for profile in policy['profiles'].values():
                path=profile['challenge_file']
                if path in policy['statements']:continue
                # The reviewed statement bytes are vendored, never chosen by the submission.
                raw=(self.root/'direct-fixtures'/statement_fixture(self.config,path)).read_bytes()
                require(sha(raw)==profile['challenge_sha256'],'Reviewed statement hash mismatch')
                policy['statements'][path]=raw
            self.trust[revision]=policy
        return self.trust

    def run(self,number):
        if number not in self.runs:self.runs[number]=self.fetched.get(('run',number)) or self.api.json(PREFIX+f'actions/runs/{number}')
        return self.runs[number]

    def jobs(self,run):
        """The jobs of a run attempt (direct_import.own_jobs_finished)."""
        key=(run['id'],run['run_attempt'])
        if key not in self.run_jobs:
            self.run_jobs[key]=self.api.pages(PREFIX+f'actions/runs/{run["id"]}/attempts/{run["run_attempt"]}/jobs',key='jobs')
        return self.run_jobs[key]

    def inspect(self,pr,base_sha=None):
        """inspect_pr once per PR version and base in one run. Every verifier run and every publisher run of a PR leaves
        its own pr-submission artifact (184 unexpired on 2026-11-12), and each read costs about ten GitHub requests:
        from 06:18Z on 2026-11-12 the direct refresh step passed its 14-minute limit on every run and imported nothing."""
        # The whole PR object and the base: a cached answer is the one inspect_pr would give again (it reads the head,
        # base, user, labels and test markers of the object).
        key=json.dumps([pr,base_sha or (pr.get('base') or {}).get('sha')],sort_keys=True,default=str)
        if key not in self.inspected:
            try:self.inspected[key]=(True,inspect_pr(self.api,pr,base_sha))
            except (Rejected,ValueError,KeyError,TypeError) as error:self.inspected[key]=(False,error)
        ok,value=self.inspected[key]
        if not ok:raise value
        return copy.deepcopy(value)

    def artifact(self,metadata):
        return self.fetched.get(('zip',metadata['id'])) or self.api.get(PREFIX+f'actions/artifacts/{metadata["id"]}/zip')

    PREFETCH_WORKERS=8

    def prefetch(self,jobs):
        """The same GETs as artifact() and run(), in parallel, before verify() reads them one by one in its own order.
        On 2026-11-12 its 435 artifact and 233 run reads (about 1 s each) took the step past its 14-minute limit. A failed
        prefetch changes nothing: the read in order tries again and fails as before. A ('json', path) job is any other
        GET that a serial loop reads by fetched_json (2026-12-02: the PR objects and the issue source commits)."""
        jobs=[job for job in dict.fromkeys(jobs) if job not in self.fetched]
        def one(job):
            kind,value=job
            try:return job,(self.api.get(PREFIX+f'actions/artifacts/{value}/zip') if kind=='zip' else self.api.json(value) if kind=='json'
                            else self.api.json(PREFIX+f'actions/runs/{value}'))
            except Exception:return job,None
        with ThreadPoolExecutor(self.PREFETCH_WORKERS) as pool:
            for job,result in pool.map(one,jobs):
                if result:self.fetched[job]=result

    def fetched_json(self,path):
        """api.json(path), from the prefetch when it read it."""
        return self.fetched.get(('json',path)) or self.api.json(path)

    def prefetch_inspect(self,jobs):
        """inspect() of each (PR object, base) in parallel, before verify() asks for them one by one. Each costs about ten
        GETs in a row; on 2026-12-02 about 100 of them, one after the other, took 4.5 of the 13.5 minutes of the direct
        step (the step limit is 14). inspect() keeps a failure as its answer, so the later call in order gets the same
        result or error as without the prefetch."""
        unique={}
        for pr,base in jobs:unique.setdefault(json.dumps([pr,base],sort_keys=True,default=str),(pr,base))
        def one(job):
            try:self.inspect(*job)
            except Exception:pass
        with ThreadPoolExecutor(self.PREFETCH_WORKERS) as pool:
            list(pool.map(one,unique.values()))

    def prefetch_results(self,results,claims,by_id):
        """Prefetch the result archives that verify() reads, then the receipt archives and runs that they name."""
        wanted=[]
        for artifact in results:
            match=re.fullmatch(r'direct-submission-(\d+)-(\d+)-(\d+)',artifact['name'])
            if (match and 'direct-issue-'+match[3] in claims) or (not match and artifact['name'].startswith('pr-submission-') and claims):
                wanted.append(artifact)
        self.prefetch([('zip',a['id']) for a in wanted])
        follow=[];inspect=[]
        for artifact in wanted:
            try:
                for name,content in archive_members(self.fetched[('zip',artifact['id'])],artifact).items():
                    if name!='direct-submission.json' and not re.fullmatch(r'(?:pr-submission-\d+(?:-lean)?|direct-submission-\d+-lean)\.json',name):continue
                    env=read_json(content)
                    number=env.get('issue_number') if env.get('schema_version')==1 else env.get('request',{}).get('pr_number')
                    key=('direct-issue-' if env.get('schema_version')==1 else 'direct-pr-')+str(number)
                    if key not in claims or claims[key].get('verification',{}).get('result_artifact_id')==artifact['id']:continue
                    proof=by_id.get(env['receipt_artifact']['id'])
                    if proof and not proof.get('expired'):follow.append(('zip',proof['id']))
                    follow+=[('run',int(env[k])) for k in ('run_id','publisher_run_id') if env.get(k) is not None]
                    if env.get('schema_version')!=1:inspect.append((claims[key]['item'],env['request']['base_sha']))
            except Exception:
                continue
        self.prefetch(follow)
        self.prefetch_inspect(inspect)

    def was_verified(self,key,submission,previous):
        """Did the previous bundle have these exact submission bytes as Lean Verified? The final outcome decides; before
        there is one, the receipt of the Lean checkpoint does. An edited submission is a new source."""
        state=previous.get('final_states',{}).get(self.outcome_id(key,submission))
        if state:return state['decision']=='lean-verified'
        prior=previous.get('entries',{}).get(key,{})
        return prior.get('submission')==submission and bool(prior.get('verification'))

    def discover(self,previous=None):
        claims={}
        # Closed issues too: the verifier closes an issue after its final result (Nil
        # rule 2026-10-17). verify() lists a closed issue only with a final Lean
        # Verified outcome; on 2026-10-17 an open-only read dropped the 3SUM leader.
        issues=self.api.pages(PREFIX+'issues',{'state':'all'})
        prs=self.api.pages(PREFIX+'pulls',{'state':'all'})
        self.listed={('direct-pr-' if 'pull_request' in i else 'direct-issue-')+str(i['number']) for i in issues}
        self.listed|={'direct-pr-'+str(p['number']) for p in prs}
        # The source commit of each issue and the full object of each PR, in parallel (prefetch); the loops below read them in order.
        commits=[]
        for item in issues:
            if 'pull_request' in item or item['number'] in SMOKE_NUMBERS or not item.get('title','').startswith('[Lean submission]'):continue
            try:sub=parse_body(item['body']);commits.append(('json',f'repos/{current_repo(sub["repo_url"])}/commits/{sub["commit"]}'))
            except Exception:continue
        self.prefetch(commits+[('json',PREFIX+f'pulls/{p["number"]}') for p in prs if p['number'] not in SMOKE_NUMBERS])
        for item in issues:
            if 'pull_request' in item:continue
            if item['number'] in SMOKE_NUMBERS or is_test_submission(item):
                self.notes.append(f'Excluded test issue #{item["number"]}');continue
            if not item.get('title','').startswith('[Lean submission]'):continue
            try:
                sub=parse_body(item['body'])
                owner_repo=current_repo(sub['repo_url'])
                commit=self.fetched_json(f'repos/{owner_repo}/commits/{sub["commit"]}')
                require(commit['sha']==sub['commit'],'Issue source pin mismatch')
                claims['direct-issue-'+str(item['number'])]=dict(route='issue',item=item,submission=sub,closed=item.get('state')!='open',
                                                                 commit_message=((commit.get('commit') or {}).get('message') or ''))
            except GitHubError as error:
                if error.status not in SOURCE_MISSING: raise
                key='direct-issue-'+str(item['number'])
                if self.was_verified(key,sub,previous or {}):
                    # Lead, 2026-12-27: a deleted source must not remove a Lean Verified row that has our receipt (#94 and
                    # #104 left the board that way). The row stays, says that its source is gone, and waits for the lead:
                    # an author can also delete a repository on purpose. verify() lists it only with its receipt.
                    claims[key]=dict(route='issue',item=item,submission=sub,closed=item.get('state')!='open',commit_message='',source_gone=True)
                    self.notes.append(f'{key}: SOURCE GONE (HTTP {error.status}); the Lean Verified row stays'+('' if key in self.kept_gone else
                                      '; the lead decides: moved-repos.json (a new address), or review-decisions.json gone_sources (keep) or holds (remove)'))
                else:self.notes.append(f'Ignored unavailable source for issue #{item["number"]}')
            except (Rejected,ValueError,KeyError,TypeError):
                self.notes.append(f'Ignored invalid issue #{item["number"]}')
        for listing in prs:
            number=listing['number']
            if number in SMOKE_NUMBERS or is_test_submission(listing):
                self.notes.append(f'Excluded test PR #{number}');continue
            pr=self.fetched_json(PREFIX+f'pulls/{number}')
            if is_test_submission(pr):continue
            if pr['state']=='closed' and not pr.get('merged'):
                # A PR closed after the verifier's claimed-only report for its head stays a Claimed claim.
                try:
                    if self.claimed_only(dict(route='pull_request',item=pr)):
                        layout=self.inspect(pr)
                        claims['direct-pr-'+str(number)]=dict(route='pull_request',item=pr,submission=layout['submission'],layout=layout,
                                                             closed=True,claimed_only=True)
                except (Rejected,ValueError,KeyError,TypeError):
                    self.notes.append(f'Ignored invalid closed PR #{number}')
                continue
            try:
                # Closed PR base can include its own merge; use original base from
                # receipts later. Open PR claims use the API base observed now.
                if pr['state']=='open' and is_silent_draft(pr):
                    # Nil, 2026-10-24: a draft PR is not a claim; it is read again once it is ready for review.
                    self.notes.append(f'Draft PR #{number}: not a claim until it is ready for review')
                elif pr['state']=='open':
                    layout=self.inspect(pr)
                    claims['direct-pr-'+str(number)]=dict(route='pull_request',item=pr,submission=layout['submission'],layout=layout)
                elif pr.get('merged'):
                    claims['direct-pr-'+str(number)]=dict(route='pull_request',item=pr,submission=None)
            except (Rejected,ValueError,KeyError,TypeError):
                self.notes.append(f'Ignored invalid PR #{number}')
        return claims

    def claimed_only(self,claim):
        """The verifier's own claimed-only report for this exact version: on an issue the bos-claimed-v1 reply
        with its submission digest, on a PR the final bos-pr-v2 result for its head that says claimed_only. The
        verifier closes such a submission right after that report; it stays listed as Claimed (Lead, 2026-10-23,
        after PR #52). Only comments of the workflow bot count."""
        item=claim['item'];number=item['number']
        if claim['route']=='issue':
            version=sha(canonical(claim['submission']).encode())
            marker=f"<!-- bos-claimed-v1 {number} {version} -->"
            match=lambda body:body.startswith(marker)
        else:
            version=item['head']['sha']
            marker=f"<!-- bos-pr-v2 {number} {version} -->"
            match=lambda body:body.startswith(marker) and 'PR proof result: **claimed_only**.' in body
        seen=self.claimed_seen.get(str(number))
        if seen and seen.get('version')==version and seen.get('updated_at')==item.get('updated_at') and item.get('updated_at'):
            result=seen['claimed_only'] is True
        else:
            comments=self.api.pages(PREFIX+f'issues/{number}/comments')
            result=any((c.get('user') or {}).get('login')=='github-actions[bot]' and (c.get('user') or {}).get('type')=='Bot'
                       and match(c.get('body') or '') for c in comments)
        self.claimed_cache[str(number)]=dict(version=version,updated_at=item.get('updated_at'),claimed_only=result)
        return result

    def not_verified(self,claim):
        """The verifier's own FINAL 'Not verified' report for this exact issue version: the bos-direct-v1 reply
        with its submission digest whose first line says 'Not verified for source commit <commit>'. A result
        that says it belongs to an older or closed submission is not final for this version. Only comments of the
        workflow bot count. The late claimed-only end posts such a report too ('remains Claimed; no proof run
        started'); that submission stays listed as Claimed, so it does not count. Such an issue stays open (setup failures, timeouts), and its author resubmits through
        a new issue, so it is not listed (Lead, 2026-10-31, after issue #89: a zip-only repository)."""
        item=claim['item'];number=item['number']
        version=sha(canonical(claim['submission']).encode())
        first=re.compile(rf"<!-- bos-direct-v1 {number} {version} [0-9a-f]{{64}} -->\r?\nNot verified for source commit `{claim['submission']['commit']}`\.")
        seen=self.not_verified_seen.get(str(number))
        if seen and seen.get('version')==version and seen.get('updated_at')==item.get('updated_at') and item.get('updated_at'):
            result=seen['not_verified'] is True
        else:
            comments=self.api.pages(PREFIX+f'issues/{number}/comments')
            result=any((c.get('user') or {}).get('login')=='github-actions[bot]' and (c.get('user') or {}).get('type')=='Bot'
                       and first.match(c.get('body') or '') and not not_final(c.get('body') or '')
                       for c in comments)
        self.not_verified_cache[str(number)]=dict(version=version,updated_at=item.get('updated_at'),not_verified=result)
        return result

    def evidence(self,key,env,run,artifact,proof_artifact,result_raw,proof_raw,verdict,publisher=None):
        identity=f'{key}-{run["id"]}-{run["run_attempt"]}'+('-'+env['verification_stage'] if env.get('verification_stage') else '')
        prefix='sources/'+identity
        witness=dict(envelope=env,verification_run=run,result_artifact=artifact,proof_artifact=proof_artifact)
        if publisher:witness['publisher_run']=publisher
        zipped=io.BytesIO()
        with zipfile.ZipFile(zipped,'w',zipfile.ZIP_DEFLATED) as archive:
            for name, raw in [('result-artifact.zip', result_raw), ('proof-artifact.zip', proof_raw)]:
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, raw)
        self.files[prefix+'.zip']=zipped.getvalue()
        self.files[prefix+'-source.json']=json_bytes(witness)
        summary=dict(schema_version=1,status='passed' if verdict['decision']=='lean-verified' else verdict['decision'],checked_at=verdict['checked_at'],
            description=verdict['reason'],receipt_url=verdict['receipt_url'],
            artifact_path=prefix+'.zip',artifact_sha256=sha(zipped.getvalue()),source_receipt_path=prefix+'-source.json')
        self.files[prefix+'.json']=json_bytes(summary)
        # A contingency-tables result keeps the statement hash of its run (verifier #371): other_claims names the exponent
        # of a bare A in the proof scope only for a run on the new statement (CT_STATEMENT_321).
        ct=verdict.get('problem_id')==PROBLEMS['contingency-tables'][0] and isinstance(env.get('challenge'),dict)
        return dict(**verdict,**({'challenge_sha256':env['challenge'].get('sha256')} if ct else {}),
                    receipt_path=prefix+'.json',receipt_sha256=sha(self.files[prefix+'.json']),policy_hash=self.policy_hash,result_artifact_id=artifact.get('id'),
                    controller_fingerprint=sha(canonical(self.trust[run['head_sha']]['controller_blobs']).encode()) if run.get('head_sha') in self.trust else None,
                    pr_identity=dict(number=env.get('request',{}).get('pr_number'), head=env.get('request',{}).get('head_sha'),
                        changed_files_sha256=env.get('request',{}).get('changed_files_sha256'), controller=run.get('head_sha')) if env.get('route')=='pull_request' else None,
                    source_file=env.get('receipt',{}).get('profile',{}).get('solution_module','Submission').replace('.', '/')+'.lean')

    def derivation(self,key,verdict):
        """A passing issue result with a derivation hold is 'held' until the lead approves its submission digest."""
        if verdict['derivation_hold'] and verdict['decision']=='lean-verified' and (key,verdict['id'].rsplit('-',1)[1]) not in self.approved:
            return dict(verdict,decision='held',reason=HELD_NOTE)
        return verdict

    def lead_hold(self,key,verdict):
        """A passing result of an id in review-decisions.json holds is 'held' (HELD_NOTE) while the entry stays."""
        if verdict['decision']=='lean-verified' and key in self.holds:
            return dict(verdict,decision='held',reason=HELD_NOTE,lead_hold=self.holds[key].get('reason',''))
        return verdict

    def declares_port(self,key,claim):
        """Where and with which words the entry calls itself a port or refile ('README: ...'), or ''. The body of the issue or PR
        and the pinned commit's message come with the listing (an issue's source pin is read at discovery); the README of the
        pinned commit (an issue's repository) and the commit messages of a PR cost one read each, once per run and source. A
        read that fails holds: it is read again at the next refresh, and a held row costs only a delay."""
        item=claim['item']
        words=port_in(item.get('body'))
        if words:return 'body: '+words
        try:
            if claim['route']=='issue':
                words=port_in(claim.get('commit_message'))
                if words:return 'commit message: '+words
                sub=claim['submission'];repo=current_repo(sub['repo_url']);cache=repo+'@'+sub['commit']
                if cache not in self.port_seen:
                    try:readme=base64.b64decode(self.api.json(f'repos/{repo}/readme',{'ref':sub['commit']}).get('content',''))
                    except GitHubError as error:
                        if error.status!=404:raise
                        readme=b''  # no README
                    words=port_in_readme(readme.decode('utf-8','replace'))
                    self.port_seen[cache]='README: '+words if words else ''
            else:
                cache=f'pr-{item["number"]}@{item["head"]["sha"]}'
                if cache not in self.port_seen:
                    messages=[(c.get('commit') or {}).get('message') or '' for c in self.api.pages(PREFIX+f'pulls/{item["number"]}/commits')]
                    words=next(filter(None,map(port_in,messages)),'')
                    self.port_seen[cache]='commit message: '+words if words else ''
            return self.port_seen[cache]
        except (GitHubError,ValueError,KeyError,TypeError) as error:
            self.notes.append(f'{key}: the port check could not read the submission ({type(error).__name__}); held until it can')
            return f'not read ({type(error).__name__}); the next refresh reads it again'

    def port_hold(self,key,claim,verdict):
        """A passing result of an entry that declares itself a port or refile is 'held' until a note for it exists in
        data/direct-notes.json or the lead approves its digest (review-decisions.json derivations)."""
        # A source that is gone cannot be read again. Its result passed this check before (was_verified).
        if verdict['decision']!='lean-verified' or key in self.credited or claim.get('source_gone'):return verdict
        if (key,str(verdict.get('id','')).rsplit('-',1)[-1]) in self.approved:return verdict
        match=self.declares_port(key,claim)
        if match:
            self.port_match[key]=match
            return dict(verdict,decision='held',reason=PORT_NOTE)
        return verdict

    def held_results(self,claims):
        """The entries whose Lean checks passed and that no board lists as Lean Verified, because a hold waits for the lead:
        a credit note (port) or a derivation decision. Also a closed issue, which then has no row at all (verifier #389,
        2026-12-16: listed 20 h late). The dead-man check (watch repo, held-results) alerts the lead on each one."""
        held=[]
        for key,claim in sorted(claims.items()):
            hold={PORT_NOTE:'port',HELD_NOTE:'derivation'}.get(claim.get('review_note'))
            if not hold or claim.get('verification') or claim.get('exclude') or not claim.get('submission') or key in self.settled:continue
            held.append(dict(id=key,problem=claim['submission']['problem'],hold=hold,**({'matched':self.port_match[key]} if hold=='port' and key in self.port_match else {})))
        return held

    def outcome_id(self,key,submission):
        return key+':'+sha(canonical(submission).encode())

    def retain_outcome(self,key,claim,stage,verdict,evidence):
        identity=self.outcome_id(key,claim['submission'])
        previous=self.final_states.get(identity)
        if previous and previous['decision']=='blocked':
            claim.pop('verification',None);claim['review_note']='Final nanoda check rejected this proof; the submitted bound remains Claimed.'
            return
        if stage=='lean' and previous:
            # A late checkpoint cannot replace any final outcome for this source.
            if previous['decision']!='lean-verified':claim.pop('verification',None)
            return
        if stage=='final' and verdict['decision']=='setup' and previous:
            # A setup failure is no result: the earlier final outcome for this source stays (newest real result wins).
            return
        if stage=='final':
            self.final_states[identity]=dict(key=key,submission=claim['submission'],decision=verdict['decision'],evidence=evidence,
                                             **({'note':verdict['reason']} if verdict['decision']=='held' and verdict['reason']!=HELD_NOTE else {}))
        if verdict['decision']=='blocked':
            claim.pop('verification',None);claim['review_note']='Final nanoda check rejected this proof; the submitted bound remains Claimed.'
            self.notes.append(key+': nanoda rejected; Lean Verified removed; eligible row remains Claimed; publisher maintainer alert applies')
        elif verdict['decision']=='held':
            # Re-read at each refresh while the artifact lasts, so an approval lists it at the next run.
            claim.pop('verification',None);claim['review_note']=verdict['reason'] if verdict['reason'] in (HELD_NOTE,PORT_NOTE) else HELD_NOTE
            self.notes.append(key+(': Lean checks passed; held for a credit note (the submission says it is a port or refile); add a note for it in direct-notes.json'
                                   if claim['review_note']==PORT_NOTE else
                                   ': Lean checks passed; held by the lead (review-decisions.json holds: '+verdict['lead_hold']+'); remove the entry to list it'
                                   if verdict.get('lead_hold') is not None else
                                   ': Lean checks passed; held for lead review (derivation report); decide in review-decisions.json derivations'))
        elif verdict['decision'] in NO_VERDICT:
            claim.pop('verification',None);claim['review_note']=NO_VERDICT[verdict['decision']]
            self.notes.append(key+': '+NO_VERDICT_LINES[verdict['decision']]+'; the row remains Claimed')
        elif verdict['decision']=='lean-verified':
            claim['verification']=evidence;claim.pop('review_note',None)
        else:claim.pop('verification',None)

    def verify(self,claims,previous):
        self.final_states=copy.deepcopy(previous.get('final_states',{}))
        # Keep a validated receipt across GitHub artifact expiry, but never across
        # changed submission bytes, test labels, or changed trust policy.
        for key,claim in claims.items():
            prior=previous.get('entries',{}).get(key,{})
            same=claim['submission']==prior.get('submission')
            if claim['submission'] is None and prior.get('submission') and claim['item']['head']['sha']==prior['submission']['commit']:
                claim['submission']=prior['submission'];same=True
            proof=prior.get('verification')
            approved_fingerprints={sha(canonical(blobs).encode()) for blobs in [self.config['controller_blobs'],*self.config.get('previous_controller_blobs',{}).values()]}
            if same and proof and (proof.get('policy_hash')==self.policy_hash or proof.get('controller_fingerprint') in approved_fingerprints):
                path=self.root/proof['receipt_path']
                if path.is_file() and sha(path.read_bytes())==proof['receipt_sha256']:
                    claim['verification']=proof
        for key,claim in claims.items():
            if claim['submission'] is None:
                for state in self.final_states.values():
                    if state['key']==key and state['submission']['commit']==claim['item']['head']['sha']:
                        claim['submission']=state['submission'];break
            if claim['submission']:
                state=self.final_states.get(self.outcome_id(key,claim['submission']))
                if state and state['decision']!='lean-verified':
                    claim.pop('verification',None)
                    if state['decision']=='blocked':claim['review_note']='Final nanoda check rejected this proof; the submitted bound remains Claimed.'
                    if state['decision']=='held':claim['review_note']=state.get('note') if state.get('note')==PORT_NOTE else HELD_NOTE
                    if state['decision'] in NO_VERDICT:claim['review_note']=NO_VERDICT[state['decision']]
        artifacts=self.api.pages(PREFIX+'actions/artifacts',key='artifacts')
        by_id={a['id']:a for a in artifacts}
        # Newest result for a source wins; process oldest first.
        results=sorted((a for a in artifacts if not a.get('expired') and a['name'].startswith(('direct-submission-','pr-submission-'))),key=lambda a:a['id'])
        self.prefetch_results(results,claims,by_id)
        for artifact in results:
            match=re.fullmatch(r'direct-submission-(\d+)-(\d+)-(\d+)',artifact['name'])
            if match:
                key='direct-issue-'+match[3]
                if key not in claims:continue
            else:
                if not artifact['name'].startswith('pr-submission-'):continue
                if not claims:continue
            raw=self.artifact(artifact)
            members=archive_members(raw,artifact)
            for name,content in members.items():
                if name!='direct-submission.json' and not re.fullmatch(r'(?:pr-submission-\d+(?:-lean)?|direct-submission-\d+-lean)\.json',name):continue
                env=read_json(content)
                number=env.get('issue_number') if env.get('schema_version')==1 else env.get('request',{}).get('pr_number')
                key=('direct-issue-' if env.get('schema_version')==1 else 'direct-pr-')+str(number)
                if key not in claims:continue
                claim=claims[key];item=claim['item']
                if is_test_submission(item,env):
                    claim['exclude']=True;continue
                if claim.get('verification',{}).get('result_artifact_id') == artifact['id']:
                    continue
                try:
                    run=self.run(int(env['run_id']));self.trusted(run['head_sha'])
                    proof_meta=by_id[env['receipt_artifact']['id']]
                    require(not proof_meta.get('expired'),'Evidence artifact expired')
                    proof_raw=self.artifact(proof_meta)
                    if env['schema_version']==1:
                        publisher=None
                        if name.endswith('-lean.json'):
                            publisher=self.run(int(env['publisher_run_id']));self.trusted(publisher['head_sha'])
                        # A final result of a run whose other matrix jobs still run: read the jobs of its issue.
                        jobs=self.jobs(run) if publisher is None and run.get('status')=='in_progress' else None
                        verdict=validate_result(raw,item,run,artifact,self.trust,receipt_archive=proof_raw,receipt_artifact=proof_meta,publisher=publisher,jobs=jobs)
                        verdict=self.port_hold(key,claim,self.lead_hold(key,self.derivation(key,verdict)))
                    else:
                        publisher=self.run(int(env['publisher_run_id']));self.trusted(publisher['head_sha'])
                        layout=self.inspect(item,env['request']['base_sha'])
                        verdict,env,_=validate_pr_result(raw,artifact,name,item,run,publisher,proof_raw,proof_meta,self.trust,layout)
                        verdict=self.port_hold(key,claim,self.lead_hold(key,verdict))
                        claim['submission']=layout['submission']
                    evidence=self.evidence(key,env,run,artifact,proof_meta,raw,proof_raw,verdict,publisher)
                    self.retain_outcome(key,claim,env.get('verification_stage','final'),verdict,evidence)
                except (Rejected,ValueError,KeyError,TypeError,zipfile.BadZipFile) as error:
                    self.notes.append(key+': receipt not admitted ('+type(error).__name__+')')
        self.held=self.held_results(claims)  # before a closed entry leaves the list
        kept={}
        for key,claim in claims.items():
            if not claim.get('submission') or claim.get('exclude'):continue
            pair=paired_issue(key,claim,claims,self.config)
            if pair and not claims[pair].get('exclude'):
                # Its result goes on the PR's row (pair_results), so no end of the issue is dropped here.
                state=self.final_states.get(self.outcome_id(key,claim['submission'])) or {}
                self.notes.append(f"{key}: paired with {pair}, no row of its own; result: "
                                  +(state.get('decision') or ('lean-verified' if claim.get('verification') else 'none yet')))
                kept[key]=claim;continue
            if claim.get('source_gone') and not claim.get('verification'):
                self.notes.append(key+': its source is gone and it has no valid Lean Verified receipt; not listed');continue
            if claim['route']=='issue' and not claim.get('verification') and not self.no_verdict(key,claim) and self.not_verified(claim):
                self.notes.append(key+': final result is Not verified; not listed (the author resubmits through a new issue)');continue
            if claim.get('closed') and not self.final_verified(key,claim):
                if claim.get('claimed_only') or (claim['route']=='issue' and self.claimed_only(claim)):
                    claim['claimed_only']=True;claim['review_note']=CLAIMED_ONLY_NOTE;kept[key]=claim;continue
                self.notes.append(key+': closed without a final Lean Verified result; not listed');continue
            if key in self.holds:self.notes.append(key+': held by the lead (review-decisions.json holds); not listed until the entry is removed')
            kept[key]=claim
        return kept

    def no_verdict(self,key,claim):
        """The final outcome for these exact submission bytes is not a verdict: a check that ran out of time, a check
        chain that stopped for a verifier problem, or a setup that failed before the proof check."""
        state=self.final_states.get(self.outcome_id(key,claim['submission']))
        return bool(state and state['decision'] in NO_VERDICT)

    def final_verified(self,key,claim):
        # The final outcome for these exact submission bytes (an edited body is a new source).
        state=self.final_states.get(self.outcome_id(key,claim['submission']))
        return bool(state and state['decision']=='lean-verified')

    def collect(self):
        path=self.root/'direct-submissions.json'
        previous=json.loads(path.read_text()) if path.exists() else {}
        discovered=self.discover(previous)
        # 2026-10-22 16:18Z: GitHub listed no verifier issue at all for one read, so the
        # refresh dropped 13 rows (the 3SUM leader among them). An issue or PR is never
        # removed from these lists, so a known submission that is missing means the read
        # is incomplete: keep the previous bundle (main() exits 1; the step is soft).
        missing=sorted(set(previous.get('entries',{}))-self.listed)
        if missing:
            raise ValueError(f'GitHub lists {len(missing)} known submission(s) no more ({", ".join(missing[:5])}); preserve previous data')
        claims=self.verify(discovered,previous)
        for claim in claims.values():
            if claim['route']=='pull_request':claim['ready_at']=self.ready_at(claim['item'])
        return claims

    def ready_at(self,pr):
        """The last time a PR that was a draft was marked ready for review, else None. A draft is not a claim, so its row
        dates from then, as on the CrocSwap board (refresh.claim_date); the date decides between equal bounds (Lead,
        2026-12-29)."""
        _,ready,checked=claim_date(pr,self.ready_seen.get(str(pr['number']),{}),
                                   lambda number:self.api.pages(PREFIX+f'issues/{number}/timeline'))
        if checked:self.ready_cache[str(pr['number'])]=dict(ready_checked=checked,ready_at=ready)
        return ready

def row_for(key,claim,now,old=None,note=None,config=None):
    sub=claim['submission'];item=claim['item'];proof=claim.get('verification');login=item['user']['login']
    ready=claim.get('ready_at');dated=ready or item['created_at']  # Importer.ready_at: a former draft PR
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',login),'Invalid submitter login')
    tier='verified' if proof else 'claimed';route=claim['route']
    # A PR names its folder; an issue has one only when the trust file pins it (pinned_profiles), and the check read that folder.
    folder=sub.get('source_subdir') or pinned_folder(sub,config or {}) or '';folder+='/' if folder else ''
    # A receipt names the solution module it checked, so its file is in the commit. Without one nothing says that
    # Submission.lean exists (issue #89: a zip-only commit made the blob link a 404): link the commit tree.
    repo=current_repo(sub['repo_url']);repo_url='https://github.com/'+repo
    source=(repo_url+'/blob/'+sub['commit']+'/'+folder+proof.get('source_file','Submission.lean') if proof
            else repo_url+'/tree/'+sub['commit']+('/'+folder.rstrip('/') if folder else ''))
    snapshot=dict(route=route,number=item['number'],url=item['html_url'],submitter=login,created_at=item['created_at'],**({'ready_at':ready} if ready else {}),submission=sub)
    path='sources/'+key+'-submission.json';raw=json_bytes(snapshot)
    # A dft rate bound "sqrtloglog:C" or k bound "loglogpow:K[+]" is the open endpoint 1/2 with its third key (direct_import
    # board_score and board_third).
    score,relation,_=board_score(sub)
    row=dict(id=key,kind='improvement',score=score,score_relation=relation,**board_third(sub),tier=tier,
        submitted_at=dated,spec_version='1',title=f'{login} direct {sub["problem"]} submission',
        authors=[dict(name=login,url='https://github.com/'+login)],predecessors=[note['predecessor']] if note and note.get('predecessor') else [],submission_url=item['html_url'],
        source_commit=sub['commit'],artifact=dict(path=path,sha256=sha(raw)),
        evidence=dict(paper_url=item['html_url'],theorem='Race.bound',certificate_path=None),dependencies=[],
        upstream_status='merged' if route=='pull_request' and item.get('merged') else 'closed-unmerged' if route=='pull_request' and claim.get('closed') else 'open',
        upstream_status_at=item.get('merged_at') or dated,site_observed_at=old['site_observed_at'] if old else now,
        source=dict(kind='repo-artifact',url=source))
    meta=dict(checked_at=now[:10],source_url=source,repo=repo,
        site_badge=False,eligible_for_record=row['upstream_status']=='merged',proof_status=proof['reason'] if proof else claim.get('review_note','Submitted bound; independent verification has not passed.'),
        upstream_tier=tier,site_tier=tier,comparison_key=PROBLEMS[sub['problem']][0]+'/v1',
        publication_date=dated,publication_date_precision='date-time',publication_date_role='Submission ready for review' if ready else 'Submission opened',
        publication_source_url=item['html_url'],direct_submission=True,route=route)
    # A reviewed credit note (data/direct-notes.json) survives the hourly rebuild of direct rows.
    if note:meta['credit_note']=note['text']
    # Credited logins are for Other bounds rows only (other_claims). A reviewed display credit also names a Big O row's
    # authors (Lead, 2026-11-07, verifier #183: a refile of Halit Ziya KARTAL's proof with only the constant changed):
    # the names, in credit order, each linking its account when the credit names one, else none (author_links.py). The table,
    # the record posts and the chat read them. For a name with a GitHub account the site shows one name on every row of the
    # account (src/lib/profile-name.ts): our pinned name, then the name of a reviewed note, then the GitHub profile name.
    require(not (note and note.get('authors')),'Credited authors on a Big O board row: '+key)
    require(not (note and note.get('upgrades')),'An upgrade of a hand claim on a Big O board row: '+key)
    if note and note.get('credit'):
        require(credit_ok(note['credit']),'Invalid display credit')
        row['authors']=[author_entry(x,note['credit'].get('accounts',{}).get(x)) for x in note['credit']['names']]
        # A refile of another author's proof (Nil, 2026-11-09): the refiler line, apart from the authors.
        if note['credit'].get('refiledBy'):meta['refiled_by']=note['credit']['refiledBy']
    if proof:
        row['rerun_status']=dict(state='passed',checked_at=proof['checked_at'],receipt_path=proof['receipt_path'])
        meta['receipt_url']=proof['receipt_url']
    if claim.get('source_gone'):meta['source_gone']=True  # the site then links no source (data.ts)
    return row,meta,{path:raw}

REVIEW_LABEL='verification-needs-review'

def verification_state(key,claim,final_states):
    """passed (a Lean Verified receipt), held (a derivation hold, or the verifier's review label on the
    issue or PR), failed (a final outcome for these exact submission bytes that is not Lean Verified)
    or pending. The records feed holds a pending direct claim's post until its verification ends, and
    a held one until the lead approves it (Nil and Lead, 2026-10-23)."""
    if claim.get('verification'):return 'passed'
    if claim.get('pair_review'):return 'held'  # an issue result that the lead must see (pr_record_binding.pair_results)
    state=(final_states or {}).get(key+':'+sha(canonical(claim['submission']).encode()))
    labels={l.get('name') for l in claim['item'].get('labels') or [] if isinstance(l,dict)}
    if (state and state['decision']=='held') or REVIEW_LABEL in labels:return 'held'
    return 'failed' if state and state['decision']!='lean-verified' else 'pending'

def display_up(bound,places=6):
    """A decimal of a lower-is-better bound, rounded up: a shown value never claims more than the proof.
    An integer bound shows as the integer (1091, as the Catalan rows show 590; lead, 2026-10-27)."""
    value=Fraction(bound)
    if value.denominator==1:return str(value.numerator)
    scaled=-((-value.numerator*10**places)//value.denominator)
    text=f'{scaled//10**places}.{scaled%10**places:0{places}d}'.rstrip('0')
    return text+'0' if text.endswith('.') else text

def decimal_down(bound,places):
    """(shown, display) of a higher-is-better bound below 1 as a decimal (0.38272): rounded down to `places` decimal
    places, so it never claims more than the proof; the display adds \\approx when the rounding lost a digit. An inexact
    value with fewer than 6 significant digits in those places (below 10^{5-places}) would show as 0 or nearly 0, so it
    shows in the form of display_down (d.ddddd\\cdot10^{e}, rounded down) instead (Reviewer, 2026-12-19)."""
    value=Fraction(bound);scaled=value.numerator*10**places//value.denominator
    if scaled<10**5 and scaled*value.denominator!=value.numerator*10**places:return display_down(bound)
    text=f'{scaled//10**places}.{scaled%10**places:0{places}d}'.rstrip('0').rstrip('.')
    return text,('' if scaled*value.denominator==value.numerator*10**places else '\\approx')+text

def degree_display(bound,degree):
    """A d^p in the form of the contingency tables claims (80{,}000d^{17}): A rounded up as display_up, its whole part in
    groups of three digits."""
    whole,dot,fraction=display_up(bound).partition('.')
    groups=[whole[max(0,i-3):i] for i in range(len(whole),0,-3)][::-1]
    return '{,}'.join(groups)+dot+fraction+'d^{'+str(degree)+'}'

def display_down(bound,digits=6):
    """(shown, display) of a higher-is-better bound, in the row's form d.ddddd\\cdot10^{e}: the shown value is
    rounded down to `digits` significant digits, so it never claims more than the proof; the display adds
    \\approx when the rounding lost a digit. A Heilbronn saving is a small fraction (2/100866719 is
    1.98281\\cdot10^{-8}), so a fixed number of decimal places would show 0."""
    value=Fraction(bound);require(value>0,'Invalid saving')
    exponent=len(str(value.numerator//value.denominator))-1 if value>=1 else -len(str(value.denominator//value.numerator))
    if Fraction(10)**exponent>value:exponent-=1
    if Fraction(10)**(exponent+1)<=value:exponent+=1
    scaled=value*Fraction(10)**(digits-1-exponent);mantissa=scaled.numerator//scaled.denominator
    text=str(mantissa);text=(text[0]+'.'+text[1:]).rstrip('0').rstrip('.')
    shown=text+'\\cdot10^{'+str(exponent)+'}'
    return shown,('' if scaled.denominator==1 else '\\approx')+shown

def worse_than_classic(doc,bound):
    """Is the bound worse than the board's classical baseline? Nil ruling 2026-11-02 (verifier #94): the best Lean
    Verified bound is listed even when it is worse (a stepping stone). The lead, 2026-11-02: that is for Lean
    Verified rows only, so a direct claim without a Lean Verified result (open, held, failed or claimed-only) that is
    worse is not listed. A tie is not worse. Only Subset Sum has a range beyond its baseline today."""
    base=[r for r in doc['records'] if r['id']=='classical-baseline']
    if not base:return False
    if doc['score'].get('encoding')=='density-time':
        # directed-sssp: the classic is a function row (m + n log n); compare T with it at the row's own D.
        t=sssp.parse(bound);return t[2:]>sssp.time_at(sssp.parse_function(base[0]['score']),t[:2])
    classic,value=Fraction(base[0]['score']),Fraction(bound)
    return value<classic if doc['score']['direction']=='higher-is-better' else value>classic

SCOPE_BOUND_MAX=60
def scope_bound(bound,display):
    """The bound as the proof scope shows it. A short bound shows as is. A long exact fraction (matroid prophet, 2026-12-05:
    over 1,200 digits) shows as the row's short decimal, and the text says the receipt has the exact value (task 0bc5d185)."""
    if len(bound)<=SCOPE_BOUND_MAX:return bound
    return '\\('+display+'\\); the exact fraction is in the receipt'

def other_claims(claims,withdrawn,notes):
    """{'other-<slug>': {'claims': [...]}} for the Lean Verified direct results of Other bounds rows."""
    boards={}
    for key,claim in sorted(claims.items()):
        sub=claim['submission'];proof=claim.get('verification')
        if sub['problem'] not in OTHER or key in withdrawn or not proof or not re.fullmatch(r'direct-issue-[1-9][0-9]*',key):continue
        item=claim['item'];login=item['user']['login']
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',login),'Invalid submitter login')
        row=OTHER[sub['problem']]
        statement=row.get('statement')
        if row.get('degree'):
            # A row of A d^p claims (contingency tables): the rounded-up A with thousands groups, then d^{p}. A bound with
            # its exponent ("A*d^p", verifier #371), or a bare A checked on the new statement, shows the statement's
            # exponent p in the proof scope (Bound p (A)); a bare A checked on the #321 statement keeps "Bound (A)".
            p,a=ct_bound(sub['bound']);shown=display=degree_display(str(a),p)
            # An absent hash means the #321 statement: every issue result after this code stores it (evidence). A PR result
            # never does (its verdict has no problem_id); the PR route admits no Other board today. If it ever does, change this.
            if '*' in sub['bound'] or proof.get('challenge_sha256',CT_STATEMENT_321)!=CT_STATEMENT_321:statement+=' '+str(p)
        elif row.get('places'):shown,display=decimal_down(sub['bound'],row['places'])
        else:
            shown,display=display_down(sub['bound']) if row.get('higher') else (display_up(sub['bound']),)*2
        # A row whose hand claims show the exact fraction (van der Waerden): a short exact bound shows as it is, with no
        # rounding, so the table compares at a glance. A long one keeps the rounded decimal.
        if row.get('exact') and len(sub['bound'])<=row['exact']:shown=display=sub['bound']
        note=notes.get(key,{}).get('text','')
        require(not re.search(r'[<>&]',note),'A credit note has a character (< > &) that the page cannot show as text')
        # A reviewed credit (data/direct-notes.json authors, a lead decision): the GitHub logins credited for the
        # result, in order, the submitter among them. It replaces the submitter alone; the date, value and receipt stay.
        logins=notes.get(key,{}).get('authors') or [login]
        require(login in logins and all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',x) for x in logins),'Invalid credited logins')
        author,authors=' and '.join(logins),[dict(name=x,url='https://github.com/'+x) for x in logins]
        # A reviewed display credit (Lead, 2026-11-07, prime gaps: the proof is mostly Axiom Math's and Jonas Whidden's
        # work): plain-text author line and names, in credit order, shown wherever the row's author is (table, record
        # posts, chat). The logins above still check the submitter. A name links its account when the credit names one
        # (data/author_links.py), else it has no link: never the submission (Lead, 2026-11-08).
        credit=notes.get(key,{}).get('credit')
        if credit:
            require(credit_ok(credit),'Invalid display credit')
            author,authors=credit['author'],[author_entry(x,credit.get('accounts',{}).get(x)) for x in credit['names']]
        refiled=credit.get('refiledBy') if credit else None
        boards.setdefault('other-'+sub['problem'],{'claims':[]})['claims'].append(dict(
            author=author,handle=key,value=sub['bound'],display=display,date=item['created_at'],dateSource=item['html_url'],dateKind='first-stated',
            url=item['html_url'],lean=True,evidence='lean-verified',note=note,authors=authors,
            leanNote='Yes: the Big O Speedrun verifier checked this Lean proof (Lean kernel and the permitted-axiom audit).',
            # The Other page links 'at commit <sha> of <repo URL>' (src/lib/source-links.ts): keep this form.
            proofScope='The verifier checked '+(row['scope'].format(scope_bound(sub['bound'],display)) if row.get('scope') else
                'Race.bound : '+statement+' ('+scope_bound(str(a) if row.get('degree') else sub['bound'],display)+')')+' at commit '+sub['commit']+' of '+
                # A source that is gone has no link, so it does not have the linked form.
                (current_repo(sub['repo_url'])+'. This source is no longer on GitHub.' if claim.get('source_gone') else 'https://github.com/'+current_repo(sub['repo_url'])+'.'),
            bound=row['bound'].format(value=shown),receiptPath=proof['receipt_path'],**({'refiledBy':refiled} if refiled else {})))
        # A reviewed upgrade (Lead, 2026-11-08, verifier #187: a port of S. Litsey's own 295 proof to the verifier's
        # toolchain): the result makes that hand claim of the row Lean Verified in place, not a second row (other-merge.ts).
        upgrades=notes.get(key,{}).get('upgrades')
        if upgrades:
            require(upgrades_ok(upgrades) and upgrades['value']==sub['bound'],'Invalid upgrade of a hand claim')
            boards['other-'+sub['problem']]['claims'][-1]['upgrades']=dict(upgrades)
    return boards

def prepare(root,claims,files,now,final_states=None,config=None,claimed_cache=None,not_verified_cache=None,ready_cache=None,held=None):
    documents={slug:json.loads((root/(slug+'.json')).read_text()) for slug in SLUGS.values()}
    suppressed=apply_bindings(documents,claims,final_states or {},config or {})
    # A PR and the issue of the same author and commit are one row, the PR's. The entries below keep the claims as read.
    paired,issues=pair_results(claims,final_states or {},config or {},NO_VERDICT)
    listed={**claims,**paired};suppressed|=issues
    notes_path=root/'direct-notes.json'
    reviewed=json.loads(notes_path.read_text()) if notes_path.exists() else {}
    notes=reviewed.get('notes',{})
    # Submissions their submitter withdrew (data/direct-notes.json): no row, however often the claim is read again.
    withdrawn=reviewed.get('withdrawn',{})
    # The lead's holds (review-decisions.json holds, Lead 2026-12-17, verifier#397): no row at all, not even a pending
    # Claimed one, and so no post, while the entry stays. The claim keeps its state; removing the entry lists it again.
    decisions_path=root/'review-decisions.json'
    hidden=set(withdrawn)|{h['id'] for h in (json.loads(decisions_path.read_text()).get('holds',[]) if decisions_path.exists() else [])}
    for slug,doc in documents.items():
        old={r['id']:r for r in doc['records']}
        doc['records']=[r for r in doc['records'] if not doc['record_metadata'][r['id']].get('direct_submission')]
        doc['record_metadata']={k:v for k,v in doc['record_metadata'].items() if not v.get('direct_submission')}
        for key,claim in sorted(listed.items()):
            if key in suppressed or key in hidden or SLUGS.get(claim['submission']['problem'])!=slug:continue
            if not claim.get('verification') and worse_than_classic(doc,board_score(claim['submission'])[0]):continue
            row,meta,source=row_for(key,claim,now,old.get(key),notes.get(key),config);files.update(source)
            meta['verification']=verification_state(key,claim,final_states)
            doc['records'].append(row);doc['record_metadata'][key]=meta
        prior=json.loads((root/(slug+'.json')).read_text())
        if doc!=prior:
            doc['updated_at']=now;doc['checked_at']=now[:10]
            files[slug+'.json']=json_bytes(doc)
    files['direct-other.json']=json_bytes(dict(schema_version=1,boards=other_claims(claims,hidden,notes)))
    state=dict(schema_version=1,entries={k:{field:v for field,v in c.items() if field in ('route','submission','verification')} for k,c in claims.items()})
    # The dead-man check (watch repo, review-wait) alerts the lead on each entry with source_gone 'waits'.
    decided=hidden|{g['id'] for g in (json.loads(decisions_path.read_text()).get('gone_sources',[]) if decisions_path.exists() else [])}
    for k,c in claims.items():
        if c.get('source_gone'):state['entries'][k]['source_gone']='decided' if k in decided else 'waits'
    # The dead-man check also alerts on each of these (Importer.held_results, and a paired PR row that waits for the lead).
    waiting=list(held or []);known=hidden|{h['id'] for h in waiting}
    waiting+=[dict(id=k,problem=c['submission']['problem'],hold='pair') for k,c in sorted(paired.items()) if c.get('pair_review') and k not in known]
    if waiting:state['held_results']=waiting
    state['final_states']=final_states or {}
    if claimed_cache:state['claimed_only_cache']=dict(sorted(claimed_cache.items(),key=lambda kv:int(kv[0])))
    if not_verified_cache:state['not_verified_cache']=dict(sorted(not_verified_cache.items(),key=lambda kv:int(kv[0])))
    if ready_cache:state['ready_cache']=dict(sorted(ready_cache.items(),key=lambda kv:int(kv[0])))
    files['direct-submissions.json']=json_bytes(state)
    if any(slug+'.json' in files for slug in SLUGS.values()):
        registry=json.loads((root/'registry.json').read_text());registry['updated_at']=now;registry['checked_at']=now[:10]
        files['registry.json']=json_bytes(registry)
    return {p:raw for p,raw in files.items() if not (root/p).exists() or (root/p).read_bytes()!=raw}

def transaction(root,files,check_only=False):
    # All validation completes in a private staging copy before any bundle write.
    with tempfile.TemporaryDirectory(prefix='bos-direct-') as temp:
        stage=Path(temp)/'data';shutil.copytree(root,stage,ignore=shutil.ignore_patterns('__pycache__'))
        for path,raw in files.items():
            dest=stage/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        result=subprocess.run([sys.executable,str(stage/'validate.py')],capture_output=True,text=True)
        if result.returncode:raise RuntimeError('Staged direct data validation failed: '+result.stderr[-2000:])
        if check_only:return
        old={path:(root/path).read_bytes() if (root/path).exists() else None for path in files}
        try:
            for path in files:
                dest=root/path;dest.parent.mkdir(parents=True,exist_ok=True)
                tmp=dest.with_name(dest.name+'.direct-tmp');tmp.write_bytes(files[path]);os.replace(tmp,dest)
        except BaseException:
            for path,raw in old.items():
                if raw is None:(root/path).unlink(missing_ok=True)
                else:(root/path).write_bytes(raw)
            raise

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--check-only',action='store_true');args=parser.parse_args()
    importer=Importer(GitHub());claims=importer.collect()
    now=datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
    files=prepare(ROOT,claims,importer.files,now,importer.final_states,importer.config,importer.claimed_cache,importer.not_verified_cache,importer.ready_cache,importer.held)
    from maintainer_import import collect_maintainer
    files=collect_maintainer(importer,files,now)
    transaction(ROOT,files,args.check_only)
    print(f'{now}: direct submissions: {len(claims)} rows; {len(files)} changed files; check_only={args.check_only}')
    for note in importer.notes:print(note)

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Direct import failed; previous bundle retained: '+str(error),file=sys.stderr)
        sys.exit(1)
