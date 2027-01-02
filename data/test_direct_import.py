"""Offline identity, statement and policy tests; no live registry changes."""
from datetime import datetime, timezone
import copy
import io
import json
from pathlib import Path
import unittest
import zipfile
from fractions import Fraction
import direct_import as gate

FIXTURES = Path(__file__).with_name('direct-fixtures')

class DirectImportTests(unittest.TestCase):
    def setUp(self):
        self.revision = 'a'*40  # Synthetic, never configured in a live importer.
        profiles = json.loads((FIXTURES/'profiles.json').read_text())
        self.trust = {self.revision:dict(workflow_id=42, branch='main', profiles=profiles,
            statements={p['challenge_file']:(FIXTURES/Path(p['challenge_file']).name).read_bytes() for p in profiles.values()})}
        self.run = dict(id=123, run_attempt=2, head_sha=self.revision, workflow_id=42,
            path=gate.WORKFLOW, head_branch='main', event='issues', status='completed', conclusion='success',
            repository={'full_name':gate.REPOSITORY},head_repository={'full_name':gate.REPOSITORY},
            html_url='https://github.com/bigospeedrun/verifier/actions/runs/123',referenced_workflows=[{'path':gate.REPOSITORY+'/'+gate.REUSABLE+'@refs/heads/main','sha':self.revision}])
        self.issue = dict(number=7, state='open', title='[Lean submission] test', user={'login':'submitter'},
            created_at='2026-10-10T10:00:00Z',updated_at='2026-10-10T10:00:00Z',
            html_url='https://github.com/bigospeedrun/verifier/issues/7')
        self.configure('dft', '47171/62500000')

    def configure(self, problem, bound, entrypoint=None):
        raw=dict(schema_version=1,problem=problem,bound=bound,repo_url='https://github.com/chafreaky/wht-power-saving-lean',
                 commit='837dc3130adc79f7b7ab4ddd56c15576bbd766b0',authors=[])
        if entrypoint:raw['entrypoint']=entrypoint
        self.issue['body']=f"### Problem\n\n{problem}\n\n### Repository URL\n\n{raw['repo_url']}\n\n### Commit SHA\n\n{raw['commit']}\n\n### Bound\n\n{bound}\n"
        sub=gate.normalize(raw);profile=self.trust[self.revision]['profiles'][entrypoint or problem];names=profile['theorem_names']
        receipt=dict(profile=copy.deepcopy(profile),request=dict(direct_submission=sub,repo_url=sub['repo_url'],commit=sub['commit'],
            challenge_file=profile['challenge_file'],theorem_names=','.join(names),lean_toolchain=profile['lean_toolchain']),
            verifier_commit=self.revision,run_url=self.run['html_url'],theorem_names=names,finished_unix=1791638746,
            generated_challenge_sha256=gate.sha(gate.challenge_bytes(sub,self.trust[self.revision]['statements'][profile['challenge_file']])),
            status='passed',kernels={'lean':{'status':'passed'},'nanoda':{'status':'passed'}},
            axiom_audit={'status':'passed','reported_axioms':{n:sorted(gate.AXIOMS) for n in names}},
            theorems={n:dict(lean_kernel='passed',nanoda_kernel='passed',reported_axioms=sorted(gate.AXIOMS)) for n in names})
        receipt['checked_at']=datetime.fromtimestamp(receipt['finished_unix'],timezone.utc).isoformat().replace('+00:00','Z')
        receipt['artifact_sha256']={}
        self.env=dict(test_only=False,importable=True,problem_id=gate.PROBLEMS[problem][0],score_relation='attained',
            model_revision=profile['upstream_commit'],model_sha256=profile['challenge_sha256'],source_published_at=None,workflow_conclusion=None,
            checked_at=receipt['checked_at'],theorem_names=names,challenge=dict(file=profile['challenge_file'],sha256=profile['challenge_sha256'],upstream_commit=profile['upstream_commit'],generated_sha256=receipt['generated_challenge_sha256']),schema_version=1,submission=sub,submission_sha256=gate.sha(gate.canonical(sub).encode()),
            issue_body_sha256=gate.sha(self.issue['body'].encode()),issue_submitter_login='submitter',issue_number=7,
            issue_url=self.issue['html_url'],issue_created_at=self.issue['created_at'],issue_updated_at=self.issue['updated_at'],
            run_id='123',run_attempt='2',run_url=self.run['html_url'],verifier_commit=self.revision,status='passed',receipt=receipt)

    def check(self, *, env=None, run=None, issue=None, meta_change=None, extra_file=False, receipt_meta_change=None, raw_receipt_tamper=False, log_files=None, publisher=None, jobs=None, raw_receipt=None):
        env=copy.deepcopy(self.env if env is None else env)
        raw=json.dumps(env['receipt'] if raw_receipt is None else raw_receipt).encode()
        receipt_stream=io.BytesIO()
        with zipfile.ZipFile(receipt_stream,'w',zipfile.ZIP_DEFLATED) as zipped:
            zipped.writestr('receipt.json',raw if not raw_receipt_tamper else b'{}')
            for name, content in (log_files or {}).items():
                zipped.writestr(name, content)
        receipt_archive=receipt_stream.getvalue()
        receipt_meta=dict(id=100,expired=False,name='verifier-receipt-and-logs-123-2-7'+('-lean' if publisher else ''),digest='sha256:'+gate.sha(receipt_archive),workflow_run={'id':123,'head_sha':self.revision})
        env['receipt_artifact']={k:receipt_meta[k] for k in ['id','name','digest']}
        env['receipt_artifact']['archive_url']='https://github.com/bigospeedrun/verifier/actions/runs/123/artifacts/100'
        env['receipt_url']=env['receipt_artifact']['archive_url']
        env['receipt_sha256']=gate.sha(raw)
        if receipt_meta_change:receipt_meta.update(receipt_meta_change)
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as zipped:
            zipped.writestr('direct-submission-7-lean.json' if publisher else 'direct-submission.json',json.dumps(env))
            if extra_file:zipped.writestr('../code.py','not executed')
        archive=stream.getvalue()
        meta=dict(id=99,expired=False,digest='sha256:'+gate.sha(archive),name='direct-submission-123-2-7',
                  workflow_run={'id':123,'head_sha':self.revision})
        if publisher:
            meta.update(name='pr-submission-123-2-publisher-456-2',workflow_run={'id':456,'head_sha':self.revision})
        if meta_change:meta.update(meta_change)
        return gate.validate_result(archive, self.issue if issue is None else issue,self.run if run is None else run,meta,self.trust,receipt_archive=receipt_archive,receipt_artifact=receipt_meta,publisher=publisher,jobs=jobs)

    def test_committed_form_and_challenge_fixture(self):
        body = (FIXTURES/'issue-form-body.txt').read_text()
        submission = gate.parse_body(body)
        self.assertEqual(submission['bound'], '1/1000')
        self.assertEqual(submission['authors'], [])
        envelope = json.loads((FIXTURES/'generic-envelope.json').read_text())
        profile = self.trust[self.revision]['profiles'][submission['problem']]
        base = self.trust[self.revision]['statements'][profile['challenge_file']]
        self.assertEqual(gate.sha(gate.challenge_bytes(envelope['submission'], base)),
                         envelope['challenge']['generated_sha256'])
        receipt = envelope['receipt']
        for name in envelope['theorem_names']:
            self.assertEqual(receipt['theorems'][name]['reported_axioms'],
                             receipt['axiom_audit']['reported_axioms'][name])

    def test_test_labels_exclude_receipts_and_open_claims(self):
        for labels in [[{'name': 'test'}], ['test'], [{'name': 'TEST'}]]:
            for route in ['issue', 'pull_request']:
                item = dict(self.issue, labels=labels)
                if route == 'pull_request':
                    item['pull_request'] = {'url': 'https://api.github.com/repos/bigospeedrun/verifier/pulls/2'}
                self.assertTrue(gate.is_test_submission(item))
                with self.assertRaises(gate.Rejected):
                    self.check(issue=item)
        self.assertFalse(gate.is_test_submission(dict(self.issue, labels=[{'name': 'verification-needs-review'}])))
        for payload in [{'test_only': True}, {'request': {'test_only': True}},
                        {'receipt': {'test_only': True}}, {'request': {'inputs': {'test_only': True}}},
                        {'request': {'inputs': {}, 'submission': {'test_only': True}}}]:
            self.assertTrue(gate.is_test_submission(self.issue, payload))
        for field in ['request', 'receipt']:
            env = copy.deepcopy(self.env)
            env.setdefault(field, {})['test_only'] = True
            with self.assertRaises(gate.Rejected):
                self.check(env=env)

    def test_non_test_copy_retains_same_proof_but_can_admit(self):
        smoke = copy.deepcopy(self.env)
        smoke.update(test_only=True, importable=False, status='fixture_only')
        with self.assertRaises(gate.Rejected):
            self.check(env=smoke)
        production = copy.deepcopy(smoke)
        production.update(test_only=False, importable=True, status='passed')
        self.assertEqual(production['receipt'], smoke['receipt'])
        self.assertEqual(self.check(env=production)['decision'], 'lean-verified')

    def test_a_derivation_hold_is_admitted_only_as_a_non_importable_envelope(self):
        # Verifier scripts/derivation.py: a held pass has importable false; results before the report have no field.
        held=copy.deepcopy(self.env);held.update(importable=False,derivation={'status':'computed','hold':True})
        result=self.check(env=held)
        self.assertEqual((result['decision'],result['derivation_hold']),('lean-verified',True))
        self.assertFalse(self.check()['derivation_hold'])
        for bad in [dict(importable=True,derivation={'hold':True}),dict(importable=False,derivation={'hold':False}),
                    dict(importable=False,derivation=None),dict(importable=False,derivation={'hold':'yes'}),dict(importable=False,derivation=[1])]:
            with self.assertRaises(gate.Rejected):self.check(env=dict(copy.deepcopy(self.env),**bad))
        self.assertFalse(self.check(env=dict(copy.deepcopy(self.env),derivation={'status':'no_match','hold':False}))['derivation_hold'])

    def test_average_sensitivity_target_and_reviewed_statement(self):
        trust=json.loads((Path(__file__).with_name('direct-trust.json')).read_text())
        profile=trust['profiles']['average-sensitivity']
        raw=(FIXTURES/'VerifierStatement.lean').read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        sub=gate.normalize(dict(schema_version=1,problem='average-sensitivity',bound='1881/500',repo_url='https://github.com/u/p',commit='a'*40,authors=[]))
        self.assertTrue(gate.challenge_bytes(sub,raw).endswith('theorem Race.bound : BigOSpeedrun.AverageSensitivity.Bound ((1881 : ℚ) / 500) := by\n  sorry\n'.encode()))
        with self.assertRaises(gate.Rejected):
            gate.normalize(dict(sub,bound='17/2'))

    def test_catalan_target_and_reviewed_statement(self):
        # Opened 2026-10-27 after the split-build smoke (verifier run 40497685416, issue #68): its receipt's
        # generated challenge for bound 1091 has sha256 665c79be..., and its profile carried runner github-split; since
        # 2026-11-21 (verifier task 135cf916) it is a check chain, runner github-chain.
        trust=json.loads((Path(__file__).with_name('direct-trust.json')).read_text())
        profile=trust['profiles']['catalan']
        raw=(FIXTURES/'Statement.lean').read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['runner'],profile['maximum'],profile['lean_toolchain']),('github-chain','100000000','leanprover/lean4:v4.34.1'))
        sub=gate.normalize(dict(schema_version=1,problem='catalan',bound='1091',repo_url='https://github.com/u/p',commit='a'*40,authors=[]))
        generated=gate.challenge_bytes(sub,raw)
        self.assertTrue(generated.endswith('theorem Race.bound : BigOSpeedrun.Catalan.Bound ((1091 : ℚ) / 1) := by\n  sorry\n'.encode()))
        self.assertEqual(gate.sha(generated),'665c79be55f9940f1410fe849439e9dc260418ff9b160909c0f756eff1dc02a6')
        self.assertEqual(gate.PROBLEMS['catalan'],('other/catalan',100000000))
        with self.assertRaises(gate.Rejected):
            gate.normalize(dict(sub,bound='100000001'))

    def test_subset_sum_target_and_reviewed_statement(self):
        # Opened 2026-11-01 after its smoke (verifier run 41353572059, issue #98, darkhipo's 3/4 proof). The smoke
        # receipt's generated challenge for bound 3/4 has sha256 9b6ba189...: a reviewed test vector only (the smoke is
        # test_only). The range is 0 to 1, as in the profile: a bound above the classical 1/2 is in range (Nil ruling
        # 2026-11-02, verifier #94: the best Lean Verified bound is listed as a stepping stone).
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['subset-sum']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['manifest_file']),
                         ('challenges/subset-sum/Statement.lean','1','leanprover/lean4:v4.34.1','profiles/lake-manifest.json'))
        self.assertNotIn('runner',profile)
        generated=gate.challenge_bytes(dict(problem='subset-sum',bound='3/4'),raw)
        self.assertTrue(generated.endswith(b'theorem Race.bound : BigOSpeedrun.SubsetSum.SolvedInTime ((3 : Rat) / 4) := by\n  sorry\n'))
        self.assertEqual(gate.sha(generated),'9b6ba1899bc6cc4389edde0ff7c845b4a27e349ee4fafe93df480c09241da08b')
        sub=dict(schema_version=1,problem='subset-sum',bound='3/4',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        for bound in ['101/100','2']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        for bound in ['1','3/4','51/100','1/2','49/100','0']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)

    def test_3sat_target_profile_and_the_chain_smoke_receipt(self):
        # Opened after its check chain smoke (verifier task 07840cc3): issue #195, run 43624031679 at verifier 1c83d79,
        # bigospeedrun/verifier-smoke-3sat@f76c997 (OpenAI's proof with our bridge), bound 1/2. The receipt
        # (direct-fixtures/3sat-chain-smoke-receipt.json, a byte copy of its receipt.json) is test_only, so it is a
        # reviewed test vector only: its generated challenge has sha256 fdf1f637..., and the importer's policy reads it
        # as Lean Verified (Lean in 5 segments, the axiom audit, nanoda not_run_chain on a chain profile).
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['3sat']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'ThreeSatVerifierStatement.lean')
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['runner'],profile['source_roots'],profile['chain']),
                         ('challenges/3sat/VerifierStatement.lean','100','leanprover/lean4:v4.34.1','github-chain',['OAI','Submission'],
                          {'max_build_jobs':4,'max_check_jobs':4,'max_hours':30,'segment_parts':5}))
        self.assertIn('3sat',gate.HIGHER)
        self.assertEqual(gate.range_end('3sat'),Fraction(0))
        generated=gate.challenge_bytes(dict(problem='3sat',bound='1/2'),raw)
        self.assertTrue(generated.endswith(b'theorem Race.bound : BigOSpeedrun.ThreeSat.SolvedInTime ((1 : \xe2\x84\x9a) / 2) := by\n  sorry\n'))
        self.assertEqual(gate.sha(generated),'fdf1f637cc432612205129f57021c78f375e30de2ab30f8f5bd384fd0c4fca4b')
        sub=dict(schema_version=1,problem='3sat',bound='1/2',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        for bound in ['101','10001/100']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        for bound in ['0','1/2','51/100','100']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # The real chain receipt.
        receipt=json.loads((FIXTURES/'3sat-chain-smoke-receipt.json').read_text())
        revision='1c83d79fa658b9065695d2b2c25edac7c0931f8d'
        self.assertIn(revision,trust['previous_controller_blobs'])
        self.assertEqual(gate.sha(gate.challenge_bytes(gate.normalize(receipt['request']['direct_submission']),raw)),receipt['generated_challenge_sha256'])
        policy=dict(profiles=trust['profiles'],statements={profile['challenge_file']:raw})
        submission=gate.normalize(receipt['request']['direct_submission'])
        decision,reason,_=gate.validate_proof(submission,receipt,policy,revision,receipt['run_url'],allow_timeout=True)
        self.assertEqual((decision,reason),('lean-verified','Lean and permitted-axiom audit passed; nanoda incomplete: not_run_chain'))
        self.assertEqual((receipt['kernels']['lean']['status'],receipt['kernels']['lean']['segments'],receipt['kernels']['nanoda']),
                         ('passed',5,{'status':'incomplete','reason':'not_run_chain'}))

    def test_a_board_that_waits_for_new_lean_tools_needs_them_in_the_receipt(self):
        # Lead, 2027-01-01: the chain receipt of the 3-SAT smoke, as if it came from a board of CHECK_RELEASE.
        source=json.loads((FIXTURES/'3sat-chain-smoke-receipt.json').read_text());names=source['theorem_names']
        board,(release,since)=next(iter(gate.CHECK_RELEASE.items()))
        self.assertEqual((board,release),('leanprover/lean4:v4.33.0-rc2','leanprover/lean4:v4.33.1'))
        start=datetime.fromisoformat(since).timestamp()
        ok,wait=('lean-verified','Lean and permitted-axiom audit passed; nanoda incomplete: not_run_chain'),('tools',gate.TOOLS_REASON)
        for toolchain,finished,tools,expected in [
                (board,start+60,None,wait),(board,start+60.5,{'lean_toolchain':board},wait),(board,start,'incore',wait),
                (board,start+60,{'lean_toolchain':release,'comparator':'c'*40},ok),(board,start-60,None,ok),
                ('leanprover/lean4:v4.34.1',start+60,None,ok)]:
            receipt=copy.deepcopy(source);receipt['request']['lean_toolchain']=toolchain
            receipt.update(finished_unix=finished,checked_at=datetime.fromtimestamp(finished,timezone.utc).isoformat().replace('+00:00','Z'))
            if tools is not None:receipt['kernels']['lean']['check_tools']=tools
            with self.subTest(toolchain=toolchain,finished=finished-start,tools=tools):
                self.assertEqual(gate.validate_kernel_receipt(receipt,names,reviewed=receipt['profile'])[:2],expected)
        # A rejection stays a rejection.
        receipt=copy.deepcopy(source);receipt['request']['lean_toolchain']=board;receipt['kernels']['lean']['status']='rejected'
        receipt.update(finished_unix=start+60,checked_at=datetime.fromtimestamp(start+60,timezone.utc).isoformat().replace('+00:00','Z'))
        self.assertNotIn(gate.validate_kernel_receipt(receipt,names,reviewed=receipt['profile'])[0],('tools','lean-verified'))

    def test_3sat_runs_any_bound_until_a_lean_verified_row(self):
        # A larger alpha is better: with no Lean Verified row the gate is the end of the range, 0 (Nil ruling 2026-11-02),
        # so every bound runs. A Lean Verified 1/2 then gates: 1/2 again does not run, 51/100 does.
        data=json.loads((FIXTURES/'board-snapshots.json').read_text())['3sat']
        self.assertFalse([r for r in data['records'] if r.get('rerun_status')])
        summary=gate.current_record_gate('3sat',json.dumps(data).encode(),'c'*40,'2026-11-15T00:00:00Z')
        self.assertEqual((summary['score'],summary['leader_ids'],summary['any_lean_verified_at_bound']),('0',['profile-range'],False))
        sub=dict(schema_version=1,problem='3sat',bound='1/2',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        for bound in ['1/100','1/2','3/5']:
            with self.subTest(bound=bound):self.assertTrue(gate.qualifies_for_run(dict(sub,bound=bound),summary))
        data['records'].append(dict(id='direct-issue-300',score='1/2',rerun_status={'state':'passed','receipt_path':'sources/proof.json'}))
        data['record_metadata']['direct-issue-300']=dict(site_tier='verified')
        summary=gate.current_record_gate('3sat',json.dumps(data).encode(),'c'*40,'2026-11-15T00:00:00Z')
        self.assertEqual((summary['score'],summary['leader_ids'],summary['any_lean_verified_at_bound']),('1/2',['direct-issue-300'],True))
        for bound,runs in [('1/2',False),('49/100',False),('51/100',True)]:
            with self.subTest(bound=bound):self.assertEqual(gate.qualifies_for_run(dict(sub,bound=bound),summary),runs)

    def test_snaky_target_and_reviewed_statement(self):
        # Opened after verifier #106's runs (2026-11-02). The control and mutation receipts give the generated challenge
        # for bound 20 (sha256 c31e994e..., runs 41543423936 and 41544953483) and for bound 19 (7b167320..., run
        # 41544268863): reviewed test vectors only (those runs are test_only). Bounds are whole Maker moves, 0 to 100.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['snaky']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/other-snaky/VerifierStatement.lean','100','leanprover/lean4:v4.34.1','moves'))
        self.assertNotIn('runner',profile)
        self.assertEqual(gate.PROBLEMS['snaky'],('other/snaky',100))
        sub=dict(schema_version=1,problem='snaky',bound='20',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.endswith(b'theorem Race.bound : BigOSpeedrun.Snaky.Bound 20 := by\n  sorry\n'))
        self.assertEqual(gate.sha(generated),'c31e994e3757aa2e46eba45a945c54de234c55f4e175eecb3f9249317fa063ad')
        self.assertEqual(gate.sha(gate.challenge_bytes(gate.normalize(dict(sub,bound='19')),raw)),
                         '7b1673206843ef06f0f9ee90e9348b2cc9d90ca01ed935af11f967671123af78')
        for bound in ['0','19','21','100']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # A fraction is refused, and so is a bound above the range. (An unreduced 40/2 is the whole number 20.)
        for bound in ['19/2','101']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        with self.assertRaises(gate.Rejected):gate.challenge_bytes(dict(problem='snaky',bound='39/2'),raw)

    def test_prime_gaps_target_and_reviewed_statement(self):
        # Verifier #148: H_1 <= B, B a whole number from 0 to 100000. The receipts of the maintainer test runs give the
        # generated challenges: 246 2f817e68 (the control, run 42292994745 at 18158dd, and the passing smoke, run
        # 42305726764 at 2d44726) and 245 0a9ab7e7 (M1, run 42295113989). Reviewed test vectors only: those runs are test_only.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['prime-gaps']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind'],profile['runner']),
                         ('challenges/prime-gaps/Statement.lean','100000','leanprover/lean4:v4.33.1','gap','github-split'))
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'PrimeGapsStatement.lean')
        self.assertEqual(gate.PROBLEMS['prime-gaps'],('other/prime-gaps',100000))
        sub=dict(schema_version=1,problem='prime-gaps',bound='246',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.endswith(b'theorem Race.bound : BigOSpeedrun.PrimeGaps.Bound 246 := by\n  sorry\n'))
        self.assertEqual(gate.sha(generated),'2f817e68bf0098199493c98c9c7d0e861370b3874b2e96a3aabf45e35d569999')
        self.assertEqual(gate.sha(gate.challenge_bytes(gate.normalize(dict(sub,bound='245')),raw)),
                         '0a9ab7e7552be64798f19ba71685f6079229124dcc21bfa551669aad26013fb1')
        for bound in ['0','2','186','246','100000']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # A fraction is refused, and so is a bound above the range (as the verifier's WHOLE problems).
        for bound in ['491/2','100001']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        with self.assertRaises(gate.Rejected):gate.challenge_bytes(dict(problem='prime-gaps',bound='491/2'),raw)
        self.assertEqual((gate.range_end('prime-gaps'),gate.open_rank('prime-gaps')),(100000,1))

    def test_unit_distance_grid_target_and_reviewed_statement(self):
        # Verifier #244 (opened at 769723db): Nj selected edges, a whole number from 0 to 100; fewer is better. The receipts
        # of the maintainer runs give the generated challenges: 32 b5783a8e (the smoke, issue #250, run 47439959523) and
        # 31 f3a4780e (the mutation, issue #251, run 47442513581). Reviewed test vectors only: those runs are test_only.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['unit-distance-grid']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/other-unit-distance-grid/Statement.lean','100','leanprover/lean4:v4.34.1','edges'))
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'UnitDistanceGridStatement.lean')
        self.assertEqual(gate.PROBLEMS['unit-distance-grid'],('other/unit-distance-grid',100))
        sub=dict(schema_version=1,problem='unit-distance-grid',bound='32',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.endswith(b'theorem Race.bound : GridRefinement.Bound.{0} 32 := by\n  sorry\n'))
        self.assertEqual(gate.sha(generated),'b5783a8ec5beb23521e3855ffcd92eaa4f0b4624a1ce0bdd4f29a5cda5fdb5ab')
        self.assertEqual(gate.sha(gate.challenge_bytes(gate.normalize(dict(sub,bound='31')),raw)),
                         'f3a4780ef5071923c864efb0f845dde7a00c47a6deea4ad71116209506f84cec')
        for bound in ['0','31','32','100']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # A fraction is refused, and so is a bound above the range (as the verifier's WHOLE problems).
        for bound in ['65/2','101']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        with self.assertRaises(gate.Rejected):gate.challenge_bytes(dict(problem='unit-distance-grid',bound='65/2'),raw)
        self.assertEqual((gate.range_end('unit-distance-grid'),gate.open_rank('unit-distance-grid')),(100,1))

    def test_matroid_prophet_target_and_reviewed_statement(self):
        # Verifier #249 (profile at d46674ad): the fraction c of E[R] >= c E[OPT], 0 < c <= 1, larger is better (HIGHER). The receipts
        # of the maintainer runs give the generated challenges: the smoke 77e0c730 (issue #252, run 47455108141, fixture
        # c1e3afa, Max Petersen's exact fraction) and the mutation 45118237 (issue #253, run 47458301339, the numerator plus 1
        # over the denominator, reduced; it ended statement_mismatch on Race.bound). Reviewed test vectors only: those runs are test_only.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['matroid-prophet']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/other-matroid-prophet/Statement.lean','1','leanprover/lean4:v4.34.1','fraction'))
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'MatroidProphetStatement.lean')
        self.assertNotIn('runner',profile)
        self.assertEqual(gate.PROBLEMS['matroid-prophet'],('other/matroid-prophet',1))
        self.assertIn('matroid-prophet',gate.HIGHER)
        rows=json.loads((FIXTURES.parent.parent/'src'/'lib'/'other-bounds.json').read_text())['families']
        best=[c['value'] for f in rows if f['slug']=='matroid-prophet' for c in f['claims'] if c['handle']=='mvp593'][-1]
        n,d=best.split('/');self.assertEqual((len(n),len(d)),(1264,1274))
        plus=Fraction(int(n)+1,int(d))
        sub=dict(schema_version=1,problem='matroid-prophet',bound=best,repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.endswith(f'theorem Race.bound : OAI.MatroidProphet.Bound (({n} : \u211a) / {d}) := by\n  sorry\n'.encode()))
        self.assertEqual(gate.sha(generated),'77e0c73083025fd8e63334e68075419b785473580cd7f75e1cbdcd26b8bc4722')
        mutated=dict(sub,bound=f'{plus.numerator}/{plus.denominator}')
        self.assertEqual(gate.sha(gate.challenge_bytes(gate.normalize(mutated),raw)),
                         '45118237069d4d6d6c022dcd1787d3f914570192e1f7f1a6e94abd3142a3842e')
        for bound in ['1/2','1','1/'+'9'*1300,'5/9']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # Up to 1300 digits per integer (the verifier's BOUND_DIGITS); 0 and a value above 1 are refused.
        for bound in ['1/1'+'0'*1300,'0','0/1','3/2','2']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        self.assertEqual((gate.range_end('matroid-prophet'),gate.open_rank('matroid-prophet')),(0,-1))

    def test_van_der_waerden_target_and_reviewed_statement(self):
        # Verifier #259 (Lead GO 2026-12-08): the coefficient c of W_r(k) > k^(c k floor(log2 r)), c > 0, larger is better
        # (HIGHER). The route is not open yet (the verifier keeps it in submissions.CLOSED until its maintainer smoke), so
        # there is no receipt to pin; the target bytes come from the reviewed statement and the verifier's own generator.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['van-der-waerden']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/other-van-der-waerden/Statement.lean','1000','leanprover/lean4:v4.34.1','coefficient'))
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'VanDerWaerdenStatement.lean')
        # OpenAI's lakefile and ours both set autoImplicit = false, so the profile keeps the default.
        self.assertNotIn('source_lean_options',profile)
        self.assertNotIn('runner',profile)
        self.assertEqual(gate.PROBLEMS['van-der-waerden'],('other/van-der-waerden',1000))
        self.assertIn('van-der-waerden',gate.HIGHER)
        # The statement carries OpenAI's definitions and adds only Bound; it has no theorem and no sorry.
        text=raw.decode()
        self.assertIn('def Bound (c : \u211a) : Prop :=',text)
        self.assertIn('(k : \u211d) ^ ((c : \u211d) * k * (Nat.log 2 r : \u211d)) < (W r k : \u211d)',text)
        self.assertNotIn('sorry',text)
        sub=dict(schema_version=1,problem='van-der-waerden',bound='47/400',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.startswith(raw))
        self.assertTrue(generated.endswith('theorem Race.bound : BigOSpeedrun.VanDerWaerden.Bound ((47 : \u211a) / 400) := by\n  sorry\n'.encode()))
        for bound in ['1/9','1/100000','47/400','1','1000','1/'+'9'*1300]:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # c > 0 strictly (Bound 0 is the trivial 1 < W r k), at most 1300 digits per integer, and the profile range ends the form.
        for bound in ['0','0/1','1001','1/1'+'0'*1300]:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        # No Lean Verified row on the board yet, so the gate is the weakest bound of the range: every positive c runs.
        self.assertEqual((gate.range_end('van-der-waerden'),gate.open_rank('van-der-waerden')),(0,-1))

    def test_critical_line_zeros_target_and_reviewed_statement(self):
        # Verifier #264 (Lead GO 2026-12-09): the coefficient c of kappa* >= c, 0 < c <= 1, larger is better (HIGHER). The
        # route is not open yet (the verifier keeps it in submissions.CLOSED until its maintainer smoke), so there is no
        # receipt to pin; the target bytes come from the reviewed statement and the verifier's own generator.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['critical-line-zeros']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/other-critical-line-zeros/Statement.lean','1','leanprover/lean4:v4.33.0-rc2','coefficient'))
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'CriticalLineZerosStatement.lean')
        self.assertEqual(profile['source_lean_options'],{'autoImplicit':True,'maxSynthPendingDepth':3})
        # Since verifier #495 (Lead, 2027-01-01) the whole board runs on the check chain, so no split receipt is admitted any more.
        self.assertEqual((profile['runner'],profile['tools_file'],profile['nanoda']),('github-chain','profiles/tools-chain-v4.33.0-rc2.json',False))
        self.assertEqual(gate.reviewed_profile(trust,dict(problem='critical-line-zeros',repo_url='https://github.com/u/p',commit='a'*40)),profile)
        self.assertEqual(gate.PROBLEMS['critical-line-zeros'],('other/critical-line-zeros',1))
        self.assertIn('critical-line-zeros',gate.HIGHER)
        # The statement carries Anthropic's definition layer and adds only Bound.
        text=raw.decode()
        self.assertIn('def Bound (c : \u211a) : Prop :=',text)
        self.assertIn('((c : \u211d) - \u03b5) * (Ncount 0 T : \u211d) \u2264 N0simple 0 T',text)
        sub=dict(schema_version=1,problem='critical-line-zeros',bound='19/27',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.startswith(raw))
        self.assertTrue(generated.endswith('theorem Race.bound : BigOSpeedrun.CriticalLineZeros.Bound ((19 : \u211a) / 27) := by\n  sorry\n'.encode()))
        for bound in ['19/27','1','27/40','168125175919853/250000000000000']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # 0.672500703679412 <= c <= 1 (the verifier FLOOR, H rounded up, so every accepted c beats Anthropic's Lean Verified
        # H), at most 40 digits per integer.
        for bound in ['0','0/1','2','28/27','1/1'+'0'*40,'1/2','2/3','672500703679411/1000000000000000','6725007036794113/10000000000000000']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        # The gate reads only the claims of the row file; the maintainer binding of Anthropic's row is not one, so the gate
        # is the weakest bound of the range.
        self.assertEqual((gate.range_end('critical-line-zeros'),gate.open_rank('critical-line-zeros')),(0,-1))

    def test_union_closed_target_and_reviewed_statement(self):
        # Task 66e56b49: the constant c of formal-conjectures' union_closed.variants.yu, 0 < c <= 1/2, higher is better. The
        # maintainer runs (#402 to #406) are test_only and never imported, so there is no receipt to pin; the target bytes
        # come from the reviewed statement and the verifier's own generator.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['union-closed']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertTrue(profile['challenge_sha256'].startswith('66d50737'))
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind'],
                          profile['manifest_file'],profile['tools_file']),
                         ('challenges/other-union-closed/Statement.lean','1/2','leanprover/lean4:v4.36.0','frequency',
                          'profiles/v4.36.0-lake-manifest.json','profiles/tools-incore-v4.36.0.json'))  # in-core since 2026-12-20 (task 49290141)
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'UnionClosedStatement.lean')
        self.assertNotIn('source_lean_options',profile)
        self.assertNotIn('runner',profile)
        self.assertEqual(gate.PROBLEMS['union-closed'],('other/union-closed',Fraction(1,2)))
        self.assertIn('union-closed',gate.HIGHER)
        self.assertIn('abbrev IsUnionClosed',raw.decode())
        sub=dict(schema_version=1,problem='union-closed',bound='1196/3125',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.startswith(raw))
        # The smoke receipts (verifier 3adedf2) give generated_challenge_sha256 ae6c4c8b for 1196/3125 (#402, #404 to #406)
        # and a89e270a for 1197/3125 (#403).
        self.assertTrue(generated.endswith('''theorem Race.bound
    [Nonempty n]
    (h_ne_singleton_empty : A \u2260 {\u2205})
    (h_union_closed : BigOSpeedrun.UnionClosed.IsUnionClosed A) :
    \u2203 i : n, ((1196 : \u211a) / 3125) * #A \u2264 #{x \u2208 A | i \u2208 x} := by
  sorry
'''.encode()))
        self.assertTrue(gate.sha(generated).startswith('ae6c4c8b'))
        self.assertTrue(gate.sha(gate.challenge_bytes(gate.normalize(dict(sub,bound='1197/3125')),raw)).startswith('a89e270a'))
        for bound in ['1196/3125','1/2','1/'+'9'*40,'19117/50000']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # 0 < c <= 1/2 (c = 0 needs no proof: target_zero; above 1/2 the claim is false), at most 40 digits per integer.
        for bound in ['0','0/1','501/1000','1','1/1'+'0'*40]:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        # The row has no Lean Verified claim yet, so the gate is the end of the range: 0, below every attained score.
        self.assertEqual((gate.range_end('union-closed'),gate.open_rank('union-closed')),(0,-1))

    def test_sidorenko_target_and_reviewed_statement(self):
        # Verifier #478 (Lead, 2027-01-01): a whole number C, a smaller C is better, 1 to 1640 as the verifier's form (submissions.WHOLE,
        # PROVED and FLOOR). The maintainer runs at 1641 are test_only; the range refuses them here too.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        key='sidorenko';profile=trust['profiles'][key]
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),('1641','leanprover/lean4:v4.34.1','constant'))
        self.assertEqual(gate.PROBLEMS[key],('other/'+key,1641))
        self.assertNotIn(key,gate.HIGHER)
        sub=dict(schema_version=1,problem=key,bound='8',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        self.assertEqual(gate.challenge_bytes(gate.normalize(sub),raw),raw+(
            '\n-- Big O Speedrun exact-bound target; generated from validated integers.\n'
            'theorem Race.bound : BigOSpeedrun.Sidorenko.Bound 8 := by\n  sorry\n').encode())
        for bound in ['1','5','1640']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        for bound in ['0','1641','2000','11/2','5.5','-1']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        self.assertEqual(gate.range_end(key),1641)

    def test_walsh_hadamard_target_and_reviewed_statement(self):
        # Nil and Lead, 2026-12-31: the exponent a, a smaller a is better, 1 <= a < 3/2 as the verifier's form (submissions.PROVED
        # and FLOOR). The maintainer runs at 3/2 are test_only; the range refuses them here too.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        key='walsh-hadamard-depth-two';profile=trust['profiles'][key]
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),('3/2','leanprover/lean4:v4.34.1','exponent'))
        self.assertEqual(gate.PROBLEMS[key],('other/'+key,Fraction(3,2)))
        self.assertNotIn(key,gate.HIGHER)
        sub=dict(schema_version=1,problem=key,bound='688929/500000',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        self.assertEqual(gate.challenge_bytes(gate.normalize(sub),raw),raw+(
            '\n-- Big O Speedrun exact-bound target; generated from validated integers.\n'
            'theorem Race.bound : BigOSpeedrun.WalshHadamard.Bound ((688929 : ℚ) / 500000) := by\n  sorry\n').encode())
        for bound in ['1','7/5','149/100']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        for bound in ['3/2','2','0','999/1000','1.4']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        self.assertEqual(gate.range_end(key),Fraction(3,2))

    def test_contingency_tables_target_and_reviewed_statement(self):
        # Verifier #321 (Nil opened the route 2026-12-12, ask 7deb7b20): the constant A of the inverse spectral gap bound
        # A d^17, 0 < A <= 80000, smaller is better. The maintainer runs (#351 to #354) are test_only and never imported, so
        # there is no receipt to pin; the target bytes come from the reviewed statement and the verifier's own generator.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['contingency-tables']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        # Verifier #371 (Lead, 2026-12-14): the statement is Bound p A with d ^ p (bf346962 before, Bound A with d ^ 17).
        self.assertTrue(profile['challenge_sha256'].startswith('c32cad0f'))
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/other-contingency-tables/Statement.lean','80000','leanprover/lean4:v4.34.1','coefficient'))
        self.assertEqual(gate.statement_fixture(trust,profile['challenge_file']),'ContingencyTablesStatement.lean')
        self.assertNotIn('source_lean_options',profile)
        self.assertNotIn('runner',profile)
        self.assertEqual(gate.PROBLEMS['contingency-tables'],('other/contingency-tables',80000))
        self.assertNotIn('contingency-tables',gate.HIGHER)
        text=raw.decode()
        self.assertIn('def Bound (p : \u2115) (A : \u211a) : Prop :=',text)
        sub=dict(schema_version=1,problem='contingency-tables',bound='20400',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.startswith(raw))
        # A bare A keeps p = 17. The bytes and hash are the verifier's own (scripts/submissions.challenge_source at 9bd508b).
        self.assertTrue(generated.endswith('theorem Race.bound : BigOSpeedrun.ContingencyTables.Bound 17 ((20400 : \u211a) / 1) := by\n  sorry\n'.encode()))
        self.assertTrue(gate.sha(generated).startswith('95ed124b'))
        generated=gate.challenge_bytes(gate.normalize(dict(sub,bound='3/2*d^5')),raw)
        self.assertTrue(generated.endswith('theorem Race.bound : BigOSpeedrun.ContingencyTables.Bound 5 ((3 : \u211a) / 2) := by\n  sorry\n'.encode()))
        self.assertTrue(gate.sha(generated).startswith('ab3eb439'))
        # The text is the normal form (as the verifier's ct_bound): "A" or "A*d^p", p 0 to 17 without leading zeros, A
        # reduced and positive. The range ends at 80000 d^17 in (p, A) order, so a smaller p takes any A.
        for bound in ['20400','80000','1','40799/2','1/'+'9'*40,'80000*d^17','3/2*d^5','80001*d^16','1*d^0','9'*40+'*d^0']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        self.assertEqual([gate.ct_bound(b) for b in ['20400','3/2*d^5']],[(17,20400),(5,Fraction(3,2))])
        # 0 < A (Bound 0 is false for every p: not_bound_zero), at most 40 digits per integer, no unreduced fraction (the
        # verifier refuses it since #371), p at most 17, no other form.
        for bound in ['0','0/1','40800/2','80001','160001/2','1/1'+'0'*40,'80001*d^17','0*d^5','0/1*d^5','6/4*d^3','3*d^18',
                      '3*d^05','3*d^100','3*d^-1','3*d^','3*d^p','3 *d^5','3*d^5 ','3d^5','3*d^{5}','*d^5','3*d^5*d^5']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        # The reference gate compares (p, A) as the verifier's qualifies_for_run; a record without its exponent is an error.
        record=dict(schema_version=1,problem_id='other/contingency-tables',score='80000',degree='17',score_relation='attained',any_lean_verified_at_bound=True)
        runs=lambda bound,r=record:gate.qualifies_for_run(dict(sub,bound=bound),r)
        self.assertEqual([runs(b) for b in ['79999','80000','80000*d^17','99999*d^16']],[True,False,False,True])
        self.assertTrue(runs('80000',dict(record,any_lean_verified_at_bound=False)))
        self.assertFalse(runs('1*d^5',dict(record,degree='4',score='99999')))
        with self.assertRaises(gate.Rejected):runs('1',{k:v for k,v in record.items() if k!='degree'})
        # EcoDataLab's row is Claimed, so no Lean Verified claim gates yet: the gate is the end of the range.
        self.assertEqual((gate.range_end('contingency-tables'),gate.open_rank('contingency-tables')),(80000,1))

    def test_heilbronn_target_and_reviewed_statement(self):
        # Verifier #105: the saving eta, 0 < eta <= 5/6, and a higher saving is better (HIGHER, as in the verifier).
        # The receipts of the test runs on verifier e5890d5 give the generated challenges: 1/50893237 cc485a03
        # (control, run 41567042077), 1/50893238 c93fc030 (M1, run 41567693486) and 0 e6ed8e63 (the maintainer smoke,
        # run 41571110767; the form refuses 0). Reviewed test vectors only: those runs are test_only.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        profile=trust['profiles']['heilbronn-triangle']
        raw=(FIXTURES/gate.statement_fixture(trust,profile['challenge_file'])).read_bytes()
        self.assertEqual(gate.sha(raw),profile['challenge_sha256'])
        self.assertEqual((profile['challenge_file'],profile['maximum'],profile['lean_toolchain'],profile['bound_kind']),
                         ('challenges/heilbronn-triangle/VerifierStatement.lean','5/6','leanprover/lean4:v4.34.1','saving'))
        self.assertNotIn('runner',profile)
        self.assertEqual(gate.PROBLEMS['heilbronn-triangle'],('other/heilbronn-triangle',Fraction(5,6)))
        self.assertEqual(Fraction(gate.PROBLEMS['heilbronn-triangle'][1]),Fraction(profile['maximum']))
        sub=dict(schema_version=1,problem='heilbronn-triangle',bound='1/50893237',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        generated=gate.challenge_bytes(gate.normalize(sub),raw)
        self.assertTrue(generated.endswith(b'theorem Race.bound : BigOSpeedrun.HeilbronnTriangle.Bound ((1 : \xe2\x84\x9a) / 50893237) := by\n  sorry\n'))
        self.assertEqual(gate.sha(generated),'cc485a03f569e325754c5137d4aa96b6ec0e19d78e453c1d5ac56318a74ddf8a')
        self.assertEqual(gate.sha(gate.challenge_bytes(gate.normalize(dict(sub,bound='1/50893238')),raw)),
                         'c93fc030847a89b14476ad86c865d89d8365ce2d9a0b46be72ec0deeac6e1cbc')
        self.assertEqual(gate.sha(gate.challenge_bytes(dict(problem='heilbronn-triangle',bound='0'),raw)),
                         'e6ed8e63ebdb6b6605140015220786df2ff428a049b9d61a335248356f0520ee')
        for bound in ['1/50893237','2/100866719','1/2','5/6']:
            with self.subTest(bound=bound):self.assertEqual(gate.normalize(dict(sub,bound=bound))['bound'],bound)
        # Up to 300 digits per integer on Heilbronn (the comparator exponent 1/(100000 K) has 237), 40 elsewhere.
        from math import comb
        q=100000*(comb(comb(163,41),3)**2+1);self.assertEqual(len(str(q)),237)
        self.assertEqual(gate.normalize(dict(sub,bound=f'1/{q}'))['bound'],f'1/{q}')
        self.assertTrue(gate.challenge_bytes(gate.normalize(dict(sub,bound=f'1/{q}')),raw).endswith(f'Bound ((1 : ℚ) / {q}) := by\n  sorry\n'.encode()))
        self.assertEqual(gate.normalize(dict(sub,bound='1/'+'9'*300))['bound'],'1/'+'9'*300)
        with self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound='1/1'+'0'*300))
        other=dict(sub,problem='catalan')
        self.assertEqual(gate.normalize(dict(other,bound='1/'+'9'*40))['bound'],'1/'+'9'*40)
        with self.assertRaises(gate.Rejected):gate.normalize(dict(other,bound='1/1'+'0'*40))
        # 0 is the classical bound (a form error; only the maintainer smoke runs it), and 1 is above the range.
        for bound in ['0','1','6/7']:
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(dict(sub,bound=bound))
        # A higher saving is better: the weakest bound of the range is 0, an open endpoint sorts below, max wins.
        self.assertEqual((gate.range_end('heilbronn-triangle'),gate.open_rank('heilbronn-triangle')),(0,-1))
        self.assertEqual((gate.range_end('snaky'),gate.open_rank('snaky')),(100,1))
        gate_row=dict(schema_version=1,problem_id='other/heilbronn-triangle',score='1/50893237',score_relation='attained',any_lean_verified_at_bound=True)
        self.assertTrue(gate.qualifies_for_run(dict(sub,bound='1/50893236'),gate_row))
        self.assertFalse(gate.qualifies_for_run(dict(sub,bound='1/50893237'),gate_row))
        self.assertFalse(gate.qualifies_for_run(dict(sub,bound='1/50893238'),gate_row))

    def test_each_board_range_is_its_profile_range(self):
        # The site lists every bound the verifier can run (Nil ruling 2026-11-02): the import range and the board's
        # score range end at the profile maximum.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        for key,slug in {'dft':'exact-dft','3sum':'3sum','apsp':'apsp','subset-sum':'subset-sum'}.items():
            with self.subTest(board=slug):
                score=json.loads((FIXTURES.parent/(slug+'.json')).read_text())['score']
                self.assertEqual(Fraction(gate.PROBLEMS[key][1]),Fraction(trust['profiles'][key]['maximum']))
                self.assertEqual(Fraction(score['maximum']),Fraction(trust['profiles'][key]['maximum']))
                self.assertEqual(score['minimum'],'0')

    def test_each_profile_reads_its_own_reviewed_statement(self):
        # Catalan and Subset Sum both name their statement Statement.lean: statement_fixtures keeps the copies apart.
        trust=json.loads((FIXTURES.parent/'direct-trust.json').read_text())
        names={key:gate.statement_fixture(trust,p['challenge_file']) for key,p in trust['profiles'].items()}
        self.assertEqual((names['catalan'],names['subset-sum'],names['snaky'],names['heilbronn-triangle']),
                         ('Statement.lean','SubsetSumStatement.lean','SnakyVerifierStatement.lean','HeilbronnVerifierStatement.lean'))
        for key,profile in trust['profiles'].items():
            with self.subTest(profile=key):
                self.assertEqual(gate.sha((FIXTURES/names[key]).read_bytes()),profile['challenge_sha256'])

    def test_early_issue_binds_publisher_stage_and_pending_reason(self):
        self.trust[self.revision]['publisher_workflow_id']=43
        publisher=dict(self.run,id=456,workflow_id=43,path='.github/workflows/pr-publish.yml',event='workflow_run',html_url='https://github.com/bigospeedrun/verifier/actions/runs/456')
        self.env.update(verification_stage='lean',publisher_commit=self.revision,publisher_run_id='456',publisher_run_attempt='2')
        receipt=self.env['receipt'];receipt['verification_stage']='lean'
        receipt['kernels']['nanoda']=dict(status='pending',reason='advisory_queued')
        for target in receipt['theorems'].values():target['nanoda_kernel']='pending'
        run=dict(self.run,status='in_progress',conclusion=None)
        self.assertEqual(self.check(run=run,publisher=publisher)['decision'],'lean-verified')
        with self.assertRaises(gate.Rejected):self.check(run=run)
        with self.assertRaises(gate.Rejected):self.check(run=run,publisher=dict(publisher,head_sha='b'*40))
        receipt['kernels']['nanoda']['reason']='unknown'
        self.assertEqual(self.check(run=run,publisher=publisher)['decision'],'pending')

    def jobs(self, own=('completed','success'), other=('in_progress',None), split=False, top_report=False, chain=False):
        """The jobs of run 123 attempt 2, as in run 41393097953 (#94 finished, #99 still running): issue 7 and issue 8.
        top_report: report is a job of submissions.yml, not of the reusable check workflow (verifier#190).
        chain: issue 7 runs a check chain (verifier task b1457f08): two build legs and one check leg ran, the rest skipped,
        and chain_final has the state own."""
        def job(number,name,status,conclusion):
            entry=f'({number}, submitter, issue{", true" if (split or chain) and number==7 else ""})'
            entry=f'report {entry}' if top_report and name=='report' else f'check {entry} / {name}'
            return dict(id=len(name)+number,name=entry,status=status,conclusion=conclusion,run_id=123,run_attempt=2,head_sha=self.revision)
        jobs=[dict(id=1,name='select',status='completed',conclusion='success',run_id=123,run_attempt=2,head_sha=self.revision)]
        for number,(status,conclusion) in [(7,own),(8,other)]:
            if chain and number==7:
                ran={'chain_build1','chain_build2','chain_export','chain_check1'}
                jobs+=[job(7,name,'completed','skipped') for name in ['build','verify','pr_verify']]
                jobs+=[job(7,name,'completed','success' if name in ran else 'skipped') for name in
                       ['chain_build1','chain_build2','chain_build3','chain_build4','chain_export','chain_check1','chain_check2','chain_check3','chain_check4',
                        'chain_check5','chain_check6']]
                jobs.append(job(7,'chain_final',status,conclusion))
                if status=='completed':jobs.append(job(7,'report','completed',conclusion))
                continue
            jobs+=[job(number,'build','completed','success' if split and number==7 else 'skipped'),job(number,'pr_verify','completed','skipped'),
                   job(number,'verify',status,conclusion)]
            # Every real run lists the chain jobs of each matrix entry, skipped when the issue is no chain (run 49357724016).
            jobs+=[job(number,name,'completed','skipped') for name in
                   ['chain_build1','chain_build2','chain_build3','chain_build4','chain_export','chain_check1','chain_check2','chain_check3',
                    'chain_check4','chain_check5','chain_check6','chain_final']]
            if status=='completed':jobs.append(job(number,'report','completed',conclusion))
        return jobs

    def test_a_final_result_is_admitted_when_its_own_jobs_finished(self):
        # Lead, 2026-11-02: run 41393097953 checked #94 and #99; #94 was finished, #99 runs for up to 350 min.
        running=dict(self.run,status='in_progress',conclusion=None)
        # (a) Another issue's job still runs: admitted.
        self.assertEqual(self.check(run=running,jobs=self.jobs())['decision'],'lean-verified')
        self.assertEqual(self.check(run=running,jobs=self.jobs(split=True))['decision'],'lean-verified')
        self.assertEqual(self.check(run=running,jobs=self.jobs(other=('completed','failure')))['decision'],'lean-verified')
        # verifier#190: the report job of submissions.yml counts as the report of its issue.
        for split in [False,True]:
            self.assertEqual(self.check(run=running,jobs=self.jobs(split=split,top_report=True))['decision'],'lean-verified')
        failed=[dict(j,conclusion='failure') if j['name']=='report (7, submitter, issue)' else j for j in self.jobs(top_report=True)]
        with self.assertRaises(gate.Rejected):self.check(run=running,jobs=failed)
        both=self.jobs()+[j for j in self.jobs(top_report=True) if j['name']=='report (7, submitter, issue)']
        with self.assertRaises(gate.Rejected):self.check(run=running,jobs=both)
        # Without the jobs, an unfinished run stays unadmitted, as before.
        with self.assertRaises(gate.Rejected):self.check(run=running)
        # Run 49357724016 (Reviewer, 2026-12-14): the real job list of a passed split issue, with the new build jobs and every
        # chain job skipped, is admitted while another issue's job still runs (the skipped chain jobs made it a chain before).
        real=[dict(id=100+i,name='check (7, submitter, issue, true) / '+name,status='completed',conclusion=c,run_id=123,run_attempt=2,head_sha=self.revision)
              for i,(name,c) in enumerate([('build','success'),('chain_build1','skipped'),('pr_verify','skipped'),('chain_build2','skipped'),
                                           ('chain_build3','skipped'),('chain_build4','skipped'),('chain_export','skipped'),('chain_check1','skipped'),
                                           ('chain_check2','skipped'),('chain_check3','skipped'),('chain_check6','skipped'),('chain_check4','skipped'),
                                           ('chain_check5','skipped'),('chain_final','skipped'),('build2','success'),('build3','success'),
                                           ('verify','success'),('build4','skipped')])]
        real.append(dict(id=200,name='report (7, submitter, issue, true)',status='completed',conclusion='success',run_id=123,run_attempt=2,head_sha=self.revision))
        other=[j for j in self.jobs() if j['name'].startswith('check (8') and j['name'].endswith('/ verify')]
        self.assertEqual(self.check(run=running,jobs=[self.jobs()[0],*real,*other])['decision'],'lean-verified')
        # A check chain: chain_final and report succeeded, each other leg succeeded or was skipped (verify is skipped).
        for top_report in [False,True]:
            self.assertEqual(self.check(run=running,jobs=self.jobs(chain=True,top_report=top_report))['decision'],'lean-verified')
        for own in [('in_progress',None),('completed','failure'),('completed','skipped'),('completed','cancelled')]:
            with self.subTest(chain_final=own),self.assertRaises(gate.Rejected):self.check(run=running,jobs=self.jobs(chain=True,own=own))
        for name in ['chain_build2','chain_export','chain_check1','chain_check4','chain_check5','chain_check6']:
            jobs=[dict(j,conclusion='failure') if j['name']=='check (7, submitter, issue, true) / '+name else j for j in self.jobs(chain=True)]
            with self.subTest(failed=name),self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        # Verifier 2049039: check5 and check6 are jobs of the issue (a running check5 rejects too); a check7 is no job name.
        self.assertTrue(gate.CHECK_JOB.fullmatch('check (7, submitter, issue, true) / chain_check6'))
        self.assertIsNone(gate.CHECK_JOB.fullmatch('check (7, submitter, issue, true) / chain_check7'))
        jobs=[dict(j,status='in_progress',conclusion=None) if j['name']=='check (7, submitter, issue, true) / chain_check5' else j for j in self.jobs(chain=True)]
        with self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        for name in ['chain_final','report']:
            jobs=[j for j in self.jobs(chain=True) if j['name']!='check (7, submitter, issue, true) / '+name]
            with self.subTest(missing=name),self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        # (b) Its own job still runs, or (c) failed or was cancelled: rejected (read again when the run completes).
        for own in [('in_progress',None),('queued',None),('completed','failure'),('completed','cancelled'),('completed','skipped'),('completed','timed_out')]:
            with self.subTest(own=own),self.assertRaises(gate.Rejected):
                self.check(run=running,jobs=self.jobs(own=own))
        for name in ['build','pr_verify']:
            jobs=[dict(j,conclusion='failure') if j['name'].startswith('check (7') and j['name'].endswith('/ '+name) else j for j in self.jobs()]
            with self.subTest(failed=name),self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        # No job of its own (the jobs of another run, attempt or revision), or a duplicate job: rejected.
        for change in [{'run_id':124},{'run_attempt':1},{'head_sha':'b'*40}]:
            jobs=[dict(j,**change) if j['name'].startswith('check (7') else j for j in self.jobs()]
            with self.subTest(change=change),self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        for jobs in [[j for j in self.jobs() if not j['name'].startswith('check (7')],[],self.jobs()+[j for j in self.jobs() if j['name']=='check (7, submitter, issue) / report']]:
            with self.subTest(jobs=len(jobs)),self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        # A pull request with the same number is not this issue.
        jobs=[dict(j,name=j['name'].replace(', issue)',', pull_request)')) if j['name'].startswith('check (7') else j for j in self.jobs()]
        with self.assertRaises(gate.Rejected):self.check(run=running,jobs=jobs)
        # (d) Every run trust check still applies: an untrusted workflow, repository, revision, branch or event rejects.
        for change in [{'path':'untrusted.yml'},{'workflow_id':43},{'head_repository':{'full_name':'attacker/verifier'}},
                       {'head_branch':'other'},{'event':'pull_request_target'},{'referenced_workflows':[]},{'status':'queued'}]:
            with self.subTest(change=change),self.assertRaises(gate.Rejected):
                self.check(run={**running,**change},jobs=self.jobs())
        jobs=[dict(j,head_sha='b'*40) for j in self.jobs()]
        with self.assertRaises(gate.Rejected):self.check(run={**running,'head_sha':'b'*40},jobs=jobs)
        # The receipt and issue bindings still apply.
        with self.assertRaises(gate.Rejected):self.check(run=running,jobs=self.jobs(),raw_receipt_tamper=True)
        with self.assertRaises(gate.Rejected):self.check(run=running,jobs=self.jobs(),issue=dict(self.issue,body=self.issue['body'].replace('47171','47172')))

    def test_a_check_that_ran_out_of_time_is_a_timeout_not_a_rejection(self):
        # Lead, 2026-11-02 (verifier #99, run 41393097953): the receipt has status 'timeout', the Lean kernel incomplete
        # with reason 'timeout', the audit not started and nanoda stopped at the total deadline.
        def stopped(**change):
            env=copy.deepcopy(self.env);receipt=env['receipt']
            receipt.update(status='timeout',kernels={'lean':{'status':'incomplete','reason':'timeout','systemd_result':'timeout'},
                                                     'nanoda':{'status':'incomplete','reason':'total_deadline'}},axiom_audit={'status':'not_started'})
            for t in receipt['theorems'].values():t.update(lean_kernel='incomplete',nanoda_kernel='incomplete',reported_axioms=None)
            receipt.update(change);env['status']='not_verified'
            return env
        verdict=self.check(env=stopped())
        self.assertEqual((verdict['decision'],verdict['reason']),('timeout',gate.TIMEOUT_REASON))
        # Either signal alone: the total deadline, or the Lean kernel's own time limit.
        self.assertEqual(self.check(env=stopped(status='not_verified'))['decision'],'timeout')
        only_deadline=stopped();only_deadline['receipt']['kernels']['lean']={'status':'not_completed_or_rejected','reason':'lean_compile_error'}
        self.assertTrue(gate.timed_out(only_deadline['receipt']))
        # A real failure is no timeout: Lean rejected the proof, or it failed to compile, or nanoda rejected it.
        for kernels in [{'lean':{'status':'rejected','reason':'lean_kernel_rejection'}},{'lean':{'status':'not_completed_or_rejected','reason':'lean_compile_error'}},
                        {'lean':{'status':'incomplete','reason':'timeout'},'nanoda':{'status':'rejected'}}]:
            env=stopped(status='not_verified',kernels=kernels)
            with self.subTest(kernels=kernels):
                self.assertFalse(gate.timed_out(env['receipt']))
                with self.assertRaises(gate.Rejected):self.check(env=env)
        # A timeout after Lean passed is decided by the usual rules, never as a timeout.
        self.assertFalse(gate.timed_out(dict(self.env['receipt'],status='timeout')))
        # Every binding still applies: the request, the exact statement, the completion time.
        for change in [{'generated_challenge_sha256':'0'*64},{'checked_at':'2020-01-01T00:00:00Z'},{'theorem_names':['Other']}]:
            with self.subTest(change=change),self.assertRaises(gate.Rejected):self.check(env=stopped(**change))
        # Only the final issue route: maintainer and PR receipts keep the strict policy.
        with self.assertRaises(gate.Rejected):gate.validate_kernel_receipt(stopped()['receipt'],self.env['receipt']['theorem_names'])

    def chain_profile(self):
        """The dft profile reviewed as a check chain (runner github-chain), in the trust and in the receipt."""
        self.trust[self.revision]['profiles']['dft']['runner']='github-chain'
        self.env['receipt']['profile']['runner']='github-chain'

    def test_a_pinned_source_is_held_to_its_pinned_profile(self):
        # Task 752c443d (verifier #444, Lead 2026-12-27): one reviewed source of the issue route runs on a check chain with
        # another tools file. Its receipt matches only with the same pin in the trust file; nothing else changes.
        repo,commit='https://github.com/chafreaky/wht-power-saving-lean','837dc3130adc79f7b7ab4ddd56c15576bbd766b0'
        execution={'runner':'github-chain','tools_file':'profiles/tools-chain-v4.33.1.json','lake_workers_start':1,
                   'chain':{'max_build_jobs':4,'max_check_jobs':6,'max_hours':30,'segment_parts':0},'source_subdir':'submissions/apsp/me-x'}
        pin={'problem':'apsp','repo_url':repo,'commit':commit,'execution':execution}
        trust=self.trust[self.revision]
        self.configure('apsp','11/4')
        board=copy.deepcopy(trust['profiles']['apsp'])
        normal=copy.deepcopy(self.env)
        self.assertEqual(self.check(env=normal)['decision'],'lean-verified')
        chain=copy.deepcopy(self.env)
        chain['receipt']['profile'].update(copy.deepcopy(execution))
        chain['receipt']['kernels']['nanoda']={'status':'incomplete','reason':'not_run_chain'}
        for t in chain['receipt']['theorems'].values():t['nanoda_kernel']='incomplete'
        with self.assertRaisesRegex(gate.Rejected,'Trusted profile mismatch'):self.check(env=chain)  # no pin: refused
        trust['pinned_profiles']=[pin]
        self.assertEqual(self.check(env=chain)['decision'],'lean-verified')
        self.assertEqual(trust['profiles']['apsp'],board)
        with self.assertRaisesRegex(gate.Rejected,'Trusted profile mismatch'):self.check(env=normal)  # the pinned source runs only on the chain
        for change in [{'tools_file':'profiles/anthropic-tools.json'},{'source_subdir':'submissions/apsp/other'},{'lean_toolchain':'leanprover/lean4:v4.34.1'},
                       {'challenge_sha256':'0'*64},{'runner':'github-split'}]:
            env=copy.deepcopy(chain);env['receipt']['profile'].update(change)
            with self.subTest(receipt=change),self.assertRaises(gate.Rejected):self.check(env=env)
        # Another source, or another problem, is not the pinned one: its board's profile applies.
        for change in [{'commit':'b'*40},{'repo_url':repo+'-2'},{'problem':'3sum'}]:
            trust['pinned_profiles']=[dict(pin,**change)]
            with self.subTest(pin=change):
                self.assertEqual(self.check(env=normal)['decision'],'lean-verified')
                with self.assertRaises(gate.Rejected):self.check(env=chain)
        # A pin cannot change the statement, and it never applies to a pull request or an entrypoint.
        for bad in [dict(execution,challenge_sha256='0'*64),dict(execution,runner='github'),{'runner':'github-chain'},None,
                    dict(execution,source_subdir='submissions/3sum/x')]:
            trust['pinned_profiles']=[dict(pin,execution=bad)]
            with self.subTest(execution=bad),self.assertRaisesRegex(gate.Rejected,'Invalid pinned profile'):self.check(env=chain)
        trust['pinned_profiles']=[pin,pin]
        with self.assertRaisesRegex(gate.Rejected,'Two pinned'):self.check(env=chain)
        trust['pinned_profiles']=[pin]
        sub=dict(self.env['submission'],source_subdir='submissions/apsp/me-x')
        self.assertEqual(gate.reviewed_profile(trust,sub),board)

    def test_a_chain_stop_is_no_verdict_only_in_a_chain(self):
        # Lead, 2026-11-14 (verifier task b1457f08): a chain that stops before a verdict is no verdict. The two caps are a
        # timeout; a verifier problem (Reviewer, 2026-11-14: coverage, no segment record or receipt, no export record) is
        # the decision 'chain', whose text does not mention time.
        def stopped(reason,audit={'status':'passed','reported_axioms':{n:sorted(gate.AXIOMS) for n in self.env['theorem_names']}}):
            env=copy.deepcopy(self.env);receipt=env['receipt']
            receipt.update(status='not_verified',kernels={'lean':{'status':'incomplete','reason':reason},
                                                          'nanoda':{'status':'incomplete','reason':'not_run_chain'}},axiom_audit=copy.deepcopy(audit))
            for t in receipt['theorems'].values():t.update(lean_kernel='incomplete',nanoda_kernel='incomplete')
            env['status']='not_verified'
            return env
        expected={**{r:('timeout',gate.TIMEOUT_REASON) for r in gate.CHAIN_CAP_REASONS},**{r:('chain',gate.CHAIN_REASON) for r in gate.CHAIN_FAULT_REASONS}}
        self.assertEqual(set(expected),{'build_chain_cap','check_chain_cap','chain_coverage','no_segment_record','no_segment_receipt','export_not_run'})
        # Not a chain receipt: the reviewed profile has no chain runner, so a chain reason is a pending result, as before.
        for reason in expected:
            with self.subTest(chain=False,reason=reason):
                self.assertFalse(gate.timed_out(stopped(reason)['receipt']) or gate.chain_stopped(stopped(reason)['receipt']))
                self.assertEqual(self.check(env=stopped(reason))['decision'],'pending')
        self.chain_profile()
        for reason,outcome in expected.items():
            for audit in [{'status':'not_started'},None]:
                env=stopped(reason) if audit is None else stopped(reason,audit)
                with self.subTest(reason=reason,audit=audit):
                    verdict=self.check(env=env)
                    self.assertEqual((verdict['decision'],verdict['reason']),outcome)
        # A failed audit, a forbidden axiom, a kernel rejection, or a segment stopped by memory or disk is neither.
        for reason in expected:
            rejected=stopped(reason);rejected['receipt']['theorems'][self.env['theorem_names'][0]]['lean_kernel']='rejected'
            for env in [stopped(reason,{'status':'not_completed_or_rejected'}),
                        stopped(reason,{'status':'passed','reported_axioms':{n:['sorryAx'] for n in self.env['theorem_names']}}),rejected]:
                with self.subTest(reason=reason,audit=env['receipt']['axiom_audit']):
                    self.assertFalse(gate.timed_out(env['receipt']) or gate.chain_stopped(env['receipt']))
        for reason in ['out_of_memory','disk_limit','unknown']:
            with self.subTest(reason=reason):
                self.assertFalse(gate.timed_out(stopped(reason)['receipt']) or gate.chain_stopped(stopped(reason)['receipt']))
                self.assertEqual(self.check(env=stopped(reason))['decision'],'pending')

    def test_a_chain_audit_that_stopped_for_time_is_a_timeout(self):
        # Lead, 2026-11-14: in a chain the audit runs in the export job, before any kernel check. When it stops for time
        # (systemd timeout, or the total deadline before it started), the chain ends with the Lean kernel not_started.
        def stopped(audit,export={'status':'passed'}):
            env=copy.deepcopy(self.env);receipt=env['receipt']
            receipt.update(status='not_verified',kernels={'lean':{'status':'not_started'},'nanoda':{'status':'incomplete','reason':'not_run_chain'}},
                           axiom_audit=audit)
            if export is not None:receipt['chain_export']=export
            for t in receipt['theorems'].values():t.update(lean_kernel='not_started',nanoda_kernel='incomplete',reported_axioms=None)
            env['status']='not_verified'
            return env
        timeout={'status':'not_completed_or_rejected','systemd_result':'timeout','guard_stop':False,'reported_axioms':{}}
        self.assertFalse(gate.timed_out(stopped(timeout)['receipt']))  # Not a chain receipt.
        self.chain_profile()
        for audit in [timeout,{'status':'not_started'}]:
            with self.subTest(audit=audit):
                verdict=self.check(env=stopped(audit))
                self.assertEqual((verdict['decision'],verdict['reason']),('timeout',gate.TIMEOUT_REASON))
        # A failed audit, a guard stop, a forbidden axiom, a passed audit (no_segment_record) or no passed export is no timeout.
        for env in [stopped(dict(timeout,systemd_result='exit-code')),stopped(dict(timeout,guard_stop=True)),
                    stopped(dict(timeout,reported_axioms={n:['sorryAx'] for n in self.env['theorem_names']})),
                    stopped({'status':'passed','reported_axioms':{n:sorted(gate.AXIOMS) for n in self.env['theorem_names']}}),
                    stopped(timeout,export=None),stopped(timeout,export={'status':'rejected'})]:
            with self.subTest(audit=env['receipt']['axiom_audit'],export=env['receipt'].get('chain_export')):
                self.assertFalse(gate.timed_out(env['receipt']))

    def test_nanoda_not_run_chain_is_admitted_only_in_a_chain(self):
        self.env['receipt']['kernels']['nanoda']={'status':'incomplete','reason':'not_run_chain'}
        for theorem in self.env['receipt']['theorems'].values():theorem['nanoda_kernel']='incomplete'
        self.assertEqual(self.check()['decision'],'pending')
        self.chain_profile()
        verdict=self.check()
        self.assertEqual((verdict['decision'],verdict['reason']),('lean-verified','Lean and permitted-axiom audit passed; nanoda incomplete: not_run_chain'))
        # A chain receipt matches only a reviewed chain profile, and the reverse.
        env=copy.deepcopy(self.env);env['receipt']['profile']['runner']='github-split'
        with self.assertRaises(gate.Rejected):self.check(env=env)
        self.trust[self.revision]['profiles']['dft'].pop('runner')
        with self.assertRaises(gate.Rejected):self.check()
        self.assertFalse(gate.same_profile({'a':1,'runner':'github-chain'},{'a':1}))
        self.assertFalse(gate.same_profile({'a':1},{'a':1,'runner':'github-chain'}))
        self.assertTrue(gate.same_profile({'a':1,'runner':'github-chain'},{'a':1,'runner':'github-chain'}))

    def test_nanoda_not_run_profile_is_admitted_only_when_both_profiles_turn_nanoda_off(self):
        # Verifier task 8a7e3fa9 (Lead, 2026-12-13): critical-line zeros has 'nanoda': false, so the verifier runs no nanoda
        # pass and writes nanoda incomplete (not_run_profile). The row says so plainly: "nanoda not run (profile)".
        self.env['receipt']['kernels']['nanoda']={'status':'incomplete','reason':'not_run_profile'}
        for theorem in self.env['receipt']['theorems'].values():theorem['nanoda_kernel']='incomplete'
        self.assertEqual(self.check()['decision'],'pending')
        # Only the receipt says nanoda false: not admitted (the reviewed profile must say it too).
        env=copy.deepcopy(self.env);env['receipt']['profile']['nanoda']=False
        self.assertEqual(self.check(env=env)['decision'],'pending')
        # Only the reviewed profile says it: not admitted either.
        self.trust[self.revision]['profiles']['dft']['nanoda']=False
        self.assertEqual(self.check()['decision'],'pending')
        verdict=self.check(env=env)
        self.assertEqual((verdict['decision'],verdict['reason']),('lean-verified','Lean and permitted-axiom audit passed; nanoda not run (profile)'))
        # The key is an execution key: a receipt from before it (nanoda ran and passed) still matches the reviewed profile.
        env2=copy.deepcopy(self.env);env2['receipt']['kernels']['nanoda']={'status':'passed'}
        for theorem in env2['receipt']['theorems'].values():theorem['nanoda_kernel']='passed'
        self.assertEqual(self.check(env=env2)['decision'],'lean-verified')
        # Its only value is false.
        for value in [True,'false',0,None]:
            env3=copy.deepcopy(env);env3['receipt']['profile']['nanoda']=value
            with self.subTest(value=value),self.assertRaises(gate.Rejected):self.check(env=env3)
        self.assertIn('nanoda',gate.EXECUTION_KEYS)

    def test_an_axiom_audit_that_ran_out_of_time_after_lean_passed_is_a_timeout(self):
        # Lead, 2026-11-02: our time limit, not a verdict. The verifier records the audit's systemd result, no reason.
        def stopped(audit,**change):
            env=copy.deepcopy(self.env);receipt=env['receipt']
            receipt['axiom_audit']=audit;receipt['kernels']['nanoda']={'status':'not_started'}
            for t in receipt['theorems'].values():t.update(nanoda_kernel='not_started',reported_axioms=None)
            receipt.update({'status':'not_verified',**change});env['status']='not_verified'
            return env
        killed={'status':'not_completed_or_rejected','systemd_result':'timeout','guard_stop':None,'reported_axioms':{}}
        self.assertEqual(self.check(env=stopped(killed))['decision'],'timeout')
        # The total deadline came before the audit started.
        self.assertEqual(self.check(env=stopped({'status':'not_started'},status='timeout'))['decision'],'timeout')
        names=self.env['receipt']['theorem_names']
        for audit in [dict(killed,reported_axioms={names[0]:['sorryAx']}),  # it found a forbidden axiom before the limit
                      dict(killed,systemd_result='oom-kill'),dict(killed,guard_stop='disk space below 1 GiB'),
                      dict(killed,systemd_result='success'),dict(killed,status='invalid_output'),{'status':'not_started'}]:
            env=stopped(audit)
            with self.subTest(audit=audit):
                self.assertFalse(gate.timed_out(env['receipt']))
                with self.assertRaises(gate.Rejected):self.check(env=env)
        # Only the final issue route.
        with self.assertRaises(gate.Rejected):gate.validate_kernel_receipt(stopped(killed)['receipt'],names)

    def test_a_setup_that_failed_before_any_check_is_not_a_rejection(self):
        # Lead, 2026-11-02 (verifier #99 rerun 41494392206): the unit tests failed before prepare. The raw receipt has no
        # provenance; the report adds the run's own (setdefault), and the envelope has no generated challenge hash.
        names=self.env['receipt']['theorem_names']
        def failed(raw,**challenge):
            env=copy.deepcopy(self.env);env.update(status='not_verified',checked_at=raw['checked_at'])
            env['receipt']=dict(raw,run_url=self.run['html_url'],verifier_commit=self.revision)
            env['challenge']=dict(env['challenge'],**{'generated_sha256':raw.get('generated_challenge_sha256'),**challenge})
            return env
        bare={'schema_version':1,'status':'setup_failed','steps':[],'kernels':{'nanoda':{'status':'pending','reason':'advisory_queued'}},'theorems':{},
              'artifact_sha256':{},'finished_unix':1791638746,'checked_at':self.env['receipt']['checked_at'],'total_wall_seconds':0.0,'verification_stage':'final'}
        verdict=self.check(env=failed(bare),raw_receipt=bare)
        self.assertEqual((verdict['decision'],verdict['reason']),('setup',gate.SETUP_REASON))
        # prepare started (its provenance) and stopped at any step: each binding it wrote must match.
        started=dict(bare,run_url=self.run['html_url'],verifier_commit=self.revision,error='clone failed',
                     kernels={'lean':{'status':'not_started'},'nanoda':{'status':'pending'}},axiom_audit={'status':'not_started'})
        source=self.env['receipt']
        cloned=dict(started,request=source['request'],profile=source['profile'],theorem_names=names,theorems={n:{} for n in names})
        staged=dict(cloned,generated_challenge_sha256=source['generated_challenge_sha256'])
        for raw in [started,cloned,staged]:
            with self.subTest(raw=sorted(raw)):self.assertEqual(self.check(env=failed(raw),raw_receipt=raw)['decision'],'setup')
        # Not our failure: a setup error that is the submission's own fault (#89), or a check that started.
        for raw in [dict(bare,error='solution module is missing'),dict(bare,error='the theorem writes the bound in another form than the submission'),
                    dict(staged,kernels={'lean':{'status':'rejected'}}),
                    dict(staged,kernels={'lean':{'status':'not_completed_or_rejected','reason':'lean_compile_error'}}),
                    dict(staged,axiom_audit={'status':'not_completed_or_rejected','systemd_result':'timeout'}),
                    dict(staged,kernels={'lean':{'status':'not_started'},'nanoda':{'status':'rejected'}})]:
            with self.subTest(raw=raw.get('error') or raw.get('kernels') or raw.get('axiom_audit')):
                self.assertFalse(gate.setup_failed(raw))
                with self.assertRaises(gate.Rejected):self.check(env=failed(raw),raw_receipt=raw)
        # Every binding: the run's own provenance only, no other added key, the request, the statement, the targets.
        other_run=failed(bare);other_run['receipt']['run_url']='https://github.com/bigospeedrun/verifier/actions/runs/1'
        added=failed(bare);added['receipt']['profile']=source['profile']
        wrong_request=dict(cloned,request=dict(source['request'],commit='0'*40))
        wrong_statement=dict(staged,generated_challenge_sha256='0'*64)
        for env,raw in [(other_run,bare),(added,bare),(failed(bare,generated_sha256='0'*64),bare),(failed(staged,generated_sha256=None),staged),
                        (failed(wrong_request),wrong_request),(failed(wrong_statement,generated_sha256=source['generated_challenge_sha256']),wrong_statement),
                        (failed(dict(cloned,theorems={})),dict(cloned,theorems={})),(failed(dict(bare,theorems={'x':{}})),dict(bare,theorems={'x':{}}))]:
            with self.subTest(env=env['receipt']),self.assertRaises(gate.Rejected):self.check(env=env,raw_receipt=raw)
        # Only a setup failure gets the run's provenance: a passed receipt without it is rejected.
        passed=copy.deepcopy(source);del passed['run_url'];del passed['verifier_commit']
        with self.assertRaises(gate.Rejected):self.check(raw_receipt=passed)
        # Only the final issue route: maintainer and PR receipts keep the strict policy.
        with self.assertRaises(gate.Rejected):gate.validate_kernel_receipt(failed(bare)['receipt'],names)

    def test_evidence_log_hashes(self):
        content = b'Synthetic test log, not proof evidence.'
        receipt = self.env['receipt']
        receipt['kernels']['lean']['log'] = 'lean.log'
        receipt['artifact_sha256'] = {'lean.log': gate.sha(content)}
        self.assertEqual(self.check(log_files={'lean.log': content})['decision'], 'lean-verified')
        for files in [{}, {'lean.log': b'changed'}]:
            with self.assertRaises(gate.Rejected):
                self.check(log_files=files)
        receipt['artifact_sha256'] = {}
        with self.assertRaises(gate.Rejected):
            self.check(log_files={'lean.log': content})

    def test_all_problems_exact_score_and_repeatability(self):
        for problem,bound in [('dft','1/1000'),('3sum','1999/1000'),('apsp','2999/1000')]:
            self.configure(problem,bound)
            result=self.check()
            self.assertEqual(result['decision'],'lean-verified')
            self.assertEqual(result['score'],bound)
            self.assertEqual(result,self.check())
            self.assertEqual(result['receipt_url'],self.run['html_url'])
            self.assertEqual(result['issue_submitter'],'submitter')
            self.assertEqual(result['authors'],[])

    def test_legacy_replay_is_never_importable(self):
        fixture=json.loads((FIXTURES/'dft-837dc31.json').read_text())
        self.assertTrue(fixture['test_only'])
        self.assertEqual(gate.normalize(fixture['submission'])['bound'],'47171/62500000')
        self.env['test_only']=True
        self.env['receipt']=json.loads((FIXTURES/'historical-dft-receipt.json').read_text())
        with self.assertRaises(gate.Rejected):self.check()

    def test_every_named_theorem_is_required(self):
        name=self.env['receipt']['theorem_names'][0]
        del self.env['receipt']['theorems'][name]
        with self.assertRaises(gate.Rejected):self.check()

    def test_nanoda_policy(self):
        for state,reason,expected in [('passed',None,'lean-verified'),('incomplete','out_of_memory','lean-verified'),
                ('incomplete','timeout','lean-verified'),('rejected',None,'blocked'),('not_completed_or_rejected',None,'pending')]:
            with self.subTest(state=state,reason=reason):
                self.env['receipt']['kernels']['nanoda']={'status':state,'reason':reason}
                for theorem in self.env['receipt']['theorems'].values():theorem['nanoda_kernel']=state
                self.env['receipt']['status']='not_verified' if state!='passed' else 'passed'
                self.assertEqual(self.check()['decision'],expected)

    def test_lean_and_audit_required(self):
        for field in ['lean','audit']:
            env=copy.deepcopy(self.env)
            if field=='lean':env['receipt']['kernels']['lean']['status']='failed'
            else:env['receipt']['axiom_audit']['status']='failed'
            self.assertEqual(self.check(env=env)['decision'],'pending')

    def test_reject_unpermitted_or_mismatched_axioms(self):
        for mismatch in [False,True]:
            env=copy.deepcopy(self.env);name=env['receipt']['theorem_names'][0]
            env['receipt']['axiom_audit']['reported_axioms'][name].append('sorryAx' if not mismatch else 'propext')
            with self.assertRaises(gate.Rejected):self.check(env=env)

    def test_identity_and_artifact_tampering(self):
        for change in [{'head_sha':'b'*40},{'path':'untrusted.yml'},{'workflow_id':43},
                       {'head_repository':{'full_name':'attacker/verifier'}},{'run_attempt':3},{'status':'in_progress'},{'referenced_workflows':[]}]:
            with self.subTest(change=change),self.assertRaises(gate.Rejected):self.check(run={**self.run,**change})
        for change in [{'digest':'sha256:'+'0'*64},{'name':'direct-submission-123-1'},{'expired':True},
                       {'workflow_run':{'id':124,'head_sha':self.revision}}]:
            with self.subTest(change=change),self.assertRaises(gate.Rejected):self.check(meta_change=change)
        with self.assertRaises(gate.Rejected):self.check(extra_file=True)

    def test_exact_issue_bytes_and_version_bound(self):
        # The verifier closes the issue after its final comment; the result still binds.
        self.assertEqual(self.check(issue={**self.issue,'state':'closed'})['decision'],'lean-verified')
        for change in [{'body':self.issue['body']+'\n'},{'user':{'login':'other'}},{'state':'locked'},
                       {'created_at':'2026-10-10T11:00:00Z'},{'pull_request':{}}]:
            with self.subTest(change=change),self.assertRaises(gate.Rejected):self.check(issue={**self.issue,**change})
        for field in ['issue_body_sha256','issue_submitter_login','submission_sha256']:
            env=copy.deepcopy(self.env);env.pop(field)
            with self.subTest(field=field),self.assertRaises(gate.Rejected):self.check(env=env)

    def test_result_comment_keeps_unchanged_submission_valid(self):
        later = dict(self.issue, updated_at='2026-10-10T23:00:00Z')
        result = self.check(issue=later)
        self.assertEqual(result['decision'], 'lean-verified')
        self.assertEqual(result['id'], self.check()['id'])
        self.assertEqual(result['issue_updated_at_at_verification'], self.issue['updated_at'])
        self.assertEqual(result['issue_updated_at_at_import'], later['updated_at'])
        with self.assertRaises(gate.Rejected):
            self.check(issue=dict(later, body=later['body'].replace('47171/62500000', '1/1000')))

    def test_source_bound_profile_and_theorem_tampering(self):
        for kind in ['source','bound','profile','generated','theorem']:
            env=copy.deepcopy(self.env);receipt=env['receipt']
            if kind=='source':receipt['request']['commit']='b'*40
            if kind=='bound':receipt['request']['direct_submission']['bound']='1/100'
            if kind=='profile':receipt['profile']['challenge_sha256']='0'*64
            if kind=='generated':receipt['generated_challenge_sha256']='0'*64
            if kind=='theorem':receipt['theorem_names']=['Other.bound']
            with self.subTest(kind=kind),self.assertRaises(gate.Rejected):self.check(env=env)

    def test_the_profile_runner_is_an_execution_key(self):
        # Lead, 2026-11-02 (verifier #99): 3SUM issues run split, so newer receipts carry "runner"; older ones have none.
        # Only the runner may differ from the reviewed profile, and only as github or github-split.
        for runner in ['github', 'github-split']:
            env=copy.deepcopy(self.env);env['receipt']['profile']['runner']=runner
            with self.subTest(runner=runner):self.assertEqual(self.check(env=env)['decision'],'lean-verified')
        for runner in ['maintainer-desktop', 'github-Split', 'github-chain', None, '']:
            env=copy.deepcopy(self.env);env['receipt']['profile']['runner']=runner
            with self.subTest(runner=runner),self.assertRaises(gate.Rejected):self.check(env=env)
        env=copy.deepcopy(self.env);env['receipt']['profile']['runner']='github-split';env['receipt']['profile']['lean_toolchain']='leanprover/lean4:v4.0.0'
        with self.assertRaises(gate.Rejected):self.check(env=env)
        self.assertTrue(gate.same_profile({'a':1,'runner':'github-split'},{'a':1}))
        self.assertTrue(gate.same_profile({'a':1},{'a':1,'runner':'github-split'}))
        self.assertFalse(gate.same_profile({'a':2,'runner':'github'},{'a':1}))
        self.assertFalse(gate.same_profile(None,{'a':1}))
        # Verifier c141043: the first Lake worker count (Catalan 1) is an execution key; older receipts carry none.
        for count in [1,2,3,4]:
            env=copy.deepcopy(self.env);env['receipt']['profile']['lake_workers_start']=count
            with self.subTest(count=count):self.assertEqual(self.check(env=env)['decision'],'lean-verified')
        for count in [0,5,'1',True,None,1.0]:
            env=copy.deepcopy(self.env);env['receipt']['profile']['lake_workers_start']=count
            with self.subTest(count=count),self.assertRaises(gate.Rejected):self.check(env=env)
        self.assertTrue(gate.same_profile({'a':1},{'a':1,'lake_workers_start':1}))
        self.assertFalse(gate.same_profile({'a':2,'lake_workers_start':1},{'a':1}))
        # Lead 2026-12-02 (verifier 2049039): the chain caps and the first nanoda thread count are execution keys. A receipt
        # with other caps or threads, or none, still matches; any other key that differs still rejects.
        for extra in [{'chain':{'max_build_jobs':4,'max_check_jobs':6,'max_hours':30,'segment_parts':5}},{'nanoda_threads_start':2},
                      {'chain':{'max_check_jobs':4},'nanoda_threads_start':1},{'large_check_swap':True}]:
            env=copy.deepcopy(self.env);env['receipt']['profile'].update(extra)
            with self.subTest(extra=extra):self.assertEqual(self.check(env=env)['decision'],'lean-verified')
        profile=self.env['receipt']['profile']
        others=[k for k in profile if k not in gate.EXECUTION_KEYS]
        for key in ['challenge_sha256','lean_toolchain','tools_file','theorem_names','upstream_commit']:self.assertIn(key,others)
        # A key that the reviewed profile does not have (here an axiom list) rejects too.
        env=copy.deepcopy(self.env);env['receipt']['profile'].update(chain={'max_check_jobs':6},permitted_axioms=['propext','sorryAx'])
        with self.assertRaises(gate.Rejected):self.check(env=env)
        for key in others:
            env=copy.deepcopy(self.env);env['receipt']['profile']['chain']={'max_check_jobs':6};env['receipt']['profile']['nanoda_threads_start']=2
            env['receipt']['profile'][key]='changed'
            with self.subTest(key=key),self.assertRaises(gate.Rejected):self.check(env=env)
        self.assertTrue(gate.same_profile({'a':1,'chain':{'max_check_jobs':6}},{'a':1,'chain':{'max_check_jobs':4}}))
        self.assertFalse(gate.same_profile({'a':2,'chain':{'max_check_jobs':6}},{'a':1,'chain':{'max_check_jobs':6}}))

    def test_input_parser_rejects_unbounded_and_ambiguous_data(self):
        with self.assertRaises(gate.Rejected):gate.read_json('{"bound":1,"bound":2}')
        for bound in ['1e-3','1/0','-1','0.'+'1'*100,'9'*41,'1/'+'9'*41,'1'+'0'*40+'/3']:
            sub=copy.deepcopy(self.env['submission']);sub['bound']=bound
            with self.subTest(bound=bound),self.assertRaises(gate.Rejected):gate.normalize(sub)

    def test_bounds_up_to_40_digits_per_integer_are_read_exactly(self):
        # Issue #35 (2026-10-21): the reduced 3SUM bound needs 19 digits in each integer.
        for problem,bound in [('3sum','4800698571997281331/2500000000000000000'),('dft','1/'+'9'*40),('dft','1'+'0'*38+'1/'+'3'+'0'*39)]:
            sub=copy.deepcopy(self.env['submission']);sub.update(problem=problem,bound=bound)
            with self.subTest(bound=bound):
                self.assertEqual(gate.normalize(sub)['bound'],bound)
                from fractions import Fraction
                n,d=Fraction(bound).as_integer_ratio();self.assertEqual(f'{n}/{d}' if d!=1 else str(n),bound)

    def test_new_envelope_and_receipt_artifact_bindings(self):
        for key,value in [('problem_id','apsp/word-ram'),('score_relation','strict-upper-bound'),
                          ('model_revision','b'*40),('checked_at','2020-01-01T00:00:00Z'),('test_only',True),
                          ('importable',False),('source_published_at','2026-10-10T13:00:00Z')]:
            env=copy.deepcopy(self.env);env[key]=value
            with self.subTest(field=key),self.assertRaises(gate.Rejected):self.check(env=env)
        with self.assertRaises(gate.Rejected):self.check(receipt_meta_change={'id':101})
        with self.assertRaises(gate.Rejected):self.check(receipt_meta_change={'digest':'sha256:'+'0'*64})
        with self.assertRaises(gate.Rejected):self.check(raw_receipt_tamper=True)

    def test_strict_form_and_reduced_bounds(self):
        for body in [self.issue['body']+'### Authors\n\nName',
                     json.dumps(self.env['submission']),self.issue['body'].replace('### Bound','### Unknown')]:
            with self.subTest(body=body),self.assertRaises(gate.Rejected):gate.parse_body(body)
        # An unreduced bound is stored reduced, as the verifier stores it (Lead, 2026-11-08, verifier #187: '295/1').
        self.assertEqual(gate.parse_body(self.issue['body'].replace('47171/62500000','94342/125000000')),self.env['submission'])
        catalan='### Problem\n\ncatalan\n\n### Repository URL\n\nhttps://github.com/u/p\n\n### Commit SHA\n\n'+'a'*40+'\n\n### Bound\n\n{}\n'
        for raw,stored in [('295/1','295'),('590/2','295'),('295','295'),('1056463/2000','1056463/2000')]:
            with self.subTest(raw=raw):self.assertEqual(gate.parse_body(catalan.format(raw))['bound'],stored)
        # The digit limit applies to the bound as written, as in the verifier: 41 digits are refused even when it reduces.
        for raw in ['295/'+'1'+'0'*40,'1'*41+'/1','295/0','295/01','-295']:
            with self.subTest(raw=raw),self.assertRaises(gate.Rejected):gate.parse_body(catalan.format(raw))
        self.assertEqual(gate.parse_body(self.issue['body'].replace('\n','\r\n')),self.env['submission'])
        # Blank lines after the last field are allowed, as in the verifier (issue #94: an edited form ended with '\n\n').
        body=self.issue['body'].rstrip('\n')
        for end in ['','\n','\n\n','\n\n\n','\r\n\r\n']:
            with self.subTest(end=end):self.assertEqual(gate.parse_body(body+end),self.env['submission'])
        for end in ['\n\nx','\n x\n',' \n','\n\n### Authors\n\nName\n\n']:
            with self.subTest(end=end),self.assertRaises(gate.Rejected):gate.parse_body(body+end)

    def test_the_form_is_read_as_the_verifier_reads_it(self):
        # The verifier has the same rules (tests/test_submissions.py there): else a proof passes there and this importer refuses its receipt.
        body=self.issue['body'];want=self.env['submission']
        line='This is an agent for Nil (BOS Ops & Records), writing for [Big O Speedrun](https://bigospeedrun.com).\n\n'
        for text in [body.replace('\n\n','\n \n'),body.replace('\n\n','\n\t \n'),body+'\n \n',line+body,(line+body).replace('\n\n','\n \n').replace('\n','\r\n')]:
            with self.subTest(text=text):self.assertEqual(gate.parse_body(text),want)
        for text in [line+line+body,line.replace('Nil','Bob')+body,'x\n\n'+line+body,line.replace('BOS','<b>')+body,body.replace('### Problem\n\n','### Problem\n')]:
            with self.subTest(text=text),self.assertRaises(gate.Rejected):gate.parse_body(text)
        # The title is free when the body is the form (verifier#470).
        self.assertTrue(gate.is_submission(dict(title='APSP',body=body)) and gate.is_submission(dict(title='[Lean submission] x',body=None)))
        for text in [None,'','### Problem\n\ndft\n\n### Bound\n\n1\n']:self.assertFalse(gate.is_submission(dict(title='A question',body=text)))
        self.issue['title']='A better exponent';self.assertEqual(self.check()['decision'],'lean-verified')

    def test_actual_contract_fixtures_remain_nonimportable(self):
        for name in ['generic-envelope.json','replayed-envelope.json']:
            env=json.loads((FIXTURES/name).read_text())
            self.assertTrue(env['test_only']);self.assertFalse(env['importable'])
            with self.subTest(fixture=name),self.assertRaises(gate.Rejected):self.check(env=env)

    def test_board_and_tie_admission_policy(self):
        def board(problem, scores, verified=()):
            return dict(problem_id=gate.PROBLEMS[problem][0],score={'direction':'higher-is-better' if problem=='dft' else 'lower-is-better'},
                records=[dict(id=str(i),score=score,submission_url='https://example.invalid/'+str(i),rerun_status={'state':'passed','receipt_path':'sources/proof.json'}) for i,score in enumerate(scores)],
                record_metadata={str(i):dict(site_tier='verified' if i in verified else 'claimed',eligible_for_record=False) for i in range(len(scores))})
        for problem,score in [('dft','1/1000'),('3sum','1999/1000'),('apsp','2999/1000')]:
            self.configure(problem,score)
            # Nil ruling 2026-10-20: only Lean Verified rows gate a run; a Claimed row at the same bound is no leader.
            for verified,leaders in [((1,),['1']),((0,1),['0','1'])]:
                data=board(problem,[score,score],verified)
                summary=gate.current_record_gate(problem,json.dumps(data).encode(),'c'*40,'2026-10-10T13:00:00Z')
                self.assertEqual(summary['leader_ids'],leaders)
                self.assertFalse(gate.qualifies_for_run(self.env['submission'],summary))
                # A second issue gets its own identity; no other author's row is relabelled.
                original=copy.deepcopy(data)
                gate.qualifies_for_run(self.env['submission'],summary)
                self.assertEqual(data,original)
        data=board('dft',['1/1000'],(0,));data['records'][0]['score_relation']='strict-upper-bound'
        self.configure('dft','1/1000')
        summary=gate.current_record_gate('dft',json.dumps(data).encode(),'c'*40,'2026-10-10T13:00:00Z')
        self.assertTrue(gate.qualifies_for_run(self.env['submission'],summary))
        # On an exponent board an open endpoint n^(a+o(1)) is weaker than an attained O(n^a):
        # the attained row leads, and an attained submission at a still qualifies over the endpoint.
        for problem,score in [('3sum','3989/2000'),('apsp','5989/2000')]:
            self.configure(problem,score)
            data=board(problem,[score,score],(0,1));data['records'][0]['score_relation']='strict-upper-bound'
            summary=gate.current_record_gate(problem,json.dumps(data).encode(),'c'*40,'2026-10-10T13:00:00Z')
            self.assertEqual((summary['leader_ids'],summary['score_relation']),(['1'],'attained'))
            data=board(problem,[score],(0,));data['records'][0]['score_relation']='strict-upper-bound'
            summary=gate.current_record_gate(problem,json.dumps(data).encode(),'c'*40,'2026-10-10T13:00:00Z')
            self.assertEqual(summary['score_relation'],'strict-upper-bound')
            self.assertTrue(gate.qualifies_for_run(self.env['submission'],summary))

    def test_board_ignores_reproductions_and_candidate_issue(self):
        lean={'state':'passed','receipt_path':'sources/proof.json'}
        data=dict(problem_id=gate.PROBLEMS['dft'][0],score={'direction':'higher-is-better'},
            records=[{'id':'a','score':'1/1000','rerun_status':lean},{'id':'b','score':'1/10','rerun_status':lean},
                     {'id':'c','score':'1/100','submission_url':'candidate','rerun_status':lean},{'id':'d','score':'1/50'}],
            record_metadata={'a':{'site_tier':'verified'},'b':{'reproduction_of':'a','site_tier':'verified'},'c':{'site_tier':'verified'},'d':{'site_tier':'claimed'}})
        summary=gate.current_record_gate('dft',json.dumps(data).encode(),'c'*40,'2026-10-10T13:00:00Z','candidate')
        # The better Claimed row d does not gate (Nil ruling 2026-10-20); the Lean Verified a does.
        self.assertEqual(summary['leader_ids'],['a'])
        # Without a Lean Verified row every bound in the range runs (Nil ruling 2026-11-02, verifier 1b1af26): the gate
        # is the end of the range (0 on dft), leader 'profile-range', with or without a classical baseline.
        for records in [[{'id':'classical-baseline','score':'1/2000'},{'id':'d','score':'1/50'}],[{'id':'d','score':'1/50'}]]:
            data=dict(problem_id=gate.PROBLEMS['dft'][0],score={'direction':'higher-is-better'},
                records=records,record_metadata={'classical-baseline':{},'d':{'site_tier':'claimed'}})
            summary=gate.current_record_gate('dft',json.dumps(data).encode(),'c'*40,'2026-10-10T13:00:00Z')
            self.assertEqual((summary['score'],summary['score_relation'],summary['leader_ids'],summary['any_lean_verified_at_bound']),
                             ('0','attained',['profile-range'],False))

    def test_subset_sum_runs_any_bound_in_range_until_a_lean_verified_row(self):
        # As the verifier's test at 1b1af26: no Lean Verified row -> score 1, 'profile-range', and 4877/10000, 3/5, 3/4
        # and 1 qualify; then a Lean Verified 3/4 row gates (3/4 again and 4/5 do not qualify, 7/10 does). The board is the
        # committed snapshot, never the live data/subset-sum.json: the hourly refresh imported #94 (Lean Verified 3/4) on
        # 2026-11-02, and a live read then failed the refresh (run 41411915788).
        data=json.loads((FIXTURES/'board-snapshots.json').read_text())['subset-sum']
        self.assertFalse([r for r in data['records'] if r.get('rerun_status')])
        summary=gate.current_record_gate('subset-sum',json.dumps(data).encode(),'c'*40,'2026-11-02T00:00:00Z')
        self.assertEqual((summary['score'],summary['leader_ids'],summary['any_lean_verified_at_bound']),('1',['profile-range'],False))
        sub=dict(schema_version=1,problem='subset-sum',bound='1',repo_url='https://github.com/u/p',commit='a'*40,authors=[])
        for bound in ['4877/10000','3/5','3/4','1']:
            with self.subTest(bound=bound):self.assertTrue(gate.qualifies_for_run(dict(sub,bound=bound),summary))
        data['records'].append(dict(id='direct-issue-99',score='3/4',rerun_status={'state':'passed','receipt_path':'sources/proof.json'}))
        data['record_metadata']['direct-issue-99']=dict(site_tier='verified')
        summary=gate.current_record_gate('subset-sum',json.dumps(data).encode(),'c'*40,'2026-11-02T00:00:00Z')
        self.assertEqual((summary['score'],summary['leader_ids'],summary['any_lean_verified_at_bound']),('3/4',['direct-issue-99'],True))
        for bound,runs in [('3/4',False),('4/5',False),('7/10',True)]:
            with self.subTest(bound=bound):self.assertEqual(gate.qualifies_for_run(dict(sub,bound=bound),summary),runs)


class InCoreReceiptTests(unittest.TestCase):
    """Verifier task 49290141 (Reviewer note 2, Lead 2026-12-20): the in-core Lean check writes kernels.lean with checker
    'incore', four units with their own logs, a plain-words summary and the reason incore_acceptance. The fixture
    direct-fixtures/grh-incore-smoke-receipt.json is a byte copy of the receipt.json of the first in-core run, the GRH smoke
    (verifier issue #413, run 50613272947, verifier cb3998ff, test_only). No open board uses the in-core check yet."""
    def receipt(self):
        return json.loads((FIXTURES/'grh-incore-smoke-receipt.json').read_text())

    def test_the_real_receipt_reads_as_lean_verified(self):
        receipt=self.receipt()
        lean=receipt['kernels']['lean']
        self.assertEqual((receipt['verifier_commit'],receipt['test_only'],lean['checker'],lean['status'],lean['reason']),
                         ('cb3998ff16e9127b8bebdb3e414010c6f72f08ac',True,'incore','passed','incore_acceptance'))
        self.assertEqual([u['unit'] for u in lean['units']],['incore-challenge','incore-solution','compare','lean'])
        self.assertIn('together are the upstream comparator',lean['summary'])
        names=receipt['theorem_names']
        decision,reason,_=gate.validate_kernel_receipt(receipt,names,reviewed=receipt['profile'])
        self.assertEqual((decision,reason),('lean-verified','Lean and permitted-axiom audit passed; nanoda not run (profile)'))
        self.assertFalse(gate.proof_verdict(receipt)); self.assertFalse(gate.timed_out(receipt))

    def test_the_archive_must_hash_each_units_log(self):
        receipt=self.receipt()
        self.assertEqual(gate.receipt_logs(receipt),{'lean.log','audit.log','incore-challenge.log','incore-solution.log','compare.log'})
        self.assertLessEqual(gate.receipt_logs(receipt),set(receipt['artifact_sha256']))
        for units in [None,'lean.log',[{'unit':'compare'}],[{'unit':'compare','log':3}]]:
            bad=copy.deepcopy(receipt); bad['kernels']['lean']['units']=units
            with self.subTest(units=units),self.assertRaises(gate.Rejected):gate.receipt_logs(bad)

    def test_a_failed_in_core_unit_is_never_lean_verified(self):
        for status,reason in [('pending_review','ambiguous_failure'),('pending_review','export_changed'),('pending_review','missing_unit'),
                              ('incomplete','out_of_memory')]:
            receipt=self.receipt()
            receipt['kernels']['lean'].update(status=status,reason=reason)
            for t in receipt['theorems'].values():t['lean_kernel']=status
            decision,_,_=gate.validate_kernel_receipt(receipt,receipt['theorem_names'],reviewed=receipt['profile'])
            with self.subTest(reason=reason):self.assertEqual(decision,'pending')

if __name__=='__main__':unittest.main()
