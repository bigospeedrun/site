import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import {boardUrl} from './board.ts';
import {otherBoundLeader} from './other-leader.ts';
import {otherTableRows, isTableBreakthrough, isAssistedTableBreakthrough} from './other-table.ts';
import {otherChart} from './other-chart.ts';
import {chartRecords} from './chart.ts';

const race = data.families.find(f => f.slug === 'union-closed')!;
// An exact fraction 'p/q' or a decimal '0.123' as [numerator, denominator].
const exact = (v: string): readonly [bigint, bigint] => {
  if (v.includes('/')) { const [p, q] = v.split('/').map(BigInt); return [p, q]; }
  const [whole, frac = ''] = v.split('.');
  return [BigInt(whole + frac), 10n ** BigInt(frac.length)];
};
const less = (a: string, b: string) => { const [p, q] = exact(a), [r, s] = exact(b); return p * s < r * q; };

test('union-closed ranks higher-is-better by exact values, led by Awasthi above Wright and Shao and Zhou', () => {
  assert.equal(race.direction, 'higher');
  assert.equal(boardUrl('other-' + race.slug), 'https://board.bigospeedrun.com/other-union-closed');
  const rows = otherTableRows(race);
  assert.equal(rows.length, race.claims.length);
  assert.deepEqual(rows.slice(0, 3).map(r => r.claim.handle), ['priyam-awasthi', 'devin-wright', 'shao-zhou']);
  assert.equal(otherBoundLeader(race)?.handle, 'priyam-awasthi');
  assert.equal(race.bestHandle, 'priyam-awasthi');
  assert.equal(rows.at(-1)!.claim.handle, 'justin-gilmer');
  // Each display is the value rounded down, never above it.
  for (const c of race.claims) if (c.value !== c.display) assert.ok(!less(c.value, c.display), c.handle);
  assert.ok(race.claims.every(c => c.evidence === 'claimed'));
});

test('rows follow the Z in Q rule: a record at its date or the author\'s best value', () => {
  const claims = [...race.claims].sort((a, b) => Date.parse(a.date) - Date.parse(b.date));
  const best = new Map<string, string>();
  for (const c of claims) if (!best.has(c.handle) || less(best.get(c.handle)!, c.value)) best.set(c.handle, c.value);
  let record: string | undefined;
  for (const c of claims) {
    const isRecord = record === undefined || less(record, c.value);
    if (isRecord) record = c.value;
    assert.ok(isRecord || best.get(c.handle) === c.value, c.handle + ' ' + c.display);
  }
});

test('the label goes to Costa, the first AI-assisted row that beat the record, and the chart ends at the leader', () => {
  assert.deepEqual(race.claims.filter(c => isTableBreakthrough(race, c)).map(c => c.handle), ['simone-costa']);
  assert.ok(isAssistedTableBreakthrough(race, race.claims.find(c => c.handle === 'simone-costa')!));
  const chart = otherChart(race, () => false)!;
  assert.equal(chart.higher, true);
  const records = chartRecords(chart.entries, new Set(['claimed']), chart.higher);
  assert.equal(records.at(-1)!.id, 'priyam-awasthi:2807169/6944950');
});
