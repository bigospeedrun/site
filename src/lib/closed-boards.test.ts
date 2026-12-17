import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, existsSync} from 'node:fs';
import {closedBoards, boardNotices, closedBoardLinks, closedBoardText, isClosedBoard} from './closed-boards.ts';
import {closedBoardHtml} from './closed-boards-html.ts';
import {createKnowledge} from './chat-knowledge.ts';
import type {Problem, RecordEntry} from './types.ts';
import {landingRecords, closedLandingRecords} from './landing-records.ts';

const matrix = JSON.parse(readFileSync(new URL('../data/matrix-multiplication.json', import.meta.url), 'utf8'));
// Sign of (score - 1/2), exact: the score is a/b or a decimal.
const versusHalf = (score: string) => {
  const [a, b = '1'] = score.split('/');
  const [whole, frac = ''] = a.split('.');
  const num = BigInt(whole + frac), den = BigInt(b) * 10n ** BigInt(frac.length);
  const d = 2n * num - den;
  return d > 0n ? 1 : d < 0n ? -1 : 0;
};
const value = (score: string) => score.includes('/') ? Number(score.split('/')[0]) / Number(score.split('/')[1]) : Number(score);

// Nil, 2026-11-25 (ask 2e93b417): the matrix multiplication race is closed; Lean Verified since two independent rebuilds
// passed (Lead, 2026-11-25). The line stays true only while the board's best row is exactly 9/4, the value the line calls
// the best possible exponent.
test('only matrix multiplication is a closed Big O race, and its best row is exactly 9/4', () => {
  assert.deepEqual(Object.keys(closedBoards), ['matrix-multiplication']);
  const status = closedBoards['matrix-multiplication'];
  assert.equal(status.label, 'Race closed! (Lean Verified)');
  assert.match(status.text, /^OpenAI's \[new preprint\]\([^)]+\) proves that \\\(t = 9\/4\\\) is the best possible exponent for division-free circuits, the model of this board: /);
  assert.match(status.text, /Two independent rebuilds of the \[Lean proof\]\([^)]+\) passed: \[our verifier run\]\([^)]+\) \(with its \[stored receipt\]\([^)]+\)\) and \[Carlos Toledo's check\]\([^)]+\)\.$/);
  assert.equal(matrix.score.direction, 'lower-is-better');
  assert(matrix.records.some((r: {id: string; score: string}) => r.id === 'openai-matrix-nine-fourths-2026' && r.score === '9/4'));
  assert.deepEqual(matrix.records.filter((r: {score: string}) => value(r.score) < 2.25).map((r: {id: string}) => r.id), [], 'no row below 9/4');
});

test('the closed line links OpenAI\'s preprint and Lean proof at one pinned commit, both rebuilds, and holds no raw HTML', () => {
  const {text} = closedBoards['matrix-multiplication'];
  const links = closedBoardLinks(text);
  assert.deepEqual(links.map(l => l.label), ['new preprint', 'Lean proof', 'our verifier run', 'stored receipt', 'Carlos Toledo\'s check']);
  assert.equal(links[0].url, 'https://github.com/openai/math/tree/92b516ef8e2abf66c3db7aa31438d3010bc7956f/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026');
  assert.equal(links[1].url, 'https://github.com/openai/math/blob/92b516ef8e2abf66c3db7aa31438d3010bc7956f/lean/OAI/LinearAlgebra/SpectralBooks/ExactExponent.lean#L11');
  assert.equal(links[2].url, 'https://github.com/bigospeedrun/verifier/actions/runs/45538609390');
  assert.equal(links[3].url, 'https://bigospeedrun.com/sources/matrix-exponent-45538609390-1-source.json');
  assert(existsSync(new URL('../../public/sources/matrix-exponent-45538609390-1-source.json', import.meta.url)), 'the stored receipt is in public/');
  assert.equal(links[4].url, 'https://github.com/carlostoledo1891/cert-machine/tree/801cd9c19c7dfa3ff339088bebe1e5c1bf07d1cf/corpus/omega-nine-fourths/runs/p1/pod');
  assert.doesNotMatch(text.replace(/\\\(.*?\\\)/g, ''), /[<>&]/);
  const html = closedBoardHtml(text);
  assert.equal(html.match(/<a href="https:\/\/github\.com\/openai\/math\/[^"]+" target="_blank" rel="noopener">/g)?.length, 2);
  assert.equal(html.match(/<a href="https:\/\/github\.com\/[^"]+" target="_blank" rel="noopener">/g)?.length, 4);
  assert.equal(html.match(/<a href="https:\/\/bigospeedrun\.com\/sources\/[^"]+" target="_blank" rel="noopener">/g)?.length, 1);
  assert.match(html, /class="katex"/);
  assert.doesNotMatch(html, /\]\(|\\\(/, 'no link or math source is left');
  assert.equal(closedBoardText(closedBoards['matrix-multiplication']).startsWith('Race closed! (Lean Verified): OpenAI\'s new preprint (https://github.com/openai/math/tree/'), true);
  assert.match(closedBoardText(closedBoards['matrix-multiplication']), /Lean proof \(https:\/\/github\.com\/openai\/math\/blob\/92b516ef8e2abf66c3db7aa31438d3010bc7956f\/lean\/OAI\/LinearAlgebra\/SpectralBooks\/ExactExponent\.lean#L11\) passed/);
});

// A closed race says so in the chat knowledge, so the chat does not call it open; no other board carries the field.
test('the chat knowledge marks the matrix multiplication board as closed, and no other board', () => {
  const problem = (slug: string) => ({slug, title: slug, scope: '', symbol: 'omega', direction: 'lower-is-better', lastDataCheck: '2026-11-25', records: [], repos: []}) as unknown as Problem;
  const rows = createKnowledge(['3sum', 'matrix-multiplication', 'exact-dft'].map(problem), '2026-11-25').problems;
  assert.deepEqual(rows.filter(r => 'closed' in r).map(r => r.path), ['/matrix-multiplication']);
  assert.equal(rows.find(r => r.path === '/matrix-multiplication')?.closed, closedBoardText(closedBoards['matrix-multiplication']));
});

// Discord #matrix-multiplication, 2026-12-14: the board said "Race closed!" but the landing page kept it in the open Big O
// table. The landing page (index.astro) moves each row that isClosedBoard marks to the Closed races group.
test('the landing page moves the matrix multiplication row, and no other Big O row, to the Closed races group', () => {
  const index = readFileSync(new URL('../pages/index.astro', import.meta.url), 'utf8');
  const slugs = [...index.matchAll(/\{slug:'([a-z0-9-]+)'(?:, modelId:'([a-z0-9-]+)')?/g)].map(([, slug, modelId]) => ({slug, ...(modelId ? {modelId} : {})}));
  assert(slugs.length >= 10, 'the landing rows are found');
  assert.deepEqual(slugs.filter(isClosedBoard).map(r => r.slug), ['matrix-multiplication']);
  assert.equal(isClosedBoard({slug: 'matrix-multiplication', modelId: 'other-model'}), false, 'only the first model row moves');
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

// Lead, 2026-11-25: OpenAI's linear-circuit Fourier result is a note on the exact-dft board, not a row and not a closed line.
const dft = JSON.parse(readFileSync(new URL('../data/exact-dft.json', import.meta.url), 'utf8'));
type DftRow = {id: string; score: string; score_relation?: string; rate_constant?: string; k_exponent?: string; l_constant?: string; rerun_status?: {state?: string}};
type DftBoard = {records: DftRow[]; record_metadata: Record<string, {site_tier?: string}>};
// The row the exact-dft note names: present, a strict 1/2 with no third key, and Lean Verified (a passed rerun of a verified row).
// The rows of the board against the note (OpenAI's lower bound: no row can have kappa > 1/2). A row above 1/2 fails: the note
// would be false, and the row likely wrong. An attained 1/2 passes (the note says an exact 1/2 is the one value that beats the best
// verifier value); it makes the note's text stale, which data/validate.py reports as a warning, never as a refresh failure (Lead,
// 2026-12-17).
function dftRowsHold(board: DftBoard) {
  // Exact, not float: direct-pr-223's 4999...9/9999...9 (40 digits each) is 1/2 - 1/(2(10^40-1)), and a double rounds it to 1/2 (2026-11-25: the hourly refresh failed on this).
  assert.deepEqual(board.records.filter(r => versusHalf(r.score) > 0).map(r => r.id), [], 'the note says no row can exceed 1/2');
  noteRowHolds(board);
}
function noteRowHolds(board: DftBoard) {
  const row = board.records.find(r => r.id === 'halit-dft-routeb-228');
  assert.ok(row, 'the note names verifier#228; its row must be on the board');
  assert.deepEqual([row.score, row.score_relation, row.rate_constant, row.k_exponent], ['1/2', 'strict-upper-bound', undefined, undefined]);
  assert.equal(board.record_metadata[row.id]?.site_tier, 'verified');
  assert.equal(row.rerun_status?.state, 'passed');
}
test('the exact-dft board carries one note, links OpenAI at the pinned commit, and no row exceeds 1/2', () => {
  assert.deepEqual(Object.keys(boardNotices), ['exact-dft']);
  assert.equal(closedBoards['exact-dft'], undefined, 'the race is not closed');
  const text = boardNotices['exact-dft'];
  const links = closedBoardLinks(text);
  assert.deepEqual(links.map(l => l.label), ['new preprint', 'Lean proof']);
  assert.equal(links[0].url, 'https://github.com/openai/math/tree/92b516ef8e2abf66c3db7aa31438d3010bc7956f/preprints/The-logarithmic-exponent-of-finite-Fourier-transforms-November-24-2026');
  assert.equal(links[1].url, 'https://github.com/openai/math/blob/92b516ef8e2abf66c3db7aa31438d3010bc7956f/lean/OAI/LinearAlgebra/FiniteFourier/Main.lean#L17');
  assert.doesNotMatch(text.replace(/\\\(.*?\\\)/g, ''), /[<>&]/);
  assert.match(closedBoardHtml(text), /class="katex"/);
  // Lead, 2026-11-25 (verifier #223): for a verifier submission (at most 40 digits per number) the best value below 1/2; only an exact 1/2 beats it there. Papers have no digit limit.
  assert.match(text, /1\/2-1\/\(2\(10\^\{40\}-1\)\)/);
  assert.match(text, /For a verifier submission, whose bound has at most 40 digits per number, the best value below/);
  assert.match(text, /so there only an exact \\\(1\/2\\\) can beat it/);
  assert.doesNotMatch(text, /stays open/);
  assert.equal(dft.score.direction, 'higher-is-better');
  // The note names Halit Ziya KARTAL's verifier#228 row as a Lean Verified strict 1/2 with no third key. The check is on that row
  // only, not on the list of 1/2 rows: the hourly import adds each new verifier submission at 1/2 (an open 1/2, a rate row or a k
  // row, Claimed while it runs), and a pinned list failed every refresh from 2026-12-17 16:17Z on direct-issue-397 (Lead).
  dftRowsHold(dft);
  assert.match(text, /Halit Ziya KARTAL's proof from verifier PR 228 is Lean Verified \(we rebuilt it unchanged\)\./);
  assert.equal(versusHalf('4999999999999999999999999999999999999999/9999999999999999999999999999999999999999'), -1);
  assert.equal(versusHalf('1/2'), 0);
});

// The refresh of 2026-12-17 16:17Z added the pending Claimed k row of verifier#397 (an open 1/2) and the test failed on it. A new
// submission row at 1/2 (open, rate, k or attained) or below it must pass; a row above 1/2 must still fail. These cases call the
// same check as the test above (dftRowsHold).
test('the exact-dft checks pass with a new submission row at 1/2 and fail on a row above 1/2', () => {
  const board = structuredClone(dft) as DftBoard;
  board.records.push({id: 'direct-issue-397', score: '1/2', score_relation: 'strict-upper-bound', k_exponent: '5/2'},
    {id: 'direct-issue-999', score: '1/2', score_relation: 'strict-upper-bound'}, {id: 'direct-issue-996', score: '1/2', score_relation: 'attained'});
  board.record_metadata['direct-issue-397'] = {site_tier: 'claimed'};
  dftRowsHold(board);
  const above = {id: 'direct-issue-998', score: '5000000000000000000000000000000000000001/10000000000000000000000000000000000000000'};
  assert.throws(() => dftRowsHold({...board, records: [...board.records, above]}), /the note says no row can exceed 1\/2/);
  // The named row must still hold: without it, or with a third key on it, the check fails.
  assert.throws(() => dftRowsHold({...board, records: board.records.filter(r => r.id !== 'halit-dft-routeb-228')}));
  assert.throws(() => dftRowsHold({...board, records: board.records.map(r => r.id === 'halit-dft-routeb-228' ? {...r, rate_constant: '6'} : r)}));
});

test('the chat knowledge carries the exact-dft note, and no other board', () => {
  const problem = (slug: string) => ({slug, title: slug, scope: '', symbol: 'kappa', direction: 'higher-is-better', lastDataCheck: '2026-11-25', records: [], repos: []}) as unknown as Problem;
  const rows = createKnowledge(['3sum', 'matrix-multiplication', 'exact-dft'].map(problem), '2026-11-25').problems;
  assert.deepEqual(rows.filter(r => 'note' in r).map(r => r.path), ['/exact-dft']);
  assert.match(String(rows.find(r => r.path === '/exact-dft')?.note), /new preprint \(https:\/\/github\.com\/openai\/math\/tree\/92b516ef8e/);
  assert.equal('closed' in (rows.find(r => r.path === '/exact-dft') ?? {}), false);
});
