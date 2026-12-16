import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {ranked, rateBound, ratePlainBound, tableBound, constantOrder, rateShown, rateRounded} from './ranking.ts';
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

// Halit on Discord (2026-12-14): the board text named only the kappa form. The exact-dft page states this order in words,
// with the same rate form as the table (rateBound) and the same rounding (RATE_PLACES), and only on that board.
test('the exact-dft page text states the order at 1/2 that the test above pins', () => {
  const page = readFileSync(new URL('../components/ProblemPage.astro', import.meta.url), 'utf8');
  assert.match(page, /const RATE_FORM=rateBound\('C'\);/);
  assert.equal(rateBound('C'), 'O(n\\sqrt{\\log n}\\,e^{C\\sqrt{\\log\\log n}})');
  const sentence = page.slice(page.indexOf("{p.slug==='exact-dft'&&<> At "), page.indexOf('.</>}</>', page.indexOf("{p.slug==='exact-dft'&&<> At ")));
  assert.ok(sentence.length > 0);
  // The k rows come before the rate rows (dft-k.test.ts); the rate part starts at RATE_FORM.
  const rate = sentence.slice(sentence.indexOf('math(RATE_FORM)'));
  assert.ok(sentence.indexOf('O(n\\\\sqrt{\\\\log n})') < sentence.indexOf('math(RATE_FORM)'));
  const order = ['math(RATE_FORM)', 'a lower', 'rounded up to {RATE_PLACES} decimals', 'an equal rounded', 'every saving below', 'O(n \\\\log^{1/2+\\\\varepsilon} n)'];
  const at = order.map(part => rate.indexOf(part));
  assert.ok(at.every(i => i >= 0), JSON.stringify(at));
  assert.deepEqual([...at].sort((a, b) => a - b), at, 'the parts come in this order');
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

// Nil, Ask 4e460e8c (2026-12-02): a short C (at most 3 digits over 3, or an integer) shows exactly; a long C shows its
// ranking key, C rounded up to 4 decimals, so tied rows show the same value.
const LONG = '6514069715863697040556369704055636970421/987654321098765432109876543210987654323'; // 40/39 digits, 6.59549558657...

test('the shown C: exact when short, else rounded up to 4 decimals', () => {
  assert.equal(rateShown('168/25'), '168/25');
  assert.equal(rateShown('6'), '6');
  assert.equal(rateShown('1013'), '1013');
  assert.equal(rateShown('999/998'), '999/998');
  assert.equal(rateShown(LONG), '6.5955');
  // Rounded up: a value just below 6.5955 shows 6.5955, never less than C, and the same as LONG (a tie).
  assert.equal(rateShown('6595499999/1000000000'), '6.5955');
  assert.equal(rateShown('1/1024'), '0.0010');
});

test('the rank key: C rounded up to 4 decimals, a reduced fraction as the importer gate', () => {
  assert.equal(rateRounded(LONG), '13191/2000');
  assert.equal(rateRounded('168/25'), '168/25');
  assert.equal(rateRounded('6'), '6');
  assert.equal(rateRounded('65953000001/10000000000'), '32977/5000');
  assert.equal(rateRounded('1/1024'), '1/1000');
});

test('an equal rounded C is a tie: the earlier row first and no post; 6.5954 beats 6.5955', () => {
  const board = (rs: ReturnType<typeof row>[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'higher-is-better'}, rs, 'Exact DFT'), table: 'big-o'});
  const lead = row('long', {rateConstant: LONG}, '2026-12-02T00:00:00Z');
  const tie = row('tie', {rateConstant: '13191/2000'}, '2026-12-03T00:00:00Z');
  const claimedTie = row('claimed-tie', {rateConstant: '6595499999/1000000000'}, '2026-12-01T00:00:00Z', 'claimed');
  assert.deepEqual(order([tie, lead]), [['long', 1], ['tie', 1]]);
  // The evidence level first, then the earlier row: a Claimed earlier tie ranks after the Lean Verified row.
  assert.deepEqual(order([claimedTie, tie, lead]), [['long', 1], ['tie', 1], ['claimed-tie', 1]]);
  const before = board([lead]), after = board([lead, tie]);
  assert.equal(after.leader, 'long');
  assert.deepEqual(after.records.map(r => r.bound), ['O(n sqrt(log n) e^(6.5955 sqrt(log log n)))', 'O(n sqrt(log n) e^(6.5955 sqrt(log log n)))']);
  const posted = [{key: JSON.stringify([SLUG, 'long', '1/2', 'strict-upper-bound', LONG]) + ':lean', posted_at: '2026-12-02T01:00:00Z'}];
  assert.deepEqual(plan(baseline({schema_version: 1, boards: [before]}), {schema_version: 1, boards: [after]}, posted, Date.parse('2026-12-03T12:00:00Z')).messages, []);
  // Even a tie that leads its board (the first row there) does not post again: the posted bound key rounds C.
  const alone = board([row('tie', {rateConstant: '13191/2000'}, '2026-12-03T00:00:00Z')]);
  assert.deepEqual(plan(baseline({schema_version: 1, boards: [board([])]}), {schema_version: 1, boards: [alone]}, posted, Date.parse('2026-12-03T12:00:00Z')).messages, []);
  const better = board([lead, row('better', {rateConstant: '32977/5000'}, '2026-12-03T00:00:00Z')]);
  assert.equal(better.leader, 'better');
  const result = plan(baseline({schema_version: 1, boards: [before]}), {schema_version: 1, boards: [better]}, posted, Date.parse('2026-12-03T12:00:00Z'));
  assert.deepEqual(result.messages.map(m => m.key), [JSON.stringify([SLUG, 'better', '1/2', 'strict-upper-bound', '32977/5000']) + ':lean']);
  assert.match(result.messages[0].content, /`O\(n sqrt\(log n\) e\^\(6\.5954 sqrt\(log log n\)\)\)`/);
});

test('the long C in the table, the chat, the chart and the posts: 6.5955; the identity keeps the exact C', () => {
  const rows = [row('c672', {rateConstant: '168/25'}, '2026-12-02T00:00:00Z'), row('long', {rateConstant: LONG}, '2026-12-03T00:00:00Z')];
  assert.deepEqual(order(rows), [['long', 1], ['c672', 2]]);
  assert.equal(rateBound(rateShown(LONG)), 'O(n\\sqrt{\\log n}\\,e^{6.5955\\sqrt{\\log\\log n}})');
  assert.equal(tableBound({score: '1/2', scoreRelation: 'strict-upper-bound', bound: 'x', rateConstant: LONG, rateShown: '6.5955'}, true, 3), rateBound('6.5955'));
  assert.match(math(rateBound('6.5955')), /class="katex"/);
  const board = (rs: ReturnType<typeof row>[]): FeedBoard => ({...feedBoard({slug: SLUG, direction: 'higher-is-better'}, rs, 'Exact DFT'), table: 'big-o'});
  const before = board([rows[0]]), after = board(rows);
  assert.deepEqual(after.records.map(r => r.bound), ['O(n sqrt(log n) e^(168/25 sqrt(log log n)))', 'O(n sqrt(log n) e^(6.5955 sqrt(log log n)))']);
  const result = plan(baseline({schema_version: 1, boards: [before]}), {schema_version: 1, boards: [after]}, [], Date.parse('2026-12-03T12:00:00Z'));
  assert.equal(result.messages.length, 1);
  assert.equal(result.messages[0].key, JSON.stringify([SLUG, 'long', '1/2', 'strict-upper-bound', LONG]) + ':lean');
  assert.match(result.messages[0].content, /`O\(n sqrt\(log n\) e\^\(6\.5955 sqrt\(log log n\)\)\)`/);
  assert.match(result.messages[0].x_text!, /New value: O\(n sqrt\(log n\) e\^\(6\.5955 sqrt\(log log n\)\)\)\n/);
});
