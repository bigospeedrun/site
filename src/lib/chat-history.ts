// The record history of each race, and the directed SSSP chart, for the chat (task 4a31ceb4). Only the build imports this file:
// the site server reads the finished chat-knowledge.json.
import type {Problem, RecordEntry} from './types.ts';
import {feedBoard, plainTex} from './records-feed.ts';
import {chartDate, chartRecords, type ChartEntry} from './chart.ts';
import {boardLeaders} from './sssp-board.ts';
import {boardChart} from './sssp-chart.ts';
import {otherBoundLeader} from './other-leader.ts';
import {rankOtherClaims} from './other-rank.ts';
import {shownLevel} from './other-table.ts';
import type {ChatKnowledge, OtherBoundsData} from './chat-knowledge.ts';

// The newest lines of a race. Only integer multiplication has more.
export const HISTORY_LINES = 50;
export interface RecordHistory {recordHistory?: string[]; olderRecords?: number}

// The code of a line: L or C is the evidence level. L- was the best Lean Verified result of its date, not the best result.
const line = (date: string, bound: string, authors: {name: string}[], lean: boolean, best: boolean) =>
  `${date.slice(0, 10)} | ${bound} | ${authors.map(a => a.name).join(', ')} | ${lean ? 'L' : 'C'}${best ? '' : '-'}`;

function history(rows: {date: string; text: string}[]): RecordHistory {
  // Two values that read the same on one day are one line.
  const lines = [...new Set([...rows].sort((a, b) => Date.parse(b.date) - Date.parse(a.date)).map(r => r.text))];
  return lines.length ? {recordHistory: lines.slice(0, HISTORY_LINES), ...(lines.length > HISTORY_LINES ? {olderRecords: lines.length - HISTORY_LINES} : {})} : {};
}

// The steps of the record line of the chart (chartRecords), at all evidence levels and at Lean Verified alone, without the leaders.
// Directed SSSP has no one record line: its history is every other result of the board.
export function problemHistory(p: Problem, records: RecordEntry[]): RecordHistory {
  const sssp = p.slug === 'directed-sssp';
  const leaders = new Set([...boardLeaders(p, records), ...(sssp ? [] : boardLeaders(p, records.filter(r => r.evidenceLevel === 'lean-verified')))].map(r => r.id));
  const dated = records.filter(r => chartDate(r) !== undefined);
  const steps = (levels: string[]) => new Set(sssp ? dated.map(r => r.id)
    : chartRecords(dated.map(r => ({...r, level: r.evidenceLevel, time: Date.parse(chartDate(r)!)})) as unknown as ChartEntry[], new Set(levels), p.direction === 'higher-is-better').map(e => e.id));
  const best = steps(['claimed', 'lean-verified']), lean = steps(['lean-verified']);
  // The plain bound of each row, as the record posts write it; a function row of directed SSSP has none there.
  const bounds = new Map(feedBoard(p, records, p.title).records.map(r => [r.id, r.bound]));
  // A carried row is a result of another board, which has it in its own history.
  return history(dated.filter(r => (best.has(r.id) || lean.has(r.id)) && !leaders.has(r.id) && !r.carried).map(r => ({date: chartDate(r)!,
    text: line(chartDate(r)!, bounds.get(r.id) ?? plainTex(r.bound), r.authors, r.evidenceLevel === 'lean-verified', best.has(r.id))})));
}

// The claims of an Other bounds row that were first in its table on their date. As in chartRecords, claims of one commit (the same
// time) count together: only the best of them was a record. A row that ranks by several measures names the others behind the bound.
export function otherHistory(f: OtherBoundsData['families'][number]): RecordHistory {
  const steps = (claims: typeof f.claims) => {
    const found = new Set<typeof f.claims[number]>(), ordered = [...claims].sort((a, b) => Date.parse(a.date) - Date.parse(b.date));
    ordered.forEach((claim, i) => { if (ordered[i + 1] && Date.parse(ordered[i + 1].date) === Date.parse(claim.date)) return;
      found.add(rankOtherClaims(ordered.slice(0, i + 1), f.direction, f.rankBy)[0].claim); });
    return found;
  };
  const bound = (c: typeof f.claims[number]) => {
    const text = plainTex(c.bound), measures = (c as {measures?: Record<string, string>}).measures ?? {};
    const more = (f.rankBy ?? []).filter(k => measures[k] !== undefined && !text.includes(k)).map(k => `${k} ${measures[k]}`).join(', ');
    return more ? `${text} (${more})` : text;
  };
  const isLean = (c: typeof f.claims[number]) => shownLevel(c) === 'lean-verified';
  const best = steps(f.claims), lean = steps(f.claims.filter(isLean)), leader = otherBoundLeader(f);
  return history(f.claims.filter(c => c !== leader && (best.has(c) || lean.has(c)))
    .map(c => ({date: c.date, text: line(c.date, bound(c), c.authors, isLean(c), best.has(c))})));
}

// The directed SSSP chart in words: each line with its time at each density, and the results that a ring marks.
export function ssspChartFacts(board: unknown, records: RecordEntry[]) {
  const model = boardChart(board, records);
  const at = (p: {x: number; y: number}) => `${plainTex(model.xs[p.x])}: ${plainTex(model.ys[p.y])}`;
  return {
    about: 'The chart on the page. The horizontal axis is the edge density, the vertical axis the running time; both show ordered classes, not a scale. A line is drawn only at the densities where its result is at least as fast as every earlier one. The dashed line is the lower bound. A ring marks a result that is a record at its own density. A result with no line and no ring is only in the table.',
    lines: model.series.map(s => ({name: plainTex(s.label), ...(s.dashed ? {dashed: true} : {}), points: s.points.map(p => s.dashed ? at(p).replace(': O(', ': Omega(') : at(p))})),
    rings: model.markers.map(m => ({name: records.find(r => r.id === m.id)?.authors.map(a => a.name).join(', ') || m.label, point: at(m)})),
  };
}

// The facts with the history of every race and the chart of directed SSSP.
export function withHistory(knowledge: ChatKnowledge, problems: Problem[], boardRecords: (p: Problem) => RecordEntry[], otherBounds: OtherBoundsData, ssspBoard: unknown): ChatKnowledge {
  const problem = (path: string) => problems.find(p => path === '/' + p.slug || path === `/${p.slug}/${p.modelId}`)!;
  return {...knowledge,
    problems: knowledge.problems.map(row => {
      const p = problem(row.path), records = boardRecords(p), classic = p.records.filter(r => r.id === 'classical-baseline');
      return {...row, ...problemHistory(p, records), ...(p.slug === 'directed-sssp' ? {chart: ssspChartFacts(ssspBoard, [...classic, ...records])} : {})};
    }),
    otherBounds: {...knowledge.otherBounds, rows: knowledge.otherBounds.rows.map(row => ({...row, ...otherHistory(otherBounds.families.find(f => '/other/' + f.slug === row.path)!)}))},
  };
}
