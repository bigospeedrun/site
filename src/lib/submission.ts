import type {Problem} from './types';
import campaignSlugs from './prove2me-campaigns.ts';

export const verifierUrl = 'https://github.com/bigospeedrun/verifier';
export const discordUrl = 'https://discord.gg/JEN582WvNv';
// The Discord channel where people post new results.
export const submitChannel = '#submit-a-result';

// Supported trusted statements, checked against the verifier README on 2026-10-11.
// Add a site slug here when the verifier accepts submissions for its statement.
export const verifierProblems: ReadonlySet<string> = new Set(['exact-dft', '3sum', 'apsp', 'subset-sum', 'directed-sssp', '3sat', 'matrix-multiplication']);

// The verifier takes a pull request only for these (PR_PROBLEMS in its scripts/pr_submissions.py, checked on 2026-12-31).
// Its issue form takes every problem, so a new problem needs a change here only when a pull request works for it too.
export const pullRequestProblems: ReadonlySet<string> = new Set(['exact-dft', '3sum', 'apsp']);

// Other bounds rows whose verifier route is open: the verifier's issue form lists them, and data/direct-trust.json
// has their profile. Our verifier is the main path (Nil, 2026-10-19). guide: how to convert an existing proof repository.
export const verifierIssueUrl = verifierUrl + '/issues/new?template=lean-submission.yml';
export const verifierOtherRows: Readonly<Record<string, {guide?: string}>> = {
  'average-sensitivity': {},
  catalan: {guide: verifierUrl + '/blob/main/docs/convert-layout.md'},
  snaky: {},
  'heilbronn-triangle': {},
  'prime-gaps': {},
  'unit-distance-grid': {},
  'matroid-prophet': {},
  'van-der-waerden': {},
  'critical-line-zeros': {},
  'contingency-tables': {},
  'union-closed': {},
  'walsh-hadamard-depth-two': {},
  'sidorenko': {},
};

export function submissionRoute(problem: Pick<Problem, 'slug' | 'repos'>) {
  if (problem.repos.some(repo => repo.open)) return 'review';
  return verifierProblems.has(problem.slug) ? 'verifier' : 'site';
}

// Races that have a prove2.me campaign: the page where proofs of the race's bound are submitted.
// prove2.me checks each proof with Lean on its server. The list is derived from the campaigns that
// data/prove2me-trust.json reviews (scripts/sync-data.mjs writes src/lib/prove2me-campaigns.ts), so
// a new campaign there shows on the pages by itself. Board keys: a race slug, or other-<slug> for an
// Other bounds row.
// The campaign of matrix multiplication is only for the exponent, which is settled at 9/4. The race is for the factor behind
// n^(9/4) (Nil, 2026-12-31), so the pages do not send people there. The importer still reads that campaign.
const settledCampaigns: ReadonlySet<string> = new Set(['matrix-multiplication']);
export const prove2meCampaigns: Readonly<Record<string, string>> = Object.fromEntries(
  Object.entries(campaignSlugs).filter(([board]) => !settledCampaigns.has(board)).map(([board, slug]) => [board, 'https://prove2.me/campaigns/' + slug]));
export const prove2meCampaign = (problem: Pick<Problem, 'slug'>): string | undefined => prove2meCampaigns[problem.slug];
export const prove2meCampaignForOther = (rowSlug: string): string | undefined => prove2meCampaigns['other-' + rowSlug];
