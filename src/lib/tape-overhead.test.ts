import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {TAPE_BOUNDS, TAPE_EXACT, overheadBound, overheadOrder, overheadPlainBound, overheadStep} from './overhead.ts';
import {ranked, opensEndpoint, tableBound, thirdKeyText} from './ranking.ts';
import {baseline, feedBoard, plan, xPostLength} from './records-feed.ts';
import type {FeedBoard, FeedState} from './records-feed.ts';
import {math} from './math.ts';
import {boundLists} from './bound-classes.ts';

// Integer multiplication, the full running time behind n sqrt(log n) (Nil, 2026-12-31; Lead, 2026-12-31).
const SLUG = 'integer-multiplication', MAX = 'mvp593-sharp-multitape-224c1fe8', FACTOR = TAPE_BOUNDS[1];
type Row = {id: string; score: string; scoreRelation: 'attained' | 'strict-upper-bound'; date: string; repoId: number; evidenceLevel: 'lean-verified' | 'claimed'; authors: {name: string}[]; overhead?: string};
const row = (id: string, extra: Partial<Row> = {}): Row =>
  ({id, score: '1/2', scoreRelation: 'strict-upper-bound', date: '2026-11-25T00:00:00Z', repoId: 0, evidenceLevel: 'lean-verified', authors: [{name: id}], ...extra});
const OPENAI = row('openai'), OLD = row('old', {date: '2026-12-14T11:28:51Z', authors: [{name: 'Max Petersen'}]});
const claimed = row(MAX, {scoreRelation: 'attained', overhead: FACTOR, evidenceLevel: 'claimed', date: OLD.date, authors: OLD.authors});
const lean: Row = {...claimed, evidenceLevel: 'lean-verified'};
const board = (rows: Row[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'higher-is-better'}, rows, 'Integer Multiplication'), table: 'big-o'});
const START = Date.parse('2027-01-01T00:00:00Z'), HOUR = 60 * 60 * 1000;
const step = (state: FeedState, rows: Row[], hours: number, posts: Parameters<typeof plan>[2] = []) => plan(state, {schema_version: 1, boards: [board(rows)]}, posts, START + hours * HOUR);

test('the order: a higher kappa, the exact bound, the factor, then the rows for every kappa below 1/2', () => {
  const rows = [OLD, OPENAI, claimed, row('exact', {scoreRelation: 'attained', overhead: TAPE_EXACT}), row('low', {score: '49/100', scoreRelation: 'attained'}), row('high', {score: '51/100', scoreRelation: 'attained'})];
  assert.deepEqual(ranked(rows, 'higher-is-better').map(r => [r.record.id, r.rank]), [['high', 1], ['exact', 2], [MAX, 3], ['openai', 4], ['old', 4], ['low', 6]]);
  assert.ok(overheadOrder(TAPE_EXACT, FACTOR) > 0 && overheadOrder(FACTOR, TAPE_EXACT) < 0);
  assert.equal(overheadOrder(FACTOR, FACTOR), 0);
  assert.equal(overheadStep(TAPE_EXACT, FACTOR), undefined, 'the exact bound is a new shape, so it always posts');
});

test('the text of the bounds; data/validate.py has the same list', () => {
  assert.equal(overheadBound(TAPE_EXACT), 'O(n\\sqrt{\\log n})');
  assert.equal(overheadBound(FACTOR), 'O(n\\sqrt{\\log n}\\cdot 2^{O((\\log\\log n)^{5/6}(\\log\\log\\log n)^{1/3})})');
  assert.equal(overheadPlainBound(FACTOR), 'O(n sqrt(log n) 2^(O((log log n)^(5/6) (log log log n)^(1/3))))');
  assert.equal(tableBound({...claimed, bound: 'x'}, true, 3), overheadBound(FACTOR));
  // The plot axis names its bands without the O( ), as it does for the powers.
  assert.deepEqual(boundLists[SLUG].classes.slice(1).map(band => `O(${band.tex('', false)})`), [FACTOR, TAPE_EXACT].map(overheadBound));
  for (const text of TAPE_BOUNDS) {
    assert.doesNotMatch(math(overheadBound(text)), /katex-error/);
    assert.equal(opensEndpoint({scoreRelation: 'attained', overhead: text}), false);
    assert.equal(thirdKeyText({overhead: text}), text);
  }
  const python = readFileSync(new URL('../../data/validate.py', import.meta.url), 'utf8').match(/^TAPE_BOUNDS=\((.*)\)$/m)![1];
  assert.deepEqual([...python.matchAll(/'([^']*)'/g)].map(m => m[1]), TAPE_BOUNDS);
});

test('posts: the Claimed row stays silent, also after the hold limit; the same row posts once when it is Lean Verified', () => {
  const start = {...baseline({schema_version: 1, boards: [board([OPENAI, OLD])]})};
  assert.equal(board([OPENAI, OLD, claimed]).leader, MAX);
  let state = start;
  for (const hours of [0, 1, 25, 24 * 30]) {
    const quiet = step(state, [OPENAI, OLD, claimed], hours);
    assert.deepEqual(quiet.messages, [], `${hours} h`);
    state = quiet.state;
  }
  // The post does not depend on the old row: step B can remove it at the same time.
  for (const after of [[OPENAI, OLD, lean], [OPENAI, lean]]) {
    const result = step(state, after, 24 * 31);
    assert.deepEqual(result.messages.map(m => m.key), [JSON.stringify([SLUG, MAX, '1/2', 'attained', FACTOR]) + ':lean']);
    assert.equal(result.messages[0].content, '**New record** | **Integer Multiplication** | `O(n sqrt(log n) 2^(O((log log n)^(5/6) (log log log n)^(1/3))))` | by Max Petersen | Lean Verified | [bigospeedrun.com/integer-multiplication](https://bigospeedrun.com/integer-multiplication)');
    assert.ok(xPostLength(result.messages[0].x_text!) < 250);
    const posts = [{key: result.messages[0].key, text: result.messages[0].content, x_text: result.messages[0].x_text, posted_at: '2027-02-01T00:00:00Z', authors: ['Max Petersen']}];
    assert.deepEqual(step(result.state, after, 24 * 32, posts).messages, []);
  }
});

test('posts: the silence is for this one row only', () => {
  const other = {...claimed, id: 'other', authors: [{name: 'Other'}]};
  assert.match(step(baseline({schema_version: 1, boards: [board([OPENAI, OLD])]}), [OPENAI, OLD, other], 0).messages[0].content, /^\*\*New claim\*\*/);
});
