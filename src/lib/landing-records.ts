import type {ChartLine,RecordEntry} from './types.ts';
import {ranked} from './ranking.ts';
import {ssspFrontier} from './sssp-board.ts';
// Keep the landing's post-announcement publication rule. An observation is not a publication.
// The breakthrough has its own column, so it is never also the latest result.
export function landingRecords(records:RecordEntry[],direction:string,lines:ChartLine[]=[]):RecordEntry[]{
 const seen=new Set<string>();
 // Directed SSSP has no order of rows: its frontier rows, the newest first (sssp-board.ts).
 const order=records.some(r=>r.score.includes(' ; '))?ssspFrontier(records,lines).sort((a,b)=>b.date.localeCompare(a.date)):ranked(records,direction).map(row=>row.record);
 return order.filter(record=>{
  if(record.isBreakthrough||record.publicationYear||record.dateLabel==='Observed'||record.date.slice(0,10)<='2026-10-06'||seen.has(record.evidenceLevel))return false;
  seen.add(record.evidenceLevel);return true;
 });
}
// A closed race (closed-boards.ts) shows its leading row in Latest, with its evidence level, even when that row is the
// breakthrough: the visitor sees the result that closed the race (Lead, 2026-12-14, Reviewer point on 49a28c5c).
export function closedLandingRecords(records:RecordEntry[],direction:string):RecordEntry[]{
 return ranked(records,direction).slice(0,1).map(row=>row.record);
}
// A landing bound is an open endpoint (its card says "holds for every fixed epsilon > 0, the exact endpoint is excluded")
// when its row is a strict upper bound. A DFT rate row is an open 1/2 too, but its bound states the rate C itself
// (Nil, Ask 97536155), so it has no endpoint note, as on the board table and the chart (josephbebel's C about 2.2076,
// site#34). A DFT k row (Nil, Ask 3a41d3fe) has the note only when its k is an endpoint: its bound then holds for k + epsilon
// for every epsilon > 0, not at k.
// The rule is in ranking.ts, which the chart's browser code imports too.
export {opensEndpoint} from './ranking.ts';
export function firstSelected<T extends {evidenceLevel:string}>(records:readonly T[],levels:readonly string[]):T|undefined{
 return records.find(record=>levels.includes(record.evidenceLevel));
}
// The holder of a landing bound, short (Nil, 2026-11-04): one or two names as the board table shows them, else the
// first name and "and N more". A grouped credit ("A and B") is one credit, as on the board table.
export function shortAuthors<T>(authors:readonly T[]):{shown:T[];more:number}{
 return authors.length>2?{shown:[authors[0]],more:authors.length-1}:{shown:[...authors],more:0};
}
