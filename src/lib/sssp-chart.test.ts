import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { chartModel } from './sssp-chart.ts';
import { ssspRecordRows } from './sssp-board.ts';
import { parse, latex } from './sssp.ts';
// The board data must give Nil's approved chart (~/nil/bigospeedrun-notes/sssp-chart-source, 2026-11-03): the same
// ticks, the same ordered time classes, and each result drawn at the same ticks with the same class.
const board = JSON.parse(readFileSync(new URL('../../data/directed-sssp.json', import.meta.url), 'utf8'));
const dates: Record<string, string> = {}; for (const r of board.records) dates[r.id] = board.record_metadata[r.id].publication_date ?? r.submitted_at ?? '9999';
// The record rows of a raw board file, as the page computes them (SsspBoard.astro): a Lean Verified row has tier verified.
const recordIds = (b: any) => new Set(ssspRecordRows(b.records.map((r: any) => ({ id: r.id, score: r.score, date: dates[r.id] ?? r.submitted_at ?? '9999',
 evidenceLevel: r.tier === 'verified' ? 'lean-verified' : 'claimed' })), b.chart.lines).map(r => r.id));
// The axes and lines come from the hand-made rows and chart lines, so they are pinned. The point rows come from the hourly
// import (verifier results), so this test pins no list of them: the rule is tested on a fixture below. On 2026-11-06 a pinned
// list here failed the hourly refresh when verifier #147 was imported.
test('the board data gives the approved chart', () => {
 const m = chartModel(board, {}, dates, recordIds(board));
 assert.deepEqual(m.xs, ['m=\\Theta(1)', 'm=\\Theta(n/\\log n)', 'm=\\Theta(n \\log^{1/4} n)', 'm=\\Theta(n \\log^{1/3} n)', 'm=\\Theta(n \\log^{1/2} n)', 'm=\\Theta(n \\log^{3/4} n)', 'm=\\Theta(n \\log n)', 'm=\\Theta(n^{2})']);
 const L = (e: string) => e === '1' ? 'O(n \\log n)' : `O(n \\log^{${e}} n)`;
 // The times of the lines. The time of an imported record row can add a place on the axis, so m.ys itself is not pinned.
 assert.deepEqual(chartModel(board, {}, dates, new Set()).ys, ['O(n)', L('1/4'), L('1/3'), L('1/2'), L('3/4'), L('7/9'), L('5/6'), L('11/12'), L('1'), 'O(n^{2})']);
 const drawn = Object.fromEntries(m.series.map(s => [s.id, s.points.map(p => `${p.x}:${m.ys[p.y]}`).join(' ')]));
 assert.deepEqual(drawn, {
  'classical-baseline': `0:O(n) 1:O(n) 2:${L('1')} 3:${L('1')} 4:${L('1')} 5:${L('1')} 6:${L('1')} 7:O(n^{2})`,
  'duan-et-al-stoc-2025': `1:O(n) 2:${L('11/12')} 3:${L('1')}`,
  'duan-et-al-icalp-2026': `1:O(n) 2:${L('3/4')} 3:${L('5/6')} 4:${L('1')}`,
  'chd-lean-cost': `2:${L('3/4')} 3:${L('7/9')} 4:${L('5/6')} 5:${L('11/12')}`,
  'lower-bound': `0:O(n) 1:O(n) 2:${L('1/4')} 3:${L('1/3')} 4:${L('1/2')} 5:${L('3/4')} 6:${L('1')} 7:O(n^{2})`,
 });
 // Each record row whose density is a tick has one marker there, and nothing else has one: a chart that drops its markers fails
 // here. The Vals AI row stays on the chart while no row beats it there.
 const ids = recordIds(board);
 const expected = board.records.filter((r: any) => ids.has(r.id) && r.score.includes(' ; ')).map((r: any) => [r.id,
  board.chart.ticks.indexOf(r.score.split(' ; ')[0]), `O(${latex(parse(r.score).slice(2))})`]).filter(([, x]: any) => x >= 0);
 assert.deepEqual(m.markers.map(k => [k.id, k.x - board.chart.below_n_ticks.length, m.ys[k.y]]), expected);
 const vals = m.markers.find(k => k.id === 'directed-sssp-2026');
 if (ids.has('directed-sssp-2026')) assert.deepEqual(vals && [vals.x, m.ys[vals.y]], [5, L('11/12')]);
});
test('the chart marks only record rows: a point row that ties or loses to a function row at its density stays off (Lead, 2026-11-06)', () => {
 const point = (id: string, score: string, tier = 'verified') => ({ id, score, tier, submitted_at: '2026-11-05T00:00:00Z' });
 const fixture = { ...board, records: [...board.records.filter((r: any) => !r.score.includes(' ; ')), point('directed-sssp-2026', 'n log^3/4 ; n log^11/12'),
  // #147: n^2 ties Dijkstra at m <= n^2. #158: n log^2 n loses to Dijkstra's n log n at m <= n log n. 'fast': n log^1/2 at m <= n log^1/4.
  point('direct-issue-147', 'n^2 ; n^2'), point('direct-issue-158', 'n log ; n log^2'), point('fast', 'n log^1/4 ; n log^1/2', 'claimed')] };
 const ids = recordIds(fixture);
 assert.deepEqual([...ids].sort(), ['directed-sssp-2026', 'fast']);
 const m = chartModel(fixture, {}, {}, ids);
 assert.deepEqual(m.markers.map(k => [k.id, k.x, m.ys[k.y]]), [['directed-sssp-2026', 5, 'O(n \\log^{11/12} n)'], ['fast', 2, 'O(n \\log^{1/2} n)']]);
 // With every point row allowed, #147 would be marked at m = n^2 (the bug of run 42173455967).
 assert.ok(chartModel(fixture, {}, {}, new Set(['direct-issue-147'])).markers.some(k => k.id === 'direct-issue-147'));
});
test('a record row with a time that no line has gets its own place on the axis (task 7d74319e)', () => {
 const fixture = { ...board, records: [...board.records, { id: 'new', score: 'n log^3/4 ; n log^4/5', tier: 'verified', submitted_at: '2027-01-02T00:00:00Z' }] };
 const lines = chartModel(fixture, {}, dates, new Set()), m = chartModel(fixture, {}, dates, new Set(['new'])), time = 'O(n \\log^{4/5} n)';
 assert.deepEqual(m.markers.map(k => [k.id, k.x, m.ys[k.y]]), [['new', 5, time]]);
 const at = m.ys.indexOf(time);
 assert.deepEqual([m.ys[at - 1], m.ys[at + 1]], ['O(n \\log^{7/9} n)', 'O(n \\log^{5/6} n)']);
 assert.deepEqual(m.ys.toSpliced(at, 1), lines.ys);
 // The lines keep their densities and times.
 const points = (c: typeof m) => c.series.map(s => [s.id, s.points.map(p => [p.x, c.ys[p.y]])]);
 assert.deepEqual(points(m), points(lines));
});
test('each chart line has the cap of its shared function row', () => {
 const cases = JSON.parse(readFileSync(new URL('../../data/direct-fixtures/sssp-cases.json', import.meta.url), 'utf8'));
 for (const line of board.chart.lines) { const row = cases.functions.find((f: any) => f.text === line.function); assert.ok(row?.up_to, line.id); assert.equal(line.up_to, row.up_to, line.id); }
});
