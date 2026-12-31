import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, existsSync} from 'node:fs';
import {closedBoards, boardNotices, closedBoardLead, closedBoardLinks, closedBoardText, isClosedBoard} from './closed-boards.ts';
import {closedBoardHtml} from './closed-boards-html.ts';
import {createKnowledge} from './chat-knowledge.ts';
import type {Problem, RecordEntry} from './types.ts';
import {landingRecords, closedLandingRecords} from './landing-records.ts';

const matrix = JSON.parse(readFileSync(new URL('../data/matrix-multiplication.json', import.meta.url), 'utf8'));
const value = (score: string) => score.includes('/') ? Number(score.split('/')[0]) / Number(score.split('/')[1]) : Number(score);

// Nil, 2026-12-31: the matrix multiplication race is open again, for the factor behind n^(9/4). The exponent stays settled, so its
// note is true only while the best row is exactly 9/4.
test('exact DFT is the only closed Big O race, only two open races have a note, and the best matrix multiplication row is exactly 9/4', () => {
  assert.deepEqual(Object.keys(closedBoards), ['exact-dft']);
  assert.deepEqual(Object.keys(boardNotices), ['integer-factoring-randomized', 'matrix-multiplication']);
  assert.equal(matrix.score.direction, 'lower-is-better');
  assert(matrix.records.some((r: {id: string; score: string}) => r.id === 'openai-matrix-nine-fourths-2026' && r.score === '9/4'));
  assert.deepEqual(matrix.records.filter((r: {score: string}) => value(r.score) < 2.25).map((r: {id: string}) => r.id), [], 'no row below 9/4');
});

// Nil, 2026-12-31 (ask d5712607): the rows that name the Riemann hypothesis or the Dirichlet GRH no longer assume an unproved
// hypothesis. The note must say so, point at the Quasi-Riemann race, and claim no check of our own.
test('the factoring note points at the Quasi-Riemann race and claims no check of ours', () => {
  const text = boardNotices['integer-factoring-randomized'];
  const links = closedBoardLinks(text);
  assert.deepEqual(links.map(l => l.label), ['Quasi-Riemann race']);
  assert.equal(links[0].url, 'https://bigospeedrun.com/other/quasi-riemann');
  assert.match(text, /no longer assume an unproved hypothesis/);
  assert.match(text, /We have not checked the combined proofs ourselves/);
  // The board still has rows whose titles name the hypotheses, or the note has nothing to explain.
  const board = JSON.parse(readFileSync(new URL('../data/integer-factoring-randomized.json', import.meta.url), 'utf8')) as {records: {title: string}[]};
  assert(board.records.some(r => /\bGRH\b|Riemann/.test(r.title)), 'a row still names a hypothesis');
  assert.doesNotMatch(text.replace(/\\\(.*?\\\)/g, ''), /[<>&]/);
  const html = closedBoardHtml(text);
  assert.equal(html.match(/<a href="https:\/\/[^"]+" target="_blank" rel="noopener">/g)?.length, 1);
  assert.doesNotMatch(html, /katex-error|\]\(|\\\(/, 'no link or math source is left');
});

test('the matrix multiplication note links both rebuilds and the preprint, and does not call the bound for each n verified', () => {
  const text = boardNotices['matrix-multiplication'];
  const links = closedBoardLinks(text);
  assert.deepEqual(links.map(l => l.label), ['Lean proof', 'our verifier run', 'stored receipt', 'Carlos Toledo\'s check', 'preprint', 'Submit a Lean proof']);
  assert.equal(links[0].url, 'https://github.com/openai/math/blob/92b516ef8e2abf66c3db7aa31438d3010bc7956f/lean/OAI/LinearAlgebra/SpectralBooks/ExactExponent.lean#L11');
  assert.equal(links[1].url, 'https://github.com/bigospeedrun/verifier/actions/runs/45538609390');
  assert.equal(links[2].url, 'https://bigospeedrun.com/sources/matrix-exponent-45538609390-1-source.json');
  assert(existsSync(new URL('../../public/sources/matrix-exponent-45538609390-1-source.json', import.meta.url)), 'the stored receipt is in public/');
  assert.equal(links[3].url, 'https://github.com/carlostoledo1891/cert-machine/tree/801cd9c19c7dfa3ff339088bebe1e5c1bf07d1cf/corpus/omega-nine-fourths/runs/p1/pod');
  assert.equal(links[4].url, 'https://github.com/openai/math/tree/92b516ef8e2abf66c3db7aa31438d3010bc7956f/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026');
  assert.equal(links[5].url, 'https://github.com/bigospeedrun/verifier#submit');
  // Readers took "9/4 is proved" as "n^2.25 is reached" (Discord, 2026-12-31).
  assert.ok(text.includes('for every \\(\\varepsilon > 0\\), but not \\(O(n^{9/4})\\) itself.'));
  assert.match(text, /That bound is from the paper only, and we have not verified it\./);
  assert.doesNotMatch(text.replace(/\\\(.*?\\\)/g, ''), /[<>&]/);
  const html = closedBoardHtml(text);
  assert.equal(html.match(/<a href="https:\/\/[^"]+" target="_blank" rel="noopener">/g)?.length, 6);
  assert.match(html, /class="katex"/);
  assert.doesNotMatch(html, /katex-error|\]\(|\\\(/, 'no link or math source is left');
});

// A closed race says so in the chat knowledge, so the chat does not call it open; the note of an open race is there too.
test('the chat knowledge marks only the exact DFT board as closed, and carries the matrix multiplication note', () => {
  const problem = (slug: string) => ({slug, title: slug, scope: '', symbol: 'omega', direction: 'lower-is-better', lastDataCheck: '2026-11-25', records: [], repos: []}) as unknown as Problem;
  const rows = createKnowledge(['3sum', 'matrix-multiplication', 'exact-dft'].map(problem), '2026-11-25').problems;
  assert.deepEqual(rows.filter(r => 'closed' in r).map(r => r.path), ['/exact-dft']);
  assert.equal(rows.find(r => r.path === '/exact-dft')?.closed, closedBoardText(closedBoards['exact-dft']));
  assert.deepEqual(rows.filter(r => 'note' in r).map(r => r.path), ['/matrix-multiplication']);
  assert.match(String(rows.find(r => r.path === '/matrix-multiplication')?.note), /Lean proof \(https:\/\/github\.com\/openai\/math\/blob\/92b516ef8e/);
});

// Discord #matrix-multiplication, 2026-12-14: the board said "Race closed!" but the landing page kept it in the open Big O
// table. The landing page (index.astro) moves each row that isClosedBoard marks to the Closed races group.
test('the landing page moves the exact DFT row, and no other Big O row, to the Closed races group', () => {
  const index = readFileSync(new URL('../pages/index.astro', import.meta.url), 'utf8');
  const slugs = [...index.matchAll(/\{slug:'([a-z0-9-]+)'(?:, modelId:'([a-z0-9-]+)')?/g)].map(([, slug, modelId]) => ({slug, ...(modelId ? {modelId} : {})}));
  assert(slugs.length >= 10, 'the landing rows are found');
  assert.deepEqual(slugs.filter(isClosedBoard).map(r => r.slug), ['exact-dft']);
  assert.equal(isClosedBoard({slug: 'exact-dft', modelId: 'other-model'}), false, 'only the first model row moves');
  assert.equal(isClosedBoard({slug: 'toString'}), false);
  assert.match(index, /const rows=allRows\.filter\(row=>!isClosedBoard\(row\)\)/);
  assert.match(index, /<OtherBounds closedBigO=\{allRows\.filter\(isClosedBoard\)\}/);
  assert.match(index, /const latest=\(isClosedBoard\(row\)\?closedLandingRecords\(records,problem\.direction\):landingRecords\(/);
});

// Reviewer point on 49a28c5c (Lead, 2026-12-14): the closed row's Latest shows the row that closed the race, with its
// evidence level, even when it is the breakthrough row that landingRecords leaves out (the open table shows a dash).
test('a closed race shows its leading row in Latest, the breakthrough row too', () => {
  const record = (id: string, score: string, evidenceLevel: RecordEntry['evidenceLevel'], extra: Partial<RecordEntry> = {}) =>
    ({id, score, evidenceLevel, date: '2026-10-10T22:29:27Z', repoId: 0, dateLabel: 'Source date', ...extra}) as RecordEntry;
  const rows = [record('later-claim', '23/10', 'claimed', {date: '2026-11-01T00:00:00Z'}), record('nine-fourths', '9/4', 'lean-verified', {isBreakthrough: true})];
  assert.deepEqual(landingRecords(rows, 'lower-is-better').map(r => r.id), ['later-claim']);
  assert.deepEqual(closedLandingRecords(rows, 'lower-is-better').map(r => [r.id, r.evidenceLevel]), [['nine-fourths', 'lean-verified']]);
  assert.deepEqual(landingRecords([rows[1]], 'lower-is-better'), []);
  assert.deepEqual(closedLandingRecords([], 'lower-is-better'), []);
});

// Nil, 2026-12-30: the exact DFT race is closed. OpenAI's linear-circuit result is the lower bound; it is not a row.
const dft = JSON.parse(readFileSync(new URL('../data/exact-dft.json', import.meta.url), 'utf8'));
type DftRow = {id: string; score: string; score_relation?: string; rate_constant?: string; k_exponent?: string; l_constant?: string; rerun_status?: {state?: string}};
type DftBoard = {records: DftRow[]; record_metadata: Record<string, {site_tier?: string}>};
// The row that closed the exact-dft race: verifier#454, an attained 1/2 with no third key, Lean Verified (a passed rerun of a verified row).
// The check is on that row only: the hourly import adds other rows, and a new row must never fail the refresh. So a
// row above 1/2, which contradicts the closed line, passes here; data/validate.py warns about it (Lead, 2026-12-30).
function closingRowHolds(board: DftBoard) {
  const row = board.records.find(r => r.id === 'direct-pr-454');
  assert.ok(row, 'the closed line rests on verifier#454; its row must be on the board');
  assert.deepEqual([row.score, row.score_relation, row.rate_constant, row.k_exponent], ['1/2', 'attained', undefined, undefined]);
  assert.equal(board.record_metadata[row.id]?.site_tier, 'verified');
  assert.equal(row.rerun_status?.state, 'passed');
}
test('the exact-dft closed line names both results, links OpenAI at the pinned commit, and says that we have not run its proof', () => {
  const {label, text} = closedBoards['exact-dft'];
  // No evidence level in the label: we have not rebuilt the lower bound (Nil, 2026-12-30).
  assert.equal(label, 'Race closed!');
  const links = closedBoardLinks(text);
  assert.deepEqual(links.map(l => l.label), ['PR 454', 'preprint', 'Lean proof', 'PR 453', 'PR 450']);
  assert.equal(links[1].url, 'https://github.com/openai/math/tree/92b516ef8e2abf66c3db7aa31438d3010bc7956f/preprints/The-logarithmic-exponent-of-finite-Fourier-transforms-November-24-2026');
  assert.equal(links[2].url, 'https://github.com/openai/math/blob/92b516ef8e2abf66c3db7aa31438d3010bc7956f/lean/OAI/LinearAlgebra/FiniteFourier/Main.lean#L17');
  for (const i of [0, 3, 4]) assert.equal(links[i].url, 'https://github.com/bigospeedrun/verifier/pull/' + links[i].label.slice(3));
  assert.doesNotMatch(text.replace(/\\\(.*?\\\)/g, ''), /[<>&]/);
  const html = closedBoardHtml(text);
  assert.match(html, /class="katex"/);
  assert.doesNotMatch(html, /katex-error|\]\(|\\\(/);
  assert.match(text, /we have not run it ourselves\./);
  assert.match(closedBoardText(closedBoards['exact-dft']), /^Race closed! Josh Alman's /);
  assert.equal(closedBoardLead('Race closed! (Lean Verified)'), 'Race closed! (Lean Verified):');
  assert.equal(dft.score.direction, 'higher-is-better');
  closingRowHolds(dft);
  // The closed line's second place: verifier#453, k = 0 endpoint, Lean Verified.
  const second = dft.records.find((r: DftRow) => r.id === 'direct-pr-453');
  assert.deepEqual([second?.score, second?.score_relation, second?.k_exponent, second?.rerun_status?.state], ['1/2', 'strict-upper-bound', '0', 'passed']);
});

test('the check of the row that closed the exact-dft race passes with other new rows and fails without that Lean Verified row', () => {
  const board = structuredClone(dft) as DftBoard;
  board.records.push({id: 'direct-issue-999', score: '1/2', score_relation: 'strict-upper-bound', k_exponent: '5/2'},
    {id: 'direct-issue-998', score: '1/2', score_relation: 'attained'}, {id: 'direct-issue-997', score: '3/5', score_relation: 'attained'});
  closingRowHolds(board);
  assert.throws(() => closingRowHolds({...board, records: board.records.filter(r => r.id !== 'direct-pr-454')}));
  assert.throws(() => closingRowHolds({...board, records: board.records.map(r => r.id === 'direct-pr-454' ? {...r, score_relation: 'strict-upper-bound'} : r)}));
  assert.throws(() => closingRowHolds({...board, record_metadata: {...board.record_metadata, 'direct-pr-454': {site_tier: 'claimed'}}}));
});
