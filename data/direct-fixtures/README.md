Offline test fixtures only. These files do not authorize a verifier revision or a registry import.
Trusted statement snapshots and profiles come from the local verifier contract inspected on 2026-10-10.
Historical receipt replay is tested as non-importable. Tests construct synthetic GitHub metadata.
No Lean or submitted code is executed. Statement copyright and license notices are retained in each source.

The reference gate is `current_record_gate` in `data/direct_import.py`.
Resolve bigospeedrun/site main to one commit, then read the problem JSON at that
commit. Its output schema is version 1: problem_id, site_commit, data_sha256,
checked_at, direction, score, score_relation, leader_ids, and
any_lean_verified_at_bound. The direction is redundant with the problem model.
The selector includes all board evidence levels, excludes classical-baseline and
reproductions, and can exclude the candidate issue URL. A tied attained bound
qualifies only when the matching leaders are not already Lean Verified.

The hourly direct_refresh.py now discovers open issues and PRs and admits
receipt-backed rows through direct_import.py and direct_pr.py. Source credit is
the authenticated submitter login; the site author snapshot supplies profile
names. Submission creation time is labeled as such, not paper priority.

The reviewed controller policy is in data/direct-trust.json. It pins every tracked
non-submissions blob at verifier 49c04a7818afddbd32f21b74fe7206a411bde6c7.
New source-only merges can produce trusted runs; other repository changes need review
and a policy update. Both workflow IDs, run attempts and artifact digests are
checked against API metadata. The fixed-bound dft233 profile can admit a trusted
legacy receipt for its one exact saving; the public form cannot select profiles.

Run `python3 data/direct_refresh.py --check-only` for a data-only dry run, or omit
that flag to apply a staged, schema-validated transaction. GITHUB_TOKEN supplies
GitHub read access. Failed refreshes leave the previous bundle intact, and the
workflow's separate continue-on-error step allows other imports to finish.
Receipt archives and API provenance are kept under data/sources for artifact
expiry. Closed issues and closed-unmerged PRs disappear; merged verified PRs stay.

Final producer contract checked against verifier commit `01c71e9` on 2026-10-10.
The form and envelope fixtures are byte copies from that commit.

On 2026-10-11, test-source exclusion was added before receipt admission.
`is_test_submission` is the shared filter for both GitHub issue and PR metadata:
a `test` label or a propagated `test_only: true` excludes every evidence tier,
including Claimed. Both receipt routes and open-claim discovery apply this filter using current
GitHub labels. Smoke issue #1 and PR #2 are also permanently excluded by number.

PR envelope/receipt fixtures were read at verifier 49c04a7. They remain synthetic
and non-importable. Production proof outcomes are never inferred from fixtures.

Early publication contract reviewed at verifier 038a82c on 2026-10-11.
The prior 49c04a7 policy is retained for its in-flight final-only smoke.
Early evidence binds a completed trusted publisher, the source run and attempt,
the immutable -lean proof artifact, and verification_stage=lean in both envelope
and receipt. Only exact-target Lean acceptance with the permitted-axiom audit and
nanoda pending/advisory_queued can use this path. Source verification may still run.
Final outcomes are retained per submission fingerprint in direct-submissions.json.
A final nanoda rejection removes Lean Verified status. An eligible open or merged
submission remains Claimed, with the rejection stated in its proof status. The
rejected source cannot regain Verified status after artifact expiry or a late
early-publisher result. A final ambiguous result removes early Verified
status. A changed source is a new submission fingerprint. Smoke identities and all
test flags remain excluded. The publisher owns the maintainer rejection alert.

Live issue smoke replay checked on 2026-10-11:
https://github.com/bigospeedrun/verifier/actions/runs/38089724305
The two live-issue-smoke ZIPs are unchanged public GitHub artifacts 11686036945
(result) and 11686437001 (proof). live-issue-smoke-api.json retains the API fields
used by validation. Both archive digests, the exact raw receipt hash, and every
receipt-listed evidence hash are tested offline. Both kernels and the permitted
axiom audit passed. The original envelope stays fixture_only/test_only and is
rejected, even without its test label. Its raw receipt equals the envelope receipt.

The counterfactual test changes only test flags, envelope admission status, and
resulting receipt/archive hashes. It preserves all proof outcomes, theorem targets,
source pins, log hashes and timestamps. This copy passes receipt validation but is
not a new proof run or a board import. Discovery still permanently excludes issue
1 and PR 2. The generic PR early receipt is covered below; its final nanoda outcome remains pending.


Live PR early receipt replay checked on 2026-10-11:
https://github.com/bigospeedrun/verifier/actions/runs/38099440876
Publisher: https://github.com/bigospeedrun/verifier/actions/runs/38099445948
The live-pr-smoke ZIPs are unchanged public artifacts 11688532955 (proof) and
11688234279 (publisher result). Both archive digests, raw receipt hash and every
listed evidence-file hash match. The API confirmed PR 2 merged as
79878b79d2eec01cbdc40417547cd2d99d6aba04. The source folder, manifest and changed-file
list were independently inspected through the GitHub API at the verified head and
base pins; live-pr-smoke-api.json saves that inspected layout and API identities.
Controller content matched the reviewed 038a82c policy for both workflows.

The original test-only envelope is excluded with or without its test label. The
counterfactual test clears only test flags, changes importable to true, and updates
the derived request/receipt/archive hashes. All actual proof results, theorem
names, exact bound, source pins and proof log hashes remain unchanged. That copy
admits as Lean Verified with nanoda advisory pending and requires API-confirmed
merge. It is not a new proof run, and PR 2 remains permanently excluded from
production discovery. The final nanoda result is not asserted by this fixture.

Final PR replay checked on 2026-10-11: source run 38099440876 completed successfully;
publisher run 38105662522 published artifacts 11689691758 (proof) and 11689541707
(result). The unchanged archives are live-pr-final-*.zip. Raw receipt SHA256 is
6ea83cedd5cd9027d3de374ebf29c304e92c0779dd45ef6e2aeb9a69606d114b.
Both kernels and the permitted-axiom audit passed. The same real-exclusion and
counterfactual-admission tests now cover the final stage, including API merge.

Publisher commit 00844597c637bebb242b1860e9be797f3ffaab42 was reviewed separately:
excluding submission folders, its only changes from 038a82c are two documentation
links (AGENTS.md and README.md) and docs/new-statements.md. It is now an exact
additional controller snapshot; no verifier code or workflow identity changed.
This does not approve later controller revisions automatically.

Statement copies are named after their challenge file, except where two profiles share a file name.
`statement_fixtures` in data/direct-trust.json then names the copy by challenge path
(`direct_import.statement_fixture`). Catalan keeps Statement.lean (sha256 9ba7370f). Subset Sum
(challenges/subset-sum/Statement.lean, sha256 80bc6d28, verifier 56c9b1e, 2026-11-01) is SubsetSumStatement.lean.
3-SAT (challenges/3sat/VerifierStatement.lean, sha256 33c48181, verifier 90989c8, 2026-11-15) is
ThreeSatVerifierStatement.lean. 3sat-chain-smoke-receipt.json is a byte copy of receipt.json of the 3-SAT check
chain smoke (verifier run 43624031679, test issue #195, verifier 1c83d79, bound 1/2): a test vector only, since
the smoke is test_only.
Unit-distance final grid (challenges/other-unit-distance-grid/Statement.lean, sha256 05831fea, verifier 769723d,
2026-12-05) is UnitDistanceGridStatement.lean.
Matroid prophet (challenges/other-matroid-prophet/Statement.lean, sha256 9feca02b, verifier d46674a, 2026-12-05) is
MatroidProphetStatement.lean.
Van der Waerden numbers (challenges/other-van-der-waerden/Statement.lean, sha256 4dc45e6d, verifier #259, 2026-12-08) is
VanDerWaerdenStatement.lean. Its route is not open yet: the verifier keeps it in submissions.CLOSED until the
maintainer smoke passes, so there is no receipt to replay here and the row shows no submit line.
Simple zeta zeros on the critical line (challenges/other-critical-line-zeros/Statement.lean, sha256 1a523ee6, verifier #264,
2026-12-09) is CriticalLineZerosStatement.lean. Its route is not open yet: the verifier keeps it in submissions.CLOSED
until the maintainer smoke passes, so there is no receipt to replay here and the row shows no submit line.
Contingency-table sampling (challenges/other-contingency-tables/Statement.lean, sha256 bf346962, verifier #321, 2026-12-13)
is ContingencyTablesStatement.lean. Its route opens with the verifier opening commit after the maintainer runs (#351 to
#354, all test_only, never imported), so there is no receipt to replay here yet.
Union-closed sets (challenges/other-union-closed/Statement.lean, sha256 66d50737, task 66e56b49, 2026-12-19) is
UnionClosedStatement.lean. Its route opens with the verifier opening commit 834d285 after the maintainer runs (#402 to
#406, all test_only, never imported), so there is no receipt to replay here yet.

Live 3-SAT chain replay checked on 2026-11-15: verifier #205, run
https://github.com/bigospeedrun/verifier/actions/runs/43694265500 at verifier f5e8aee (OpenAI's proof ported by
Big O Speedrun, bigospeedrun/verifier-smoke-3sat@42b408a, bound 1/2). The two live-3sat-chain ZIPs are unchanged
public GitHub artifacts 14159774550 (result) and 14159319336 (proof); live-3sat-chain-api.json retains the API
fields used by validation. The proof archive holds the chain jobs' files (audit.log among them) with their hashes,
and the real result validates as Lean Verified. The #204 run (43669454457, verifier 486a851) passed, but its
archive did not hold the audit.log that its receipt named, so the site refused it; a copy of #205 in that layout
is refused the same way ("Unchecked kernel/audit log").
Matrix multiplication (challenges/matrix-multiplication/OverheadStatement.lean, sha256 c06e3d56, verifier 69c186f, 2026-12-31) is
MatrixOverheadStatement.lean: OpenAI's MatrixMultiplication.lean, then our definitions of the running time behind n^(9/4).

WalshHadamardStatement.lean is a byte copy of the verifier's challenges/other-walsh-hadamard-depth-two/Statement.lean (Nil and Lead,
2026-12-31). Its route opens after the maintainer runs of smoke.WH_FIXTURE and smoke.WH_MUTATIONS.

SidorenkoStatement.lean is a byte copy of the verifier's challenges/other-sidorenko/Statement.lean (verifier #478, Lead 2027-01-01).
Its route opens after the maintainer runs of smoke.SI_FIXTURE and smoke.SI_MUTATIONS.
