export const breakthroughLabel = 'Agent breakthrough';
export const breakthroughDefinition = 'The first result by AI agents that broke the classic bound. It starts the race.';
// Nil, 2026-11-06: when a human is an author, the first result is "Agent-assisted", unless the source says that agents did
// all the work (a lab row such as OpenAI's keeps the plain label). A claim of src/lib/other-bounds.json marks it with
// `assisted: true` (on the claim that the table labels, checked by a test); a board marks its record here.
export const assistedBreakthroughLabel = 'Agent-assisted breakthrough';
export const assistedBreakthroughDefinition = 'The first result by AI agents working with named human authors that broke the classic bound. It starts the race.';
// Nil, 2027-01-01 (metric TSP): on a race that humans started before the agents, the human result that broke the classic bound has
// its own label, and no later row of that race has one. A claim of src/lib/other-bounds.json marks it with `human: true`.
export const humanBreakthroughLabel = 'Human breakthrough';
export const humanBreakthroughDefinition = 'A result by human authors that broke the classic bound before any AI agents did. For now, only the metric TSP race has this label, and it takes the place of the agent label there.';
export const breakthroughLabelOf = (assisted?: boolean, human?: boolean) => human ? humanBreakthroughLabel : assisted ? assistedBreakthroughLabel : breakthroughLabel;
// A race with no baseline (Z in Q, Busy Beaver ZFC) has no classic bound to break, and its first rows can be older than the first
// result by agents, so its label says only what is true there.
export const breakthroughDefinitionOf = (assisted?: boolean, baseline = true, human = false) => human ? humanBreakthroughDefinition : !baseline
  ? `The first result in this race by AI agents${assisted ? ' working with named human authors' : ''}.`
  : assisted ? assistedBreakthroughDefinition : breakthroughDefinition;
const assistedBoardBreakthroughs = new Set(['integer-factoring/rudich-rousseau-2026']);
export const isAssistedBreakthroughRecord = (slug: string, id: string) => assistedBoardBreakthroughs.has(slug + '/' + id);
// Nil, 2026-12-31: two levels. "Human Verified" stopped as a level, and its rows are Claimed with a note (ReviewNote).
export const evidenceLevels = [
 {id:'claimed', name:'Claimed', definition:'The result is published, but we have not checked a Lean proof of it. When another repository reviewed it, a note on the row names that repository.'},
 {id:'lean-verified', name:'Lean Verified', definition:'We rebuild its Lean proof from source and check, with the Lean kernel, that it proves our exact problem statement. A result also counts when prove2.me, which checks each proof with Lean on its server, proved it and we reviewed that its Lean statement is our problem statement. A result also counts when at least two people other than its authors each publish their own build of its Lean proof and a kernel check that accepts it, and we reviewed that its Lean statement is our problem statement; the note of that result names them.'},
] as const;
export type EvidenceLevel = typeof evidenceLevels[number]['id'];
// The line under a row's authors on a refile or port of the authors' proof (Nil, 2026-11-09: the refiler or porter is
// never an author). Nil, 2026-11-15 ("what does ported mean?"): the terms are defined once, on the About page
// (#credit-lines), and each place that shows the line links there.
export const creditLines = [
 {id:'ported', prefix:'Ported by ', name:'Ported by', definition:"The porter took the authors' published Lean proof and made only the changes that the checker (our verifier or prove2.me) needs to check it, such as a small bridge file to our exact problem statement or a move to the checker's Lean version. The proof stays the authors' work. The porter is not an author."},
 {id:'refiled', prefix:'Refiled by ', name:'Refiled by', definition:"Someone other than the authors submitted the authors' proof. The refiler is not an author."},
] as const;
export const creditLine = (line:string) => creditLines.find(item => line.startsWith(item.prefix));
export const creditLineUrl = (line:string):string => '/about#' + (creditLine(line)?.id ?? 'credit-lines');
// Nil, 2026-11-04: of two rows with an equal bound, the Lean Verified row ranks before the Claimed row; inside one level the
// earlier row ranks first. Larger is higher; an unknown level is Claimed.
export const evidenceOrder = (level?:string):number => level==='lean-verified'?1:0;
export const evidenceName = (level:EvidenceLevel):string => evidenceLevels.find(item=>item.id===level)!.name;
export const classifyEvidence = (input:{proofPassed:boolean}):EvidenceLevel => input.proofPassed?'lean-verified':'claimed';
// A review by another repository. A Claimed row shows it as a small note with a link; it changes no level and no rank.
export interface ReviewNote {name:string; url:string}
// The CrocSwap review of an integer multiplication row: CrocSwap's own record of a pull request, not a merge alone (certified: see
// crocswapVerification in src/lib/crocswap-cert.ts; Lead ruling b3, 2026-10-30), or its selected main-branch result.
export function crocswapReview(input:{slug:string;repo:string;upstreamSelected?:boolean;certified?:boolean;submissionUrl?:string;source?:string}):ReviewNote|undefined {
 if(input.slug!=='integer-multiplication'||input.repo!=='CrocSwap/integer-mult-bounds'||(input.certified!==true&&input.upstreamSelected!==true))return undefined;
 // An accepted pull request is the review; a selected README entry uses its pinned source.
 const url=/^https:\/\/github\.com\/CrocSwap\/integer-mult-bounds\/pull\/\d+\/?$/.test(input.submissionUrl??'')?input.submissionUrl:input.source;
 return url?{name:'CrocSwap',url}:undefined;
}
// An Other bounds row may name one review repository (reviewRepository in src/lib/other-bounds.json). A claim whose pull
// request that repository merged (review.status 'merged') has the note; an open or closed pull request has none.
export interface OtherReviewRepository {name:string; url:string}
export interface OtherClaimReview {pr:number; status:string} // status: 'open', 'merged' or 'closed'
export const otherReviewPrUrl=(reviewRepository:OtherReviewRepository,review:OtherClaimReview):string=>`${reviewRepository.url}/pull/${review.pr}`;
export const reviewerName=(reviewRepository:OtherReviewRepository):string=>reviewRepository.name.split('/').at(-1)!;
export function otherReview(reviewRepository:OtherReviewRepository|undefined,claim:{review?:OtherClaimReview}):ReviewNote|undefined {
 return reviewRepository&&claim.review?.status==='merged'?{name:reviewerName(reviewRepository),url:otherReviewPrUrl(reviewRepository,claim.review)}:undefined;
}
// Repository admission is separate from evidence strength: open submissions and independent claims remain eligible.
export function isBoardEntry(slug:string,record:{id?:string;repo:string;upstreamStatus:string;reproductionOf?:string}):boolean {
 if(record.reproductionOf||record.id==="classical-baseline")return false;
 return !(slug==='integer-multiplication'&&record.repo==='CrocSwap/integer-mult-bounds'&&record.upstreamStatus==='closed-unmerged');
}

export function isBreakthroughRecord(slug:string,id:string):boolean {
 const originals:Record<string,string>={'matrix-multiplication':'openai-matrix-nine-fourths-2026','integer-multiplication':'openai-original-109','exact-dft':'exact-dft-2026','3sum':'anthropic-2026','apsp':'anthropic-2026','subset-sum':'subset-sum-2026','3sat':'openai-eth-2026','integer-factoring':'rudich-rousseau-2026','integer-factoring-randomized':'cogentic-randomized-1-3-2026','directed-sssp':'directed-sssp-2026'};
 return originals[slug]===id;
}
// The checkbox "Show claimed results" has a use only where both levels exist (Nil, 2026-12-31). Without it a page shows all rows.
export const hasClaimedToggle=(levels:readonly string[]):boolean=>evidenceLevels.every(level=>levels.includes(level.id));
