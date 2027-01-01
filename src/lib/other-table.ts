// The rows of the table of an Other bounds row (Nil, 2026-11-04: "the agent breakthrough is missing from the table").
// A row whose baseline is OpenAI's release (a baseline without a label) shows that baseline as a row of its own: the
// row's Agent breakthrough, credited to OpenAI, Claimed. It ranks by the rules of the claims (other-rank.ts). When its
// number cannot be read with the numbers of the claims, it ranks last: each claim of the row improved on it.
// A row with a Classic baseline (a published paper) keeps that baseline above the table; its agent breakthrough is its
// first claim marked agent. Only the table shows the baseline row: the leader, the landing page, chat-knowledge and
// the records feed read the claims, so the race-start row never posts.
// A row with no baseline (Z in Q: no bound existed before its first claim; Busy Beaver ZFC: Nil, 2026-11-17, no classic
// baseline) shows no baseline; like a row with a Classic baseline, its agent breakthrough is its first claim marked agent.
// For Busy Beaver ZFC that is 354 (Nil, 2026-12-30: the label only, still no classic baseline).
import {otherClaimNumber, parseDegreeClaim, rankOtherClaims} from './other-rank.ts';
import type {EvidenceLevel} from './evidence.ts';
import avatars from './author-avatars.json' with {type: 'json'};

type Baseline = {label?: string; value: string; display?: string; exactValue: string; bound: string; url: string; date: string};
type Claim = {handle: string; display: string; value: string; date: string; evidence?: string; agent?: boolean; assisted?: boolean; human?: boolean; baseline?: boolean; attained?: boolean};
export type BaselineClaim = {handle: string; display: string; value: string; bound: string; date: string; dateSource: string; dateKind: string;
  url: string; evidence: 'claimed'; note: string; proofScope: string; authors: {name: string; url: string; avatar?: string}[]; attained?: boolean; breakthrough: true};

export const isClassicBaseline = (baseline: {label?: string} | undefined) => Boolean(baseline?.label);
// A baseline without a label is OpenAI's release, shown as the row's Agent breakthrough.
export const isOpenAIBaseline = (baseline: {label?: string} | undefined) => baseline !== undefined && !baseline.label;

export function baselineClaim(baseline: Baseline | undefined): BaselineClaim | undefined {
  if (!baseline || !isOpenAIBaseline(baseline)) return undefined;
  return {handle: 'openai-baseline', display: baseline.display ?? baseline.value, value: baseline.exactValue, bound: baseline.bound,
    date: baseline.date, dateSource: baseline.url, dateKind: 'first-stated', url: baseline.url, evidence: 'claimed', note: '',
    proofScope: 'A written proof in OpenAI\'s preprint, released with the start of this race. We have not checked a Lean proof of it.',
    // The author links OpenAI's GitHub profile, never the preprint: that is the row's source (Lead, 2026-11-08, site#17).
    // The baseline row is made here, not in other-bounds-data.ts, so it takes OpenAI's avatar here too (site#20, 2026-11-10:
    // the Heilbronn table showed initials for OpenAI's row while the board pages showed its picture).
    authors: [{name: 'OpenAI', url: 'https://github.com/openai', ...((avatars as Record<string, string>).openai ? {avatar: (avatars as Record<string, string>).openai} : {})}], breakthrough: true};
}

// Every claim has a number, or every claim is an A d^p claim: the order of rankOtherClaims is then by value.
const byValue = (claims: Pick<Claim, 'display' | 'value'>[]) =>
  claims.every(c => parseDegreeClaim(c.display) !== null) || claims.every(c => otherClaimNumber(c) !== null);

export function otherTableRows<C extends Claim>(family: {baseline?: Baseline; claims: C[]; direction: string; rankBy?: string[]}): {claim: C | BaselineClaim; rank: number; tie: boolean}[] {
  // A claim with `baseline: true` is OpenAI's baseline result itself, listed as a claim so that a maintainer rerun can
  // bind to it (van-der-waerden, task 55f01df6): it takes the place of the baseline row.
  const base = family.claims.some(c => c.baseline) ? undefined : baselineClaim(family.baseline);
  if (!base) return rankOtherClaims(family.claims, family.direction, family.rankBy);
  // In date order, as the claims are: of equal rows at one level the earlier ranks first.
  const at = family.claims.findIndex(c => Date.parse(c.date) > Date.parse(base.date));
  const all: (C | BaselineClaim)[] = at < 0 ? [...family.claims, base] : [...family.claims.slice(0, at), base, ...family.claims.slice(at)];
  if (byValue(all) || !byValue(family.claims)) return rankOtherClaims(all, family.direction);
  return [...rankOtherClaims(family.claims, family.direction), {claim: base, rank: family.claims.length + 1, tie: false}];
}

// The claim that the table labels Human breakthrough: its data says `human: true` (Nil, 2027-01-01, metric TSP). It is then the one
// breakthrough of its race (Lead, 2027-01-01): no other row has a label, and the landing page and the X rule (x-skip.ts) read it.
export const isHumanTableBreakthrough = (claim: object): boolean => 'human' in claim && claim.human === true;

// The claim that the table labels Agent breakthrough: the OpenAI baseline row (or the claim that stands for it), or on a row with a Classic baseline its
// first claim marked agent.
export function isTableBreakthrough(family: {baseline?: {label?: string; value: string}; claims: Claim[]}, claim: object): boolean {
  if ('breakthrough' in claim && claim.breakthrough === true) return true;
  if ('baseline' in claim && claim.baseline === true && isOpenAIBaseline(family.baseline)) return true;
  if (isOpenAIBaseline(family.baseline) || family.claims.some(isHumanTableBreakthrough)) return false;
  const first = family.claims.filter(c => c.agent).sort((a, b) => Date.parse(a.date) - Date.parse(b.date))[0];
  return first !== undefined && first === claim;
}

// The claim that the table labels Agent-assisted breakthrough: the labelled claim, when its data says `assisted: true`.
export function isAssistedTableBreakthrough(family: Parameters<typeof isTableBreakthrough>[0], claim: object): boolean {
  return isTableBreakthrough(family, claim) && 'assisted' in claim && claim.assisted === true;
}

// The evidence level that the table shows for a claim, which the evidence filters read.
export function shownLevel(claim: {evidence?: string}): EvidenceLevel {
  return claim.evidence === 'lean-verified' ? 'lean-verified' : 'claimed';
}
