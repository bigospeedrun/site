import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import {boardUrl} from './board.ts';
import {boundLists, place, plotList} from './bound-classes.ts';
import {breakthroughDefinitionOf, breakthroughLabelOf, humanBreakthroughDefinition, humanBreakthroughLabel} from './evidence.ts';
import {otherChart} from './other-chart.ts';
import {otherBoundLeader} from './other-leader.ts';
import {otherClaimNumber} from './other-rank.ts';
import {isHumanTableBreakthrough, isTableBreakthrough, otherTableRows} from './other-table.ts';
import {otherBreakthroughBar} from './x-skip.ts';
import {verifierOtherRows} from './submission.ts';
import {createKnowledge} from './chat-knowledge.ts';

const race = data.families.find(f => f.slug === 'metric-tsp')! as any;
const saving = (c: any) => { const [n, d] = c.value.split('/').map(Number); return n / d; };

test('metric TSP ranks the saving below 3/2, and the largest saving leads', () => {
  assert.equal(race.direction, 'higher');
  assert.equal(boardUrl('other-' + race.slug), 'https://board.bigospeedrun.com/other-metric-tsp');
  const rows = otherTableRows(race).map(r => saving(r.claim));
  assert.deepEqual(rows, [...rows].sort((a, b) => b - a));
  assert.equal(otherBoundLeader(race)?.handle, race.bestHandle);
  assert.equal(otherBoundLeader(race), otherTableRows(race)[0].claim);
});

test('each row shows the ratio as 3/2 minus its saving, and the number in it is the ranked value', () => {
  for (const c of race.claims) {
    assert.match(c.bound, /^3\/2-(\d+(\.\d+)?\\cdot)?10\^\{-\d+\}$/, c.handle);
    assert.equal(c.display, c.bound);
    assert.ok(Math.abs(otherClaimNumber(c)! / saving(c) - 1) < 1e-9, c.handle);
  }
});

test('the leader of 25 December states its ratio in full in the row details, and the ratio agrees with the saving', () => {
  const c = race.claims.find((x: any) => x.handle === 'gupta-sohrabi-tuncel-reservations');
  assert.ok(c.note.startsWith('The ratio is \\(1.499899562692\\)'));
  assert.ok(Math.abs(1.5 - saving(c) - 1.499899562692) < 1e-13);
});

test('the 2020 result of Karlin, Klein and Oveis Gharan is the one breakthrough of the race, and the X rule reads it', () => {
  const human = (data.families as any[]).flatMap(f => f.claims.filter(isHumanTableBreakthrough).map((c: any) => f.slug + '/' + c.handle));
  assert.deepEqual(human, ['metric-tsp/karlin-klein-oveis-gharan']);
  const claim = race.claims.find(isHumanTableBreakthrough);
  assert.equal(claim.url, 'https://arxiv.org/abs/2007.01409');
  // No other row has a label, also when its data marks it as the work of agents (Lead, 2027-01-01).
  for (const c of race.claims) assert.equal(isTableBreakthrough(race, c), false, c.handle);
  const later = {...race.claims[3], agent: true};
  assert.equal(isTableBreakthrough({...race, claims: [...race.claims, later]}, later), false);
  assert.deepEqual(otherBreakthroughBar('other-metric-tsp'), {score: claim.value, direction: 'higher', same: claim.value});
  assert.equal(claim, race.claims[0], 'the first row by date');
  assert.equal(breakthroughLabelOf(false, true), humanBreakthroughLabel);
  assert.equal(breakthroughDefinitionOf(false, true, true), humanBreakthroughDefinition);
});

test('the plot has a band for the classic ratio above a log band of the saving, and every row has a place', () => {
  const chart = otherChart(race)!;
  const list = plotList('metric-tsp', chart.entries)!;
  assert.equal(list, boundLists['metric-tsp']);
  assert.equal(place(list, chart.classicRow!).index, -1);
  for (const entry of chart.entries) assert.equal(place(list, entry).index, 0, entry.id);
  assert.equal(chart.entries.filter(e => e.human).length, 1);
  assert.equal(chart.omitted, 0);
  // The band ends at the latest at the ratio 111/110 of the page's lower bound.
  assert.equal(list.main!.stuck, '27/55');
  assert.ok(Math.abs(1.5 - 27 / 55 - 111 / 110) < 1e-12 && race.note.text.includes('111/110'));
});

test('the page links our Lean statement, and the field goes away when the verifier route opens', () => {
  assert.equal(race.openStatement, 'https://github.com/bigospeedrun/verifier/blob/statement/metric-tsp/challenges/other-metric-tsp/README.md');
  assert.equal(verifierOtherRows['metric-tsp'], undefined, 'the route is open: remove openStatement');
  assert.ok(!race.statement.includes('verifier'), 'one place says that the route is not open');
  const row = createKnowledge([], '2027-01-01', undefined, data as any).otherBounds.rows.find((r: any) => r.path === '/other/metric-tsp') as any;
  assert.equal(row.leanStatement.url, race.openStatement);
  assert.match(row.leanStatement.text, /does not accept proofs for this race yet/);
});
