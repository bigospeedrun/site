// A claim with `attained: false` proves every value up to its value, but not the value itself (Luka Spinoti's F2 row: every
// fixed kappa < 1/2). A claim that attains the value is a better bound, so it ranks alone above and posts as a new
// result (Lead, 2026-12-31).
import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import state from '../../data/discord-records.json' with {type: 'json'};
import posts from '../../data/records-posts.json' with {type: 'json'};
import xLog from '../../data/x-posts.json' with {type: 'json'};
import {rankOtherClaims} from './other-rank.ts';
import {otherBoundLeader} from './other-leader.ts';
import {mergeDirect} from './other-merge.ts';
import {otherChart} from './other-chart.ts';
import {chartRecords} from './chart.ts';
import {baseline, plan, otherFeedBoard, type FeedState} from './records-feed.ts';

// The row with its three claims of 2026-12-31, whatever is added later (also an exact 1/2 by Luka Spinoti: the same handle and value).
const f2 = () => {
  const row = structuredClone(data.families.find(f => f.slug === 'binary-polynomial-multiplication')!) as any;
  const claims = row.claims.filter((c: any) => ['arpcs:1/274877906944', 'arpcs:1/1302', 'LSpinoti:1/2'].includes(c.handle + ':' + c.value) && (c.handle !== 'LSpinoti' || c.attained === false));
  return {...row, bestHandle: 'LSpinoti', claims: claims.map((c: any) => ({...c, evidence: 'claimed'}))};
};
const NOW = Date.parse('2027-01-02T00:00:00Z');
const snapshot = (row: any) => ({schema_version: 1 as const, boards: [otherFeedBoard(row)]});
const exact = (evidence: string) => ({...f2().claims.at(-1), attained: undefined, handle: 'exact', author: 'E', authors: [{name: 'E'}], evidence,
  display: 'O(n\\sqrt{\\log n})', bound: 'O(n\\sqrt{\\log n})', date: '2027-01-01T00:00:00Z'});
const withExact = (evidence: string) => { const row = f2(); return {...row, bestHandle: 'exact', claims: [...row.claims, exact(evidence)]}; };

test('the mark is on Luka Spinoti\'s F2 row, and only a false mark on a bound with an epsilon is allowed', () => {
  const marked = data.families.flatMap(f => (f.claims as any[]).filter(c => 'attained' in c).map(c => ({slug: f.slug, ...c})));
  assert.ok(marked.some(c => c.slug === 'binary-polynomial-multiplication' && c.handle === 'LSpinoti'));
  for (const c of marked) { assert.equal(c.attained, false); assert.match(c.bound, /\\varepsilon/); }
});

test('the row keeps its place, and an exact claim ranks above it without a tie at every level', () => {
  assert.deepEqual(rankOtherClaims(f2().claims, 'higher').map(r => [(r.claim as any).handle, r.rank, r.tie]), [['LSpinoti', 1, false], ['arpcs', 2, false], ['arpcs', 3, false]]);
  for (const evidence of ['claimed', 'lean-verified']) {
    const row = withExact(evidence);
    assert.deepEqual(rankOtherClaims(row.claims, 'higher').map(r => [(r.claim as any).handle, r.rank, r.tie]).slice(0, 2), [['exact', 1, false], ['LSpinoti', 2, false]]);
    assert.equal((otherBoundLeader(row) as any).handle, 'exact');
  }
  // A higher evidence level does not lift the open claim above a Claimed exact one.
  const row = withExact('claimed');
  row.claims.find((c: any) => c.handle === 'LSpinoti').evidence = 'lean-verified';
  assert.equal((rankOtherClaims(row.claims, 'higher')[0].claim as any).handle, 'exact');
});

test('of two open claims with one value the usual rules decide; the mark works for A d^p and measured claims too', () => {
  const c = (handle: string, extra = {}) => ({handle, display: '7', value: '7', date: '2026-12-01', evidence: 'claimed', ...extra});
  const order = (rows: any[], rankBy?: string[]) => rankOtherClaims(rows, 'lower', rankBy).map(r => [(r.claim as any).handle, r.rank]);
  assert.deepEqual(order([c('a', {attained: false}), c('b', {attained: false, evidence: 'lean-verified'})]), [['b', 1], ['a', 1]]);
  const d = {display: '5d^{2}', value: '5d^{2}'};
  assert.deepEqual(order([c('a', {...d, attained: false}), c('b', d)]), [['b', 1], ['a', 2]]);
  const m = {measures: {degree: '4'}};
  assert.deepEqual(order([c('a', {...m, attained: false}), c('b', m)], ['degree']), [['b', 1], ['a', 2]]);
});

test('an imported exact result takes the lead from an open claim, and not from a claim that attains the value', () => {
  const claim = {...exact('lean-verified'), handle: 'direct-issue-999', url: 'https://github.com/bigospeedrun/verifier/issues/999', note: '', proofScope: '', leanNote: ''};
  const lead = (row: any) => (mergeDirect({families: [row]} as any, {boards: {['other-' + row.slug]: {claims: [claim]}}} as any).families[0] as any).bestHandle;
  assert.equal(lead(f2()), 'direct-issue-999');
  assert.equal(lead(withExact('claimed')), 'exact');
});

test('a chart ends at an exact claim', () => {
  // The F2 page has no chart, because its classic baseline has no number; without the baseline the same rows have one.
  assert.equal(otherChart(f2(), () => false), undefined);
  const chart = (row: any) => otherChart({...row, baseline: undefined}, () => false)!;
  assert.deepEqual(chart(f2()).entries.map(e => [e.score, e.scoreRelation]), [['1/2', 'strict-upper-bound'], ['1/1302', undefined], ['1/274877906944', undefined]]);
  const entries = chart({...withExact('claimed'), claims: withExact('claimed').claims.map((c: any) => ({...c, date: '2027-01-01T00:00:00Z'}))}).entries;
  assert.deepEqual(chartRecords(entries, new Set(['claimed']), true).map(e => e.id), ['exact:1/2']);
});

test('the mark itself posts nothing; an exact claim posts as a new result, once', () => {
  const saved = state as unknown as FeedState;
  // The row posted on 2026-12-15 under its first handle. Its key says strict-upper-bound in both logs, so X does not send it
  // again and it does not count as a post of the exact 1/2.
  const key = '["other-binary-polynomial-multiplication","openai-codex:1/2","1/2","strict-upper-bound"]:record';
  const posted = posts.filter(p => p.key === key);
  assert.equal(posted.length, 1);
  assert.ok(Object.hasOwn(xLog, key));
  assert.deepEqual(plan(saved, snapshot(f2()), posted, NOW).messages, []);
  for (const [evidence, words] of [['claimed', '**New claim**'], ['lean-verified', '**New record**']] as const) {
    const first = plan(baseline(snapshot(f2())), snapshot(withExact(evidence)), posted, NOW);
    assert.deepEqual(first.messages.map(m => m.content.split(' | ')[0]), [words]);
    assert.deepEqual(plan(first.state, snapshot(withExact(evidence)), posted, NOW).messages, []);
  }
});
