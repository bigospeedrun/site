import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {SHAPES, overheadBound, overheadKey, overheadOpen, overheadOrder, overheadPlainBound, overheadStep} from './overhead.ts';
import {ranked, progression, tableBound, thirdKeyText, opensEndpoint, sameRankKey} from './ranking.ts';
import {feedBoard, plan, baseline, postBound} from './records-feed.ts';
import type {FeedBoard, FeedState} from './records-feed.ts';
import {chartRecords} from './chart.ts';
import type {ChartEntry} from './chart.ts';
import {math} from './math.ts';

// Matrix multiplication, the full running time behind n^(9/4) (Nil, Ask 7fbff652, 2026-12-31).
const fixture = JSON.parse(readFileSync(new URL('./fixtures/overhead.json', import.meta.url), 'utf8')) as {shapes: string[]; bounds_best_first: string[]; refused: string[]};
const SLUG = 'matrix-multiplication', NOW = Date.parse('2027-01-10T12:00:00Z');
type Row = {id: string; score: string; scoreRelation?: 'attained' | 'strict-upper-bound'; date: string; repoId: number; evidenceLevel: 'lean-verified' | 'claimed'; authors: {name: string}[]; overhead?: string; verification?: {state: 'pending'; since: string}};
const row = (id: string, overhead?: string, extra: Partial<Row> = {}): Row =>
  ({id, score: '9/4', date: '2026-12-01T00:00:00Z', repoId: 0, evidenceLevel: 'lean-verified', authors: [{name: id}], ...(overhead ? {overhead, scoreRelation: 'attained' as const} : {}), ...extra});
const OPENAI = row('openai');
const board = (rows: Row[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'lower-is-better'}, rows, 'Matrix Multiplication'), table: 'big-o'});
const key = (id: string, text: string, kind = 'lean') => JSON.stringify([SLUG, id, '9/4', 'attained', text]) + ':' + kind;
const post = (id: string, text: string, extra = {}) => ({key: key(id, text), text: '', x_text: `New value: ${overheadPlainBound(text)}\n`, posted_at: '2027-01-01T00:00:00Z', authors: [id], ...extra});
const step = (before: Row[], after: Row[], posts: ReturnType<typeof post>[] = [], state: Partial<FeedState> = {}) =>
  plan({...baseline({schema_version: 1, boards: [board(before)]}), ...state}, {schema_version: 1, boards: [board(after)]}, posts, NOW);
const keys = (r: ReturnType<typeof plan>) => r.messages.map(m => m.key);

test('the port agrees with overhead.py: the shapes, the order of the bounds and the refused texts', () => {
  assert.deepEqual(SHAPES.map(s => s.name), fixture.shapes);
  assert.equal(SHAPES.length, 203);
  const bounds = fixture.bounds_best_first;
  for (let i = 1; i < bounds.length; i++) {
    assert.ok(overheadOrder(bounds[i - 1], bounds[i]) > 0, bounds[i]);
    assert.ok(overheadOrder(bounds[i], bounds[i - 1]) < 0, bounds[i]);
  }
  for (const text of bounds) assert.equal(overheadOrder(text, text), 0, text);
  for (const text of fixture.refused) assert.throws(() => overheadKey(text), /Invalid overhead/, JSON.stringify(text));
});

test('the ranking: n^(9/4), then a smaller shape, then a smaller number; the row with no overhead is last', () => {
  const rows = [OPENAI, row('classic', undefined, {score: '2371177/1000000', evidenceLevel: 'claimed'}), row('log2', 'n^9/4 log^2'), row('star', 'n^9/4 2^(9900 log*)'),
    row('all', 'n^9/4'), row('log0', 'n^9/4 log^0+'), row('last', 'n^9/4 2^(9900 log/log*)'), row('log1.9', 'n^9/4 log^1.9')];
  assert.deepEqual(ranked(rows, 'lower-is-better').map(r => [r.record.id, r.rank]),
    [['all', 1], ['star', 2], ['log0', 3], ['log1.9', 4], ['log2', 5], ['last', 6], ['openai', 7], ['classic', 8]]);
  // Equal bounds: the higher evidence level first, then the earlier row, in one rank.
  const tie = [row('late', 'n^9/4 log^2', {date: '2027-01-02T00:00:00Z'}), row('claimed', 'n^9/4 log^2', {evidenceLevel: 'claimed', date: '2026-11-01T00:00:00Z'}), row('early', 'n^9/4 log^2')];
  assert.deepEqual(ranked(tie, 'lower-is-better').map(r => [r.record.id, r.rank]), [['early', 1], ['late', 1], ['claimed', 1]]);
  assert.equal(thirdKeyText({overhead: 'n^9/4 log^2'}), 'n^9/4 log^2');
  assert.ok(sameRankKey({overhead: 'n^9/4'}, {overhead: 'n^9/4'}) && !sameRankKey({overhead: 'n^9/4'}, {}));
});

test('the bound: KaTeX on the site, plain text in posts; 0+ shows epsilon, and the numbers 1 are not written', () => {
  const texts: Record<string, [string, string]> = {
    'n^9/4': ['O(n^{9/4})', 'O(n^(9/4))'],
    'n^9/4 2^(5 log*)': ['O(n^{9/4}\\,2^{5\\,\\log^{*}n})', 'O(n^(9/4) 2^(5 log* n))'],
    'n^9/4 2^(1 log*)': ['O(n^{9/4}\\,2^{\\log^{*}n})', 'O(n^(9/4) 2^(log* n))'],
    'n^9/4 loglog^3': ['O(n^{9/4}\\,(\\log\\log n)^{3})', 'O(n^(9/4) (log log n)^3)'],
    'n^9/4 log^1': ['O(n^{9/4}\\,\\log n)', 'O(n^(9/4) log n)'],
    'n^9/4 log^0+': ['O(n^{9/4}\\,(\\log n)^{\\varepsilon})', 'O(n^(9/4) (log n)^epsilon), for every fixed epsilon > 0'],
    'n^9/4 2^(0.7 log^1/2)': ['O(n^{9/4}\\,2^{0.7\\,(\\log n)^{1/2}})', 'O(n^(9/4) 2^(0.7 (log n)^(1/2)))'],
    'n^9/4 2^(2 log^2/3 loglog^1/3)': ['O(n^{9/4}\\,2^{2\\,(\\log n)^{2/3}\\,(\\log\\log n)^{1/3}})', 'O(n^(9/4) 2^(2 (log n)^(2/3) (log log n)^(1/3)))'],
    'n^9/4 2^(2 log^2/3 loglog^-1)': ['O(n^{9/4}\\,2^{2\\,(\\log n)^{2/3}/(\\log\\log n)})', 'O(n^(9/4) 2^(2 (log n)^(2/3)/(log log n)))'],
    'n^9/4 2^(3 log loglog^-1/2)': ['O(n^{9/4+3/(\\log\\log n)^{1/2}})', 'O(n^(9/4 + 3/(log log n)^(1/2)))'],
    'n^9/4 2^(1 log/logloglog)': ['O(n^{9/4+1/(\\log\\log\\log n)})', 'O(n^(9/4 + 1/(log log log n)))'],
    'n^9/4 2^(2 log/log*)': ['O(n^{9/4+2/\\log^{*}n})', 'O(n^(9/4 + 2/(log* n)))'],
  };
  for (const [text, [tex, plain]] of Object.entries(texts)) {
    assert.equal(overheadBound(text), tex);
    assert.equal(overheadPlainBound(text), plain);
    assert.equal(tableBound({score: '9/4', scoreRelation: 'attained', bound: 'x', overhead: text}, false, 3), tex);
    const feed = board([row('a', text)]);
    assert.equal(postBound(feed, feed.records[0]), plain);
    assert.equal(opensEndpoint({scoreRelation: 'attained', overhead: text}), text.endsWith('^0+'));
  }
  // No two bounds look alike, and KaTeX takes them all.
  assert.equal(new Set(fixture.bounds_best_first.map(overheadBound)).size, fixture.bounds_best_first.length);
  assert.equal(new Set(fixture.bounds_best_first.map(overheadPlainBound)).size, fixture.bounds_best_first.length);
  for (const text of fixture.bounds_best_first) assert.doesNotMatch(math(overheadBound(text)), /katex-error/, text);
  assert.ok(overheadOpen('n^9/4 2^(0+ log*)') && !overheadOpen('n^9/4'));
  // The present row keeps its text on the site and in posts.
  assert.equal(board([OPENAI]).records[0].bound, 'O(n^(2.25 + epsilon)), for every fixed epsilon > 0');
});

test('the chart line and the progression go on through the overheads, although the score stays 9/4', () => {
  const rows = [OPENAI, row('half', 'n^9/4 2^(2 log^1/2)', {date: '2027-01-02T00:00:00Z'}), row('worse', 'n^9/4 2^(3 log^1/2)', {date: '2027-01-03T00:00:00Z'}), row('log2', 'n^9/4 log^2', {date: '2027-01-04T00:00:00Z'})];
  assert.deepEqual(progression(rows, 'lower-is-better').map(r => r.id), ['openai', 'half', 'log2']);
  const entries: ChartEntry[] = rows.map(r => ({id: r.id, repoId: 0, score: r.score, scoreRelation: r.scoreRelation, ...(r.overhead ? {overhead: r.overhead} : {}),
    level: 'lean-verified', time: Date.parse(r.date), date: r.date, author: r.id, boundHtml: '', url: ''}));
  assert.deepEqual(chartRecords(entries, new Set(['lean-verified']), false).map(e => e.id), ['openai', 'half', 'log2']);
});

test('posts: the first overhead posts as a new record, and a better shape always posts', () => {
  let result = step([OPENAI], [OPENAI, row('a', 'n^9/4 2^(4 log^1/2)')]);
  assert.deepEqual(keys(result), [key('a', 'n^9/4 2^(4 log^1/2)')]);
  assert.match(result.messages[0].content, /^\*\*New record\*\* \| \*\*Matrix Multiplication\*\* \| `O\(n\^\(9\/4\) 2\^\(4 \(log n\)\^\(1\/2\)\)\)` \| by a \| Lean Verified/);
  assert.match(result.messages[0].x_text!, /New value: O\(n\^\(9\/4\) 2\^\(4 \(log n\)\^\(1\/2\)\)\)\n/);
  const rows = [OPENAI, row('a', 'n^9/4 log^0.1')];
  result = step(rows, [...rows, row('b', 'n^9/4 2^(9900 loglog^3/4)')], [post('a', 'n^9/4 log^0.1')]);
  assert.deepEqual(keys(result), [key('b', 'n^9/4 2^(9900 loglog^3/4)')]);
  // A row that the verifier would not run (a larger shape) and that is Claimed does not lead, so it does not post.
  assert.deepEqual(keys(step(rows, [...rows, row('c', 'n^9/4 2^(1 log^1/2)', {evidenceLevel: 'claimed'})], [post('a', 'n^9/4 log^0.1')])), []);
});

test('posts: inside one shape only from 10% below the last posted number; the others are reserved', () => {
  const before = [OPENAI, row('a', 'n^9/4 log^3')], posts = [post('a', 'n^9/4 log^3')];
  for (const [n, posted] of [['2.9', false], ['2.8', false], ['2.7', true], ['0.1', true], ['0+', true]] as const) {
    const text = 'n^9/4 log^' + n, result = step(before, [...before, row('b', text)], posts);
    assert.deepEqual(keys(result), posted ? [key('b', text)] : [], text);
    assert.ok(result.state.reserved.includes(key('b', text)), text);
  }
  // Silent steps do not move the reference.
  const silent = [...before, row('b', 'n^9/4 log^2.8')];
  assert.deepEqual(keys(step(silent, [...silent, row('c', 'n^9/4 log^2.6')], posts)), [key('c', 'n^9/4 log^2.6')]);
  // A deleted post and a post of a withdrawn number are no reference.
  assert.deepEqual(keys(step(before, [...before, row('c', 'n^9/4 log^2.5')], [...posts, post('gone', 'n^9/4 log^0.2')])), [key('c', 'n^9/4 log^2.5')]);
  // With no post of the shape, the first Lean Verified number is the reference: the same proof in a new shape is silent by hand.
  const first = step([OPENAI], [OPENAI, row('same', 'n^9/4 log^3')], [], {silent: ['same']});
  assert.deepEqual(first.messages, []);
  const later = (text: string) => plan(first.state, {schema_version: 1, boards: [board([OPENAI, row('same', 'n^9/4 log^3'), row('b', text)])]}, [], NOW);
  assert.deepEqual(keys(later('n^9/4 log^2.8')), []);
  assert.deepEqual(keys(later('n^9/4 log^2.7')), [key('b', 'n^9/4 log^2.7')]);
  // The reference stays the first number, not the last one: 2.6 is 13% below 3 and only 7% below the silent 2.8.
  const two = [OPENAI, row('same', 'n^9/4 log^3'), row('b', 'n^9/4 log^2.8')];
  assert.deepEqual(keys(step(two, [...two, row('c', 'n^9/4 log^2.6')])), [key('c', 'n^9/4 log^2.6')]);
});

test('posts: a claim waits for its check, and one that was posted posts once more as Record verified', () => {
  const pending = row('a', 'n^9/4 log^2', {evidenceLevel: 'claimed', verification: {state: 'pending', since: '2027-01-10T00:00:00Z'}});
  assert.deepEqual(keys(step([OPENAI], [OPENAI, pending])), []);
  const base = [OPENAI, row('x', 'n^9/4 log^3')], posted = {...post('a', 'n^9/4 log^2'), key: key('a', 'n^9/4 log^2', 'record'), x_text: 'New value: other\n'};
  const result = step([...base, pending], [...base, row('a', 'n^9/4 log^2')], [post('x', 'n^9/4 log^3'), posted]);
  assert.deepEqual(keys(result), [key('a', 'n^9/4 log^2')]);
  assert.match(result.messages[0].content, /^\*\*Record verified\*\*/);
});

test('posts: a saved post with an overhead, also one that this code cannot read, never stops the other boards', () => {
  const other = (score: string, id: string) => ({...feedBoard({slug: '3sum', direction: 'lower-is-better'}, [{...row(id), score, scoreRelation: 'attained'}], '3SUM'), table: 'big-o' as const});
  const rows = board([OPENAI, row('a', 'n^9/4 log^2')]), next = board([OPENAI, row('a', 'n^9/4 log^2'), row('b', 'n^9/4 log^1')]);
  for (const text of ['n^9/4 log^2', 'n^9/4', 'n^9/4 2^(0+ log/log*)', 'n^3 log^2', 'some future form 7']) {
    const result = plan(baseline({schema_version: 1, boards: [rows, other('19/10', 'old')]}), {schema_version: 1, boards: [next, other('18/10', 'new')]}, [{key: key('a', text), posted_at: '2027-01-01T00:00:00Z'}], NOW);
    assert.deepEqual(keys(result), [key('b', 'n^9/4 log^1'), JSON.stringify(['3sum', 'new', '18/10', 'attained']) + ':lean'], text);
  }
});
