import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {ranked, progression, tableBound, constantOrder, thirdKey, rankKey, thirdKeyText, kBound, kPlainBound, kShown, rateBound, opensEndpoint} from './ranking.ts';
import {feedBoard, plan, baseline, postBound} from './records-feed.ts';
import type {FeedBoard} from './records-feed.ts';
import {chartRecords} from './chart.ts';
import type {ChartEntry} from './chart.ts';
import {math} from './math.ts';

// Exact DFT k rows (Nil, Ask 3a41d3fe, 2026-12-16): a row at the open endpoint 1/2 with work O(n sqrt(log n) (log log n)^k)
// (kRelation attained) or, for every real e > 0, O(n sqrt(log n) (log log n)^(k+e)) (kRelation endpoint). Order at 1/2, best
// first: attained 1/2; the k rows (the EXACT k, smaller first, attained before endpoint at an equal k: Lead, 2026-12-16); the
// rate rows (smaller C first); the open 1/2 with no third key. Inside equal keys the evidence level, then the date.
const SLUG = 'exact-dft';
type Row = {id: string; score: string; scoreRelation: 'attained' | 'strict-upper-bound'; date: string; repoId: number; evidenceLevel: 'lean-verified' | 'claimed'; authors: {name: string}[]; kExponent?: string; kRelation?: 'attained' | 'endpoint'; rateConstant?: string};
const row = (id: string, extra: Partial<Row> = {}, date = '2026-12-01T00:00:00Z', level: Row['evidenceLevel'] = 'lean-verified'): Row =>
  ({id, score: '1/2', scoreRelation: 'strict-upper-bound', date, repoId: 0, evidenceLevel: level, authors: [{name: id}], ...extra});
const kRow = (id: string, k: string, relation: 'attained' | 'endpoint', date?: string, level?: Row['evidenceLevel']) => row(id, {kExponent: k, kRelation: relation}, date, level);
const order = (rows: Row[]) => ranked(rows, 'higher-is-better').map(r => [r.record.id, r.rank]);
const board = (rows: Row[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'higher-is-better'}, rows, 'Exact DFT'), table: 'big-o'});

test('the order at 1/2: attained, then k rows, then rate rows, then the open 1/2; smaller k first, attained before endpoint', () => {
  const rows = [row('open'), row('rate', {rateConstant: '1/10000'}), kRow('e52', '5/2', 'endpoint'), row('attained', {scoreRelation: 'attained'}),
    kRow('a52', '5/2', 'attained'), kRow('e2', '2', 'endpoint'), kRow('a1000', '1000', 'attained'), kRow('e0', '0', 'endpoint'), {...row('below'), score: '499/1000'}];
  assert.deepEqual(order(rows), [['attained', 1], ['e0', 2], ['e2', 3], ['a52', 4], ['e52', 5], ['a1000', 6], ['rate', 7], ['open', 8], ['below', 9]]);
  // Every k row beats every rate row, and every rate row beats the open 1/2: the pair (kind, value).
  assert.ok(constantOrder({kExponent: '1000', kRelation: 'endpoint'}, {rateConstant: '1/10000'}) > 0);
  assert.ok(constantOrder({rateConstant: '1/10000'}, {kExponent: '1000', kRelation: 'endpoint'}) < 0);
  assert.ok(constantOrder({kExponent: '1000', kRelation: 'endpoint'}, {}) > 0);
  assert.ok(constantOrder({rateConstant: '6'}, {}) > 0);
  assert.equal(constantOrder({}, {}), 0);
  // The c of L_N[theta, c] keeps its order: lower first, exact (not rounded).
  assert.ok(constantOrder({lConstant: '19229994271/10000000000'}, {lConstant: '19431417/10000000'}) > 0);
  assert.ok(constantOrder({lConstant: '100001/100000'}, {lConstant: '1000011/1000000'}) > 0);
});

test('k ranks exactly: only an equal k and relation is a tie (the evidence level, then the date); the display rounds', () => {
  assert.deepEqual(rankKey({kExponent: '200001/100000', kRelation: 'attained'}), {kind: 'k', value: '200001/100000', relation: 'attained'});
  assert.deepEqual(thirdKey({kExponent: '200001/100000', kRelation: 'attained'}), {kind: 'k', value: '200001/100000', relation: 'attained'});
  assert.deepEqual(rankKey({kExponent: '0', kRelation: 'endpoint'}), {kind: 'k', value: '0', relation: 'endpoint'});
  // 2.00001 beats 2.0001, although both show 2.0001.
  assert.deepEqual(order([kRow('b', '20001/10000', 'attained'), kRow('a', '200001/100000', 'attained', '2026-12-05T00:00:00Z')]), [['a', 1], ['b', 2]]);
  assert.equal(kShown('200001/100000'), kShown('20001/10000'));
  // An endpoint 2.00001 beats an attained 2.0001 (take e = 0.00004).
  assert.deepEqual(order([kRow('a', '20001/10000', 'attained'), kRow('e', '200001/100000', 'endpoint', '2026-12-05T00:00:00Z')]), [['e', 1], ['a', 2]]);
  // At an equal k, attained before endpoint.
  assert.deepEqual(order([kRow('e', '5/2', 'endpoint'), kRow('a', '5/2', 'attained', '2026-12-05T00:00:00Z')]), [['a', 1], ['e', 2]]);
  const tie = [kRow('late', '5/2', 'attained', '2026-12-03T00:00:00Z'), kRow('claimed', '5/2', 'attained', '2026-11-01T00:00:00Z', 'claimed'), kRow('early', '5/2', 'attained')];
  assert.deepEqual(order(tie), [['early', 1], ['late', 1], ['claimed', 1]]);
});

test('the bound shows k: KaTeX on the site, plain text in posts; an endpoint adds epsilon to k', () => {
  assert.equal(kBound('5/2', 'endpoint'), 'O(n\\sqrt{\\log n}\\,(\\log\\log n)^{5/2+\\varepsilon})');
  assert.equal(kBound('5/2', 'attained'), 'O(n\\sqrt{\\log n}\\,(\\log\\log n)^{5/2})');
  assert.match(math(kBound('5/2', 'endpoint')), /class="katex"/);
  assert.doesNotMatch(math(kBound('5/2', 'endpoint')), /katex-error/);
  assert.equal(kPlainBound('5/2', 'endpoint'), 'O(n sqrt(log n) (log log n)^(5/2 + epsilon))');
  assert.equal(kBound('0', 'endpoint'), 'O(n\\sqrt{\\log n}\\,(\\log\\log n)^{\\varepsilon})');
  assert.equal(kPlainBound('0', 'endpoint'), 'O(n sqrt(log n) (log log n)^(epsilon))');
  assert.equal(kPlainBound('3', 'attained'), 'O(n sqrt(log n) (log log n)^(3))');
  // A long k shows rounded up to 4 decimals, so the shown bound stays true and tied rows show the same value.
  assert.equal(kShown('5/2'), '5/2');
  assert.equal(kShown('200001/100000'), '2.0001');
  assert.equal(tableBound({score: '1/2', scoreRelation: 'strict-upper-bound', bound: 'x', kExponent: '5/2', kRelation: 'endpoint'}, true, 3), kBound('5/2', 'endpoint'));
  assert.equal(tableBound({score: '1/2', scoreRelation: 'strict-upper-bound', bound: 'x', kExponent: '200001/100000', kRelation: 'attained'}, true, 3), kBound('2.0001', 'attained'));
  // The rate rows keep their bound.
  assert.equal(tableBound({score: '1/2', scoreRelation: 'strict-upper-bound', bound: 'x', rateConstant: '168/25'}, true, 3), rateBound('168/25'));
  const feed = board([kRow('e52', '5/2', 'endpoint'), kRow('long', '200001/100000', 'attained')]);
  assert.equal(feed.records[0].bound, 'O(n sqrt(log n) (log log n)^(5/2 + epsilon))');
  assert.equal(postBound(feed, feed.records[0]), feed.records[0].bound);
  // A post shows the exact k (Lead, 2026-12-16); only the posted-bound key rounds it.
  assert.equal(postBound(feed, feed.records[1]), 'O(n sqrt(log n) (log log n)^(200001/100000))');
});

test('the endpoint note: an endpoint k has it, an attained k and a rate row do not', () => {
  assert.equal(opensEndpoint({scoreRelation: 'strict-upper-bound', kExponent: '5/2', kRelation: 'endpoint'}), true);
  assert.equal(opensEndpoint({scoreRelation: 'strict-upper-bound', kExponent: '5/2', kRelation: 'attained'}), false);
  assert.equal(opensEndpoint({scoreRelation: 'strict-upper-bound', rateConstant: '6'}), false);
  assert.equal(opensEndpoint({scoreRelation: 'strict-upper-bound'}), true);
  assert.equal(opensEndpoint({scoreRelation: 'attained'}), false);
});

test('the chart line and the progression end at the k leader', () => {
  const rows = [row('open', {}, '2026-11-26T00:00:00Z'), row('rate', {rateConstant: '168/25'}, '2026-12-02T00:00:00Z'), kRow('e52', '5/2', 'endpoint', '2026-12-17T00:00:00Z'), kRow('e3', '3', 'endpoint', '2026-12-18T00:00:00Z')];
  assert.deepEqual(progression(rows, 'higher-is-better').map(r => r.id), ['open', 'rate', 'e52']);
  const entries: ChartEntry[] = rows.map(r => ({id: r.id, repoId: 0, score: r.score, scoreRelation: r.scoreRelation, ...(r.rateConstant ? {rateConstant: r.rateConstant} : {}),
    ...(r.kExponent ? {kExponent: r.kExponent, kRelation: r.kRelation} : {}), level: 'lean-verified', time: Date.parse(r.date), date: r.date, author: r.id, boundHtml: '', url: ''}));
  assert.deepEqual(chartRecords(entries, new Set(['lean-verified']), true).map(e => e.id), ['open', 'rate', 'e52']);
});

test('record posts: the first k row over a rate leader is a new record; the identity of rate rows does not change', () => {
  const rate = row('direct-issue-237', {rateConstant: '168/25'}, '2026-12-02T00:00:00Z');
  const before = board([row('halit-dft-routeb-228', {}, '2026-11-26T00:00:00Z'), rate]);
  const after = board([row('halit-dft-routeb-228', {}, '2026-11-26T00:00:00Z'), rate, kRow('direct-issue-400', '5/2', 'endpoint', '2026-12-17T00:00:00Z')]);
  assert.equal(after.leader, 'direct-issue-400');
  let result = plan(baseline({schema_version: 1, boards: [before]}), {schema_version: 1, boards: [after]}, [], Date.parse('2026-12-17T12:00:00Z'));
  assert.deepEqual(result.messages.map(m => m.key), [JSON.stringify([SLUG, 'direct-issue-400', '1/2', 'strict-upper-bound', 'k endpoint 5/2']) + ':lean']);
  assert.match(result.messages[0].content, /\*\*New record\*\* \| \*\*Exact DFT\*\* \| `O\(n sqrt\(log n\) \(log log n\)\^\(5\/2 \+ epsilon\)\)`/);
  assert.match(result.messages[0].x_text!, /New value: O\(n sqrt\(log n\) \(log log n\)\^\(5\/2 \+ epsilon\)\)\n/);
  // The rate row keeps the key of its live post (slug, id, score, relation, C): nothing re-posts.
  assert.equal(thirdKeyText({rateConstant: '168/25'}), '168/25');
  assert.equal(thirdKeyText({lConstant: '105'}), '105');
  assert.equal(thirdKeyText({kExponent: '5/2', kRelation: 'attained'}), 'k attained 5/2');
  const posted = [{key: JSON.stringify([SLUG, 'direct-issue-237', '1/2', 'strict-upper-bound', '168/25']) + ':lean', posted_at: '2026-12-02T01:00:00Z'},
    {key: JSON.stringify([SLUG, 'direct-issue-400', '1/2', 'strict-upper-bound', 'k endpoint 5/2']) + ':lean', posted_at: '2026-12-17T01:00:00Z'}];
  assert.deepEqual(plan(baseline({schema_version: 1, boards: [after]}), {schema_version: 1, boards: [after]}, posted, Date.parse('2026-12-17T12:00:00Z')).messages, []);
  // The same k and relation by another author does not post again; a smaller k that shows the same rounded value does, with
  // its exact k in the text; the attained 5/2 does too (a better bound).
  const same = board([rate, kRow('direct-issue-400', '5/2', 'endpoint', '2026-12-17T00:00:00Z'), kRow('same', '5/2', 'endpoint', '2026-12-18T00:00:00Z')]);
  result = plan(baseline({schema_version: 1, boards: [after]}), {schema_version: 1, boards: [same]}, posted, Date.parse('2026-12-18T12:00:00Z'));
  assert.deepEqual(result.messages, []);
  const smaller = board([rate, kRow('direct-issue-400', '5/2', 'endpoint', '2026-12-17T00:00:00Z'), kRow('smaller', '24999999/10000000', 'endpoint', '2026-12-18T00:00:00Z')]);
  assert.equal(smaller.leader, 'smaller');
  result = plan(baseline({schema_version: 1, boards: [after]}), {schema_version: 1, boards: [smaller]}, posted, Date.parse('2026-12-18T12:00:00Z'));
  assert.deepEqual(result.messages.map(m => m.key), [JSON.stringify([SLUG, 'smaller', '1/2', 'strict-upper-bound', 'k endpoint 24999999/10000000']) + ':lean']);
  assert.match(result.messages[0].content, /`O\(n sqrt\(log n\) \(log log n\)\^\(24999999\/10000000 \+ epsilon\)\)`/);
  const attained = board([rate, kRow('direct-issue-400', '5/2', 'endpoint', '2026-12-17T00:00:00Z'), kRow('att', '5/2', 'attained', '2026-12-18T00:00:00Z')]);
  assert.equal(attained.leader, 'att');
  result = plan(baseline({schema_version: 1, boards: [after]}), {schema_version: 1, boards: [attained]}, posted, Date.parse('2026-12-18T12:00:00Z'));
  assert.deepEqual(result.messages.map(m => m.key), [JSON.stringify([SLUG, 'att', '1/2', 'strict-upper-bound', 'k attained 5/2']) + ':lean']);
  assert.match(result.messages[0].content, /`O\(n sqrt\(log n\) \(log log n\)\^\(5\/2\)\)`/);
});

test('only exact-dft rows at an open 1/2 have k_exponent, always with k_relation and no other third key', () => {
  const dir = new URL('../data/', import.meta.url);
  for (const name of readdirSync(dir).filter(n => n.endsWith('.json'))) {
    const data = JSON.parse(readFileSync(new URL(name, dir), 'utf8'));
    if (!Array.isArray(data.records)) continue;
    for (const r of data.records.filter((x: {k_exponent?: string; k_relation?: string}) => x.k_exponent !== undefined || x.k_relation !== undefined)) {
      assert.deepEqual([name, r.score, r.score_relation, r.rate_constant, r.l_constant], ['exact-dft.json', '1/2', 'strict-upper-bound', undefined, undefined]);
      assert.ok(['attained', 'endpoint'].includes(r.k_relation));
    }
  }
});

test('the exact-dft page states the order at 1/2 in short sentences: k rows before rate rows, the open 1/2 last', () => {
  const page = readFileSync(new URL('../components/ProblemPage.astro', import.meta.url), 'utf8');
  const start = page.indexOf("{p.slug==='exact-dft'&&<> At ");
  const sentence = page.slice(start, page.indexOf('.</>}</>', start));
  const parts = ["rows rank by what multiplies", "First, <span set:html={math('O(n\\\\sqrt{\\\\log n})')}/> itself.", "math('(\\\\log\\\\log n)^k')", 'ranks right after the row that attains',
    "math('e^{C\\\\sqrt{\\\\log\\\\log n}}')", 'rounded up to {RATE_PLACES} decimals', 'Last, rows that hold for every saving below', "O(n\\\\log^{1/2+\\\\varepsilon} n)"];
  const at = parts.map(part => sentence.indexOf(part));
  assert.ok(at.every(i => i >= 0), JSON.stringify(at));
  assert.deepEqual([...at].sort((a, b) => a - b), at);
  // k is not rounded for ranking, so the sentence names no rounding before the C rows.
  assert.ok(sentence.indexOf('rounded') > sentence.indexOf("math('e^{C"));
});
