import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import {boardUrl} from './board.ts';
import {otherBoundLeader} from './other-leader.ts';
import {otherTableRows, isTableBreakthrough, isAssistedTableBreakthrough} from './other-table.ts';
import {otherChart} from './other-chart.ts';
import {boundOrder, hasPlace, place, plotList} from './bound-classes.ts';
import {otherClaimNumber} from './other-rank.ts';

const race = data.families.find(f => f.slug === 'sparse-squares')!;

test('sparse squares ranks by the growth key, which the ranking reads from each value', () => {
  assert.equal(race.direction, 'lower');
  assert.equal(boardUrl('other-' + race.slug), 'https://board.bigospeedrun.com/other-sparse-squares');
  // The display is the full bound; the ranking must read the key (the value), never a number inside the bound.
  for (const c of race.claims) {
    const [p, q] = c.value.split('/').map(Number);
    assert.equal(otherClaimNumber(c), p / q, c.display);
  }
  const rows = otherTableRows(race);
  assert.deepEqual(rows.map(r => [r.claim.value, r.claim.date.slice(0, 10), r.rank, r.tie]), [
    ['2/3', '2026-12-13', 1, false],
    ['3/4', '2026-12-12', 2, false],
    ['3/2', '2026-11-11', 3, false],
    ['3/2', '2026-11-29', 3, true],
  ]);
  assert.equal(otherBoundLeader(race)?.value, '2/3');
  assert.equal(race.bestHandle, otherBoundLeader(race)?.handle);
});

test('sparse squares labels only the first AI-assisted record, has only Claimed rows, and its chart has the two forms of bound', () => {
  const chart = otherChart(race)!, list = plotList(race.slug, chart.entries)!;
  assert.equal(chart.entries.length, race.claims.length);
  assert.ok(chart.entries.every(e => hasPlace(list, e)));
  // The key 1 + e is the power e, and a key below 1 is the power of log n in the exponent. The classic bound is the worst one.
  assert.deepEqual(['3/2', '3/4', '2/3'].map(score => { const p = place(list, {score}); return [p.index, p.value]; }), [[1, '1/2'], [2, '3/4'], [2, '2/3']]);
  assert.ok(chart.entries.every(e => boundOrder(list, e, chart.classicRow!) > 0));
  // Lead, 2026-12-18: the label goes to Korsky's 2/3 (the first AI-assisted row that beats the record), not to his tie row.
  assert.deepEqual(race.claims.filter(c => isTableBreakthrough(race, c)).map(c => [c.handle, c.value]), [['samuel-korsky', '2/3']]);
  assert.ok(isAssistedTableBreakthrough(race, race.claims.find(c => c.value === '2/3')!));
  assert.ok(race.claims.every(c => c.evidence === 'claimed'));
  assert.ok(race.claims.filter(c => c.handle === 'samuel-korsky').every(c => /Tools used: OpenAI ChatGPT/.test(c.note)));
  assert.ok(race.claims.filter(c => c.handle === 'mahmoud-elgamal').every(c => !/AI|ChatGPT/.test(c.note)));
});
