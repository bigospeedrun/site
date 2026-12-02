import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {ranked, rateBound, ratePlainBound, tableBound, constantOrder} from './ranking.ts';
import {feedBoard, plan, baseline, postBound} from './records-feed.ts';
import type {FeedBoard} from './records-feed.ts';
import {math} from './math.ts';

// Exact DFT rate rows (Nil, Ask 97536155, 2026-12-02; verifier#237; Reviewer design note, Lead GO): a row with work
// O(n sqrt(log n) e^{C sqrt(log log n)}) has score 1/2 with relation strict-upper-bound and the third key C (record field
// rate_constant, rateConstant here). At 1/2: an attained row first, then the rate rows (a smaller C first), then an open
// 1/2 with no C; inside equal keys the evidence level, then the date.
const SLUG = 'exact-dft';
const row = (id: string, extra: object = {}, date = '2026-12-01T00:00:00Z', level = 'lean-verified') =>
  ({id, score: '1/2', scoreRelation: 'strict-upper-bound' as 'attained' | 'strict-upper-bound', date, repoId: 0, evidenceLevel: level as 'lean-verified', authors: [{name: id}], ...extra});
const attained = (id: string) => ({...row(id), scoreRelation: 'attained' as const});
const order = (rows: ReturnType<typeof row>[]) => ranked(rows, 'higher-is-better').map(r => [r.record.id, r.rank]);

test('the order at 1/2: attained, then the rate rows by C, then the open 1/2 with no C', () => {
  const rows = [row('open'), row('c672', {rateConstant: '168/25'}), attained('attained'), row('c6', {rateConstant: '6'}), {...row('below'), score: '499/1000'}];
  assert.deepEqual(order(rows), [['attained', 1], ['c6', 2], ['c672', 3], ['open', 4], ['below', 5]]);
  // A tie at an equal C: the evidence level, then the date; both share the rank.
  const tie = [row('late', {rateConstant: '6'}, '2026-12-02T00:00:00Z'), row('claimed', {rateConstant: '6'}, '2026-11-01T00:00:00Z', 'claimed'), row('early', {rateConstant: '6'})];
  assert.deepEqual(order(tie), [['early', 1], ['late', 1], ['claimed', 1]]);
  assert.equal(constantOrder({rateConstant: '59/10'}, {rateConstant: '6'}) > 0, true);
});

test('no board has both constants, and only exact-dft rows at an open 1/2 have rate_constant', () => {
  const dir = new URL('../data/', import.meta.url);
  for (const name of readdirSync(dir).filter(n => n.endsWith('.json'))) {
    const data = JSON.parse(readFileSync(new URL(name, dir), 'utf8'));
    if (!Array.isArray(data.records)) continue;
    const l = data.records.some((r: {l_constant?: string}) => r.l_constant !== undefined);
    const rate = data.records.filter((r: {rate_constant?: string}) => r.rate_constant !== undefined);
    assert.ok(!(l && rate.length), name);
    for (const r of rate) assert.deepEqual([name, r.score, r.score_relation], ['exact-dft.json', '1/2', 'strict-upper-bound']);
  }
});

test('the bound shows the exact C: KaTeX on the site, plain text in posts, with no epsilon clause', () => {
  assert.equal(rateBound('168/25'), 'O(n\\sqrt{\\log n}\\,e^{\\frac{168}{25}\\sqrt{\\log\\log n}})');
  assert.equal(rateBound('6'), 'O(n\\sqrt{\\log n}\\,e^{6\\sqrt{\\log\\log n}})');
  assert.match(math(rateBound('168/25')), /class="katex"/);
  assert.equal(ratePlainBound('168/25'), 'O(n sqrt(log n) e^(168/25 sqrt(log log n)))');
  assert.equal(tableBound({score: '1/2', scoreRelation: 'strict-upper-bound', bound: 'x', rateConstant: '168/25'}, true, 3), rateBound('168/25'));
  const board = feedBoard({slug: SLUG, direction: 'higher-is-better'}, [row('c672', {rateConstant: '168/25'})], 'Exact DFT');
  assert.equal(board.records[0].bound, 'O(n sqrt(log n) e^(168/25 sqrt(log log n)))');
  assert.equal(postBound({...board, table: 'big-o'}, board.records[0]), board.records[0].bound);
  assert.doesNotMatch(board.records[0].bound, /epsilon/);
});

test('record posts: a first rate row over the open 1/2 leaders and a smaller C are new records; an equal C is not', () => {
  const board = (rows: ReturnType<typeof row>[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'higher-is-better'}, rows, 'Exact DFT'), table: 'big-o'});
  const open = [row('halit-dft-routeb-228', {}, '2026-11-26T00:00:00Z'), row('ananasclassic-dft-frontier223', {}, '2026-11-29T09:04:03Z')];
  const first = board(open);
  const withRate = board([...open, row('direct-issue-237', {rateConstant: '168/25'}, '2026-12-02T00:00:00Z')]);
  assert.equal(withRate.leader, 'direct-issue-237');
  let result = plan(baseline({schema_version: 1, boards: [first]}), {schema_version: 1, boards: [withRate]});
  assert.equal(result.messages.length, 1);
  assert.equal(result.messages[0].key, JSON.stringify([SLUG, 'direct-issue-237', '1/2', 'strict-upper-bound', '168/25']) + ':lean');
  assert.match(result.messages[0].content, /\*\*New record\*\* \| \*\*Exact DFT\*\* \| `O\(n sqrt\(log n\) e\^\(168\/25 sqrt\(log log n\)\)\)`/);
  assert.match(result.messages[0].x_text!, /New value: O\(n sqrt\(log n\) e\^\(168\/25 sqrt\(log log n\)\)\)\n/);
  // A smaller C by another author posts; the same C by another author does not.
  const smaller = board([...open, row('direct-issue-237', {rateConstant: '168/25'}, '2026-12-02T00:00:00Z'), row('c6', {rateConstant: '6'}, '2026-12-03T00:00:00Z')]);
  result = plan(baseline({schema_version: 1, boards: [withRate]}), {schema_version: 1, boards: [smaller]}, [], Date.parse('2026-12-03T12:00:00Z'));
  assert.deepEqual(result.messages.map(m => m.key), [JSON.stringify([SLUG, 'c6', '1/2', 'strict-upper-bound', '6']) + ':lean']);
  const equal = board([...open, row('direct-issue-237', {rateConstant: '168/25'}, '2026-12-02T00:00:00Z'), row('same', {rateConstant: '168/25'}, '2026-12-03T00:00:00Z')]);
  assert.equal(equal.leader, 'direct-issue-237');
  // The same bound key as the live #237 post (slug, score, relation, kind, C): no second post, as on every board.
  const posted = [{key: JSON.stringify([SLUG, 'direct-issue-237', '1/2', 'strict-upper-bound', '168/25']) + ':lean', posted_at: '2026-12-02T01:00:00Z'}];
  result = plan(baseline({schema_version: 1, boards: [withRate]}), {schema_version: 1, boards: [equal]}, posted, Date.parse('2026-12-03T12:00:00Z'));
  assert.deepEqual(result.messages, []);
  // A different C is a different bound key, so the same live post does not stop it.
  result = plan(baseline({schema_version: 1, boards: [withRate]}), {schema_version: 1, boards: [smaller]}, posted, Date.parse('2026-12-03T12:00:00Z'));
  assert.equal(result.messages.length, 1);
});
