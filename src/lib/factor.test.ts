import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {factorKey, factorOpen, factorOrder, factorStep, factorText} from './overhead.ts';
import {ranked, progression, tableBound, thirdKeyText, opensEndpoint, sameRankKey} from './ranking.ts';
import {feedBoard, plan, baseline, postBound} from './records-feed.ts';
import type {FeedBoard} from './records-feed.ts';
import {boundOrder, plotList, rowsWithoutPlace} from './bound-classes.ts';
import {chartRecords} from './chart.ts';
import type {ChartEntry} from './chart.ts';
import {math} from './math.ts';

// The factor behind the power on 3SUM and APSP (Lead, 2027-01-02). No row has one yet, so every row here is made up.
const fixture = JSON.parse(readFileSync(new URL('./fixtures/factor.json', import.meta.url), 'utf8')) as {factors_best_first: (string | null)[]; refused: string[]};
const SLUG = '3sum', NOW = Date.parse('2027-01-10T12:00:00Z');
type Row = {id: string; score: string; scoreRelation: 'attained' | 'strict-upper-bound'; date: string; repoId: number; evidenceLevel: 'lean-verified' | 'claimed'; authors: {name: string}[]; factor?: string};
const row = (id: string, score: string, factor?: string, extra: Partial<Row> = {}): Row =>
  ({id, score, scoreRelation: 'attained', date: '2026-12-01T00:00:00Z', repoId: 0, evidenceLevel: 'claimed', authors: [{name: id}], ...(factor ? {factor} : {}), ...extra});
// The best first.
const ROWS = [row('lower', '9/5', '2^(9900 log/log*)'), row('williams', '2', '2^(-0.5 log^1/2)'), row('log-2', '2', 'log^-2'), row('log-1', '2', 'log^-1'), row('plain', '2'),
  row('log0', '2', 'log^0+'), row('log1', '2', 'log^1'), row('log1.5', '2', 'log^1.5'), row('epsilon', '2', undefined, {scoreRelation: 'strict-upper-bound'}), row('higher', '201/100', 'log^-9900')];
const board = (rows: Row[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'lower-is-better'}, rows, '3SUM'), table: 'big-o'});
const key = (r: Row) => JSON.stringify([SLUG, r.id, r.score, r.scoreRelation, ...(r.factor ? [r.factor] : [])]) + (r.evidenceLevel === 'claimed' ? ':record' : ':lean');
const post = (r: Row) => ({key: key(r), text: '', x_text: `New value: ${board([r]).records[0].bound}\n`, posted_at: '2027-01-01T00:00:00Z', authors: [r.id]});
const posts = (before: Row[], after: Row[], sent: ReturnType<typeof post>[] = []) =>
  plan(baseline({schema_version: 1, boards: [board(before)]}), {schema_version: 1, boards: [board(after)]}, sent, NOW).messages.map(m => m.key);

test('the port agrees with factor.py: the order of the factors and the refused texts', () => {
  const all = fixture.factors_best_first.map(text => text ?? undefined);
  assert.equal(all.length, 203 * 13 + 1);
  for (let i = 1; i < all.length; i++) assert.ok(factorOrder(all[i - 1], all[i]) > 0 && factorOrder(all[i], all[i - 1]) < 0, String(all[i]));
  for (const text of all) assert.equal(factorOrder(text, text), 0, String(text));
  for (const text of fixture.refused) assert.throws(() => factorKey(text), /Invalid factor/, JSON.stringify(text));
});

test('the ranking: the power, then a division, no factor, a factor, and the open endpoint last', () => {
  assert.deepEqual(ranked([...ROWS].reverse(), 'lower-is-better').map(r => [r.record.id, r.rank]), ROWS.map((r, i) => [r.id, i + 1]));
  const tie = [row('claimed', '2', 'log^1', {date: '2026-11-01T00:00:00Z'}), row('lean', '2', 'log^1', {evidenceLevel: 'lean-verified'})];
  assert.deepEqual(ranked(tie, 'lower-is-better').map(r => [r.record.id, r.rank]), [['lean', 1], ['claimed', 1]]);
  assert.equal(thirdKeyText({factor: 'log^-1'}), 'log^-1');
  assert.ok(sameRankKey({factor: 'log^1'}, {factor: 'log^1'}) && !sameRankKey({factor: 'log^1'}, {}) && sameRankKey({}, {}));
  // The record line and the chart follow the same order.
  const dated = [...ROWS].reverse().map((r, i) => ({...r, date: `2026-12-${10 + i}T00:00:00Z`}));
  assert.deepEqual(progression(dated, 'lower-is-better').map(r => r.id), dated.map(r => r.id));
  const entries: ChartEntry[] = dated.map(r => ({...r, level: r.evidenceLevel, time: Date.parse(r.date), author: r.id, boundHtml: '', url: ''}));
  assert.deepEqual(chartRecords(entries, new Set(['claimed']), false).map(e => e.id), dated.map(r => r.id));
});

test('the bound: KaTeX on the site, plain text in posts', () => {
  const texts: [string, string, string, string][] = [
    ['2', 'log^-1', 'O(n^{2}/\\log n)', 'O(n^2/log n)'],
    ['2', 'log^-1.5', 'O(n^{2}/(\\log n)^{1.5})', 'O(n^2/(log n)^1.5)'],
    ['2', '2^(-0.5 log^1/2)', 'O(n^{2}/2^{0.5\\,(\\log n)^{1/2}})', 'O(n^2/2^(0.5 (log n)^(1/2)))'],
    ['2', '2^(-3 log/log*)', 'O(n^{2}/n^{3/\\log^{*}n})', 'O(n^2/n^(3/(log* n)))'],
    ['1999/1000', 'log^1.5', 'O(n^{1.999}\\,(\\log n)^{1.5})', 'O(n^1.999 (log n)^1.5)'],
    ['1999/1000', 'loglog^1', 'O(n^{1.999}\\,\\log\\log n)', 'O(n^1.999 log log n)'],
    ['1999/1000', 'log^0+', 'O(n^{1.999}\\,(\\log n)^{\\varepsilon})', 'O(n^1.999 (log n)^epsilon), for every fixed epsilon > 0'],
    ['1999/1000', '2^(2 log/logloglog)', 'O(n^{1.999}\\,n^{2/(\\log\\log\\log n)})', 'O(n^1.999 n^(2/(log log log n)))'],
  ];
  for (const [score, factor, tex, plain] of texts) {
    const bound = tableBound({score, scoreRelation: 'attained', bound: 'O(n^{2})', factor}, false, 3);
    assert.equal(bound, tex);
    // The chatbot data make the bound again from the finished one, which now has a log or a power of 2.
    assert.equal(tableBound({score, scoreRelation: 'attained', bound, factor}, false, 3), tex);
    assert.doesNotMatch(math(tex), /katex-error/);
    const feed = board([row('a', score, factor)]);
    assert.equal(feed.records[0].bound, plain);
    assert.equal(postBound(feed, feed.records[0]), plain);
    assert.equal(opensEndpoint({scoreRelation: 'attained', factor}), factor.endsWith('0+'));
  }
  // No two factors look alike, and KaTeX takes them all.
  const all = fixture.factors_best_first.filter(text => text !== null);
  for (const tex of [true, false]) assert.equal(new Set(all.map(text => factorText(text, tex))).size, all.length);
  for (const text of all) assert.doesNotMatch(math('n^{2}' + factorText(text)), /katex-error/, text);
  assert.ok(factorOpen('log^0+') && !factorOpen('log^-0.1'));
});

test('the plot has a place for every row, in the order of the ranking', () => {
  const list = plotList(SLUG, ROWS.slice(1, -1))!;
  assert.deepEqual(rowsWithoutPlace(SLUG, ROWS.slice(1, -1)), []);
  ROWS.slice(1, -1).forEach((a, i, rows) => rows.forEach((b, j) => assert.equal(Math.sign(boundOrder(list, a, b)), Math.sign(j - i), `${a.id} ${b.id}`)));
});

test('posts: a new form always posts, the same form at the same power only from 10%', () => {
  const plain = row('plain', '2'), log = row('log', '2', 'log^3');
  for (const [before, factor, sent] of [[log, 'log^2.8', false], [log, 'log^2.7', true], [log, 'loglog^9', true], [log, undefined, true], [log, 'log^-1', true], [plain, 'log^-0.1', true],
    [row('down', '2', 'log^-1'), 'log^-1.1', false], [row('down', '2', 'log^-1'), 'log^-1.2', true], [row('down', '2', 'log^-1'), '2^(-0.1 log^1/2)', true]] as const) {
    const next = row('next', '2', factor);
    assert.deepEqual(posts([before], [before, next], [post(before)]), sent ? [key(next)] : [], `${before.factor} ${factor}`);
  }
  // At a lower power the number of the old factor says nothing.
  const next = row('next', '1999/1000', 'log^3');
  assert.deepEqual(posts([log], [log, next], [post(log)]), [key(next)]);
  assert.deepEqual(posts([log], [log, row('worse', '2', 'log^3.1')], [post(log)]), []);
});
