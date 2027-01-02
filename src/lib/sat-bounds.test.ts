import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {SAT_BOUNDS, TAPE_BOUNDS, overheadBound, overheadOrder, overheadPlainBound} from './overhead.ts';
import {ranked, opensEndpoint, tableBound} from './ranking.ts';
import {baseline, feedBoard, plan} from './records-feed.ts';
import {boundLists, boundOrder, hasPlace, place, plotList, type BoundRow} from './bound-classes.ts';
import {classAxis, classHeight, classSizes, classTemplates} from './class-axis.ts';
import {math} from './math.ts';

// 3-SAT (Nil, 2027-01-01): a row with alpha = 1/2 can state its full running time, and such a row ranks before one that proves only
// 2^{n/(log n)^{1/2-o(1)}}.
const TEXT = SAT_BOUNDS[0], LIST = boundLists['3sat'];
const data = JSON.parse(readFileSync(new URL('../../data/3sat.json', import.meta.url), 'utf8'));
type Row = {id: string; score: string; scoreRelation: 'attained'; date: string; repoId: number; evidenceLevel: 'lean-verified' | 'claimed'; authors: {name: string}[]; overhead?: string};
const rows: Row[] = data.records.filter((r: any) => r.id !== 'classical-baseline').map((r: any) => ({id: r.id, score: r.score, scoreRelation: 'attained', date: r.submitted_at, repoId: 0,
  evidenceLevel: r.tier === 'verified' ? 'lean-verified' : 'claimed', authors: r.authors, ...(r.overhead ? {overhead: r.overhead} : {})}));
const named = (id: string) => rows.find(r => r.id === id)!;
const made = (score: string, overhead?: string): BoundRow => ({score, ...(overhead ? {overhead} : {})});

test('the order on the page: the checked proof of Anthropic, the equal bound of the OpenAI paper, then the Lean proof of OpenAI', () => {
  const three = ['anthropic-eth-2026', 'openai-eth-paper-2026', 'openai-eth-2026'];
  assert.equal(named(three[0]).evidenceLevel, 'lean-verified');
  assert.deepEqual(ranked(rows.filter(r => three.includes(r.id)), 'higher-is-better').map(r => [r.record.id, r.rank, r.tie]), [[three[0], 1, false], [three[1], 1, true], [three[2], 3, false]]);
  assert.equal(named('openai-eth-2026').overhead, undefined, 'our check states only 1/2 - o(1)');
  // A better alpha beats every row at 1/2.
  const better = {...named('openai-eth-2026'), id: 'better', score: '51/100'};
  assert.deepEqual(ranked([...three.map(named), better], 'higher-is-better').map(r => r.record.id), ['better', ...three]);
});

test('the text of the bound; data/validate.py has the same list', () => {
  assert.equal(overheadBound(TEXT), 'O^*(2^{O(n\\log\\log n/\\sqrt{\\log n})})');
  assert.equal(overheadPlainBound(TEXT), 'O*(2^(O(n log log n / sqrt(log n))))');
  assert.equal(tableBound({...named('anthropic-eth-2026'), bound: 'x'}, false, 3), overheadBound(TEXT));
  assert.equal(opensEndpoint(named('anthropic-eth-2026')), false);
  assert.equal(overheadOrder(TEXT, TEXT), 0);
  for (const text of SAT_BOUNDS) { assert.doesNotMatch(math(overheadBound(text)), /katex-error/); assert.ok(!TAPE_BOUNDS.includes(text)); }
  const python = readFileSync(new URL('../../data/validate.py', import.meta.url), 'utf8').match(/^SAT_BOUNDS=\((.*)\)$/m)![1];
  assert.deepEqual([...python.matchAll(/'([^']*)'/g)].map(m => m[1]), SAT_BOUNDS);
});

test('the plot: one band for the classic bound, one for alpha and one for the full running time', () => {
  const all = [LIST.classic!, made('1/4'), made('1/2'), made('1/2', TEXT), made('2/3')];
  for (let i = 1; i < all.length; i++) assert.ok(boundOrder(LIST, all[i], all[i - 1]) > 0, String(i));
  assert.equal(place(LIST, made('1/2', TEXT)).open, false);
  assert.ok(!hasPlace(LIST, made('1/2', 'n log^1/2')));
  assert.equal(plotList('3sat', rows), LIST);
  const shown = [LIST.classic!, ...rows], axis = classAxis(LIST, shown, classSizes(false, classHeight(LIST, shown, false)));
  assert.deepEqual(axis.regions.slice(0, 3).map(r => r.formula.replace(/\\textcolor\{#\w+\}\{(\\?\w+)\}/, '$1')), ['1.307031578^n', '2^{n/(\\log n)^{1/2-o(1)}}', '2^{O(n\\log\\log n/\\sqrt{\\log n})}']);
  for (const tex of classTemplates(LIST, all)) assert.doesNotMatch(math(tex), /katex-error/);
});

test('posts: the row for the paper and the check of the Anthropic proof are silent, and nothing else posts', () => {
  const board = (list: Row[]) => ({...feedBoard({slug: '3sat', direction: 'higher-is-better'}, list, '3-SAT'), table: 'big-o' as const});
  const before = rows.filter(r => r.id !== 'openai-eth-paper-2026').map(({overhead, ...r}) => ({...r, ...(r.id === 'anthropic-eth-2026' ? {evidenceLevel: 'claimed'} : {})}) as Row);
  const silent = JSON.parse(readFileSync(new URL('../../data/discord-records.json', import.meta.url), 'utf8')).silent;
  const state = {...baseline({schema_version: 1, boards: [board(before)]}), silent};
  const next = plan(state, {schema_version: 1, boards: [board(rows)]}, [], Date.parse('2027-01-02T00:00:00Z'));
  assert.deepEqual(next.messages, []);
  assert.notDeepEqual(plan({...state, silent: []}, {schema_version: 1, boards: [board(rows)]}, [], Date.parse('2027-01-02T00:00:00Z')).messages, [], 'only the silent list stops the post');
  assert.deepEqual(plan(next.state, {schema_version: 1, boards: [board(rows)]}, [], Date.parse('2027-02-02T00:00:00Z')).messages, []);
});
