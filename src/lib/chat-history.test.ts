import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {HISTORY_LINES, problemHistory, otherHistory, ssspChartFacts, withHistory} from './chat-history.ts';
import {createKnowledge, buildSystemPrompt} from './chat-knowledge.ts';
import type {Problem, RecordEntry} from './types.ts';

const row = (id: string, score: string, date: string, evidenceLevel: 'claimed' | 'lean-verified', more: object = {}) => ({id, score, scoreRelation: 'attained', date, dateLabel: 'Commit date', evidenceLevel,
  repoId: 0, authors: [{name: id}], bound: `O(n^{${score}})`, evidence: [], predecessors: [], dependencies: [], comparisonNote: '', ...more}) as unknown as RecordEntry;
const problem = (slug: string, records: RecordEntry[]) => ({slug, modelId: 'm', title: slug, scope: '', symbol: 'exponent', direction: 'lower-is-better', records, repos: [], lastDataCheck: '2026-10-20'}) as unknown as Problem;

test('the history has each earlier record once, newest first, and marks the records among the Lean Verified results only', () => {
  const rows = [row('first', '19/10', '2026-10-01', 'claimed'), row('lean-only', '39/20', '2026-10-02', 'lean-verified'), row('worse', '197/100', '2026-10-03', 'claimed'),
    row('second', '9/5', '2026-10-04', 'lean-verified'), row('undated', '3/2', '2026-10-05', 'claimed', {dateLabel: 'Observed'}), row('carried', '179/100', '2026-10-05', 'lean-verified', {carried: true}),
    row('lean-leader', '89/50', '2026-10-06', 'lean-verified'), row('leader', '8/5', '2026-10-07', 'claimed')];
  const listed = rows.filter(r => r.id !== 'undated');
  assert.deepEqual(problemHistory(problem('3sum', listed), listed), {recordHistory: [
    '2026-10-04 | O(n^1.8) | second | L', '2026-10-02 | O(n^1.95) | lean-only | L-', '2026-10-01 | O(n^1.9) | first | C']});
  // A result without a date of its own is in no record line.
  assert.doesNotMatch(JSON.stringify(problemHistory(problem('3sum', rows), rows)), /undated/);
});

test('a long history keeps the newest lines and counts the others; a race with only its leader has none', () => {
  const rows = Array.from({length: HISTORY_LINES + 4}, (_, i) => row('r' + i, `${2000 - i}/1000`, new Date(Date.UTC(2026, 9, 1 + i)).toISOString(), 'claimed'));
  const {recordHistory, olderRecords} = problemHistory(problem('3sum', rows), rows);
  assert.equal(recordHistory!.length, HISTORY_LINES); assert.equal(olderRecords, 3); assert.match(recordHistory![0], new RegExp(`\\| r${HISTORY_LINES + 2} \\| C$`));
  assert.deepEqual(problemHistory(problem('3sum', rows.slice(0, 1)), rows.slice(0, 1)), {});
});

test('an Other bounds row: the claims that were first in the table on their date, also when they have no number', () => {
  const claim = (handle: string, display: string, date: string, evidence = 'claimed') => ({handle, display, value: display, bound: `x\\le ${display}`, date, evidence, authors: [{name: handle}], url: '', note: '', proofScope: ''});
  const family = (claims: object[], bestHandle: string) => ({slug: 'x', direction: 'lower', bestHandle, claims}) as unknown as Parameters<typeof otherHistory>[0];
  assert.deepEqual(otherHistory(family([claim('a', '9', '2026-10-01'), claim('b', '12', '2026-10-02'), claim('c', '11', '2026-10-03', 'lean-verified'), claim('a', '8', '2026-10-04'), claim('d', '7', '2026-10-05')], 'd')),
    {recordHistory: ['2026-10-04 | x ≤ 8 | a | C', '2026-10-03 | x ≤ 11 | c | L-', '2026-10-01 | x ≤ 9 | a | C']});
  assert.deepEqual(otherHistory(family([claim('a', '80{,}000d^{17}', '2026-10-01'), claim('b', '90{,}000d^{17}', '2026-10-02'), claim('c', '5d^{11}', '2026-10-03')], 'c')),
    {recordHistory: ['2026-10-01 | x ≤ 80,000d^17 | a | C']});
  // Two claims of one commit: only the better one was a record, in any order. A row with several measures names the others.
  for (const pair of [['9', '7'], ['7', '9']]) assert.deepEqual(otherHistory(family([claim('z', '12', '2026-10-01'), ...pair.map(v => claim('p' + v, v, '2026-10-02')), claim('b', '5', '2026-10-03')], 'b')).recordHistory!.map(l => l.split(' | ')[2]), ['p7', 'z']);
  const many = {...family([{...claim('a', '9', '2026-10-01'), bound: '9\\text{ variables}', measures: {degree: '6', variables: '9', terms: '40'}}, {...claim('b', '12', '2026-10-02'), bound: '12\\text{ variables}', measures: {degree: '4', variables: '12', terms: '50'}}], 'b'), rankBy: ['degree', 'variables', 'terms']};
  assert.deepEqual(otherHistory(many as Parameters<typeof otherHistory>[0]).recordHistory, ['2026-10-01 | 9 variables (degree 6, terms 40) | a | C']);
  // Two values that read the same on one day are one line.
  assert.equal(otherHistory(family([{...claim('a', '9', '2026-10-01'), bound: 'x\\le 9'}, {...claim('a', '8', '2026-10-01'), bound: 'x\\le 9'}, claim('b', '7', '2026-10-02')], 'b')).recordHistory!.length, 1);
});

test('directed SSSP: the history is every other listed result, and the chart facts say each line, the lower bound and the rings', () => {
  const board = JSON.parse(readFileSync(new URL('../../data/directed-sssp.json', import.meta.url), 'utf8'));
  const classic = row('classical-baseline', 'm + n log', '1987-01-01', 'claimed', {bound: 'O(m + n \\log n)'});
  const rows = [row('duan-et-al-stoc-2025', 'm log^2/3 + n', '2025-04-23', 'claimed', {bound: 'O(m \\log^{2/3} n + n)'}), row('directed-sssp-2026', 'n log^3/4 ; n log^11/12', '2026-09-21', 'lean-verified'), row('slow', 'n log^3/4 ; n log^2', '2026-11-01', 'lean-verified')];
  const sssp = {...problem('directed-sssp', [classic, ...rows]), chartLines: board.chart.lines} as Problem;
  assert.deepEqual(problemHistory(sssp, rows).recordHistory, ['2026-11-01 | O(n log^2 n) for m <= n log^(3/4) n | slow | L', '2025-04-23 | O(m log^(2/3) n + n) | duan-et-al-stoc-2025 | C']);
  const used = {...board, records: board.records.filter((r: {id: string}) => r.id === 'classical-baseline' || rows.some(x => x.id === r.id))};
  const chart = ssspChartFacts(used, [classic, ...rows]);
  assert.deepEqual(chart.lines.map(l => l.name), ['Dijkstra + Fibonacci heap', "STOC'25", board.chart.lines[0].label, 'Omega(n + m)']);
  const lower = chart.lines.at(-1)!;
  assert.equal(lower.dashed, true); assert.ok(lower.points.includes('m = Theta(n log^(3/4) n): Omega(n log^(3/4) n)'));
  assert.ok(chart.lines[2].points.includes('m = Theta(n log^(3/4) n): O(n log^(11/12) n)'));
  assert.deepEqual(chart.rings, [{name: 'directed-sssp-2026', point: 'm = Theta(n log^(3/4) n): O(n log^(11/12) n)'}]);
});

test('the facts of each race get its history, a second model its own, and the prompt says how to read them', () => {
  const rows = [row('old', '19/10', '2026-10-01', 'claimed'), row('leader', '8/5', '2026-10-07', 'claimed')];
  const first = problem('apsp', rows), second = {...problem('apsp', rows.slice(1)), modelId: 'randomized-word-ram', primary: false} as Problem;
  const facts = withHistory(createKnowledge([first, second], '2026-10-20'), [first, second], p => p.records, {checkedAt: '', families: []}, {});
  assert.deepEqual(facts.problems.map(p => [p.path, p.recordHistory?.length ?? 0, 'chart' in p]), [['/apsp', 1, false], ['/apsp/randomized-word-ram', 0, false]]);
  const prompt = buildSystemPrompt(facts, '/', false);
  assert.match(prompt, /2026-10-01 \| O\(n\^1\.9\) \| old \| C/); assert.match(prompt, /L- was the best only among the Lean Verified results of its date/);
  assert.match(prompt, /Never copy a history line or its code into an answer/); assert.match(prompt, /Call a person by name or "they"/);
});
