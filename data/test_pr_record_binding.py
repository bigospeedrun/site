import copy
import json
from pathlib import Path
import unittest
from direct_import import canonical, reviewed_profile, sha
from pr_record_binding import apply_bindings, active, active_issue, active_pair, paired_issue, pair_results
from direct_refresh import Importer, NO_VERDICT, prepare, verification_state

ROOT=Path(__file__).resolve().parent

class ReviewedBindingTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads((ROOT/'direct-trust.json').read_text())
        self.binding=self.config['reviewed_pr_bindings'][0]
        self.binding.update(pr_number=99,package_repo='nmamano/verifier',package_head='a'*40,
            remapping_review=dict(changed_files_sha256='b'*64,review='Reviewed module remapping against pinned upstream.'))
        # A fixed Claimed fixture must not inherit the live row's verification
        # state: CI runs this suite after refreshing that row to Verified.
        self.row=dict(id=self.binding['row_id'],tier='claimed',score=self.binding['bound'],
            score_relation='attained',source_commit=self.binding['upstream_commit'],
            authors=[dict(name='Jeremy Kothe',url='https://github.com/jeremykothe2'),
                     dict(name='Ryan Shea',url='https://github.com/shea256')],
            source=dict(kind='repo-artifact',url='https://github.com/'+self.binding['upstream_repo']+
                '/blob/'+self.binding['upstream_commit']+'/README.md'))
        self.meta=dict(site_tier='claimed',comparison_key='exact-dft/uniform-exact-arithmetic/v1')
        self.docs={'exact-dft':dict(records=[self.row],record_metadata={self.row['id']:self.meta})}
        self.original=copy.deepcopy(self.row)
        self.sub=dict(problem='dft',bound=self.binding['bound'],repo_url='https://github.com/bigospeedrun/verifier',
            commit='a'*40,source_subdir=self.binding['source_subdir'])
        self.proof=dict(decision='lean-verified',reason='Lean and audit passed',checked_at='2026-10-13T00:00:00Z',
            receipt_path='sources/test-receipt.json',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/123',
            controller_fingerprint=sha(canonical(self.config['controller_blobs']).encode()),
            pr_identity=dict(number=99,head='a'*40,changed_files_sha256='b'*64,controller=self.binding['controller']))
        self.claim=dict(route='pull_request',submission=self.sub,verification=self.proof,
            item=dict(number=99,head=dict(sha='a'*40,repo=dict(full_name='nmamano/verifier'))))
        self.claims={'direct-pr-99':self.claim}

    def apply(self,states=None):return apply_bindings(self.docs,self.claims,states or {},self.config)

    def test_upgrade_preserves_author_and_source_identity(self):
        self.assertEqual(self.apply(),{'direct-pr-99'})
        self.assertEqual(self.row['tier'],'verified')
        for key in self.original:
            if key not in ('tier','rerun_status'):self.assertEqual(self.row[key],self.original[key],key)
        self.assertEqual(self.meta['verification_source_commit'],'a'*40)
        self.assertEqual(self.meta['receipt_url'],self.proof['receipt_url'])

    def test_pending_package_suppressed_without_upgrade(self):
        del self.claim['verification']
        self.assertEqual(self.apply(),{'direct-pr-99'})
        self.assertEqual(self.row['tier'],'claimed')

    def test_inactive_placeholder(self):
        self.binding['pr_number']=None
        self.assertFalse(active(self.binding));self.assertEqual(self.apply(),set())
        self.assertEqual(self.row,self.original)

    def test_each_pin_mismatch_fails_closed(self):
        for key,value in [('pr_number',100),('package_repo','other/repo'),('package_head','c'*40),
                ('source_subdir','submissions/dft/other'),('problem','3sum'),('bound','1/2'),
                ('controller','c'*40),('upstream_repo','other/repo'),('upstream_commit','c'*40),
                ('remapping_review',None),('remapping_review',dict(changed_files_sha256='c'*64,review='review'))]:
            with self.subTest(key=key):
                saved=copy.deepcopy(self.binding);self.binding[key]=value
                self.apply();self.assertEqual(self.row['tier'],'claimed')
                self.binding.clear();self.binding.update(saved)

    def test_unvalidated_or_untrusted_proof_never_upgrades(self):
        for field in ('pr_identity','controller_fingerprint'):
            saved=self.proof.pop(field);self.apply()
            self.assertEqual(self.row['tier'],'claimed');self.proof[field]=saved

    def test_changed_head_missing_claim_and_disabled_binding_demote(self):
        for change in ('head','missing','disabled'):
            with self.subTest(change=change):
                self.setUp();self.apply();self.assertEqual(self.row['tier'],'verified')
                if change=='head':self.claim['item']['head']['sha']='c'*40
                elif change=='missing':self.claims.clear()
                else:self.binding['pr_number']=None
                self.apply();self.assertEqual(self.row['tier'],'claimed')
                self.assertNotIn('rerun_status',self.row);self.assertNotIn('receipt_url',self.meta)

    def test_final_rejection_overrides_late_early_pass(self):
        self.apply()
        blocked=copy.deepcopy(self.proof);blocked.update(decision='blocked',reason='Nanoda rejected')
        state={ 'direct-pr-99:'+sha(canonical(self.sub).encode()):dict(decision='blocked',evidence=blocked) }
        self.apply(state)
        self.assertEqual(self.row['tier'],'claimed');self.assertEqual(self.row['rerun_status']['state'],'failed')
        self.assertEqual(self.row['authors'],self.original['authors'])
        self.apply(state);self.assertEqual(self.row['tier'],'claimed')

    def test_deleted_binding_demotes(self):
        self.apply();self.config['reviewed_pr_bindings']=[];self.apply()
        self.assertEqual(self.row['tier'],'claimed')
        self.assertNotIn('rerun_status',self.row)

    def test_prepare_suppresses_duplicate_and_keeps_cached_receipt(self):
        import direct_refresh
        files=direct_refresh.prepare(ROOT,self.claims,{},'2026-10-13T00:00:00Z',config=self.config)
        doc=json.loads(files['exact-dft.json'])
        ids=[r['id'] for r in doc['records']]
        self.assertNotIn('direct-pr-99',ids)
        row=next(r for r in doc['records'] if r['id']==self.binding['row_id'])
        self.assertEqual(row['tier'],'verified');self.assertEqual(row['authors'],self.original['authors'])
        cache=json.loads(files['direct-submissions.json'])
        self.assertEqual(cache['entries']['direct-pr-99']['verification'],self.proof)

    def test_repeat_is_stable(self):
        self.apply();snapshot=copy.deepcopy(self.docs);self.apply();self.assertEqual(self.docs,snapshot)

class ReviewedIssueBindingTests(unittest.TestCase):
    """reviewed_issue_bindings (task 07840cc3): OpenAI's 3-SAT proof, ported by Big O Speedrun, upgrades OpenAI's row."""
    def setUp(self):
        self.config=json.loads((ROOT/'direct-trust.json').read_text())
        self.binding=self.config['reviewed_issue_bindings'][0]
        board=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())['3sat']
        self.row=next(r for r in board['records'] if r['id']=='openai-eth-2026');self.meta=board['record_metadata']['openai-eth-2026']
        self.docs={'3sat':dict(records=[self.row],record_metadata={'openai-eth-2026':self.meta})}
        self.original=copy.deepcopy(self.row);self.original_meta=copy.deepcopy(self.meta)
        self.sub=dict(schema_version=1,problem='3sat',bound='1/2',repo_url=self.binding['repo_url'],commit=self.binding['commit'],authors=[])
        self.proof=dict(decision='lean-verified',reason='Lean and permitted-axiom audit passed; nanoda incomplete: not_run_chain',
            checked_at='2026-11-16T00:00:00Z',receipt_path='sources/direct-issue-300-1-1.json',
            receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/1',
            controller_fingerprint=sha(canonical(self.config['controller_blobs']).encode()),pr_identity=None)
        self.claim=dict(route='issue',submission=self.sub,verification=self.proof,item=dict(number=300,user=dict(login='nmamano')))
        self.claims={'direct-issue-300':self.claim}

    def apply(self,states=None):return apply_bindings(self.docs,self.claims,states or {},self.config)

    def test_the_live_binding_pins(self):
        self.assertTrue(active_issue(self.binding))
        self.assertEqual({k:self.binding[k] for k in ['row_id','problem','bound','repo_url','commit','source_subdir','submitter','upstream_repo','upstream_commit','ported_by']},
            dict(row_id='openai-eth-2026',problem='3sat',bound='1/2',repo_url='https://github.com/bigospeedrun/verifier-smoke-3sat',
                 commit='42b408ae87763c845773d2d79fd2e42a2a47a88d',source_subdir=None,submitter='nmamano',upstream_repo='openai/math',
                 upstream_commit='7ef5c0cc5ca4b0e072b7a050fca09ab24bc6fa3a',ported_by='Ported by Big O Speedrun'))

    def test_upgrade_keeps_openai_as_the_only_author(self):
        self.assertEqual(self.apply(),{'direct-issue-300'})
        self.assertEqual((self.row['tier'],self.meta['site_tier'],self.row['rerun_status']['state']),('verified','verified','passed'))
        for key in self.original:
            if key not in ('tier','rerun_status'):self.assertEqual(self.row[key],self.original[key],key)
        self.assertEqual(self.row['authors'],[dict(name='openai',url='https://github.com/openai')])
        self.assertEqual((self.meta['refiled_by'],self.meta['receipt_url'],self.meta['verification_source_commit'],self.meta['proof_status']),
            ('Ported by Big O Speedrun',self.proof['receipt_url'],self.binding['commit'],self.proof['reason']))

    def test_a_pending_or_failed_port_is_suppressed_without_upgrade(self):
        del self.claim['verification']
        self.assertEqual(self.apply(),{'direct-issue-300'});self.assertEqual(self.row,self.original);self.assertEqual(self.meta,self.original_meta)
        self.claim['verification']=self.proof;self.apply();self.assertEqual(self.row['tier'],'verified')
        for decision in ['blocked','timeout','chain','setup','pending','held']:
            with self.subTest(decision=decision):
                evidence=dict(self.proof,decision=decision)
                state={'direct-issue-300:'+sha(canonical(self.sub).encode()):dict(decision=decision,evidence=evidence)}
                self.assertEqual(self.apply(state),{'direct-issue-300'})
                self.assertEqual(self.row,self.original);self.assertEqual(self.meta,self.original_meta)

    def test_another_submission_is_not_bound(self):
        for change in [dict(item=dict(number=300,user=dict(login='someone'))),dict(route='pull_request'),
                       dict(submission=dict(self.sub,commit='c'*40)),dict(submission=dict(self.sub,repo_url='https://github.com/u/p')),
                       dict(submission=dict(self.sub,bound='51/100')),dict(submission=dict(self.sub,source_subdir='x')),
                       dict(submission=dict(self.sub,problem='subset-sum'))]:
            with self.subTest(change=change):
                saved=dict(self.claim);self.claim.update(change)
                self.assertEqual(self.apply(),set());self.assertEqual(self.row,self.original)
                self.claim.clear();self.claim.update(saved)

    def test_each_binding_pin_fails_closed(self):
        for key,value in [('upstream_commit','c'*40),('upstream_repo','other/repo'),('bound','51/100'),('row_id','anthropic-eth-2026'),
                          ('ported_by','Big O Speedrun'),('review',' '),('submitter','bad login'),('source_subdir','../x'),('commit','C'*40)]:
            with self.subTest(key=key):
                saved=copy.deepcopy(self.binding);self.binding[key]=value
                self.apply();self.assertEqual(self.row['tier'],'claimed')
                self.binding.clear();self.binding.update(saved)
        saved=copy.deepcopy(self.binding);self.binding['extra']=1;self.assertFalse(active_issue(self.binding));self.binding.pop('extra')

    def test_an_untrusted_or_pr_proof_never_upgrades(self):
        for change in [dict(controller_fingerprint=None),dict(controller_fingerprint='0'*64),dict(pr_identity=dict(number=1))]:
            with self.subTest(change=change):
                self.claim['verification']=dict(self.proof,**change)
                self.assertEqual(self.apply(),{'direct-issue-300'});self.assertEqual(self.row['tier'],'claimed')

    def test_a_removed_binding_restores_the_row(self):
        self.apply();self.assertEqual(self.row['tier'],'verified')
        self.config['reviewed_issue_bindings']=[];self.assertEqual(self.apply(),set())
        self.assertEqual(self.row,self.original);self.assertEqual(self.meta,self.original_meta)

    def test_repeat_is_stable(self):
        self.apply();snapshot=copy.deepcopy(self.docs);self.apply();self.assertEqual(self.docs,snapshot)

    def test_prepare_lists_no_submitter_row(self):
        import direct_refresh
        files=direct_refresh.prepare(ROOT,self.claims,{},'2026-11-16T00:00:00Z',config=self.config)
        doc=json.loads(files['3sat.json'])
        self.assertNotIn('direct-issue-300',[r['id'] for r in doc['records']])
        row=next(r for r in doc['records'] if r['id']=='openai-eth-2026')
        self.assertEqual((row['tier'],row['authors']),('verified',[dict(name='openai',url='https://github.com/openai')]))
        self.assertEqual(doc['record_metadata']['openai-eth-2026']['refiled_by'],'Ported by Big O Speedrun')

class ReviewedPairTests(unittest.TestCase):
    """reviewed_pr_issue_pairs (verifier #444, Lead 2026-12-27): the check chain takes only issues, so the author of a long PR
    opens an issue with the same commit. One row: the PR's id, author and date with the issue's receipt."""
    def setUp(self):
        self.config=json.loads((ROOT/'direct-trust.json').read_text())
        self.config['reviewed_pr_issue_pairs']=[dict(pr_number=99,problem='apsp',bound='14/5',source_subdir='submissions/apsp/alice-x',
            issue_repo='alice/verifier',commit='a'*40,submitter='alice',review='Same author, same commit.')]
        self.pair=self.config['reviewed_pr_issue_pairs'][0]
        self.config['pinned_profiles']=[dict(problem='apsp',repo_url='https://github.com/alice/verifier',commit='a'*40,
            execution=dict(runner='github-chain',source_subdir='submissions/apsp/alice-x'))]
        base=dict(schema_version=1,problem='apsp',bound='14/5',commit='a'*40,authors=[])
        user={'login':'alice'}
        self.pr=dict(route='pull_request',submission=dict(base,repo_url='https://github.com/bigospeedrun/verifier',source_subdir='submissions/apsp/alice-x'),
            item=dict(number=99,user=user,head=dict(sha='a'*40),created_at='2026-12-28T02:27:13Z',state='open',labels=[{'name':'verification-needs-review'}],
                html_url='https://github.com/bigospeedrun/verifier/pull/99'))
        self.claims={'direct-pr-99':self.pr,'direct-issue-900':self.issue(900)}
        self.states={}

    def issue(self,number,**submission):
        return dict(route='issue',submission=dict(schema_version=1,problem='apsp',bound='14/5',repo_url='https://github.com/alice/verifier',commit='a'*40,authors=[],**submission),
            item=dict(number=number,user={'login':'alice'},created_at='2026-12-30T00:00:00Z',state='open',labels=[],
                html_url=f'https://github.com/bigospeedrun/verifier/issues/{number}'))

    def proof(self,number,hour='00',**change):
        return dict(dict(decision='lean-verified',reason='Lean and audit passed',checked_at=f'2026-12-31T{hour}:00:00Z',source_file='Submission.lean',
            receipt_path=f'sources/direct-issue-{number}-1-1.json',receipt_url=f'https://github.com/bigospeedrun/verifier/actions/runs/{number}',
            controller_fingerprint=sha(canonical(self.config['controller_blobs']).encode()),pr_identity=None),**change)

    def end(self,key,decision):
        self.states[key+':'+sha(canonical(self.claims[key]['submission']).encode())]=dict(key=key,decision=decision,evidence={})
        self.claims[key]['review_note']='note of '+decision

    def board(self):
        files=prepare(ROOT,copy.deepcopy(self.claims),{},'2027-01-01T00:00:00Z',self.states,self.config)
        doc=json.loads(files['apsp.json']);rows=[r for r in doc['records'] if r['id'] in self.claims]
        return rows,{r['id']:doc['record_metadata'][r['id']] for r in rows},json.loads(files['direct-submissions.json'])['entries']

    def one(self):
        rows,meta,entries=self.board()
        self.assertEqual([r['id'] for r in rows],['direct-pr-99']);self.assertEqual(rows[0]['submitted_at'],'2026-12-28T02:27:13Z')
        self.assertEqual(rows[0]['authors'][0]['url'],'https://github.com/alice')
        self.assertEqual(set(self.claims),set(entries)&set(self.claims))
        return rows[0],meta['direct-pr-99'],entries

    def test_the_live_pairs_are_active_and_name_one_pr_each(self):
        pairs=json.loads((ROOT/'direct-trust.json').read_text())['reviewed_pr_issue_pairs']
        self.assertTrue(all(active_pair(p) for p in pairs));self.assertEqual(len({p['pr_number'] for p in pairs}),len(pairs))

    def test_each_live_pair_has_its_pin_for_the_check_chain(self):
        # The pin stays for as long as the row is on the site: without it the importer refuses the issue's receipt.
        trust=json.loads((ROOT/'direct-trust.json').read_text());self.assertTrue(trust['reviewed_pr_issue_pairs'])
        for pair in trust['reviewed_pr_issue_pairs']:
            profile=reviewed_profile(trust,dict(problem=pair['problem'],repo_url='https://github.com/'+pair['issue_repo'],commit=pair['commit']))
            self.assertEqual((profile['runner'],profile['source_subdir']),('github-chain',pair['source_subdir']))

    def test_a_pending_issue_gives_no_row_and_leaves_the_pr_row(self):
        row,meta,_=self.one()
        self.assertEqual((row['tier'],meta['verification']),('claimed','held'))  # held: the bot's review label on the PR

    def test_a_lean_verified_issue_verifies_the_pr_row_in_place(self):
        self.end('direct-pr-99','timeout');self.claims['direct-issue-900']['verification']=self.proof(900)
        for merged in (False,True):
            self.pr['item'].update(dict(state='closed',merged=True,merged_at='2027-01-01T00:00:00Z') if merged else {})
            with self.subTest(merged=merged):
                row,meta,entries=self.one()
                self.assertEqual((row['tier'],meta['verification'],meta['receipt_url']),('verified','passed','https://github.com/bigospeedrun/verifier/actions/runs/900'))
                self.assertEqual(row['source']['url'],'https://github.com/bigospeedrun/verifier/blob/'+'a'*40+'/submissions/apsp/alice-x/Submission.lean')
                self.assertEqual(meta['proof_status'],'Lean and audit passed')
                # The receipt stays with the issue's entry: a pair that is removed takes it off the PR row.
                self.assertNotIn('verification',entries['direct-pr-99']);self.assertIn('verification',entries['direct-issue-900'])
        self.config['reviewed_pr_issue_pairs']=[]
        rows=self.board()[0]
        self.assertEqual([(r['id'],r['tier']) for r in rows],[('direct-issue-900','verified'),('direct-pr-99','claimed')])
        # A pinned issue alone links the folder that its check read, checked or not; without a pin it links the root.
        link='https://github.com/alice/verifier/{}/'+'a'*40
        self.assertEqual(rows[0]['source']['url'],link.format('blob')+'/submissions/apsp/alice-x/Submission.lean')
        del self.claims['direct-issue-900']['verification']
        self.assertEqual(self.board()[0][0]['source']['url'],link.format('tree')+'/submissions/apsp/alice-x')
        self.config['pinned_profiles']=[]
        self.assertEqual(self.board()[0][0]['source']['url'],link.format('tree'))

    def test_a_retry_counts_and_an_end_without_a_verdict_leaves_the_row_claimed(self):
        for decision in NO_VERDICT:
            self.states={};self.pr['item']['labels']=[];self.claims={'direct-pr-99':self.pr,'direct-issue-900':self.issue(900)}
            self.end('direct-issue-900',decision)
            with self.subTest(decision=decision):
                row,meta,_=self.one()
                self.assertEqual((row['tier'],meta['proof_status'],meta['verification']),('claimed','note of '+decision,'pending'))
                self.claims['direct-issue-901']=self.issue(901);self.claims['direct-issue-901']['verification']=self.proof(901)
                row,meta,_=self.one()
                self.assertEqual((row['tier'],meta['receipt_url'][-3:]),('verified','901'))

    def test_a_rejection_or_an_unclear_end_waits_for_the_lead(self):
        self.pr['item']['labels']=[]
        for decision in ('blocked','pending','held'):
            self.states={};self.claims={'direct-pr-99':self.pr,'direct-issue-900':self.issue(900)};self.end('direct-issue-900',decision)
            with self.subTest(decision=decision):
                row,meta,_=self.one();self.assertEqual((row['tier'],meta['proof_status'],meta['verification']),('claimed','note of '+decision,'held'))
                self.claims['direct-issue-900'].pop('review_note')
                self.assertEqual(self.one()[1]['proof_status'],'Submitted bound; the result of verifier issue #900 waits for a review. The bound remains Claimed.')
        # A pass never overrules a rejection, of another issue or of the PR.
        self.claims['direct-issue-901']=self.issue(901);self.claims['direct-issue-901']['verification']=self.proof(901)
        self.states={};self.end('direct-issue-900','blocked')
        self.assertEqual((self.one()[0]['tier'],self.one()[1]['verification']),('claimed','held'))
        self.states={};self.end('direct-pr-99','blocked')
        self.assertEqual((self.one()[0]['tier'],self.one()[1]['verification']),('claimed','held'))

    def test_a_pair_that_waits_for_the_lead_is_a_held_result(self):
        # The dead-man check alerts on it, once per row.
        def held(**given):return json.loads(prepare(ROOT,copy.deepcopy(self.claims),{},'2027-01-01T00:00:00Z',self.states,self.config,**given)['direct-submissions.json']).get('held_results')
        self.pr['item']['labels']=[]
        self.assertIsNone(held())
        self.end('direct-issue-900','held')
        self.assertEqual(held(),[dict(id='direct-pr-99',problem='apsp',hold='pair')])
        port=dict(id='direct-pr-99',problem='apsp',hold='port');self.assertEqual(held(held=[port]),[port])

    def test_a_result_of_another_folder_or_controller_never_verifies(self):
        issue=self.claims['direct-issue-900']
        for change in [dict(controller_fingerprint='0'*64),dict(pr_identity=dict(number=1)),dict(decision='held')]:
            issue['verification']=self.proof(900,**change)
            with self.subTest(change=change):self.assertEqual((self.one()[0]['tier'],self.one()[1]['verification']),('claimed','held'))
        issue['verification']=self.proof(900);pin=self.config['pinned_profiles'][0]
        for pins in ([],[pin,pin],[dict(pin,commit='b'*40)],[dict(pin,execution=dict(source_subdir='submissions/apsp/other'))],[dict(pin,execution={})]):
            self.config['pinned_profiles']=pins
            with self.subTest(pins=pins):self.assertEqual(self.one()[0]['tier'],'claimed')

    def test_every_mismatch_is_a_separate_submission(self):
        self.assertEqual(paired_issue('direct-issue-900',self.claims['direct-issue-900'],self.claims,self.config),'direct-pr-99')
        def separate(label):
            with self.subTest(label):self.assertEqual(pair_results(self.claims,{},self.config,NO_VERDICT),({},set()))
        saved=copy.deepcopy((self.claims,self.pair))
        def restore():
            self.claims,pair=copy.deepcopy(saved);self.pair.clear();self.pair.update(pair)
        for key,value in [('pr_number',100),('problem','3sum'),('bound','3'),('source_subdir','submissions/apsp/other'),('issue_repo','alice/other'),
                          ('commit','b'*40),('submitter','bob'),('review',' '),('extra',1)]:
            self.pair[key]=value;separate('pair '+key);restore()
        for key,value in [('bound','3'),('commit','b'*40),('repo_url','https://github.com/bob/verifier'),('source_subdir','submissions/apsp/alice-x'),('entrypoint','dft233')]:
            self.claims['direct-issue-900']['submission'][key]=value;separate('issue '+key);restore()
        self.claims['direct-issue-900']['item']['user']={'login':'mallory'};separate('issue author');restore()
        self.claims['direct-pr-99']['item']['user']={'login':'mallory'};separate('PR author');restore()
        self.claims['direct-pr-99']['item']['head']={'sha':'b'*40};separate('a new head of the PR');restore()
        for key,value in [('bound','3'),('commit','b'*40),('source_subdir','submissions/apsp/other')]:
            self.claims['direct-pr-99']['submission'][key]=value;separate('PR '+key);restore()
        del self.claims['direct-pr-99'];separate('no PR row')
        self.assertEqual([r['id'] for r in self.board()[0]],['direct-issue-900'])

    def test_the_newest_pass_wins_and_the_receipt_of_the_pr_itself_stays(self):
        self.claims['direct-issue-901']=self.issue(901)
        for newest in (900,901):
            for number in (900,901):self.claims[f'direct-issue-{number}']['verification']=self.proof(number,'05' if number==newest else '04')
            with self.subTest(newest=newest):self.assertEqual(self.one()[1]['receipt_url'][-3:],str(newest))
        self.pr['verification']=self.proof(99,'01')
        self.assertEqual(self.one()[1]['receipt_url'][-3:],'/99')

    def test_the_end_of_a_paired_issue_is_never_dropped_by_the_importer(self):
        # Reviewer, 2026-12-28: without a pair verify() drops an issue that closed without a pass or that the bot reported
        # as Not verified; with one the PR's row must show that end (pair_results), so the claim stays.
        class API:
            def pages(self,*args,**kwargs):return []
        def kept(decision,closed,not_verified):
            importer=Importer(API(),ROOT);importer.config=self.config;importer.holds={}
            importer.not_verified=lambda claim:not_verified;importer.claimed_only=lambda claim:False
            self.states={};self.claims['direct-issue-900']['closed']=closed
            if decision:self.end('direct-issue-900',decision)
            claims=importer.verify(copy.deepcopy(self.claims),dict(final_states=self.states))
            return sorted(claims),any('direct-issue-900: paired with direct-pr-99' in n and (decision or 'none yet') in n for n in importer.notes)
        ends=[(None,False,False),('timeout',False,True),('pending',True,True),('blocked',True,False)]
        for end in ends:
            with self.subTest(end=end):self.assertEqual(kept(*end),(['direct-issue-900','direct-pr-99'],True))
        self.config['reviewed_pr_issue_pairs']=[]
        self.assertEqual([len(kept(*end)[0]) for end in ends],[2,2,1,1])

    def test_repeat_is_stable_and_the_claims_stay_as_read(self):
        self.claims['direct-issue-900']['verification']=self.proof(900);before=copy.deepcopy(self.claims)
        first=pair_results(self.claims,self.states,self.config,NO_VERDICT)
        self.assertEqual(first,pair_results(self.claims,self.states,self.config,NO_VERDICT));self.assertEqual(self.claims,before)
        self.assertEqual(verification_state('direct-pr-99',first[0]['direct-pr-99'],self.states),'passed')

if __name__=='__main__':unittest.main()
