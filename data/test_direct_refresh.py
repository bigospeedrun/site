"""Discovery, lifecycle, transactions, and board visibility without network."""
import base64
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import direct_refresh as r
import direct_import as d

ROOT=Path(__file__).resolve().parent

class DiscoveryAPI:
    def __init__(self,issues=None,prs=None):self.issues=issues or [];self.prs=prs or []
    def pages(self,path,params=None,key=None):
        if path.endswith('/issues'):return self.issues
        if path.endswith('/pulls'):return self.prs
        if path.endswith('/actions/artifacts'):return []
        if path.endswith('/timeline'):return []  # Never a draft.
        if path.endswith('/comments'):return []  # No bot report: a closed claim stays off unless Lean Verified.
        raise AssertionError(path)
    def json(self,path,params=None):
        if '/commits/' in path:return {'sha':path.rsplit('/',1)[1]}
        if '/pulls/' in path:return next(p for p in self.prs if p['number']==int(path.rsplit('/',1)[1]))
        raise AssertionError(path)

class RefreshTests(unittest.TestCase):
    def collector(self,api):
        """An importer with no previous direct-submissions.json, for collect() on a fake listing."""
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        root=Path(temp.name);(root/'direct-trust.json').write_bytes((ROOT/'direct-trust.json').read_bytes())
        return r.Importer(api,root)

    def issue(self,number=5,**kwargs):
        body=(ROOT/'direct-fixtures/issue-form-body.txt').read_text()
        return dict(number=number,state='open',title='[Lean submission] DFT',body=body,labels=[],
                    html_url=f'https://github.com/bigospeedrun/verifier/issues/{number}',user={'login':'alice'},
                    created_at='2026-10-10T10:00:00Z',**kwargs)

    def test_an_imported_contingency_row_survives_the_exponent_switch(self):
        # Verifier #371 (Lead, 2026-12-14): the statement becomes Bound p A, so the contingency-tables challenge_sha256 and
        # the trust file change. A row imported BEFORE the switch (#370, "Bound 20400") must stay Lean Verified: verify()
        # keeps the prior verification for the same submission when its run controller is still approved, and never
        # validates that receipt again. Reviewer's conditions: (1) the parser of the refresh reads the real #370 body form
        # into the same dict; (3) the old controller stays in previous_controller_blobs; and the row still shows A d^17.
        # (2), the final result imported before the switch, is the order of the pushes, not code.
        body=('### Problem\n\ncontingency-tables\n\n### Repository URL\n\nhttps://github.com/mvp593/math\n\n'
              '### Commit SHA\n\neb66b445949673b6b6aa45a71adef6bac916e491\n\n### Bound\n\n20400')
        sub=dict(schema_version=1,problem='contingency-tables',bound='20400',repo_url='https://github.com/mvp593/math',
                 commit='eb66b445949673b6b6aa45a71adef6bac916e491',authors=[])
        self.assertEqual(d.parse_body(body),sub)
        item=dict(self.issue(370),title='[Lean submission] contingency-tables 20400',body=body,user={'login':'mvp593'},
                  created_at='2026-12-14T16:45:19Z')
        before=json.loads((ROOT/'direct-trust.json').read_text())
        old_controller={'scripts/submissions.py':dict(sha='1'*40,mode='100644')}
        fingerprint=d.sha(d.canonical(old_controller).encode())
        def run(keep_old_controller):
            temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);root=Path(temp.name)
            # The trust file after the switch: another statement hash, another current controller, the old one kept or not.
            after=copy.deepcopy(before)
            after['profiles']['contingency-tables']['challenge_sha256']='c'*64
            after['controller_blobs']={'scripts/submissions.py':dict(sha='2'*40,mode='100644')}
            after['previous_controller_blobs']={k:v for k,v in after.get('previous_controller_blobs',{}).items() if v!=old_controller}
            if keep_old_controller:after['previous_controller_blobs']['1'*40]=old_controller
            (root/'direct-trust.json').write_text(json.dumps(after))
            receipt=b'{"status": "passed"}\n';(root/'sources').mkdir();(root/'sources/direct-issue-370.json').write_bytes(receipt)
            proof=dict(decision='lean-verified',policy_hash=d.sha(d.canonical(before).encode()),controller_fingerprint=fingerprint,
                       receipt_path='sources/direct-issue-370.json',receipt_sha256=d.sha(receipt),result_artifact_id=7)
            importer=r.Importer(DiscoveryAPI([item]),root)
            self.assertNotEqual(importer.policy_hash,proof['policy_hash'])
            return importer.verify(importer.discover(),dict(entries={'direct-issue-370':dict(submission=sub,verification=proof)})),proof
        claims,proof=run(True)
        self.assertEqual(claims['direct-issue-370']['submission'],sub)
        self.assertEqual(claims['direct-issue-370']['verification'],proof)
        listed=r.other_claims(claims,{},{})['other-contingency-tables']['claims']
        self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['evidence']),('20400','20{,}400d^{17}','lean-verified'))
        self.assertIn('BigOSpeedrun.ContingencyTables.Bound (20400) at commit',listed[0]['proofScope'])
        # Control: without the old controller in the approved set, the row loses its verification.
        claims,_=run(False)
        self.assertNotIn('verification',claims['direct-issue-370'])

    def test_the_checked_critical_line_rows_survive_the_move_of_their_board_to_the_check_chain(self):
        # Verifier #495 (Lead and Reviewer, 2027-01-01): critical-line-zeros gets a check chain profile, and the importer then
        # refuses a receipt of a split run (same_profile). The real results of #330, #331, #348 and #360 (data/sources), read
        # under the profile of their runs and then again under the chain profile: the same states, dates and rows. #360 also
        # has an older time stop and a setup failure, whose artifacts are read again at each refresh.
        rows={330:('49832176e074330be9d9339073703871e7d887d9','19/27','2026-12-10T16:36:57Z'),
              331:('9af7b8abfb567f561f7168d46f3492719f37b994','276640/392159','2026-12-10T21:56:36Z'),
              348:('5dc3114e38a97735dd11f41f25ff7be99323d1c7','143002679/200000000','2026-12-12T19:02:49Z'),
              360:('0fe909c8388e379dcc07603111b69d4c2cd1aa5a','178753653264253/250000000000000','2026-12-13T12:13:49Z')}
        finals={330:['48614344362'],331:['48680174803'],348:['49024319793'],360:['49225767824','49546539366','49554798198']}
        issues=[dict(number=n,state='closed',title='[Lean submission] critical-line-zeros '+bound,labels=[],user={'login':'mvp593'},
                     body=f'### Problem\n\ncritical-line-zeros\n\n### Repository URL\n\nhttps://github.com/mvp593/math\n\n### Commit SHA\n\n{commit}\n\n### Bound\n\n{bound}\n',
                     html_url=f'https://github.com/bigospeedrun/verifier/issues/{n}',created_at=at,updated_at=at) for n,(commit,bound,at) in rows.items()]
        artifacts,zips,runs=[],{},{}
        for n,ids in finals.items():
            for run in ids:
                stem=ROOT/f'sources/direct-issue-{n}-{run}-1';witness=json.loads(Path(f'{stem}-source.json').read_text())
                runs[int(run)]=witness['verification_run']
                with zipfile.ZipFile(f'{stem}.zip') as zipped:
                    for kind in ('result','proof'):
                        meta=dict(witness[kind+'_artifact'],expired=False);artifacts.append(meta);zips[meta['id']]=zipped.read(kind+'-artifact.zip')
        chain=json.loads((ROOT/'direct-trust.json').read_text());split=copy.deepcopy(chain)
        caps=dict(max_build_jobs=4,max_check_jobs=6,max_hours=30,segment_parts=5,segment_margin_seconds=3600)
        chain['profiles']['critical-line-zeros'].update(runner='github-chain',chain=caps,tools_file='profiles/tools-chain-v4.33.0-rc2.json')
        for key in ('runner','chain','lake_workers_start'):split['profiles']['critical-line-zeros'].pop(key,None)
        split['profiles']['critical-line-zeros']['tools_file']='profiles/tools-v4.33.0-rc2.json'
        class API(DiscoveryAPI):
            listed=artifacts
            def pages(self,path,params=None,key=None):
                return self.listed if path.endswith('/actions/artifacts') else super().pages(path,params,key)
            def json(self,path,params=None):
                if '/git/trees/' in path:
                    blobs=chain['previous_controller_blobs'][path.rsplit('/',1)[1]]
                    return dict(truncated=False,tree=[dict(path=name,type='blob',**blob) for name,blob in blobs.items()])
                if '/actions/runs/' in path:return runs[int(path.rsplit('/',1)[1])]
                return super().json(path,params)
            def get(self,path):return zips[int(path.split('/')[-2])]
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);root=Path(temp.name)
        shutil.copytree(ROOT/'direct-fixtures',root/'direct-fixtures')
        (root/'direct-notes.json').write_text(json.dumps(dict(notes={f'direct-issue-{n}':{} for n in rows})))  # Reviewed: no port hold.
        def refresh(config,previous,listed=artifacts):
            (root/'direct-trust.json').write_text(json.dumps(config))
            api=API(issues);api.listed=listed;importer=r.Importer(api,root)
            claims=importer.verify(importer.discover(),previous)
            for path,raw in importer.files.items():
                (root/path).parent.mkdir(exist_ok=True);(root/path).write_bytes(raw)
            entries={k:{f:v for f,v in c.items() if f in ('route','submission','verification')} for k,c in claims.items()}
            return dict(entries=entries,final_states=importer.final_states),r.other_claims(claims,{},{}),importer.notes
        before,board,_=refresh(split,{})
        listed=board['other-critical-line-zeros']['claims']
        self.assertEqual({c['handle']:(c['value'],c['date'],c['evidence']) for c in listed},
                         {f'direct-issue-{n}':(bound,at,'lean-verified') for n,(_,bound,at) in rows.items()})
        for artifacts_now in (artifacts,[]):  # While the artifacts are listed, and after they expire.
            state,after,notes=refresh(chain,before,artifacts_now)
            self.assertEqual((state,after),(before,board))
            # Only the two older results of #360 are read again, and the chain profile refuses both.
            self.assertEqual([x for x in notes if 'receipt not admitted' in x],['direct-issue-360: receipt not admitted (Rejected)']*(2 if artifacts_now else 0))
        # Control: the chain profile does not admit these split receipts as new results.
        state,after,_=refresh(chain,{})
        self.assertEqual((after,state['final_states']),({},{}))

    def test_controller_trust_ignores_submissions_and_auto_research_only(self):
        blobs=json.loads((ROOT/'direct-trust.json').read_text())['controller_blobs']
        def importer(extra):
            entries=[dict(path=p,type='blob',**v) for p,v in blobs.items()]+[dict(path=p,type='blob',sha='f'*40,mode='100644') for p in extra]
            api=DiscoveryAPI();api.json=lambda path,params=None:dict(tree=entries+[dict(path='auto-research',type='tree',sha='e'*40,mode='040000')])
            return r.Importer(api)
        trust=importer(['auto-research.md','auto-research/notes.md','auto-research/a/b.json','submissions/dft/x/Main.lean']).trusted('a'*40)['a'*40]
        # Catalan and Subset Sum both name their statement Statement.lean; each profile gets its own reviewed bytes.
        for profile in trust['profiles'].values():
            self.assertEqual(d.sha(trust['statements'][profile['challenge_file']]),profile['challenge_sha256'])
        self.assertIn('challenges/subset-sum/Statement.lean',trust['statements'])
        self.assertIn('challenges/3sat/VerifierStatement.lean',trust['statements'])
        for path in ['scripts/new.py','auto-research.md.py','auto-research-2/x.md','docs/auto-research.md']:
            with self.subTest(path=path),self.assertRaises(d.Rejected):importer([path]).trusted('a'*40)

    def test_claims_skip_tests_and_invalid_bounds(self):
        issue=self.issue();test=self.issue(1);labeled=self.issue(6);labeled['labels']=[{'name':'test'}]
        invalid=self.issue(7);invalid['body']=invalid['body'].replace('1/1000','0.001')
        flagged=self.issue(8,test_only=True)
        # An unreduced bound is a valid form, stored reduced (Lead, 2026-11-08, verifier #187: '295/1').
        unreduced=self.issue(9);unreduced['body']=unreduced['body'].replace('1/1000','2/2000')
        importer=self.collector(DiscoveryAPI([issue,test,labeled,invalid,flagged,unreduced]))
        claims=importer.collect()
        self.assertEqual(set(claims),{'direct-issue-5','direct-issue-9'})
        self.assertEqual(claims['direct-issue-9']['submission']['bound'],'1/1000')
        row,meta,_=r.row_for('direct-issue-5',claims['direct-issue-5'],'2026-10-11T00:00:00Z')
        self.assertEqual(row['tier'],'claimed');self.assertEqual(row['authors'],[dict(name='alice',url='https://github.com/alice')])
        self.assertEqual(meta['publication_date_role'],'Submission opened')

    def test_closed_issue_stays_listed_only_with_a_final_verified_result(self):
        # 2026-10-17: closing verifier issues #4/#8/#14 dropped the 3SUM leader.
        sub=d.parse_body(self.issue()['body'])
        def outcome(number,decision):
            importer=r.Importer(DiscoveryAPI())
            key=f'direct-issue-{number}'
            return importer.outcome_id(key,sub),dict(key=key,submission=sub,decision=decision,evidence={})
        previous=dict(final_states=dict([outcome(5,'lean-verified'),outcome(6,'blocked')]))
        closed=lambda number:dict(self.issue(number),state='closed')
        issues=[closed(5),closed(6),closed(7),self.issue(9)]
        api=DiscoveryAPI(issues);seen=[]
        pages=api.pages
        def record(path,params=None,key=None):
            seen.append((path,params));return pages(path,params,key)
        api.pages=record
        importer=r.Importer(api)
        claims=importer.verify(importer.discover(),previous)
        # Verified and closed stays; blocked, never-finished and closed stay off; open stays.
        self.assertEqual(set(claims),{'direct-issue-5','direct-issue-9'})
        self.assertIn((r.PREFIX+'issues',{'state':'all'}),seen)
        self.assertTrue(any('direct-issue-7: closed without a final Lean Verified result' in n for n in importer.notes))
        # A closed issue's row is the same row it had while open.
        open_claim=dict(route='issue',item=self.issue(5),submission=sub)
        self.assertEqual(r.row_for('direct-issue-5',claims['direct-issue-5'],'2026-10-11T00:00:00Z')[:2],
                         r.row_for('direct-issue-5',open_claim,'2026-10-11T00:00:00Z')[:2])
        # An upgrade of a hand claim is for Other bounds rows only (other_claims); a Big O row refuses it.
        with self.assertRaises(r.Rejected):r.row_for('direct-issue-5',open_claim,'2026-10-11T00:00:00Z',None,dict(text='t',upgrades=dict(handle='x',value='1')))
        # An edited body after closing is a new source without a final result.
        edited=closed(5);edited['body']=edited['body'].replace('1/1000','1/1001')
        importer=r.Importer(DiscoveryAPI([edited]))
        self.assertEqual(importer.verify(importer.discover(),previous),{})

    def test_a_closed_claimed_only_submission_stays_listed_by_the_bots_own_marker(self):
        # Lead, 2026-10-23 (after PR #52): the verifier closes a claimed-only submission; it stays Claimed.
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode())
        bot=lambda body:{'user':{'login':'github-actions[bot]','type':'Bot'},'body':body}
        def run(comments,closed_issue=True):
            api=DiscoveryAPI([dict(self.issue(5),state='closed' if closed_issue else 'open')])
            pages=api.pages
            api.pages=lambda path,params=None,key=None:comments if path.endswith('/comments') else pages(path,params,key)
            importer=r.Importer(api)
            return importer.verify(importer.discover(),{})
        claimed=bot(f'<!-- bos-claimed-v1 5 {digest} -->\nThis submission is listed as Claimed.')
        kept=run([claimed])
        self.assertEqual(set(kept),{'direct-issue-5'})
        row,meta,_=r.row_for('direct-issue-5',kept['direct-issue-5'],'2026-10-23T00:00:00Z')
        self.assertEqual((row['tier'],meta['proof_status']),('claimed',r.CLAIMED_ONLY_NOTE))
        # Another version's digest, or the same text from another account: not listed once closed.
        self.assertEqual(run([bot('<!-- bos-claimed-v1 5 '+'0'*64+' -->')]),{})
        self.assertEqual(run([dict(claimed,user={'login':'mallory','type':'User'})]),{})
        self.assertEqual(set(run([],closed_issue=False)),{'direct-issue-5'})  # An open issue needs no marker.

    def test_an_open_issue_with_the_bots_final_not_verified_report_is_not_listed(self):
        # Lead, 2026-10-31 (issue #89, a repository with one zip): the bot reports Not verified and leaves the
        # issue open; the author resubmits through a new issue, so the row is not listed.
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode());commit=sub['commit']
        bot=lambda body,login='github-actions[bot]',kind='Bot':{'user':{'login':login,'type':kind},'body':body}
        report=f'<!-- bos-direct-v1 5 {digest} '+'a'*64+f' -->\nNot verified for source commit `{commit}`.\n\n[Receipt and logs](https://example.test)'
        def run(comments,**item):
            api=DiscoveryAPI([dict(self.issue(5),**item)])
            pages=api.pages
            api.pages=lambda path,params=None,key=None:comments if path.endswith('/comments') else pages(path,params,key)
            importer=r.Importer(api)
            return importer.verify(importer.discover(),{}),importer
        kept,importer=run([bot(report)])
        self.assertEqual(kept,{})
        self.assertTrue(any('final result is Not verified' in note for note in importer.notes))
        self.assertEqual(set(run([bot(report.replace('\n','\r\n',1))])[0]),set(),'a CRLF body is the same report')
        # Still listed as pending: no report, another version's report, a stale report, a lookalike account, another commit.
        for comments in [[],
                         [bot(report.replace(digest,'0'*64))],
                         [bot(report+'\n\nThis result belongs to an older or closed submission. The current issue is not verified by this result.')],
                         [bot(report,'mallory','User')],
                         [bot(report.replace(commit,'f'*40))],
                         [bot(report.replace('Not verified','Lean Verified'))],
                         # A stale report with a compile error: from 2026-11-26 the sentence has its own paragraph; before,
                         # it followed the one-line quote on the same line.
                         [bot(report+'\n\nCompile error:\n\n> `` x `` \n\nThis result belongs to an older or closed submission. The current issue is not verified by this result.\n\nA pass checks')],
                         [bot(report+'\n\nCompile error:\n\n> x &#96;N&#96;This result belongs to an older or closed submission. The current issue is not verified by this result.\n\nA pass checks')]]:
            with self.subTest(comments=comments[:1]):
                self.assertEqual(set(run(comments)[0]),{'direct-issue-5'})
        # Lead, 2026-11-26: a crafted compile error that quotes a NOT_FINAL sentence does not keep a failed row listed,
        # in the current code-span quote or in the older one-line quote.
        for text in r.NOT_FINAL:
            for crafted in [report+f'\n\nCompile error:\n\n> `` {text} ``\n\nA pass checks the stated bound.',
                            report+f'\n\nCompile error:\n\n> {text}A pass checks the stated bound.\n\nTo submit a corrected proof, open a new issue.']:
                with self.subTest(crafted=crafted[-90:]):
                    self.assertEqual(run([bot(crafted)])[0],{})

    def test_a_late_claimed_only_end_that_says_not_verified_stays_listed_as_claimed(self):
        # The verifier's late claimed-only path posts a Not verified report with 'remains Claimed; no proof run
        # started', then the bos-claimed-v1 reply, and closes the issue (Reviewer, 2026-10-31).
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode())
        bot=lambda body:{'user':{'login':'github-actions[bot]','type':'Bot'},'body':body}
        report=bot(f'<!-- bos-direct-v1 5 {digest} '+'a'*64+f' -->\nNot verified for source commit `{sub["commit"]}`.\n\nThe issue or current record changed before compilation. This submission remains Claimed; no proof run started.')
        claimed=bot(f'<!-- bos-claimed-v1 5 {digest} -->\nThis submission is listed as Claimed.')
        # (issue closed, comments) -> listed: a closed one needs the bos-claimed-v1 reply; an open one is pending.
        for closed_issue,comments,listed in ((True,[report,claimed],True),(False,[report,claimed],True),(False,[report],True),(True,[report],False)):
            api=DiscoveryAPI([dict(self.issue(5),state='closed' if closed_issue else 'open')]);pages=api.pages
            api.pages=lambda path,params=None,key=None,c=comments:c if path.endswith('/comments') else pages(path,params,key)
            importer=r.Importer(api)
            with self.subTest(closed=closed_issue,comments=len(comments)):
                kept=importer.verify(importer.discover(),{})
                self.assertEqual(set(kept),{'direct-issue-5'} if listed else set())
                self.assertFalse(any('final result is Not verified' in note for note in importer.notes))

    def test_a_pending_row_links_the_commit_tree_and_a_verified_row_its_checked_file(self):
        sub=dict(d.parse_body(self.issue()['body']),source_subdir='sub/dir')
        claim=dict(route='issue',item=self.issue(5),submission=sub)
        row,meta,_=r.row_for('direct-issue-5',claim,'2026-10-31T00:00:00Z')
        tree=f"{sub['repo_url']}/tree/{sub['commit']}/sub/dir"
        self.assertEqual((row['source']['url'],meta['source_url']),(tree,tree))
        plain=dict(claim,submission=d.parse_body(self.issue()['body']))
        self.assertEqual(r.row_for('direct-issue-5',plain,'2026-10-31T00:00:00Z')[0]['source']['url'],f"{plain['submission']['repo_url']}/tree/{plain['submission']['commit']}")
        verified=dict(claim,verification=dict(checked_at='2026-10-31T00:00:00Z',receipt_path='sources/x.json',receipt_url='https://example.test',reason='ok',source_file='Solution/Main.lean'))
        self.assertEqual(r.row_for('direct-issue-5',verified,'2026-10-31T00:00:00Z')[0]['source']['url'],f"{sub['repo_url']}/blob/{sub['commit']}/sub/dir/Solution/Main.lean")

    def test_the_not_verified_verdict_is_cached_per_version_and_update_time(self):
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode())
        report=[{'user':{'login':'github-actions[bot]','type':'Bot'},'body':f'<!-- bos-direct-v1 5 {digest} '+'a'*64+f' -->\nNot verified for source commit `{sub["commit"]}`.'}]
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'direct-trust.json').write_bytes((ROOT/'direct-trust.json').read_bytes())
            def once(updated,comments):
                reads=[];api=DiscoveryAPI([dict(self.issue(5),updated_at=updated)]);pages=api.pages
                def read(path,params=None,key=None):
                    if path.endswith('/comments'):reads.append(path);return comments
                    return pages(path,params,key)
                api.pages=read
                importer=r.Importer(api,root)
                kept=importer.verify(importer.discover(),{})
                (root/'direct-submissions.json').write_text(json.dumps({'entries':{},'not_verified_cache':importer.not_verified_cache}))
                return 'direct-issue-5' in kept,len(reads)
            self.assertEqual(once('2026-10-31T10:00:00Z',report),(False,1))
            self.assertEqual(once('2026-10-31T10:00:00Z',[]),(False,0))  # cached: no read
            self.assertEqual(once('2026-10-31T11:00:00Z',[]),(True,1))  # touched: read again
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            cache={'5':dict(version=digest,updated_at='2026-10-31T10:00:00Z',not_verified=True)}
            files=r.prepare(root,{},{},'2026-10-31T12:00:00Z',{},{},None,cache)
            self.assertEqual(json.loads(files['direct-submissions.json'])['not_verified_cache'],cache)

    def test_a_closed_pr_is_kept_only_after_the_bots_claimed_only_result_for_its_head(self):
        pr=dict(number=52,state='closed',merged=False,head={'sha':'c'*40},labels=[],user={'login':'alice'})
        bot=lambda body:{'user':{'login':'github-actions[bot]','type':'Bot'},'body':body}
        layout=dict(submission=dict(d.parse_body(self.issue()['body']),repo_url='https://github.com/bigospeedrun/verifier',commit='c'*40))
        for comments,kept in [([bot('<!-- bos-pr-v2 52 '+'c'*40+' -->\nPR proof result: **claimed_only**. Bound below the record.')],True),
                              ([bot('<!-- bos-pr-v2 52 '+'c'*40+' -->\nPR proof result: **keep_open**. Receipt run mismatch.')],False),
                              ([bot('<!-- bos-pr-v2 52 '+'d'*40+' -->\nPR proof result: **claimed_only**.')],False)]:
            api=DiscoveryAPI([],[pr])
            pages=api.pages
            api.pages=lambda path,params=None,key=None,comments=comments:comments if path.endswith('/comments') else pages(path,params,key)
            with patch.object(r,'inspect_pr',return_value=layout):
                claims=r.Importer(api).discover()
            self.assertEqual('direct-pr-52' in claims,kept)
            if kept:self.assertEqual((claims['direct-pr-52']['closed'],claims['direct-pr-52']['claimed_only']),(True,True))

    def test_inspect_pr_runs_once_per_pr_version_and_base(self):
        # 2026-11-12: every pr-submission artifact read its PR again (about ten requests each), and the step passed 14 min.
        pr=dict(number=52,head={'sha':'c'*40},base={'sha':'a'*40},changed_files=2)
        layout=dict(submission=dict(bound='1'))
        importer=r.Importer(DiscoveryAPI([],[]))
        with patch.object(r,'inspect_pr',return_value=layout) as inspect:
            for base in [None,'a'*40,None]:self.assertEqual(importer.inspect(pr,base),layout)
            importer.inspect(pr,'b'*40);importer.inspect(dict(pr,head={'sha':'d'*40}))
            self.assertEqual(inspect.call_count,3)
            importer.inspect(pr)['submission']['bound']='2'
            self.assertEqual(importer.inspect(pr)['submission']['bound'],'1')  # a copy: callers cannot change the cache
        with patch.object(r,'inspect_pr',side_effect=d.Rejected('Wrong PR base')) as inspect:
            other=dict(pr,number=53)
            for _ in range(2):
                with self.assertRaises(d.Rejected):importer.inspect(other)
            self.assertEqual(inspect.call_count,1)

    def test_prefetch_serves_the_same_reads_and_a_failure_falls_back(self):
        # 2026-11-12: 435 artifact and 233 run reads in order took the step past 14 min; they now run in parallel first.
        calls=[]
        class API(DiscoveryAPI):
            def get(self,path,limit=None):
                calls.append(path)
                if path.endswith('/7/zip'):raise r.GitHubError(500)
                return b'zip:'+path.encode()
            def json(self,path,params=None):
                calls.append(path);return {'id':int(path.rsplit('/',1)[1])}
        importer=r.Importer(API([],[]))
        importer.prefetch([('zip',5),('zip',7),('run',9),('zip',5)])
        self.assertEqual(sorted(calls),sorted([r.PREFIX+'actions/artifacts/5/zip',r.PREFIX+'actions/artifacts/7/zip',r.PREFIX+'actions/runs/9']))
        calls.clear()
        self.assertEqual(importer.artifact({'id':5}),b'zip:'+(r.PREFIX+'actions/artifacts/5/zip').encode())
        self.assertEqual(importer.run(9),{'id':9})
        self.assertEqual(calls,[])  # both came from the prefetch
        with self.assertRaises(r.GitHubError):importer.artifact({'id':7})  # not prefetched: read again in order, fails as before
        self.assertEqual(calls,[r.PREFIX+'actions/artifacts/7/zip'])

    def test_prefetch_json_and_inspect_serve_the_reads_in_order(self):
        # 2026-12-02: the PR objects, issue source commits and PR inspections in order took the step to 13.5 of its 14 min.
        calls=[]
        class API(DiscoveryAPI):
            def json(self,path,params=None):
                calls.append(path)
                if path.endswith('/8'):raise r.GitHubError(404)
                return {'path':path}
        importer=r.Importer(API([],[]))
        importer.prefetch([('json','a/1'),('json','a/8'),('json','a/1')])
        self.assertEqual(sorted(calls),['a/1','a/8'])
        calls.clear()
        self.assertEqual(importer.fetched_json('a/1'),{'path':'a/1'})
        self.assertEqual(calls,[])
        with self.assertRaises(r.GitHubError):importer.fetched_json('a/8')  # a failed prefetch: read again in order, fails as before
        self.assertEqual(calls,['a/8'])
        pr={'number':52,'head':{'sha':'1'*40},'base':{'sha':'2'*40}}
        with patch.object(r,'inspect_pr',side_effect=lambda api,item,base=None:{'pr':item['number'],'base':base}) as inspect:
            importer.prefetch_inspect([(pr,'3'*40),(pr,'3'*40),(dict(pr,number=53),None)])
            self.assertEqual(inspect.call_count,2)
            self.assertEqual(importer.inspect(pr,'3'*40),{'pr':52,'base':'3'*40})
            self.assertEqual(inspect.call_count,2)  # from the prefetch
        with patch.object(r,'inspect_pr',side_effect=d.Rejected('Wrong PR base')) as inspect:
            importer.prefetch_inspect([(dict(pr,number=54),None)])
            with self.assertRaises(d.Rejected):importer.inspect(dict(pr,number=54))  # the prefetched failure is the answer
            self.assertEqual(inspect.call_count,1)

    def test_the_claimed_only_verdict_is_cached_per_version_and_update_time(self):
        # Lead, 2026-10-23: the site read the comments of every closed unmerged PR each hour.
        pr=dict(number=52,state='closed',merged=False,head={'sha':'c'*40},labels=[],user={'login':'alice'},updated_at='2026-10-23T20:00:00Z')
        bot=lambda body:{'user':{'login':'github-actions[bot]','type':'Bot'},'body':body}
        layout=dict(submission=dict(d.parse_body(self.issue()['body']),repo_url='https://github.com/bigospeedrun/verifier',commit='c'*40))
        report=[bot('<!-- bos-pr-v2 52 '+'c'*40+' -->\nPR proof result: **claimed_only**. Bound below the record.')]
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'direct-trust.json').write_bytes((ROOT/'direct-trust.json').read_bytes())
            def discover(item,comments):
                reads=[];api=DiscoveryAPI([],[item]);pages=api.pages
                def read(path,params=None,key=None):
                    if path.endswith('/comments'):reads.append(path);return comments
                    return pages(path,params,key)
                api.pages=read
                importer=r.Importer(api,root)
                with patch.object(r,'inspect_pr',return_value=layout):claims=importer.discover()
                (root/'direct-submissions.json').write_text(json.dumps({'entries':{},'claimed_only_cache':importer.claimed_cache}))
                return 'direct-pr-52' in claims,len(reads)
            self.assertEqual(discover(pr,report),(True,1))
            self.assertEqual(discover(pr,[]),(True,0))  # cached: no read
            self.assertEqual(discover(dict(pr,updated_at='2026-10-23T21:00:00Z'),[]),(False,1))  # touched: read again
            self.assertEqual(discover(dict(pr,updated_at='2026-10-23T22:00:00Z'),report),(True,1))
            self.assertEqual(discover(dict(pr,updated_at='2026-10-23T22:00:00Z',head={'sha':'d'*40}),report),(False,1))  # another head
        # prepare() writes the cache into direct-submissions.json.
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            cache={'52':dict(version='c'*40,updated_at='2026-10-23T20:00:00Z',claimed_only=True)}
            ready={'60':dict(ready_checked='2026-12-30T09:31:00Z',ready_at='2026-12-30T09:30:00Z')}
            files=r.prepare(root,{},{},'2026-10-23T22:00:00Z',{},{},cache,None,ready)
            state=json.loads(files['direct-submissions.json'])
            self.assertEqual((state['claimed_only_cache'],state['ready_cache']),(cache,ready))

    def test_a_listing_without_a_known_submission_keeps_the_previous_bundle(self):
        # 2026-10-22 16:18Z: GitHub listed no verifier issue for one read; the refresh dropped 13 rows,
        # among them the 3SUM leader direct-issue-18, and the receipt page test failed the hourly run.
        pr=dict(number=6,state='closed',merged=False,labels=[],head={'sha':'a'*40},user={'login':'alice'},
                created_at='2026-10-10T12:00:00Z',html_url='https://github.com/bigospeedrun/verifier/pull/6')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'direct-trust.json').write_bytes((ROOT/'direct-trust.json').read_bytes())
            entries={'direct-issue-5':dict(route='issue'),'direct-pr-6':dict(route='pull_request')}
            (root/'direct-submissions.json').write_text(json.dumps(dict(schema_version=1,entries=entries,final_states={})))
            for issues in ([],[dict(number=6,pull_request={})]):
                with self.subTest(issues=issues),self.assertRaisesRegex(ValueError,r'1 known submission.*direct-issue-5.*preserve previous data'):
                    r.Importer(DiscoveryAPI(issues,[pr]),root).collect()
            # Listed again (open or closed): the usual reading, no error.
            self.assertEqual(set(r.Importer(DiscoveryAPI([self.issue(5)],[pr]),root).collect()),{'direct-issue-5'})
            self.assertEqual(r.Importer(DiscoveryAPI([dict(self.issue(5),state='closed')],[pr]),root).collect(),{})

    def test_verification_state_marks_pending_failed_and_passed_direct_rows(self):
        # Nil, 2026-10-23: the records feed holds a direct claim's post until its verification ends.
        sub=d.parse_body(self.issue()['body']);claim=dict(route='issue',item=self.issue(),submission=sub)
        outcome=lambda decision:{'direct-issue-5:'+d.sha(d.canonical(sub).encode()):dict(key='direct-issue-5',submission=sub,decision=decision,evidence={})}
        self.assertEqual(r.verification_state('direct-issue-5',claim,{}),'pending')
        for decision in ('blocked','rejected'):
            self.assertEqual(r.verification_state('direct-issue-5',claim,outcome(decision)),'failed')
        self.assertEqual(r.verification_state('direct-issue-5',claim,outcome('lean-verified')),'pending')
        self.assertEqual(r.verification_state('direct-issue-5',claim,outcome('held')),'held')
        labelled=dict(claim,item=dict(self.issue(),labels=[{'name':'verification-needs-review'}]))
        self.assertEqual(r.verification_state('direct-issue-5',labelled,{}),'held')
        self.assertEqual(r.verification_state('direct-issue-5',dict(claim,verification={'receipt_path':'x'}),{}),'passed')
        # An edited submission is a new source: an old failure does not mark it.
        edited=dict(claim,submission=dict(sub,bound='1/1001'))
        self.assertEqual(r.verification_state('direct-issue-5',edited,outcome('blocked')),'pending')
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            files=r.prepare(root,{'direct-issue-5':claim},{},'2026-10-11T00:00:00Z',outcome('blocked'))
            meta=json.loads(files['exact-dft.json'])['record_metadata']['direct-issue-5']
            self.assertEqual(meta['verification'],'failed')

    def sssp_claim(self,bound,number=140,proof=True):
        body=self.issue()['body'].replace('### Problem\n\ndft','### Problem\n\ndirected-sssp').replace('1/1000',bound)
        sub=d.parse_body(body)
        verification=dict(checked_at='2026-11-04T00:00:00Z',receipt_path=f'sources/direct-issue-{number}-receipt.json',
            receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/1',reason='Lean and nanoda passed; permitted-axiom audit passed') if proof else None
        return dict(route='issue',item=dict(self.issue(number),body=body),submission=sub,**({'verification':verification} if proof else {}))

    def sssp_board(self,claims):
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            files=r.prepare(root,claims,{},'2026-11-04T00:00:00Z')
            return json.loads(files['directed-sssp.json']) if 'directed-sssp.json' in files else None

    def test_a_directed_sssp_result_is_a_row_of_its_board(self):
        # Opened 2026-11-03: the bound "D ; T" stays text (data/sssp.py), as the verifier's parse_sssp.
        claim=self.sssp_claim('n ; n log^1/2')
        self.assertEqual(claim['submission']['bound'],'n ; n log^1/2')
        row,meta,_=r.row_for('direct-issue-140',claim,'2026-11-04T00:00:00Z')
        self.assertEqual((row['score'],row['tier'],meta['comparison_key']),('n ; n log^1/2','verified','directed-sssp/comparison-addition-sparse/v1'))
        board=self.sssp_board({'direct-issue-140':claim})
        self.assertEqual([x['id'] for x in board['records']][-1],'direct-issue-140')
        self.assertEqual(board['record_metadata']['direct-issue-140']['verification'],'passed')

    def test_a_directed_sssp_claim_worse_than_the_classic_at_its_density_is_not_listed(self):
        # The classic O(m + n log n) is n^2 at D = n^2 and n log n at D = n (Lead, 2026-11-02: only a Lean Verified
        # row may be worse than the classic bound).
        doc=json.loads((ROOT/'directed-sssp.json').read_text())
        self.assertEqual([r.worse_than_classic(doc,b) for b in ['n ; n log','n ; n log loglog','n^2 ; n^2','n^2 ; n^2 log']],[False,True,False,True])
        self.assertIsNone(self.sssp_board({'direct-issue-141':self.sssp_claim('n^2 ; n^2 log',141,proof=False)}))
        board=self.sssp_board({'direct-issue-141':self.sssp_claim('n^2 ; n^2 log',141)})
        self.assertIn('direct-issue-141',[x['id'] for x in board['records']])

    def test_a_directed_sssp_form_bound_is_refused_outside_the_normal_form(self):
        for bound in ['n^2 ; n^3','n ; n^3','1/2','n log^0.75 ; n']:
            with self.subTest(bound=bound),self.assertRaises(ValueError):
                d.normalize(dict(self.sssp_claim('n ; n log')['submission'],bound=bound))

    def test_the_directed_sssp_target_is_the_verifiers(self):
        # The C-HD row's generated challenge (verifier challenges/directed-sssp/CHDRow.lean, sha256 b9569dae) is the
        # statement plus the target that the verifier writes from the five exponents.
        base=(ROOT/'direct-fixtures/SsspVerifierStatement.lean').read_bytes()
        sub=self.sssp_claim('n log^3/4 ; n log^11/12')['submission']
        self.assertEqual(d.sha(base),'cf5752049bcffcdbd9f2368cac10a57fc392881d2754a5fa60e7741519d2a6ca')
        self.assertEqual(d.sha(d.challenge_bytes(sub,base)),'b9569daeed41b0394a8a0ec10bd40fa15d005fef8afb1abfa2f77a52f7d27ab0')
        self.assertTrue(d.challenge_bytes(dict(sub,bound='n log ; n log^2 loglog^-7'),base).endswith(
            'Bound ((1 : ℚ) / 1) ((1 : ℚ) / 1) ((1 : ℚ) / 1) ((2 : ℚ) / 1) ((-7 : ℚ) / 1) := by\n  sorry\n'.encode()))

    def test_a_3sat_result_is_a_row_of_the_3sat_board(self):
        # 3-SAT (verifier task 07840cc3, check chain): a direct result is a row of data/3sat.json. A larger alpha is
        # better, so a Lean Verified 51/100 leads the board and gates the next run.
        body=self.issue()['body'].replace('### Problem\n\ndft','### Problem\n\n3sat').replace('1/1000','51/100')
        sub=d.parse_body(body);self.assertEqual((sub['problem'],sub['bound']),('3sat','51/100'))
        proof=dict(checked_at='2026-11-15T00:00:00Z',receipt_path='sources/direct-issue-300-receipt.json',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/1',reason='Lean and permitted-axiom audit passed; nanoda incomplete: not_run_chain')
        claim=dict(route='issue',item=dict(self.issue(300),body=body),submission=sub,verification=proof)
        row,meta,_=r.row_for('direct-issue-300',claim,'2026-11-15T00:00:00Z')
        self.assertEqual((row['score'],row['tier'],meta['comparison_key']),('51/100','verified','3sat/randomized-bit-model/v1'))
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            files=r.prepare(root,{'direct-issue-300':claim},{},'2026-11-15T00:00:00Z')
            board=json.loads(files['3sat.json'])
            self.assertEqual(board['record_metadata']['direct-issue-300']['verification'],'passed')
            self.assertEqual([x['id'] for x in board['records']][-1],'direct-issue-300')
            for slug in ['exact-dft','3sum','apsp','subset-sum']:self.assertNotIn(slug+'.json',files)
            self.assertEqual(json.loads(files['direct-other.json'])['boards'],{})
            gate=d.current_record_gate('3sat',files['3sat.json'],'b'*40,'2026-11-15T00:00:00Z')
            self.assertEqual((gate['score'],gate['leader_ids'],gate['any_lean_verified_at_bound']),('51/100',['direct-issue-300'],True))
            self.assertFalse(d.qualifies_for_run(sub,gate))
            self.assertTrue(d.qualifies_for_run(dict(sub,bound='13/25'),gate))

    def test_a_subset_sum_result_is_a_row_of_the_subset_sum_board(self):
        # Opened 2026-11-01 (verifier #94): a direct Subset Sum result is a board row, as on 3SUM, not an Other bounds claim.
        body=self.issue()['body'].replace('### Problem\n\ndft','### Problem\n\nsubset-sum').replace('1/1000','12/25')
        sub=d.parse_body(body);self.assertEqual((sub['problem'],sub['bound']),('subset-sum','12/25'))
        proof=dict(checked_at='2026-11-01T00:00:00Z',receipt_path='sources/direct-issue-99-receipt.json',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/1',reason='Lean and nanoda passed; permitted-axiom audit passed')
        claim=dict(route='issue',item=dict(self.issue(99),body=body),submission=sub,verification=proof)
        row,meta,_=r.row_for('direct-issue-99',claim,'2026-11-01T00:00:00Z')
        self.assertEqual((row['score'],row['tier'],meta['comparison_key']),('12/25','verified','subset-sum/randomized-word-ram/v1'))
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            files=r.prepare(root,{'direct-issue-99':claim},{},'2026-11-01T00:00:00Z')
            board=json.loads(files['subset-sum.json'])
            self.assertEqual(board['record_metadata']['direct-issue-99']['verification'],'passed')
            self.assertEqual([x['id'] for x in board['records']][-1],'direct-issue-99')
            for slug in ['exact-dft','3sum','apsp']:self.assertNotIn(slug+'.json',files)
            self.assertEqual(json.loads(files['direct-other.json'])['boards'],{})
            # The record gate reads the row (lower is better): 12/25 leads, so 12/25 again does not qualify, 47/100 does.
            gate=d.current_record_gate('subset-sum',files['subset-sum.json'],'b'*40,'2026-11-01T00:00:00Z')
            self.assertEqual((gate['score'],gate['leader_ids'],gate['any_lean_verified_at_bound']),('12/25',['direct-issue-99'],True))
            self.assertFalse(d.qualifies_for_run(sub,gate))
            self.assertTrue(d.qualifies_for_run(dict(sub,bound='47/100'),gate))

    def test_a_subset_sum_bound_worse_than_classic_is_listed_only_when_lean_verified(self):
        # Nil ruling 2026-11-02 (verifier #94): the best Lean Verified bound is listed even above the classical 1/2 (a
        # stepping stone). The lead, 2026-11-02: Lean Verified rows only; a Claimed 4/5 (open, or closed claimed-only) is not listed.
        def claim(number,bound,proof):
            body=self.issue()['body'].replace('### Problem\n\ndft','### Problem\n\nsubset-sum').replace('1/1000',bound)
            item=dict(self.issue(number),body=body)
            return dict(route='issue',item=item,submission=d.parse_body(body),**({'verification':proof} if proof else {}))
        proof=dict(checked_at='2026-11-02T00:00:00Z',receipt_path='sources/direct-issue-99-receipt.json',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/1',reason='Lean and nanoda passed; permitted-axiom audit passed')
        claims={'direct-issue-99':claim(99,'3/4',proof),'direct-issue-100':claim(100,'4/5',None),
                'direct-issue-101':dict(claim(101,'4/5',None),closed=True,claimed_only=True,review_note=r.CLAIMED_ONLY_NOTE),
                'direct-issue-102':claim(102,'1/2',None),'direct-issue-103':claim(103,'12/25',None)}
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            board=json.loads(r.prepare(root,claims,{},'2026-11-02T00:00:00Z')['subset-sum.json'])
            listed={x['id']:x['tier'] for x in board['records'] if x['id'].startswith('direct-')}
            # A tie with the classical 1/2 is not worse, so its Claimed row is listed, as is a Claimed 12/25.
            self.assertEqual(listed,{'direct-issue-99':'verified','direct-issue-102':'claimed','direct-issue-103':'claimed'})
        doc=fixtures['subset-sum']
        self.assertEqual([r.worse_than_classic(doc,b) for b in ['4/5','3/4','1/2','12/25']],[True,True,False,False])
        self.assertEqual([r.worse_than_classic(fixtures['exact-dft'],b) for b in ['0','1/1000']],[False,False])

    def test_a_final_result_of_an_unfinished_run_is_checked_with_the_jobs_of_its_attempt(self):
        # Lead, 2026-11-02 (run 41393097953): the refresh reads the jobs of the run attempt only for a final result of a
        # run that is still in progress, once per attempt, and gives them to validate_result.
        reads=[];seen=[]
        result=dict(id=11,name='direct-submission-77-1-5',expired=False);proof=dict(id=12,name='verifier-receipt-and-logs-77-1-5',expired=False)
        env=dict(schema_version=1,issue_number=5,run_id='77',receipt_artifact={'id':12})
        class API(DiscoveryAPI):
            def pages(self,path,params=None,key=None):
                if path.endswith('/actions/artifacts'):return [result,proof]
                if '/jobs' in path:reads.append((path,key));return [{'name':'select'}]
                return super().pages(path,params,key)
            def get(self,path,limit=None):return b'zip'
        for status,jobs in [('in_progress',[{'name':'select'}]),('completed',None)]:
            reads.clear();seen.clear()
            importer=r.Importer(API([self.issue()]))
            importer.runs[77]=dict(id=77,run_attempt=1,head_sha='a'*40,status=status)
            claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
            def validate(*args,**kwargs):seen.append(kwargs['jobs']);raise d.Rejected('stop')
            with patch.object(r,'archive_members',return_value={'direct-submission.json':json.dumps(env).encode()}), \
                 patch.object(importer,'trusted'),patch.object(r,'validate_result',side_effect=validate):
                importer.verify({'direct-issue-5':claim},{})
            with self.subTest(status=status):
                self.assertEqual(seen,[jobs])
                self.assertEqual(reads,[('repos/bigospeedrun/verifier/actions/runs/77/attempts/1/jobs','jobs')] if jobs else [])
                if jobs:
                    importer.jobs(importer.runs[77]);self.assertEqual(len(reads),1)  # once per attempt

    def test_a_check_that_ran_out_of_time_keeps_the_row_claimed_and_a_real_failure_drops_it(self):
        # Lead, 2026-11-02 (verifier #99): a timeout is not a verdict, and a setup that failed before the proof check
        # (rerun 41494392206) is our failure. The verifier's 'Not verified' reply is the same for all of them.
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode())
        report=[{'user':{'login':'github-actions[bot]','type':'Bot'},'body':f'<!-- bos-direct-v1 5 {digest} '+'a'*64+f' -->\nNot verified for source commit `{sub["commit"]}`.\nReason: the proof check ran out of time.'}]
        class API(DiscoveryAPI):
            def pages(self,path,params=None,key=None):
                return report if path.endswith('/comments') else super().pages(path,params,key)
        outcomes={};finals={}
        for decision in ['timeout','setup','chain','tools','pending']:
            importer=r.Importer(API([self.issue()]))
            claim=dict(route='issue',item=self.issue(),submission=sub)
            importer.retain_outcome('direct-issue-5',claim,'final',dict(decision=decision),{'marker':decision})
            kept=importer.verify({'direct-issue-5':claim},dict(final_states=copy.deepcopy(importer.final_states)))
            outcomes[decision]=kept.get('direct-issue-5');finals[decision]=copy.deepcopy(importer.final_states)
        self.assertIsNone(outcomes['pending'])  # a real failure: not listed, as before
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        for decision,note in [('timeout',r.TIMEOUT_NOTE),('setup',r.SETUP_NOTE),('chain',r.CHAIN_NOTE),('tools',r.TOOLS_NOTE)]:
            with self.subTest(decision=decision):
                listed,final=outcomes[decision],finals[decision]
                self.assertEqual((listed.get('verification'),listed['review_note']),(None,note))
                row,meta,_=r.row_for('direct-issue-5',listed,'2026-11-02T11:00:00Z')
                self.assertEqual((row['tier'],meta['site_tier'],meta['proof_status']),('claimed','claimed',note))
                self.assertNotIn('rerun_status',row)
                # Feed state failed: the records feed never posts it (records-feed.ts), also when it comes back after a drop.
                self.assertEqual(r.verification_state('direct-issue-5',listed,final),'failed')
                with tempfile.TemporaryDirectory() as temp:
                    root=Path(temp)
                    for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
                    (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
                    board=json.loads(r.prepare(root,{'direct-issue-5':listed},{},'2026-11-02T11:00:00Z',final)['exact-dft.json'])
                    self.assertEqual((board['record_metadata']['direct-issue-5']['verification'],board['record_metadata']['direct-issue-5']['proof_status']),('failed',note))
                # After a restart (no artifact read), the saved outcome keeps the status.
                again=r.Importer(API([self.issue()]))
                claim=dict(route='issue',item=self.issue(),submission=sub)
                self.assertEqual(again.verify({'direct-issue-5':claim},dict(final_states=final))['direct-issue-5']['review_note'],note)

    def test_a_setup_failure_never_replaces_a_result_and_the_next_real_result_wins(self):
        # Lead, 2026-11-02: a setup failure is no result. Results apply oldest first (verify()), so the newest real one wins.
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode())
        report=[{'user':{'login':'github-actions[bot]','type':'Bot'},'body':f'<!-- bos-direct-v1 5 {digest} '+'a'*64+f' -->\nNot verified for source commit `{sub["commit"]}`.\nReason: the verifier setup failed before the proof check.'}]
        class API(DiscoveryAPI):
            def pages(self,path,params=None,key=None):
                return report if path.endswith('/comments') else super().pages(path,params,key)
        def listed(*decisions):
            importer=r.Importer(API([self.issue()]))
            claim=dict(route='issue',item=self.issue(),submission=sub)
            for decision in decisions:
                importer.retain_outcome('direct-issue-5',claim,'final',dict(decision=decision),{'marker':decision})
            kept=importer.verify({'direct-issue-5':claim},dict(final_states=copy.deepcopy(importer.final_states)))
            return kept.get('direct-issue-5'),importer.final_states
        # After a real failure, a setup failure of a rerun keeps the failure: not listed.
        self.assertIsNone(listed('pending','setup')[0])
        # After a timeout, the timeout stays.
        row,final=listed('timeout','setup')
        self.assertEqual((row['review_note'],[s['decision'] for s in final.values()]),(r.TIMEOUT_NOTE,['timeout']))
        # A Lean Verified result stays.
        row,final=listed('lean-verified','setup')
        self.assertEqual((row['verification'],[s['decision'] for s in final.values()]),({'marker':'lean-verified'},['lean-verified']))
        # A real result after a setup failure replaces it.
        self.assertIsNone(listed('setup','pending')[0])
        self.assertEqual(listed('setup','lean-verified')[0]['verification'],{'marker':'lean-verified'})
        self.assertEqual(listed('setup','timeout')[0]['review_note'],r.TIMEOUT_NOTE)

    def test_a_draft_verifier_pr_created_from_5270_on_is_not_a_claim_until_ready(self):
        pr=dict(number=60,state='open',merged=False,draft=True,labels=[],head={'sha':'a'*40},user={'login':'alice'},created_at='2026-10-24T00:00:00Z',updated_at='2026-10-24T00:00:00Z',html_url='https://github.com/bigospeedrun/verifier/pull/60')
        sub=dict(d.parse_body(self.issue()['body']),source_subdir='submissions/dft/alice-proof')
        with patch.object(r,'inspect_pr',return_value={'submission':sub}):
            importer=self.collector(DiscoveryAPI(prs=[pr]))
            self.assertEqual(importer.collect(),{})
            self.assertTrue(any('Draft PR #60' in n for n in importer.notes))
            self.assertIn('direct-pr-60',self.collector(DiscoveryAPI(prs=[dict(pr,draft=False)])).collect())
            # An older draft is read as before.
            self.assertIn('direct-pr-60',self.collector(DiscoveryAPI(prs=[dict(pr,created_at='2026-10-20T00:00:00Z')])).collect())

    def test_a_former_draft_pr_dates_at_its_last_ready_for_review_event(self):
        # Lead, 2026-12-29: a draft is not a claim, and the date decides between equal bounds.
        created,ready='2026-12-29T01:00:00Z','2026-12-30T09:30:00Z'
        pr=dict(number=60,state='open',merged=False,draft=False,labels=[],head={'sha':'a'*40},user={'login':'alice'},created_at=created,
                updated_at='2026-12-30T09:31:00Z',html_url='https://github.com/bigospeedrun/verifier/pull/60')
        sub=dict(d.parse_body(self.issue()['body']),source_subdir='submissions/dft/alice-proof')
        events=[{'event':'ready_for_review','created_at':'2026-12-29T05:00:00Z'},{'event':'convert_to_draft','created_at':'2026-12-29T06:00:00Z'},
                {'event':'ready_for_review','created_at':ready},{'event':'labeled','created_at':'2026-12-30T09:31:00Z'}]
        reads=[]
        class API(DiscoveryAPI):
            def __init__(self,prs,events):super().__init__(prs=prs);self.events=events
            def pages(self,path,params=None,key=None):
                if path.endswith('/timeline'):reads.append(path);return self.events
                return super().pages(path,params,key)
        def collect(item,events,cache=None):
            importer=self.collector(API([item],events));importer.ready_seen=cache or {}
            claims=importer.collect();reads_now=list(reads);reads.clear()
            return claims['direct-pr-60'],importer.ready_cache,reads_now
        with patch.object(r,'inspect_pr',return_value={'submission':sub}):
            claim,cache,read=collect(pr,events)
            self.assertEqual(read,['repos/bigospeedrun/verifier/issues/60/timeline'])
            self.assertEqual(cache,{'60':dict(ready_checked=pr['updated_at'],ready_at=ready)})
            row,meta,files=r.row_for('direct-pr-60',claim,'2026-12-30T10:00:00Z')
            self.assertEqual((row['submitted_at'],row['upstream_status_at'],meta['publication_date']),(ready,)*3)
            self.assertEqual(meta['publication_date_role'],'Submission ready for review')
            # The snapshot keeps both times, and the PR object keeps the creation time that a receipt names.
            snapshot=json.loads(files['sources/direct-pr-60-submission.json'])
            self.assertEqual((snapshot['created_at'],snapshot['ready_at'],claim['item']['created_at']),(created,ready,created))
            # An untouched PR costs no second read; a changed one is read again.
            again,kept,read=collect(pr,[],cache)
            self.assertEqual((again['ready_at'],kept,read),(ready,cache,[]))
            self.assertEqual(len(collect(dict(pr,updated_at='2026-12-31T00:00:00Z'),events,cache)[2]),1)
            # Never a draft: the creation time, and a snapshot as before.
            plain,cache,_=collect(pr,[{'event':'labeled','created_at':ready}])
            row,meta,files=r.row_for('direct-pr-60',plain,'2026-12-30T10:00:00Z')
            self.assertEqual((row['submitted_at'],meta['publication_date'],meta['publication_date_role']),(created,created,'Submission opened'))
            self.assertNotIn('ready_at',json.loads(files['sources/direct-pr-60-submission.json']))
            self.assertEqual(cache,{'60':dict(ready_checked=pr['updated_at'],ready_at=None)})
            # Before the draft rule (refresh.DRAFT_SINCE): no read.
            self.assertEqual(collect(dict(pr,created_at='2026-10-12T00:00:00Z'),events)[1:],({},[]))

    def test_open_pr_claim_and_closed_unmerged_drop(self):
        pr=dict(number=6,state='open',merged=False,labels=[],head={'sha':'a'*40},user={'login':'alice'},created_at='2026-10-10T12:00:00Z',html_url='https://github.com/bigospeedrun/verifier/pull/6')
        sub=dict(d.parse_body(self.issue()['body']),source_subdir='submissions/dft/alice-proof')
        with patch.object(r,'inspect_pr',return_value={'submission':sub}):
            self.assertIn('direct-pr-6',self.collector(DiscoveryAPI(prs=[pr])).collect())
            pr['state']='closed'
            self.assertEqual(self.collector(DiscoveryAPI(prs=[pr])).collect(),{})

    def test_reviewed_credit_note_survives_the_hourly_rebuild(self):
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        docs={slug:fixtures[slug] for slug in r.SLUGS.values()}
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        note=dict(predecessor='https://github.com/bigospeedrun/verifier/issues/3',text='Same proof as an earlier submission.')
        row,meta,_=r.row_for('direct-issue-5',claim,'2026-10-11T00:00:00Z',None,note)
        self.assertEqual(row['predecessors'],[note['predecessor']]);self.assertEqual(meta['credit_note'],note['text'])
        plain_row,plain_meta,_=r.row_for('direct-issue-5',claim,'2026-10-11T00:00:00Z')
        self.assertEqual(plain_row['predecessors'],[]);self.assertNotIn('credit_note',plain_meta)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug,doc in docs.items():(root/(slug+'.json')).write_bytes(r.json_bytes(doc))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            (root/'direct-notes.json').write_text(json.dumps({'schema_version':1,'notes':{'direct-issue-5':note}}))
            first=r.prepare(root,{'direct-issue-5':claim},{},'2026-10-11T00:00:00Z')
            for path,raw in first.items():
                dest=root/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
            for hour in ('01','02'):
                again=r.prepare(root,{'direct-issue-5':claim},{},f'2026-10-11T{hour}:00:00Z')
                self.assertNotIn('exact-dft.json',again,'a rebuild with the same claim must not drop or change the note')
            board=json.loads((root/'exact-dft.json').read_text())
            kept=next(x for x in board['records'] if x['id']=='direct-issue-5')
            self.assertEqual(kept['predecessors'],[note['predecessor']])
            self.assertEqual(board['record_metadata']['direct-issue-5']['credit_note'],note['text'])

    def test_a_note_without_a_predecessor_gives_a_row_with_none(self):
        # 2026-11-02: the 3SUM row direct-issue-4 builds on Anthropic's formalization, which is not a verifier issue or PR.
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        row,meta,_=r.row_for('direct-issue-5',claim,'2026-10-11T00:00:00Z',None,dict(text='Built on a formalization outside the verifier.'))
        self.assertEqual(row['predecessors'],[]);self.assertEqual(meta['credit_note'],'Built on a formalization outside the verifier.')

    def test_a_note_predecessor_is_optional_but_a_repository_url_is_not_one(self):
        from direct_note_rules import predecessor_ok
        self.assertTrue(predecessor_ok(dict(text='x')))
        self.assertTrue(predecessor_ok(dict(text='x',predecessor='https://github.com/bigospeedrun/verifier/issues/3')))
        self.assertTrue(predecessor_ok(dict(text='x',predecessor='https://github.com/bigospeedrun/verifier/pull/41')))
        self.assertFalse(predecessor_ok(dict(text='x',predecessor='https://github.com/anthropics/formal-math')))
        self.assertFalse(predecessor_ok(dict(text='x',predecessor='')))
        self.assertNotIn('predecessor',json.loads((ROOT/'direct-notes.json').read_text())['notes']['direct-issue-4'])

    def test_withdrawn_submission_has_no_row_on_any_rebuild_and_keeps_its_state(self):
        # 2026-10-23: the submitter of three merged DFT PRs withdrew them. The refresh reads each claim every hour, so a
        # row removed by hand would come back unless the reviewed list in data/direct-notes.json keeps it out.
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        docs={slug:fixtures[slug] for slug in r.SLUGS.values()}
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug,doc in docs.items():(root/(slug+'.json')).write_bytes(r.json_bytes(doc))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            def rebuild(hour):
                files=r.prepare(root,{'direct-issue-5':claim},{},f'2026-10-11T{hour}:00:00Z')
                for path,raw in files.items():
                    dest=root/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
                return files
            rows=lambda:[x['id'] for x in json.loads((root/'exact-dft.json').read_text())['records']]
            rebuild('00')
            self.assertIn('direct-issue-5',rows())
            (root/'direct-notes.json').write_text(json.dumps({'schema_version':1,'notes':{},'withdrawn':{'direct-issue-5':'Withdrawn by its submitter.'}}))
            first=rebuild('01')
            self.assertIn('exact-dft.json',first);self.assertNotIn('direct-issue-5',rows())
            self.assertNotIn('direct-issue-5',json.loads((root/'exact-dft.json').read_text())['record_metadata'])
            for hour in ('02','03'):
                self.assertNotIn('exact-dft.json',rebuild(hour),'a later read of the same claim must not bring the row back')
            self.assertNotIn('direct-issue-5',rows())
            # The claim and its verification stay in the saved state, so the importer still knows the submission.
            self.assertIn('direct-issue-5',json.loads((root/'direct-submissions.json').read_text())['entries'])

    def test_lead_hold_lists_no_row_until_the_entry_is_removed(self):
        # Lead, 2026-12-17 (verifier#397): a pending claim held in review-decisions.json had no result yet, so the hold of a
        # passing result did not act and the refresh listed it as a Claimed row that led /dft. A held id has no row at all.
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        docs={slug:fixtures[slug] for slug in r.SLUGS.values()}
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        # A Lean Verified Other bounds claim (direct-other.json, not a board file), as in the average sensitivity test.
        body=('### Problem\n\naverage-sensitivity\n\n### Repository URL\n\nhttps://github.com/u/p\n\n### Commit SHA\n\n'+'a'*40+'\n\n### Bound\n\n1881/500\n')
        other=dict(route='issue',item=dict(self.issue(60),body=body),submission=d.parse_body(body),
                   verification=dict(decision='lean-verified',receipt_path='sources/direct-issue-60-1-1-final.json'))
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug,doc in docs.items():(root/(slug+'.json')).write_bytes(r.json_bytes(doc))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            def rebuild(hour):
                files=r.prepare(root,{'direct-issue-5':claim,'direct-issue-60':other},{},f'2026-10-11T{hour}:00:00Z')
                for path,raw in files.items():
                    dest=root/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
                return files
            rows=lambda:[x['id'] for x in json.loads((root/'exact-dft.json').read_text())['records']]
            others=lambda:json.loads((root/'direct-other.json').read_text())['boards']
            hold=lambda key:dict(id=key,reason='derived; credit ruling pending',by='BOS Lead Dev',at='2026-10-11T00:30:00Z')
            (root/'review-decisions.json').write_text(json.dumps(dict(approved=[],rejected=[],holds=[hold('direct-issue-5'),hold('direct-issue-60')])))
            rebuild('01')
            self.assertNotIn('direct-issue-5',rows())
            self.assertEqual(others(),{})
            self.assertNotIn('direct-issue-5',json.loads((root/'exact-dft.json').read_text())['record_metadata'])
            self.assertIn('direct-issue-5',json.loads((root/'direct-submissions.json').read_text())['entries'])
            self.assertNotIn('exact-dft.json',rebuild('02'),'a later read of the held claim must not list it')
            (root/'review-decisions.json').write_text(json.dumps(dict(approved=[],rejected=[],holds=[])))
            self.assertIn('exact-dft.json',rebuild('03'))
            self.assertIn('direct-issue-5',rows())
            self.assertEqual([c['handle'] for c in others()['other-average-sensitivity']['claims']],['direct-issue-60'])

    def test_closed_issues_removed_and_non_direct_rows_retained(self):
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        docs={slug:fixtures[slug] for slug in r.SLUGS.values()}
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        expected={slug:([row for row in doc['records'] if not doc['record_metadata'][row['id']].get('direct_submission')],
                        {key:meta for key,meta in doc['record_metadata'].items() if not meta.get('direct_submission')})
                  for slug,doc in docs.items()}
        # Reproduce a board that already contains a direct submission, even when
        # the checked-in snapshot does not yet contain any. Empty discovery must
        # remove it rather than preserve it as part of the historical baseline.
        row,meta,_=r.row_for('direct-issue-fixture',claim,'2026-10-10T00:00:00Z')
        docs['exact-dft']['records'].append(row)
        docs['exact-dft']['record_metadata'][row['id']]=meta
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for slug,doc in docs.items():(root/(slug+'.json')).write_bytes(r.json_bytes(doc))
            (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
            first=r.prepare(root,{'direct-issue-5':claim},{},'2026-10-11T00:00:00Z')
            for path,raw in first.items():
                dest=root/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
            self.assertIn('direct-issue-5',{x['id'] for x in json.loads(first['exact-dft.json'])['records']})
            second=r.prepare(root,{}, {},'2026-10-11T01:00:00Z')
            updated=json.loads(second['exact-dft.json'])
            self.assertEqual(updated['records'],expected['exact-dft'][0])
            self.assertEqual(updated['record_metadata'],expected['exact-dft'][1])

    def test_transaction_failure_keeps_every_original_byte(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'validate.py').write_text('raise SystemExit(1)')
            (root/'3sum.json').write_text('original')
            with self.assertRaises(RuntimeError):r.transaction(root,{'3sum.json':b'changed','sources/new.json':b'{}'})
            self.assertEqual((root/'3sum.json').read_text(),'original')
            self.assertFalse((root/'sources/new.json').exists())

    def test_successful_stage_and_check_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'validate.py').write_text('')
            (root/'3sum.json').write_text('original')
            r.transaction(root,{'3sum.json':b'changed'},True)
            self.assertEqual((root/'3sum.json').read_text(),'original')
            r.transaction(root,{'3sum.json':b'changed'})
            self.assertEqual((root/'3sum.json').read_text(),'changed')

    def test_invalid_source_404_skips_but_outage_preserves_snapshot(self):
        from direct_github import GitHubError
        for status in [404,503]:
            api=DiscoveryAPI([self.issue()])
            with patch.object(api,'json',side_effect=GitHubError(status)):
                if status==404:self.assertEqual(self.collector(api).collect(),{})
                else:
                    with self.assertRaises(GitHubError):self.collector(api).collect()

    def test_a_merged_source_repository_keeps_its_row(self):
        # Verifier #94 and #104: darkhipo/subset-sum-mitm became BigO-Hunter/subset-sum, the old name answers 404, and the
        # refresh of 2026-11-27 dropped both Lean Verified rows. The commit is read in the new repository and the row links
        # it there; the submission, and so its final state and its snapshot, keeps the recorded address.
        from direct_github import GitHubError
        old='https://github.com/darkhipo/subset-sum-mitm';commit='fccd1159daf8e41f506844d4255bdebd0ccd94cc'
        body=f'### Problem\n\nsubset-sum\n\n### Repository URL\n\n{old}\n\n### Commit SHA\n\n{commit}\n\n### Bound\n\n1/2'
        api=DiscoveryAPI([dict(self.issue(104),body=body,user={'login':'darkhipo'})]);read=api.json
        def json_(path,params=None):
            if path.startswith('repos/darkhipo/'):raise GitHubError(404)
            return read(path,params)
        with patch.object(api,'json',side_effect=json_):claims=self.collector(api).collect()
        claim=claims['direct-issue-104'];self.assertEqual(claim['submission']['repo_url'],old)
        row,meta,files=r.row_for('direct-issue-104',claim,'2026-12-27T00:00:00Z')
        self.assertEqual(row['source']['url'],'https://github.com/BigO-Hunter/subset-sum/tree/'+commit)
        self.assertEqual((meta['source_url'],meta['repo']),(row['source']['url'],'BigO-Hunter/subset-sum'))
        self.assertEqual(json.loads(files['sources/direct-issue-104-submission.json'])['submission']['repo_url'],old)
        self.assertEqual(r.current_repo('https://github.com/darkhipo/snaky-nineteen'),'darkhipo/snaky-nineteen')
        # A repository that is not in the list keeps its name, and its 404 still drops the submission.
        other=DiscoveryAPI([dict(self.issue(104),body=body.replace('subset-sum-mitm','snaky-nineteen'),user={'login':'darkhipo'})])
        with patch.object(other,'json',side_effect=json_):self.assertEqual(self.collector(other).collect(),{})

    def gone(self,status,previous=None,body=None,decisions=None,receipt=True,issue=None):
        """(root, importer) whose previous bundle has issue 5 as Lean Verified with a receipt, and whose source commit answers
        `status` (an HTTP status, or an exception)."""
        from direct_github import GitHubError
        root=self.collector(DiscoveryAPI()).root;(root/'sources').mkdir()
        path='sources/direct-issue-5-77-1.json';raw=b'{"status":"passed"}';sub=d.parse_body(self.issue()['body'])
        if receipt:(root/path).write_bytes(raw)
        proof=dict(decision='lean-verified',receipt_path=path,receipt_sha256=d.sha(raw),policy_hash=d.sha(d.canonical(json.loads((root/'direct-trust.json').read_text())).encode()),
                   checked_at='2026-10-10T12:00:00Z',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/77',reason='Lean and nanoda passed',source_file='Submission.lean')
        state=dict(key='direct-issue-5',submission=sub,decision='lean-verified',evidence=proof)
        saved=dict(entries={'direct-issue-5':dict(route='issue',submission=sub,verification=proof)},final_states={'direct-issue-5:'+d.sha(d.canonical(sub).encode()):state})
        if previous:previous(saved,state)
        (root/'direct-submissions.json').write_text(json.dumps(saved))
        if decisions:(root/'review-decisions.json').write_text(json.dumps(decisions))
        api=DiscoveryAPI([issue or dict(self.issue(),**({'body':body} if body else {}))])
        error=status if isinstance(status,Exception) else GitHubError(status)
        def json_(path,params=None):raise error
        api.json=json_
        return root,r.Importer(api,root)

    def test_a_gone_source_keeps_its_lean_verified_row_and_waits_for_the_lead(self):
        # Lead, 2026-12-27: verifier #94 and #104 left the Subset Sum board because their repository was deleted. 404: no such
        # repository. 422: the repository has no such commit any more (a rewritten history).
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        kept=dict(gone_sources=[dict(id='direct-issue-5',reason='the author merged it')]);hold=dict(holds=[dict(id='direct-issue-5',reason='deleted on purpose')])
        for status,issue,decisions,waits,listed in [(404,None,None,'waits',True),(422,None,None,'waits',True),(409,None,None,'waits',True),(404,dict(self.issue(),state='closed'),None,'waits',True),
                                                    (404,None,kept,'decided',True),(404,None,hold,'decided',False)]:
            with self.subTest(status=status,decisions=decisions):
                root,importer=self.gone(status,decisions=decisions,issue=issue);claims=importer.collect()
                self.assertEqual(set(claims),{'direct-issue-5'})
                self.assertTrue(any(f'SOURCE GONE (HTTP {status})' in n for n in importer.notes))
                row,meta,_=r.row_for('direct-issue-5',claims['direct-issue-5'],'2026-12-27T00:00:00Z')
                there=dict(claims['direct-issue-5']);del there['source_gone']
                same,plain,_=r.row_for('direct-issue-5',there,'2026-12-27T00:00:00Z')
                self.assertEqual((row,meta),(same,dict(plain,source_gone=True)))
                self.assertEqual((row['tier'],row['rerun_status']['receipt_path']),('verified','sources/direct-issue-5-77-1.json'))
                for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
                (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
                files=r.prepare(root,claims,{},'2026-12-27T00:00:00Z',importer.final_states)
                self.assertEqual(json.loads(files['direct-submissions.json'])['entries']['direct-issue-5']['source_gone'],waits)
                self.assertEqual('direct-issue-5' in json.loads(files.get('exact-dft.json',b'{}')).get('record_metadata',{}),listed)
        # The source answers again: the mark goes, and nothing waits.
        root,importer=self.gone(404);importer.api.json=DiscoveryAPI().json
        self.assertNotIn('source_gone',importer.collect()['direct-issue-5'])

    def test_a_gone_source_keeps_no_other_row(self):
        # A changed submission, a result that is not Lean Verified, a pending claim and a lost receipt leave as before.
        def blocked(saved,state):state['decision']='blocked'
        def pending(saved,state):saved['final_states'].clear();saved['entries']['direct-issue-5'].pop('verification')
        edited=self.issue()['body'].replace('1/1000','1/1001')
        for status in (404,409,422):
            for name,args in dict(edited=dict(body=edited),blocked=dict(previous=blocked),pending=dict(previous=pending),receipt=dict(receipt=False)).items():
                with self.subTest(status=status,name=name):self.assertEqual(self.gone(status,**args)[1].collect(),{})
        # The Lean checkpoint is on the board before the final outcome: the row stays while the issue is open.
        def checkpoint(saved,state):saved['final_states'].clear()
        self.assertEqual(set(self.gone(404,previous=checkpoint)[1].collect()),{'direct-issue-5'})

    def test_the_port_check_does_not_hold_a_result_whose_source_is_gone(self):
        # The README of a gone source answers 409 or 422 too, and a README that cannot be read holds the result.
        verdict=dict(decision='lean-verified',id='direct-5-x')
        for status in (404,409,422):
            with self.subTest(status=status):
                importer=self.gone(status)[1];claim=importer.collect()['direct-issue-5']
                self.assertEqual(importer.port_hold('direct-issue-5',claim,verdict),verdict)

    def test_an_error_that_is_no_answer_about_the_source_keeps_the_previous_bundle(self):
        # 403 (no access or a rate limit), 429, 5xx and a lost connection do not say that the source is gone: the import
        # stops before it writes, so the row stays as it was and gets no mark.
        from direct_github import GitHubError
        for error in (403,429,500,503,RuntimeError('GitHub GET connection failed')):
            with self.subTest(error=error):
                root,importer=self.gone(error);before=(root/'direct-submissions.json').read_bytes()
                with self.assertRaises((GitHubError,RuntimeError)):importer.collect()
                self.assertFalse(any('SOURCE GONE' in n for n in importer.notes))
                self.assertEqual((root/'direct-submissions.json').read_bytes(),before)

    def test_an_other_bounds_row_with_a_gone_source_says_so_without_a_link(self):
        slug='van-der-waerden';sub=dict(d.parse_body(self.issue()['body']),problem=slug,bound='3')
        claim=dict(route='issue',item=self.issue(),submission=sub,verification=dict(receipt_path='sources/x.json'))
        scope=lambda c:r.other_claims({'direct-issue-5':c},{},{})['other-'+slug]['claims'][0]['proofScope']
        there,gone=scope(claim),scope(dict(claim,source_gone=True))
        self.assertTrue(there.endswith(' of '+sub['repo_url']+'.'))
        self.assertEqual(gone,there.replace('https://github.com/','')+' This source is no longer on GitHub.')

    def test_exact_claim_and_verified_rows_validate_against_real_schemas(self):
        from jsonschema import Draft202012Validator,FormatChecker
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        schema=json.loads((ROOT/'schemas/records-v1.json').read_text())
        row,meta,_=r.row_for('direct-issue-5',claim,'2026-10-11T00:00:00Z')
        Draft202012Validator(schema,format_checker=FormatChecker()).validate([row])
        claim['verification']=dict(reason='Lean passed; permitted-axiom audit passed',checked_at='2026-10-11T00:00:00Z',receipt_path='sources/direct-5.json',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/123')
        verified,vmeta,_=r.row_for('direct-issue-5',claim,'2026-10-11T00:00:00Z',row)
        Draft202012Validator(schema,format_checker=FormatChecker()).validate([verified])
        self.assertEqual(verified['tier'],vmeta['site_tier'])
        self.assertEqual(verified['tier'],'verified')
        self.assertEqual(verified['rerun_status']['state'],'passed')
        self.assertEqual(vmeta['receipt_url'],claim['verification']['receipt_url'])
        self.assertEqual(row['authors'],verified['authors'])

    def test_evidence_archive_is_repeatable(self):
        importer=r.Importer(DiscoveryAPI())
        verdict=dict(decision='lean-verified',reason='checked',checked_at='2026-10-11T00:00:00Z',receipt_url='https://github.com/bigospeedrun/verifier/actions/runs/1')
        args=('direct-issue-5',{},dict(id=1,run_attempt=1),{}, {},b'result',b'proof',verdict)
        first=importer.evidence(*args);saved=dict(importer.files)
        self.assertEqual(first,importer.evidence(*args))
        self.assertEqual(saved,importer.files)
        self.assertNotIn('challenge_sha256',first)
        # A contingency-tables result keeps the statement hash of its run (verifier #371), which the proof scope reads.
        ct=dict(verdict,problem_id='other/contingency-tables');env=dict(challenge=dict(sha256='c'*64))
        self.assertEqual(importer.evidence('direct-issue-5',env,dict(id=1,run_attempt=1),{},{},b'result',b'proof',ct)['challenge_sha256'],'c'*64)
        self.assertNotIn('challenge_sha256',importer.evidence('direct-issue-5',env,dict(id=1,run_attempt=1),{},{},b'result',b'proof',verdict))

    def test_final_rejection_survives_expiry_restart_and_late_early_pass(self):
        importer=r.Importer(DiscoveryAPI())
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        key='direct-issue-5';early=dict(decision='lean-verified');blocked=dict(decision='blocked')
        importer.retain_outcome(key,claim,'lean',early,{'marker':'early'})
        self.assertIn('verification',claim)
        importer.retain_outcome(key,claim,'final',blocked,{'marker':'final-rejection'})
        self.assertFalse(claim.get('exclude'));self.assertNotIn('verification',claim)
        # Even an early publisher that uploads late cannot undo final rejection.
        importer.retain_outcome(key,claim,'lean',early,{'marker':'late-early'})
        self.assertFalse(claim.get('exclude'));self.assertNotIn('verification',claim)
        previous=dict(entries={},final_states=copy.deepcopy(importer.final_states))
        fresh=r.Importer(DiscoveryAPI())
        new_claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        self.assertEqual(set(fresh.verify({key:new_claim},previous)),{key})
        row,meta,_=r.row_for(key,new_claim,'2026-10-11T00:00:00Z')
        self.assertEqual(row['tier'],'claimed');self.assertNotIn('rerun_status',row)
        self.assertIn('nanoda check rejected',meta['proof_status'])
        self.assertEqual(fresh.final_states,previous['final_states'])
        # Changed source gets its own decision; the rejected source stays blocked.
        changed=copy.deepcopy(new_claim);changed.pop('exclude',None);changed['submission']['commit']='c'*40
        fresh.retain_outcome(key,changed,'lean',early,{'marker':'changed-source'})
        self.assertIn('verification',changed)

    def test_a_derivation_hold_stays_claimed_until_the_lead_approves_its_digest(self):
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode());key='direct-issue-5'
        verdict=dict(decision='lean-verified',reason='Lean and nanoda passed',id=f'direct-5-{digest}',derivation_hold=True)
        importer=self.collector(DiscoveryAPI())
        self.assertEqual(importer.derivation(key,verdict)['decision'],'held')
        self.assertEqual(importer.derivation(key,dict(verdict,derivation_hold=False)),dict(verdict,derivation_hold=False))
        claim=dict(route='issue',item=self.issue(),submission=sub)
        for stage in ['lean','final']:importer.retain_outcome(key,claim,stage,importer.derivation(key,verdict),{'marker':stage})
        self.assertNotIn('verification',claim)
        row,meta,_=r.row_for(key,claim,'2026-10-23T00:00:00Z')
        self.assertEqual((row['tier'],meta['proof_status']),('claimed',r.HELD_NOTE))
        # Closed while held: not listed; a later refresh keeps the note from the stored final state.
        previous=dict(entries={},final_states=copy.deepcopy(importer.final_states))
        fresh=self.collector(DiscoveryAPI())
        self.assertEqual(fresh.verify({key:dict(claim,closed=True)},previous),{})
        reopened=dict(route='issue',item=self.issue(),submission=sub)
        self.assertEqual(fresh.verify({key:reopened},previous)[key]['review_note'],r.HELD_NOTE)
        # The lead's approval of this exact digest lists the result; another digest does not.
        for listed,expected in [(digest,'lean-verified'),('0'*64,'held')]:
            approver=self.collector(DiscoveryAPI())
            (approver.root/'review-decisions.json').write_text(json.dumps({'approved':[],'derivations':[
                {'id':key,'submission_sha256':listed,'decision':'approved','by':'BOS Lead Dev','at':'2026-10-23T00:00:00Z','note':'test'}]}))
            approver=r.Importer(DiscoveryAPI(),approver.root)
            self.assertEqual(approver.derivation(key,verdict)['decision'],expected)
            claim=dict(route='issue',item=self.issue(),submission=sub)
            approver.retain_outcome(key,claim,'final',approver.derivation(key,verdict),{'marker':'final'})
            self.assertEqual('verification' in claim,expected=='lean-verified')

    def test_a_lead_hold_keeps_a_passing_result_claimed_until_its_entry_is_removed(self):
        # Lead, 2026-12-17 (verifier#393, a fork of the pending #390): review-decisions.json holds, set before any result.
        sub=d.parse_body(self.issue()['body']);digest=d.sha(d.canonical(sub).encode());key='direct-issue-5'
        verdict=dict(decision='lean-verified',reason='Lean and nanoda passed',id=f'direct-5-{digest}',derivation_hold=False)
        def importer(holds,derivations=()):
            base=self.collector(DiscoveryAPI())
            (base.root/'review-decisions.json').write_text(json.dumps({'approved':[],'derivations':list(derivations),'holds':holds}))
            return r.Importer(DiscoveryAPI(),base.root)
        entry={'id':key,'reason':'fork of #4','by':'BOS Lead Dev','at':'2026-12-17T00:00:00Z'}
        held=importer([entry])
        out=held.lead_hold(key,verdict)
        self.assertEqual((out['decision'],out['reason'],out['lead_hold']),('held',r.HELD_NOTE,'fork of #4'))
        # Another id, and a result that does not pass, keep their own outcome.
        self.assertEqual(held.lead_hold('direct-issue-6',verdict),verdict)
        for decision in ['blocked','timeout','held','pending']:
            other=dict(verdict,decision=decision);self.assertEqual(held.lead_hold(key,other),other)
        # Both stages leave the row Claimed with the note, the feed state 'held' (no post), and a note for the lead.
        claim=dict(route='issue',item=self.issue(),submission=sub)
        for stage in ['lean','final']:held.retain_outcome(key,claim,stage,held.lead_hold(key,verdict),{'marker':stage})
        self.assertNotIn('verification',claim)
        row,meta,_=r.row_for(key,claim,'2026-12-17T00:00:00Z')
        self.assertEqual((row['tier'],meta['proof_status']),('claimed',r.HELD_NOTE))
        self.assertEqual(r.verification_state(key,claim,held.final_states),'held')
        self.assertTrue(any('review-decisions.json holds' in n and 'fork of #4' in n for n in held.notes))
        # An approval of the digest does not end a lead hold, and the port check never sees a passing result.
        approved=importer([entry],[{'id':key,'submission_sha256':digest,'decision':'approved','by':'BOS Lead Dev','at':'2026-12-17T00:00:00Z','note':'test'}])
        self.assertEqual(approved.port_hold(key,claim,approved.lead_hold(key,approved.derivation(key,verdict)))['decision'],'held')
        # Removing the entry lists the result at the next run; a file without holds holds nothing.
        for released in [importer([]),self.collector(DiscoveryAPI())]:
            self.assertEqual(released.lead_hold(key,verdict),verdict)
            fresh=dict(route='issue',item=self.issue(),submission=sub)
            released.retain_outcome(key,fresh,'final',released.lead_hold(key,verdict),{'marker':'final'})
            self.assertIn('verification',fresh)

    # Lead, 2026-11-23 (verifier #212): a submission that calls itself a port or refile is held for a credit note.
    PORT_MESSAGE='Average sensitivity bound\n\nPorted from darkhipo/average-sensitivity-lean @ 78fe0e6, new constant 1/2.'

    def port_api(self,readme=None,pr_messages=None,fail=None):
        """A fake API for the declaration check: the README of a commit and the commit messages of a PR (counted reads)."""
        test=self
        class API(DiscoveryAPI):
            reads=[]
            def json(self,path,params=None):
                if path.endswith('/readme'):
                    API.reads.append((path,params))
                    if fail:raise fail
                    if readme is None:raise r.GitHubError(404)
                    return {'content':base64.b64encode(readme.encode()).decode(),'encoding':'base64'}
                return super().json(path,params)
            def pages(self,path,params=None,key=None):
                if path.endswith('/commits'):
                    API.reads.append((path,params))
                    if fail:raise fail
                    return [{'commit':{'message':m}} for m in pr_messages or []]
                return super().pages(path,params,key)
        API.reads=[]
        return API()

    def port_claim(self,number=212,message='Average sensitivity bound',body=None,route='issue'):
        item=self.issue(number);submission=d.parse_body(item['body'])
        if body is not None:item['body']=body
        if route=='pull_request':
            item=dict(item,head=dict(sha='b'*40),number=number)
            return dict(route='pull_request',item=item,submission=dict(problem='average-sensitivity',repo_url=None,commit='b'*40))
        return dict(route='issue',item=item,submission=submission,commit_message=message)

    def verdict_for(self,claim,decision='lean-verified'):
        digest=d.sha(d.canonical(claim['submission']).encode())
        return dict(decision=decision,reason='Lean and nanoda passed',id=f'direct-{claim["item"]["number"]}-{digest}',derivation_hold=False)

    def test_discovery_keeps_the_pinned_commit_message(self):
        class API(DiscoveryAPI):
            def json(self,path,params=None):
                if '/commits/' in path:return {'sha':path.rsplit('/',1)[1],'commit':{'message':RefreshTests.PORT_MESSAGE}}
                return super().json(path,params)
        claims=self.collector(API(issues=[self.issue(212)])).discover()
        self.assertEqual(claims['direct-issue-212']['commit_message'],self.PORT_MESSAGE)
        # A source without a message in the answer (the fake of every other test) gives an empty text, not a failure.
        self.assertEqual(self.collector(DiscoveryAPI(issues=[self.issue(5)])).discover()['direct-issue-5']['commit_message'],'')

    def test_the_declaration_words_are_a_port_or_a_refile_and_nothing_else(self):
        for text in ['Ported from darkhipo/average-sensitivity-lean @ 78fe0e6','a PORT OF the proof of x','Refiled from #99','refile of the Lean proof',
                     'a line-wrapped port\nof the proof','Ported  from x',
                     # verifier#223 and the other forms (Lead, 2026-11-25).
                     'This submission ports that template to the challenge RAM','porting the proof to Lean 4.34','a port to the new model',
                     'We port the argument','We ported it.','Refiling #99 here','(port)','PORTS the bound']:
            self.assertIsNotNone(r.PORT_DECLARATION.search(text),text)
        for text in ['import of Mathlib','a report of the run','support of the bound','transport of data','portfolio','a ported-from-nothing idea','re-filed',
                     'It supports the bound','reported by the CI','imports Mathlib','transporting the bound','opportunity','portable','Portland',
                     'passport','sport','export','deport','important','portion','proportional','refilling','refiled_at','port_hold']:
            self.assertIsNone(r.PORT_DECLARATION.search(text),text)

    def test_a_readme_that_credits_an_earlier_port_is_no_declaration(self):
        # Lead, 2027-01-02: lines of real submissions. The first ones credit the earlier work of another person, or name a file.
        for text in ['# Snaky 16\n\nMax Petersen assembled that package and ported it to the verifier\u2019s Lean version.',   # 389
                     '# Snaky\n\n## Credits\n\nassembled and ported by Max Petersen provide the shared soundness proofs',          # 426, 430
                     '# 3SUM\n\nThe direct parent is [LamKappa\u2019s word-RAM port](https://github.com/x/y).\nThe port supplies the compiler.',  # 457
                     '# 3SUM\n\n* [Rate](Submission/Port/Rate.lean) uses the algorithm. See `port-openai` and [`PORTING.md`](PORTING.md).',       # 456, 187
                     '# DFT\n\nKuznetsov\'s integration, ported to words with LAMBDA layers',                                     # 208
                     '# X\n\nIt builds on Ann\u2019s Lean 4.33.1 port of the proof.','# X\n\nBen\'s refile of #99 is the base.','']:
            self.assertEqual(r.port_in_readme(text),'',text)
        for text,words in [('# Integer 3SUM - Lean 4.33.1 Submission Port\n\nProof.','Submission Port'),                            # 433
                           ('<img src="x">\n\n# DFT refile: the entry of Ann\n','DFT refile'),('DFT refile\n====\n','DFT refile'),    # 186
                           ('# Zeros\n\n`Submission/GRH/` is a Lean compatibility port of the compact proof','is a Lean compatibility port'),  # 330
                           ('# H\n\n| `Submission/OAI/**` | port of [`openai/math`](https://x) |','port of'),                            # 126
                           ('# H\n\nWe ported the proof.','We ported'),('# H\n\nThis submission ports that template','This submission ports'),
                           ('# H\n\nPorted from x/y @ 1.','Ported from'),('# H\n\nIt is refiled\nas a direct submission','refiled as'),
                           ('# H\n\nAnn\'s port of X is the base. This is a port of it.','is a port of it'),
                           ('# H\n\nAnn\'s proof is a port of X.','is a port of X'),
                           ('# H\n\nIt\'s a port of X.','port of X'),('# H\n\nIt\u2019s a Lean 4 port of X.','port of X'),
                           ('# H\n\nThis repository\'s port of X is new.','port of X'),('# H\n\nPorted to Lean 4.33.1 from x/y.','4.33.1 from'),
                           ('# H\n\nA refiling of #99.','refiling of'),('# H\n\nRefiles #99.','Refiles #99')]:
            self.assertIn(words,r.port_in_readme(text),text)
        # The quoted words are one line of plain ASCII without markup, at most 180 characters.
        line=r.port_in_readme('# H\n\n<b>`\u202e'+'x '*99+'\n\x1b[0m ported from "<script>\n'+'y'*999)
        self.assertRegex(line,r'^[ -~]{1,180}$');self.assertNotRegex(line,'[<>`"]')

    def test_held_results_names_each_passing_result_that_waits_for_the_lead(self):
        def importer(notes=None,decisions=None):
            base=self.collector(DiscoveryAPI())
            (base.root/'direct-notes.json').write_text(json.dumps(notes or dict(notes={},withdrawn={})))
            (base.root/'review-decisions.json').write_text(json.dumps(decisions or {}))
            return r.Importer(self.port_api(),base.root)
        def held(i,key='direct-issue-212',stages=('final',),message=self.PORT_MESSAGE,derivation=False,**extra):
            claim=dict(self.port_claim(message=message),**extra)
            verdict=dict(self.verdict_for(claim),derivation_hold=derivation)
            for stage in stages:i.retain_outcome(key,claim,stage,i.port_hold(key,claim,i.lead_hold(key,i.derivation(key,verdict))),{'marker':stage})
            return i.held_results({key:claim})
        problem=self.port_claim()['submission']['problem']
        # From the Lean checkpoint on, with the matched words; a closed issue too (#389 had no row at all).
        for stages,extra in [(('lean',),{}),(('lean','final'),{}),(('final',),dict(closed=True))]:
            entry,=held(importer(),stages=stages,**extra)
            self.assertEqual((entry['id'],entry['problem'],entry['hold']),('direct-issue-212',problem,'port'))
            self.assertRegex(entry['matched'],'^commit message: .*Ported from darkhipo')
        self.assertEqual(held(importer(),message='New work',derivation=True),[dict(id='direct-issue-212',problem=problem,hold='derivation')])
        # Nothing waits: a passing result that is listed, a note, a withdrawn submission, a hold of the lead, a test issue.
        self.assertEqual(held(importer(),message='New work'),[])
        self.assertEqual(held(importer(dict(notes={'direct-issue-212':dict(text='A note.')},withdrawn={}))),[])
        self.assertEqual(held(importer(dict(notes={},withdrawn={'direct-issue-212':'By its author.'}))),[])
        self.assertEqual(held(importer(None,{'holds':[{'id':'direct-issue-212','reason':'fork'}]}),message='New work'),[])
        self.assertEqual(held(importer(),exclude=True),[])
        # A README that could not be read holds, and says so.
        i=importer();i.api=self.port_api(fail=r.GitHubError(500))
        self.assertEqual(held(i,message='New work')[0]['matched'],'not read (GitHubError); the next refresh reads it again')

    def test_a_port_declared_in_the_commit_message_the_body_or_the_readme_is_held_until_a_note_exists(self):
        sources={'commit message':dict(message=self.PORT_MESSAGE),
                 'issue body':dict(body=self.issue()['body']+'\n\nThis is a port of darkhipo\'s proof.'),
                 'README':dict(readme='# Bound\n\nRefiled from the original repository.')}
        for name,case in sources.items():
            with self.subTest(source=name):
                claim=self.port_claim(**{k:v for k,v in case.items() if k!='readme'});key='direct-issue-212'
                importer=self.collector(self.port_api(readme=case.get('readme')))
                verdict=self.verdict_for(claim)
                held=importer.port_hold(key,claim,verdict)
                self.assertEqual((held['decision'],held['reason']),('held',r.PORT_NOTE))
                # The row stays Claimed with the port note, in the feed state 'held' (the post waits), also after a refresh.
                for stage in ['lean','final']:importer.retain_outcome(key,claim,stage,importer.port_hold(key,claim,verdict),{'marker':stage})
                self.assertNotIn('verification',claim)
                row,meta,_=r.row_for(key,claim,'2026-11-23T00:00:00Z')
                self.assertEqual((row['tier'],meta['proof_status']),('claimed',r.PORT_NOTE))
                self.assertEqual(r.verification_state(key,claim,importer.final_states),'held')
                previous=dict(entries={},final_states=copy.deepcopy(importer.final_states))
                again=self.collector(DiscoveryAPI()).verify({key:dict(claim,review_note=None)},previous)
                self.assertEqual(again[key]['review_note'],r.PORT_NOTE)
                # Any note for the entry ends the hold (a credit note with or without refiledBy: #213 is new work).
                for note in [dict(text='A note.'),dict(text='A note.',credit=dict(author='floration',names=['floration'],refiledBy='Ported by floration'))]:
                    noted=self.collector(self.port_api(readme=case.get('readme')))
                    (noted.root/'direct-notes.json').write_text(json.dumps(dict(schema_version=1,notes={key:note},withdrawn={})))
                    noted=r.Importer(self.port_api(readme=case.get('readme')),noted.root)
                    self.assertEqual(noted.port_hold(key,claim,verdict),verdict)
                    fresh=dict(claim);noted.retain_outcome(key,fresh,'final',noted.port_hold(key,fresh,verdict),{'marker':'final'})
                    self.assertIn('verification',fresh)
                # The lead's approval of this exact digest ends it too; another digest does not.
                for listed,expected in [(verdict['id'].rsplit('-',1)[1],'lean-verified'),('0'*64,'held')]:
                    approver=self.collector(self.port_api(readme=case.get('readme')))
                    (approver.root/'review-decisions.json').write_text(json.dumps({'approved':[],'derivations':[
                        {'id':key,'submission_sha256':listed,'decision':'approved','by':'BOS Lead Dev','at':'2026-11-23T00:00:00Z','note':'test'}]}))
                    approver=r.Importer(self.port_api(readme=case.get('readme')),approver.root)
                    self.assertEqual(approver.port_hold(key,claim,verdict)['decision'],expected)

    def test_an_entry_that_does_not_declare_a_port_is_not_held_and_reads_the_readme_once(self):
        claim=self.port_claim(message='Average sensitivity bound, first version');key='direct-issue-212'
        api=self.port_api(readme='# Bound\n\nSupport of the proof; a report of the run.')
        importer=self.collector(api);verdict=self.verdict_for(claim)
        self.assertEqual(importer.port_hold(key,claim,verdict),verdict)
        self.assertEqual(importer.port_hold(key,claim,verdict),verdict)
        self.assertEqual(len(api.reads),1)
        self.assertEqual(api.reads[0][1],{'ref':claim['submission']['commit']})
        # A repository without a README (HTTP 404) is not a declaration.
        self.assertEqual(self.collector(self.port_api()).port_hold(key,claim,verdict),verdict)
        # Only a passing result is held: a failure or a derivation hold keeps its own outcome and costs no read.
        quiet=self.port_api(readme='Ported from x');importer=self.collector(quiet)
        for decision in ['blocked','timeout','held','pending']:
            other=dict(verdict,decision=decision);self.assertEqual(importer.port_hold(key,claim,other),other)
        self.assertEqual(quiet.reads,[])

    def test_a_declaration_in_the_body_or_the_commit_message_costs_no_read(self):
        api=self.port_api(readme='Ported from x');importer=self.collector(api)
        for claim in [self.port_claim(message=self.PORT_MESSAGE),self.port_claim(body='refile of #99')]:
            self.assertEqual(importer.port_hold('direct-issue-212',claim,self.verdict_for(claim))['decision'],'held')
        self.assertEqual(api.reads,[])

    def test_a_pr_is_held_by_its_commit_messages_or_its_body(self):
        key='direct-pr-215'
        for messages,body,expected in [(['Add the tree','Ported from darkhipo/x @ 78fe0e6'],'ordinary',True),(['Add the tree'],'This is a port of x',True),
                                       (['Add the tree','Fix imports'],'ordinary',False)]:
            claim=self.port_claim(215,route='pull_request');claim['item']['body']=body
            api=self.port_api(pr_messages=messages);importer=self.collector(api)
            verdict=dict(decision='lean-verified',reason='Lean passed',id='direct-pr-215')
            self.assertEqual(importer.port_hold(key,claim,verdict)['decision'],'held' if expected else 'lean-verified')
        # One read of the PR's commits per head; none when the body already declares it.
        self.assertEqual([path.rsplit('/',2)[-2:] for path,_ in api.reads],[['215','commits']])

    def test_verify_holds_a_passing_issue_result_of_a_declared_port_until_a_note_lists_it(self):
        # The call site: a result that validate_result accepts reaches retain_outcome as 'held' for the #212 commit message.
        result=dict(id=11,name='direct-submission-77-1-212',expired=False);proof=dict(id=12,name='verifier-receipt-and-logs-77-1-212',expired=False)
        env=dict(schema_version=1,issue_number=212,run_id='77',receipt_artifact={'id':12})
        def pass_result(claim):
            digest=d.sha(d.canonical(claim['submission']).encode())
            return dict(decision='lean-verified',reason='Lean and nanoda passed',id=f'direct-212-{digest}',derivation_hold=False,checked_at='2026-11-23T05:00:00Z')
        outcomes={}
        for name,notes in [('no note',None),('a note',{'direct-issue-212':dict(text='A note.')})]:
            api=self.port_api(readme='# Bound')
            class API(type(api)):
                def pages(self,path,params=None,key=None):
                    if path.endswith('/actions/artifacts'):return [result,proof]
                    return super().pages(path,params,key)
                def get(self,path,limit=None):return b'zip'
            importer=self.collector(API([self.issue(212)]))
            if notes is not None:
                (importer.root/'direct-notes.json').write_text(json.dumps(dict(schema_version=1,notes=notes,withdrawn={})))
                importer=r.Importer(API([self.issue(212)]),importer.root)
            importer.runs[77]=dict(id=77,run_attempt=1,head_sha='a'*40,status='completed')
            claim=self.port_claim(message=self.PORT_MESSAGE)
            with patch.object(r,'archive_members',return_value={'direct-submission.json':json.dumps(env).encode()}),patch.object(importer,'trusted'), \
                 patch.object(r,'validate_result',return_value=pass_result(claim)),patch.object(importer,'evidence',return_value={'marker':'x'}):
                kept=importer.verify({'direct-issue-212':claim},{})
            outcomes[name]=(kept['direct-issue-212'],list(importer.final_states.values())[0]['decision'])
            # The dead-man check reads the same list from direct-submissions.json; no list when nothing waits.
            self.assertEqual([h['id'] for h in importer.held],[] if notes else ['direct-issue-212'])
            shutil.copytree(ROOT,importer.root,dirs_exist_ok=True,ignore=shutil.ignore_patterns('sources','__pycache__'))
            state=json.loads(r.prepare(importer.root,{},{},'2026-11-23T06:00:00Z',{},{},held=importer.held)['direct-submissions.json'])
            self.assertEqual(state.get('held_results'),importer.held or None)
        held,state=outcomes['no note']
        self.assertEqual((held.get('verification'),held['review_note'],state),(None,r.PORT_NOTE,'held'))
        listed,state=outcomes['a note']
        self.assertEqual((listed['verification'],state),({'marker':'x'},'lean-verified'))

    def test_verify_holds_a_passing_pr_result_when_a_commit_message_of_the_pr_declares_a_port(self):
        result=dict(id=21,name='pr-submission-215-1-215',expired=False);proof=dict(id=22,name='verifier-receipt-and-logs-215',expired=False)
        env=dict(schema_version=2,route='pull_request',run_id='77',publisher_run_id='78',receipt_artifact={'id':22},request=dict(pr_number=215,base_sha='c'*40))
        outcomes={}
        for name,messages in [('port',['Add the tree','Ported from darkhipo/x @ 78fe0e6']),('plain',['Add the tree'])]:
            class API(type(self.port_api(pr_messages=messages))):
                def pages(self,path,params=None,key=None):
                    if path.endswith('/actions/artifacts'):return [result,proof]
                    return super().pages(path,params,key)
                def get(self,path,limit=None):return b'zip'
            importer=self.collector(API())
            for run in (77,78):importer.runs[run]=dict(id=run,run_attempt=1,head_sha='a'*40,status='completed')
            claim=self.port_claim(215,route='pull_request');layout=dict(submission=claim['submission'])
            verdict=dict(decision='lean-verified',reason='Lean passed',id='direct-pr-215',checked_at='2026-11-23T05:00:00Z')
            with patch.object(r,'archive_members',return_value={'pr-submission-215.json':json.dumps(env).encode()}),patch.object(importer,'trusted'), \
                 patch.object(importer,'inspect',return_value=layout),patch.object(r,'validate_pr_result',return_value=(verdict,env,None)), \
                 patch.object(importer,'evidence',return_value={'marker':'x'}):
                importer.verify({'direct-pr-215':claim},{})
            outcomes[name]=(claim.get('verification'),claim.get('review_note'),list(importer.final_states.values())[0]['decision'])
        self.assertEqual(outcomes['port'],(None,r.PORT_NOTE,'held'))
        self.assertEqual(outcomes['plain'],({'marker':'x'},None,'lean-verified'))

    def lead_holds(self,importer,api,key):
        """The importer of the same root, with a review-decisions.json holds entry for key."""
        (importer.root/'review-decisions.json').write_text(json.dumps({'approved':[],'derivations':[],'holds':[
            {'id':key,'reason':'fork of a pending result','by':'BOS Lead Dev','at':'2026-12-17T05:00:00Z'}]}))
        return r.Importer(api,importer.root)

    def test_verify_holds_a_passing_issue_result_of_a_lead_held_id_until_the_entry_is_removed(self):
        # The call site of the issue route (Lead, 2026-12-17, verifier#393): no port words, no derivation hold, only the entry.
        result=dict(id=11,name='direct-submission-77-1-212',expired=False);proof=dict(id=12,name='verifier-receipt-and-logs-77-1-212',expired=False)
        env=dict(schema_version=1,issue_number=212,run_id='77',receipt_artifact={'id':12})
        outcomes={}
        for name,held in [('held',True),('removed',False)]:
            api=self.port_api(readme='# Bound')
            class API(type(api)):
                def pages(self,path,params=None,key=None):
                    if path.endswith('/actions/artifacts'):return [result,proof]
                    return super().pages(path,params,key)
                def get(self,path,limit=None):return b'zip'
            importer=self.collector(API([self.issue(212)]))
            if held:importer=self.lead_holds(importer,API([self.issue(212)]),'direct-issue-212')
            importer.runs[77]=dict(id=77,run_attempt=1,head_sha='a'*40,status='completed')
            claim=self.port_claim(message='Average sensitivity bound')
            digest=d.sha(d.canonical(claim['submission']).encode())
            verdict=dict(decision='lean-verified',reason='Lean and nanoda passed',id=f'direct-212-{digest}',derivation_hold=False,checked_at='2026-12-17T05:00:00Z')
            with patch.object(r,'archive_members',return_value={'direct-submission.json':json.dumps(env).encode()}),patch.object(importer,'trusted'), \
                 patch.object(r,'validate_result',return_value=verdict),patch.object(importer,'evidence',return_value={'marker':'x'}):
                kept=importer.verify({'direct-issue-212':claim},{})
            outcomes[name]=(kept['direct-issue-212'].get('verification'),kept['direct-issue-212'].get('review_note'),list(importer.final_states.values())[0]['decision'])
        self.assertEqual(outcomes['held'],(None,r.HELD_NOTE,'held'))
        self.assertEqual(outcomes['removed'],({'marker':'x'},None,'lean-verified'))

    def test_verify_holds_a_passing_pr_result_of_a_lead_held_id(self):
        # The call site of the PR route: the same entry holds a PR result whose commit messages declare nothing.
        result=dict(id=21,name='pr-submission-215-1-215',expired=False);proof=dict(id=22,name='verifier-receipt-and-logs-215',expired=False)
        env=dict(schema_version=2,route='pull_request',run_id='77',publisher_run_id='78',receipt_artifact={'id':22},request=dict(pr_number=215,base_sha='c'*40))
        outcomes={}
        for name,held in [('held',True),('removed',False)]:
            class API(type(self.port_api(pr_messages=['Add the tree']))):
                def pages(self,path,params=None,key=None):
                    if path.endswith('/actions/artifacts'):return [result,proof]
                    if path.endswith('/commits'):return [{'commit':{'message':'Add the tree'}}]
                    return super().pages(path,params,key)
                def get(self,path,limit=None):return b'zip'
            importer=self.collector(API())
            if held:importer=self.lead_holds(importer,API(),'direct-pr-215')
            for run in (77,78):importer.runs[run]=dict(id=run,run_attempt=1,head_sha='a'*40,status='completed')
            claim=self.port_claim(215,route='pull_request');layout=dict(submission=claim['submission'])
            verdict=dict(decision='lean-verified',reason='Lean passed',id='direct-pr-215',checked_at='2026-12-17T05:00:00Z')
            with patch.object(r,'archive_members',return_value={'pr-submission-215.json':json.dumps(env).encode()}),patch.object(importer,'trusted'), \
                 patch.object(importer,'inspect',return_value=layout),patch.object(r,'validate_pr_result',return_value=(verdict,env,None)), \
                 patch.object(importer,'evidence',return_value={'marker':'x'}):
                importer.verify({'direct-pr-215':claim},{})
            outcomes[name]=(claim.get('verification'),claim.get('review_note'),list(importer.final_states.values())[0]['decision'])
        self.assertEqual(outcomes['held'],(None,r.HELD_NOTE,'held'))
        self.assertEqual(outcomes['removed'],({'marker':'x'},None,'lean-verified'))

    def test_a_check_that_cannot_read_the_submission_holds_and_is_not_remembered(self):
        claim=self.port_claim();key='direct-issue-212'
        for error in [r.GitHubError(502),ValueError('bad redirect')]:
            importer=self.collector(self.port_api(fail=error))
            self.assertEqual(importer.port_hold(key,claim,self.verdict_for(claim))['decision'],'held')
            self.assertTrue(any('could not read the submission' in n for n in importer.notes))
            self.assertEqual(importer.port_seen,{})

    def test_an_other_bounds_result_is_listed_only_when_lean_verified(self):
        # Verifier PR #15 (2026-10-23): average sensitivity is an Other bounds row, not a board.
        body=('### Problem\n\naverage-sensitivity\n\n### Repository URL\n\nhttps://github.com/u/p\n\n### Commit SHA\n\n'+'a'*40+'\n\n### Bound\n\n1881/500\n')
        sub=d.parse_body(body);item=dict(self.issue(60),body=body)
        proof=dict(decision='lean-verified',receipt_path='sources/direct-issue-60-1-1-final.json')
        claims={'direct-issue-60':dict(route='issue',item=item,submission=sub,verification=proof),
                'direct-issue-61':dict(route='issue',item=self.issue(61),submission=dict(sub),verification=None)}
        boards=r.other_claims(claims,{},{})
        listed=boards['other-average-sensitivity']['claims']
        self.assertEqual([c['handle'] for c in listed],['direct-issue-60'])
        self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['evidence'],listed[0]['url']),
                         ('1881/500','3.762','lean-verified','https://github.com/bigospeedrun/verifier/issues/60'))
        self.assertEqual(listed[0]['bound'],'\\mathrm{AS}(f)\\le 3.762d\\sqrt n')
        self.assertEqual(r.other_claims(claims,{'direct-issue-60':'withdrawn'},{}),{})
        # A reviewed credit note on an Other bounds row reaches the claim, with its KaTeX (the page renders it with inlineMath).
        note=dict(predecessor='https://github.com/bigospeedrun/verifier/issues/49',text="This is a Lean Verified \\(\\frac{1881}{500}\\) proof with its final constant lowered.")
        noted=r.other_claims(claims,{},{'direct-issue-60':note})['other-average-sensitivity']['claims'][0]
        self.assertEqual(noted['note'],note['text'])
        with self.assertRaises(r.Rejected):r.other_claims(claims,{},{'direct-issue-60':dict(note,text='A <b>tag</b>')})
        self.assertEqual([r.display_up(v) for v in ['1881/500','3','1/3','5999999/2000000','2999999999/1000000000']],['3.762','3','0.333334','3.0','3.0'])
        # Catalan (opened 2026-10-27) is an Other bounds row too: an exponent bound mu(G).
        cat=dict(sub,problem='catalan',bound='1091')
        listed=r.other_claims({'direct-issue-70':dict(route='issue',item=self.issue(70),submission=cat,verification=proof)},{},{})['other-catalan']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['bound']),('direct-issue-70','1091','\\mu(G)\\le 1091'))
        self.assertEqual(listed[0]['display'],'1091')
        self.assertIn('BigOSpeedrun.Catalan.Bound (1091)',listed[0]['proofScope'])
        # A reviewed upgrade (Lead, 2026-11-08, verifier #187): the claim carries it to other-merge.ts, which upgrades that
        # hand claim in place. Its value must equal the bound; a bad shape is refused.
        up=dict(text='A port.',upgrades=dict(handle='slitsey',value='1091'))
        upgraded=r.other_claims({'direct-issue-70':dict(route='issue',item=self.issue(70),submission=cat,verification=proof)},{},{'direct-issue-70':up})['other-catalan']['claims'][0]
        self.assertEqual(upgraded['upgrades'],dict(handle='slitsey',value='1091'))
        self.assertNotIn('upgrades',listed[0])
        # Only the reduced form names a value (Lead, 2026-11-08).
        from direct_note_rules import upgrades_ok
        self.assertEqual([upgrades_ok(dict(handle='slitsey',value=v)) for v in ('295','295/1','590/2','1/3')],[True,False,False,True])
        for bad in (dict(handle='slitsey',value='295'),dict(handle='slitsey',value='1091/1'),dict(handle='slitsey'),dict(handle='a b',value='1091'),dict(handle='slitsey',value='1091',x='y')):
            with self.assertRaises(r.Rejected):
                r.other_claims({'direct-issue-70':dict(route='issue',item=self.issue(70),submission=cat,verification=proof)},{},{'direct-issue-70':dict(up,upgrades=bad)})
        # Snaky (opened after verifier #106's runs) is an Other bounds row: Maker moves.
        snaky=dict(sub,problem='snaky',bound='20')
        listed=r.other_claims({'direct-issue-80':dict(route='issue',item=self.issue(80),submission=snaky,verification=proof)},{},{})['other-snaky']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('direct-issue-80','20','20','\\text{Maker moves}\\le 20'))
        self.assertIn('BigOSpeedrun.Snaky.Bound',listed[0]['proofScope'])
        # A reviewed credit (lead decision, verifier#142): direct-notes.json authors replace the submitter alone, in
        # that order; the date, value and receipt stay. The submitter must be among them, and the logins must be valid.
        credit=dict(authors=['shjvandekamp','alice'],text="The construction is shjvandekamp's (shjvandekamp/math@64e7eb1).")
        credit_claims={'direct-issue-80':dict(route='issue',item=self.issue(80),submission=snaky,verification=proof)}
        plain=r.other_claims(credit_claims,{},{})['other-snaky']['claims'][0]
        credited=r.other_claims(credit_claims,{},{'direct-issue-80':credit})['other-snaky']['claims'][0]
        self.assertEqual(credited['authors'],[dict(name='shjvandekamp',url='https://github.com/shjvandekamp'),dict(name='alice',url='https://github.com/alice')])
        self.assertEqual((credited['author'],credited['note']),('shjvandekamp and alice',credit['text']))
        self.assertEqual({k:v for k,v in credited.items() if k not in ('author','authors','note')},{k:v for k,v in plain.items() if k not in ('author','authors','note')})
        for bad in (['shjvandekamp'],['alice','bad/login']):
            with self.assertRaises(r.Rejected):r.other_claims(credit_claims,{},{'direct-issue-80':dict(credit,authors=bad)})
        # A reviewed display credit (Lead, 2026-11-07, prime gaps): the author line and names replace the logins in
        # the claim; the logins still check the submitter; a name links its account when the credit names one, else it has
        # no link, never the submission (Lead, 2026-11-08). Plain text only.
        names=['François Charton','Letong Hong','Jonas Whidden','MultiAgency swarm']
        shown=dict(credit,credit=dict(author='Axiom Math: François Charton and Letong Hong; Jonas Whidden; MultiAgency swarm',names=names))
        displayed=r.other_claims(credit_claims,{},{'direct-issue-80':shown})['other-snaky']['claims'][0]
        self.assertEqual(displayed['author'],shown['credit']['author'])
        self.assertEqual(displayed['authors'],[dict(name=x) for x in names])
        accounted=dict(shown,credit=dict(shown['credit'],accounts={'MultiAgency swarm':'https://github.com/darkhipo'}))
        self.assertEqual(r.other_claims(credit_claims,{},{'direct-issue-80':accounted})['other-snaky']['claims'][0]['authors'],
                         [dict(name=x) for x in names[:-1]]+[dict(name='MultiAgency swarm',url='https://github.com/darkhipo')])
        self.assertEqual({k:v for k,v in displayed.items() if k not in ('author','authors')},{k:v for k,v in credited.items() if k not in ('author','authors')})
        for bad in [dict(author='A <b>',names=['A']),dict(author='A',names=[]),dict(author='A',names=['A','A']),dict(author='A',names=['\\(x\\)']),
                    dict(author=' A',names=['A']),dict(author='A',names=['A'],extra=1),dict(author='A'),
                    dict(author='A',names=['A'],accounts={'A':'https://github.com/openai/math'}),dict(author='A',names=['A'],accounts={'B':'https://github.com/b'}),
                    dict(author='A',names=['A'],accounts=['https://github.com/a'])]:
            with self.subTest(credit=bad),self.assertRaises(r.Rejected):
                r.other_claims(credit_claims,{},{'direct-issue-80':dict(credit,credit=bad)})
        with self.assertRaises(r.Rejected):r.other_claims(credit_claims,{},{'direct-issue-80':dict(credit,authors=['not-the-submitter'],credit=shown['credit'])})
        # Big O board rows key their record posts by authors, so a credit there is refused.
        with self.assertRaises(r.Rejected):
            r.row_for('direct-issue-5',dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body'])),'2026-10-11T00:00:00Z',None,credit)
        # A display credit names a Big O row's authors too (Lead, 2026-11-07, verifier #183); a name links its account when the
        # credit names one, else it has no link (Lead, 2026-11-08); credited logins stay refused there.
        big=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        row,meta,_=r.row_for('direct-issue-5',big,'2026-10-11T00:00:00Z',None,dict(text='x',credit=dict(author='A; B',names=['Halit Ziya KARTAL','MultiAgency swarm'],accounts={'Halit Ziya KARTAL':'https://github.com/HalitZiyaKARTAL'})))
        self.assertEqual(row['authors'],[dict(name='Halit Ziya KARTAL',url='https://github.com/HalitZiyaKARTAL'),dict(name='MultiAgency swarm')])
        self.assertEqual(meta['credit_note'],'x')
        plain_row=r.row_for('direct-issue-5',big,'2026-10-11T00:00:00Z')[0]
        self.assertEqual({k:v for k,v in row.items() if k!='authors'},{k:v for k,v in plain_row.items() if k!='authors'})
        for bad in [dict(text='x',credit=dict(author='A',names=[])),dict(text='x',authors=['x'],credit=shown['credit'])]:
            with self.subTest(note=bad),self.assertRaises(r.Rejected):r.row_for('direct-issue-5',big,'2026-10-11T00:00:00Z',None,bad)
        # A refile of another author's proof (Nil, 2026-11-09, ask 021e0e9f): the original author alone in the names, the
        # refiler line apart (Big O row metadata refiled_by, Other claim refiledBy). The refiler may not also be a name.
        refile=dict(text='x',credit=dict(author='Halit Ziya KARTAL',names=['Halit Ziya KARTAL'],refiledBy='Refiled by MultiAgency swarm'))
        row,meta,_=r.row_for('direct-issue-5',big,'2026-10-11T00:00:00Z',None,refile)
        self.assertEqual(([a['name'] for a in row['authors']],meta['refiled_by']),(['Halit Ziya KARTAL'],'Refiled by MultiAgency swarm'))
        self.assertNotIn('refiled_by',r.row_for('direct-issue-5',big,'2026-10-11T00:00:00Z',None,dict(text='x',credit=dict(author='A',names=['A'])))[1])
        ported=dict(credit,credit=dict(author='S. Litsey',names=['S. Litsey'],refiledBy='Ported by MultiAgency swarm'))
        claim=r.other_claims(credit_claims,{},{'direct-issue-80':ported})['other-snaky']['claims'][0]
        self.assertEqual((claim['author'],[a['name'] for a in claim['authors']],claim['refiledBy']),('S. Litsey',['S. Litsey'],'Ported by MultiAgency swarm'))
        self.assertNotIn('refiledBy',r.other_claims(credit_claims,{},{'direct-issue-80':shown})['other-snaky']['claims'][0])
        from direct_note_rules import assistance_ok,credit_ok
        self.assertEqual([assistance_ok(x) for x in ('OpenAI Codex','none stated','',' x','a <b>','two\nlines','x'*121,None)],[True,True]+[False]*6)
        for line,ok in [('Refiled by MultiAgency swarm',True),('Ported by MultiAgency swarm',True),('Refiled by Halit Ziya KARTAL',False),
                        ('By MultiAgency swarm',False),('Refiled by ',False),('Refiled by <b>x</b>',False),(' Refiled by x',False),(7,False)]:
            with self.subTest(line=line):self.assertEqual(credit_ok(dict(author='Halit Ziya KARTAL',names=['Halit Ziya KARTAL'],refiledBy=line)),ok)
        # Prime gaps (verifier #148): H_1 <= B, a whole number.
        gaps=dict(sub,problem='prime-gaps',bound='246')
        listed=r.other_claims({'direct-issue-90':dict(route='issue',item=self.issue(90),submission=gaps,verification=proof)},{},{})['other-prime-gaps']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),('direct-issue-90','246','246','H_1\\le 246'))
        self.assertIn('BigOSpeedrun.PrimeGaps.Bound (246)',listed[0]['proofScope'])
        # Unit-distance final grid (verifier #244): Nj selected edges, a whole number.
        grid=dict(sub,problem='unit-distance-grid',bound='32')
        listed=r.other_claims({'direct-issue-252':dict(route='issue',item=self.issue(252),submission=grid,verification=proof)},{},{})['other-unit-distance-grid']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),('direct-issue-252','32','32','Nj\\le 32'))
        self.assertIn('GridRefinement.Bound.{0} (32)',listed[0]['proofScope'])
        # Matroid prophet (verifier #249): the fraction of E[R] >= c E[OPT], higher is better. The shown value is rounded down.
        matroid=dict(sub,problem='matroid-prophet',bound='2/3913')
        listed=r.other_claims({'direct-issue-260':dict(route='issue',item=self.issue(260),submission=matroid,verification=proof)},{},{})['other-matroid-prophet']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('direct-issue-260','2/3913','\\approx5.11116\\cdot10^{-4}','\\mathbb{E}[R]\\ge 5.11116\\cdot10^{-4}\\mathbb{E}[\\mathrm{OPT}]'))
        self.assertIn('OAI.MatroidProphet.Bound (2/3913)',listed[0]['proofScope'])
        # A long exact fraction (Max Petersen's, 1,200+ digits) never lands in the proof scope: the short decimal and a pointer.
        long=dict(matroid,bound=str(5356212519872800779666478444503826681827475585366684179883603072222018147943200726017469537775368141095306546406736877581516800903278731323679922214446123243926107056374826119253672787126199349573403081432320083737621482932868526593050882105943588045821240229786825875501702849842945748403027217929518720770511140624653015698151250800058501885573089495011256658095493577540107959506660454681863537961738632566131015609907945525867245860455819590944945802330423307258736424238990574379357784109430464761277457812575949232927511852426040171346735017087291900177507238412601425983101708157275487194664458212005593172113676003392130528118799021883685525615968679179959550265866531725482497595396616750355448964549792731574383215114251932505503433076232856074705766127469802442301650145107716937846403499196072713187983764094856698452628343925505781638480083102799992340877999395867781992282415190441143220091173756275975744201499302267399158946122689049920000209279327449531525878828525314891546844062125183435509343900148909534817634234777891555202880072924032174117743729411942391846319133467010099738518621080900052597525420487696648298639027480548830657058445712475633324281103563374957829880265702196992406770090877467541475796594681800052371454815673158512491047)+'/'+str(10**1200+7))
        listed=r.other_claims({'direct-issue-261':dict(route='issue',item=self.issue(261),submission=long,verification=proof)},{},{})['other-matroid-prophet']['claims']
        self.assertLess(len(listed[0]['proofScope']),400)
        self.assertIn('the exact fraction is in the receipt',listed[0]['proofScope'])
        self.assertIn(listed[0]['display'],listed[0]['proofScope'])
        self.assertNotIn(long['bound'][:40],listed[0]['proofScope'])
        self.assertIn(' of '+long['repo_url'],listed[0]['proofScope'])
        # Van der Waerden (verifier #259): the coefficient c, higher is better. The hand rows of that board show the exact
        # fraction, so a short exact coefficient shows as it is (no rounding); a long one falls back to the decimal.
        vdw=dict(sub,problem='van-der-waerden',bound='47/400')
        listed=r.other_claims({'direct-issue-265':dict(route='issue',item=self.issue(265),submission=vdw,verification=proof)},{},{})['other-van-der-waerden']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('direct-issue-265','47/400','47/400','W_r(k)>k^{(47/400)k\\lfloor\\log_2r\\rfloor}'))
        self.assertIn('BigOSpeedrun.VanDerWaerden.Bound (47/400)',listed[0]['proofScope'])
        long_c=dict(vdw,bound=str(10**30+7)+'/'+str(10**31+3))
        listed=r.other_claims({'direct-issue-266':dict(route='issue',item=self.issue(266),submission=long_c,verification=proof)},{},{})['other-van-der-waerden']['claims']
        self.assertEqual(listed[0]['display'],'\\approx1\\cdot10^{-1}')
        self.assertIn('1\\cdot10^{-1}',listed[0]['bound'])
        # Simple zeta zeros on the critical line (verifier #264): the coefficient c of kappa* >= c, higher is better. A short exact
        # fraction shows as it is, a long one as the rounded-down decimal.
        clz=dict(sub,problem='critical-line-zeros',bound='19/27')
        listed=r.other_claims({'direct-issue-270':dict(route='issue',item=self.issue(270),submission=clz,verification=proof)},{},{})['other-critical-line-zeros']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('direct-issue-270','19/27','19/27','\\kappa^{*}\\ge 19/27'))
        self.assertIn('BigOSpeedrun.CriticalLineZeros.Bound (19/27)',listed[0]['proofScope'])
        long_c=dict(clz,bound=str(10**30+7)+'/'+str(10**31+3))
        listed=r.other_claims({'direct-issue-271':dict(route='issue',item=self.issue(271),submission=long_c,verification=proof)},{},{})['other-critical-line-zeros']['claims']
        self.assertEqual(listed[0]['display'],'\\approx1\\cdot10^{-1}')
        # Union-closed sets (task 66e56b49): the constant c, higher is better. The display is the decimal of the row's hand
        # claims, rounded down to at most 14 places (approx when the rounding lost a digit); the proof scope names
        # formal-conjectures' union_closed.variants.yu.
        uc=dict(sub,problem='union-closed',bound='1196/3125')
        listed=r.other_claims({'direct-issue-410':dict(route='issue',item=self.issue(410),submission=uc,verification=proof)},{},{})['other-union-closed']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('direct-issue-410','1196/3125','0.38272','c\\ge 0.38272'))
        self.assertTrue(listed[0]['proofScope'].startswith("The verifier checked Race.bound : formal-conjectures' union_closed.variants.yu "
                                                           'with the constant c (1196/3125) at commit '))
        # A bound longer than SCOPE_BOUND_MAX shows the row's decimal in the parentheses, and the sentence stays one sentence.
        long_c=dict(uc,bound='1234567890123456789012345678901234567/3234567890123456789012345678901234567891')
        listed=r.other_claims({'direct-issue-411':dict(route='issue',item=self.issue(411),submission=long_c,verification=proof)},{},{})['other-union-closed']['claims']
        self.assertEqual(listed[0]['display'],'\\approx0.00038167938718')
        self.assertTrue(listed[0]['proofScope'].startswith("The verifier checked Race.bound : formal-conjectures' union_closed.variants.yu "
                                                           'with the constant c (\\(\\approx0.00038167938718\\); the exact fraction is in '
                                                           'the receipt) at commit '+long_c['commit']+' of '))
        for bound,shown,display in [('1/3','0.33333333333333','\\approx0.33333333333333'),('1/2','0.5','0.5'),
                                    ('18714460000/46299933333','0.40420058200518','\\approx0.40420058200518'),
                                    ('19117/50000','0.38234','0.38234'),('1/100000','0.00001','0.00001'),
                                    # Inexact with fewer than 6 significant digits in 14 places: the form of display_down, never 0.
                                    ('1/'+'9'*40,'1\\cdot10^{-40}','\\approx1\\cdot10^{-40}'),
                                    ('1/3000000000','3.33333\\cdot10^{-10}','\\approx3.33333\\cdot10^{-10}'),
                                    ('1/300000000','0.00000000333333','\\approx0.00000000333333')]:
            with self.subTest(bound=bound):self.assertEqual(r.decimal_down(bound,14),(shown,display))
        # The Sidorenko constant: a whole number, in the form of the hand claims.
        si=dict(sub,problem='sidorenko',bound='8')
        listed=r.other_claims({'direct-issue-490':dict(route='issue',item=self.issue(490),submission=si,verification=proof)},{},{})['other-sidorenko']['claims']
        self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['bound']),('8','8','C\\le 8'))
        self.assertTrue(listed[0]['proofScope'].startswith('The verifier checked Race.bound : BigOSpeedrun.Sidorenko.Bound '))
        # The depth-two Walsh-Hadamard transform: the exponent a, lower is better, in the form of the hand claims, rounded up.
        for bound,shown in [('688929/500000','1.377858'),('7/5','1.4'),('13778576651/10000000000','1.377858'),('137785/100000','1.37785')]:
            wh=dict(sub,problem='walsh-hadamard-depth-two',bound=bound)
            listed=r.other_claims({'direct-issue-480':dict(route='issue',item=self.issue(480),submission=wh,verification=proof)},{},{})['other-walsh-hadamard-depth-two']['claims']
            self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['bound']),(bound,shown,'O(N^{'+shown+'})'))
        self.assertTrue(listed[0]['proofScope'].startswith('The verifier checked Race.bound : BigOSpeedrun.WalshHadamard.Bound ('))
        # Contingency-table sampling (verifier #321): the constant A of gap^-1 <= A d^17, lower is better. The display has the
        # A d^p form of the row's claims (80{,}000d^{17}), so src/lib/other-rank.ts ranks it by p, then A; A is rounded up.
        ct=dict(sub,problem='contingency-tables',bound='20400')
        listed=r.other_claims({'direct-issue-372':dict(route='issue',item=self.issue(372),submission=ct,verification=proof)},{},{})['other-contingency-tables']['claims']
        self.assertEqual((listed[0]['handle'],listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('direct-issue-372','20400','20{,}400d^{17}','\\mathrm{gap}^{-1}\\le 20{,}400d^{17}'))
        self.assertIn('BigOSpeedrun.ContingencyTables.Bound (20400)',listed[0]['proofScope'])
        for bound,display in [('40799/2','20{,}399.5d^{17}'),('1/3','0.333334d^{17}'),('999','999d^{17}'),('1000','1{,}000d^{17}'),
                              ('80000','80{,}000d^{17}'),('123457/1000000','0.123457d^{17}')]:
            with self.subTest(bound=bound):self.assertEqual(r.degree_display(bound,17),display)
        # Verifier #371: a bound "A*d^p" shows its own exponent, ranks by it (other-rank.ts), and the proof scope names the
        # statement's arguments Bound p (A). A bare A keeps p = 17; its proof scope says "Bound (A)" only for a run on the
        # #321 statement (or a result imported before results kept the hash), else "Bound 17 (A)" (Lead, 2026-12-14).
        for challenge,scope in [(None,'Bound (20400)'),(r.CT_STATEMENT_321,'Bound (20400)'),('c32cad0f'+'0'*56,'Bound 17 (20400)')]:
            with self.subTest(challenge=challenge):
                checked=dict(proof,**({'challenge_sha256':challenge} if challenge else {}))
                listed=r.other_claims({'direct-issue-372':dict(route='issue',item=self.issue(372),submission=ct,verification=checked)},{},{})['other-contingency-tables']['claims']
                self.assertEqual(listed[0]['display'],'20{,}400d^{17}')
                self.assertIn('BigOSpeedrun.ContingencyTables.'+scope+' at commit',listed[0]['proofScope'])
        for bound,display,scope in [('3/2*d^5','1.5d^{5}','Bound 5 (3/2)'),('80001*d^16','80{,}001d^{16}','Bound 16 (80001)'),
                                    ('20400*d^17','20{,}400d^{17}','Bound 17 (20400)'),('1*d^0','1d^{0}','Bound 0 (1)')]:
            with self.subTest(bound=bound):
                listed=r.other_claims({'direct-issue-373':dict(route='issue',item=self.issue(373),submission=dict(ct,bound=bound),verification=proof)},{},{})['other-contingency-tables']['claims']
                self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['bound']),(bound,display,'\\mathrm{gap}^{-1}\\le '+display))
                self.assertIn('BigOSpeedrun.ContingencyTables.'+scope+' at commit',listed[0]['proofScope'])
        # Heilbronn (verifier #105): a saving, higher is better. The shown value is rounded down, never up.
        heilbronn=dict(sub,problem='heilbronn-triangle',bound='2/100866719')
        listed=r.other_claims({'direct-issue-81':dict(route='issue',item=self.issue(81),submission=heilbronn,verification=proof)},{},{})['other-heilbronn-triangle']['claims']
        self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['bound']),
                         ('2/100866719','\\approx1.98281\\cdot10^{-8}','\\eta\\ge 1.98281\\cdot10^{-8}'))
        self.assertIn('BigOSpeedrun.HeilbronnTriangle.Bound (2/100866719)',listed[0]['proofScope'])
        self.assertEqual(r.display_down('1/50893237'),('1.96489\\cdot10^{-8}','\\approx1.96489\\cdot10^{-8}'))
        self.assertEqual(r.display_down('1/2'),('5\\cdot10^{-1}','5\\cdot10^{-1}'))
        self.assertEqual(r.display_down('1/9999999999999999999999999999999999999999')[0],'1\\cdot10^{-40}')
        self.assertEqual(r.display_down('1/100000000'),('1\\cdot10^{-8}','1\\cdot10^{-8}'))
        # darkhipo's comparator exponent 1/(100000 K), a 237-digit denominator (verifier #105): the row form.
        from math import comb
        q=100000*(comb(comb(163,41),3)**2+1)
        tiny=dict(sub,problem='heilbronn-triangle',bound=f'1/{q}')
        listed=r.other_claims({'direct-issue-82':dict(route='issue',item=self.issue(82),submission=tiny,verification=proof)},{},{})['other-heilbronn-triangle']['claims']
        shown=r.display_down(f'1/{q}')[0]
        self.assertTrue(shown.endswith('\\cdot10^{-237}') and shown.startswith('7.'),shown)
        self.assertEqual((listed[0]['value'],listed[0]['display'],listed[0]['bound']),(f'1/{q}','\\approx'+shown,'\\eta\\ge '+shown))
        # No board row for it, and prepare writes the file.
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);root=Path(temp.name)
        # Committed board snapshots, not the live boards, which the hourly refresh changes.
        fixtures=json.loads((ROOT/'direct-fixtures/board-snapshots.json').read_text())
        for slug in r.SLUGS.values():(root/(slug+'.json')).write_bytes(r.json_bytes(fixtures[slug]))
        (root/'registry.json').write_bytes(r.json_bytes({'checked_at':'2026-10-10','updated_at':'2026-10-10T00:00:00Z'}))
        (root/'direct-trust.json').write_bytes((ROOT/'direct-trust.json').read_bytes())
        files=r.prepare(root,{'direct-issue-60':claims['direct-issue-60']},{},'2026-10-23T12:00:00Z',{},json.loads((ROOT/'direct-trust.json').read_text()))
        self.assertEqual(json.loads(files['direct-other.json'])['boards'],boards)
        for slug in r.SLUGS.values():
            if slug+'.json' in files:self.assertNotIn('direct-issue-60',files[slug+'.json'].decode())

    def test_final_ambiguous_cannot_reuse_early_pass(self):
        importer=r.Importer(DiscoveryAPI())
        claim=dict(route='issue',item=self.issue(),submission=d.parse_body(self.issue()['body']))
        key='direct-issue-5'
        importer.retain_outcome(key,claim,'lean',{'decision':'lean-verified'},{'marker':'early'})
        importer.retain_outcome(key,claim,'final',{'decision':'pending'},{'marker':'ambiguous'})
        importer.retain_outcome(key,claim,'lean',{'decision':'lean-verified'},{'marker':'late-early'})
        self.assertNotIn('verification',claim)

    def test_merged_rejected_pr_remains_claimed_after_restart(self):
        key='direct-pr-6';sub=dict(d.parse_body(self.issue()['body']),source_subdir='submissions/dft/alice-proof')
        pr=dict(number=6,state='closed',merged=True,labels=[],head={'sha':sub['commit']},user={'login':'alice'},created_at='2026-10-10T12:00:00Z',html_url='https://github.com/bigospeedrun/verifier/pull/6')
        importer=r.Importer(DiscoveryAPI(prs=[pr]))
        claim=dict(route='pull_request',item=pr,submission=sub)
        importer.retain_outcome(key,claim,'final',{'decision':'blocked'},{'marker':'rejection'})
        recovered=importer.verify({key:dict(route='pull_request',item=pr,submission=None)},dict(final_states=copy.deepcopy(importer.final_states)))
        row,meta,_=r.row_for(key,recovered[key],'2026-10-11T00:00:00Z')
        self.assertEqual(row['tier'],'claimed');self.assertEqual(row['upstream_status'],'merged')
        self.assertNotIn('rerun_status',row);self.assertNotIn('receipt_url',meta)
