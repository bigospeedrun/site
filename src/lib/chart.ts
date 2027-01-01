import { ranked, scoreNumber } from './ranking.ts';

export interface ChartEntry {
 id: string; repoId: number; score: string; scoreRelation?: string; level: string; time: number;
 // The constant c of L_N[theta, c] (the randomized integer factoring board): it ranks rows of one theta (ranking.ts).
 lConstant?: string;
 // The C of an exact DFT rate row, the same third key (ranking.ts thirdKey). The row plots at its score 1/2.
 rateConstant?: string;
 // The k and its relation of an exact DFT k row, the third key of the kind k (ranking.ts thirdKey). It plots at 1/2 too.
 kExponent?: string; kRelation?: 'attained' | 'endpoint';
 // The bound text of a full running time on the matrix or integer multiplication board (ranking.ts thirdKey). It plots at 9/4 or 1/2.
 overhead?: string;
 date: string; author: string; boundHtml: string; url: string; isBreakthrough?: boolean; assisted?: boolean;
 // The first author's avatar path, or initials when the author has no personal GitHub avatar.
 avatar?: string; initials?: string;
 // The row's position in the table, set only on a board ranked by measures (rankBy, other-chart.ts). The chart plots
 // the first measure alone, so two rows can tie there while the table separates them by the later measures.
 tableRank?: number;
}

// The chart's y value of a score. Most boards plot the score itself. 'bands' is the integer factoring scale (Lead and
// Nil, 2026-11-26), whose scores lie in three bands that a linear axis would squash: N^{c+o(1)} (s = -c <= 0) plots at
// s; alpha (0 < s <= 100) at alpha/(1+alpha), in (0, 1); theta (100 < s <= 101, s = 101 - theta) at 2 - theta, in
// (1, 2]. The map keeps the order, so the record line stays right; the ticks name the band values, not y.
export type ChartAxis = 'bands';
export const bandY = (s: number): number => s <= 0 ? s : s <= 100 ? s/(1+s) : s-99;
export const scoreValue = (score: string, axis?: ChartAxis): number => axis==='bands' ? bandY(scoreNumber(score)) : scoreNumber(score);
// A band value as a short label: a fraction with a denominator up to 12, otherwise 3 significant digits.
function bandNumber(x: number): string {
 for(let d=1;d<=12;d++){const n=Math.round(x*d);if(Math.abs(x*d-n)<1e-9)return d===1?String(n):`${n}/${d}`;}
 return String(Number(x.toPrecision(3)));
}
export function bandLabel(y: number): string {
 if(y<0)return `N^{${bandNumber(-y)}}`;
 if(y===0)return 'N^{o(1)}';
 if(y<1)return `\\alpha=${bandNumber(y/(1-y))}`;
 return `\\theta=${bandNumber(2-y)}`;
}
// Ticks at the plotted values themselves (and at N^{o(1)} when the range crosses it), each named by its band value.
export function bandScale(values: number[]) {
 const all=[...new Set(values.length?values:[0])].sort((a,b)=>a-b);
 const min=all[0],max=all[all.length-1];
 if(min<0&&max>0&&!all.includes(0))all.push(0);
 const span=max-min||1;
 return {log:false,lo:min-span*.06,hi:max+span*.1,ticks:all.sort((a,b)=>a-b).map(value=>({value,tex:bandLabel(value)}))};
}

// A source or commit date is usable even when scientific priority is unknown.
// Observation timestamps and publication years do not establish a dated result.
export function chartDate(record: {date:string;dateLabel:string;publicationYear?:number;raceEventAt?:string}): string | undefined {
 if(record.publicationYear || (!record.raceEventAt && record.dateLabel==='Observed'))return;
 const date=record.raceEventAt??record.date;
 return Number.isFinite(Date.parse(date))?date:undefined;
}

// At each timestamp use the table's rank-1 entry, including its endpoint and tie rules.
export function chartRecords(entries: ChartEntry[], levels: Set<string>, higher: boolean): ChartEntry[] {
 const ordered = entries.filter(e => e.isBreakthrough || levels.has(e.level)).sort((a,b) => a.time-b.time);
 const result: ChartEntry[] = [];
 // Only the entries that can still be first: the rest lost to one of them, so they cannot win against a later entry.
 let seen:ChartEntry[]=[];
 for (let i=0;i<ordered.length;i++) {
  seen.push(ordered[i]);
  if(ordered[i+1]?.time===ordered[i].time)continue;
  const order=ranked(seen,higher?'higher-is-better':'lower-is-better',e=>e.level);
  // On a board ranked by measures the plotted number is the first measure only, so entries the generic ranking cannot
  // separate (an equal score at one evidence level) must follow the table, which reads the later measures. Without
  // this the line would end at the earlier of two equal scores and name the wrong leader (Lead, 2026-12-18, Z in Q).
  const tied=seen=order.filter(e=>e.rank===order[0].rank).map(e=>e.record);
  const best=tied.reduce((a,b)=>b.tableRank!==undefined&&a.tableRank!==undefined&&b.tableRank<a.tableRank?b:a,order[0].record);
  if(best.id!==result.at(-1)?.id)result.push(best);
 }
 return result;
}

const DAY=86400000;
// The largest useful "Last N days" value: N days back from the latest result reach the first one.
export function chartMaxDays(entries: {time:number}[]): number {
 if(!entries.length)return 1;
 const times=entries.map(e=>e.time);
 return Math.max(1,Math.ceil((Math.max(...times)-Math.min(...times))/DAY));
}

// Zoom preserves the record that was in force at the left edge, without moving
// its mark to a made-up date. Ranges end at the latest known result, not today.
export function chartWindow(entries: ChartEntry[], levels: Set<string>, higher: boolean, hours=0, progression=chartRecords(entries,levels,higher)) {
 const times=entries.map(e=>e.time);
 const end=times.length?Math.max(...times):0;
 const first=times.length?Math.min(...times):0;
 const start=hours?Math.max(first,end-hours*3600000):first;
 const carry=progression.filter(e=>e.time<start).at(-1);
 const records=progression.filter(e=>e.time>=start);
 return {start,end,carry,records};
}

// Multi-day axes use calendar midnights in the viewer's timezone, including DST.
// Short ranges use unique minute-resolution ticks with dates and times.
export function chartTimeTicks(start:number,end:number,maxTicks:number) {
 const span=end-start;
 if(span>86400000){
  const day=new Date(start);day.setHours(0,0,0,0);
  if(day.getTime()<start)day.setDate(day.getDate()+1);
  const times:number[]=[];
  while(day.getTime()<=end){times.push(day.getTime());day.setDate(day.getDate()+1)}
  const count=Math.max(1,Math.floor(maxTicks));
  const selected=times.length<=count?times:Array.from({length:count},(_,i)=>times[count===1?0:Math.round(i*(times.length-1)/(count-1))]);
  return {showTimes:false,times:selected};
 }
 const count=span===0?1:Math.min(maxTicks,Math.floor(span/60000)+1);
 const times=Array.from({length:count},(_,i)=>count===1?start:start+span*i/(count-1));
 return {showTimes:true,times};
}

// `integer`: every value is a whole number (a count, such as Snaky's moves), so the linear ticks are whole numbers too.
export function chartWindowScale(view: ReturnType<typeof chartWindow>, limit: number | undefined, zoomed: boolean, classic?: number, integer = false, axis?: ChartAxis) {
 if(axis==='bands'){
  const records=[...(view.carry?[view.carry]:[]),...view.records];
  // As below: with a classic bound, the distant trivial limit (trial division) stays outside the axis.
  return bandScale([...records.map(r=>scoreValue(r.score,axis)),...(classic!==undefined?[classic]:!zoomed&&limit!==undefined?[limit]:[])]);
 }
 // Polynomial races have tiny improvements near the classic exponent. Keep
 // their distant trivial limit outside the axis, and retain the entering record
 // so zoom never clips the horizontal line or hides its next improvement.
 if(classic!==undefined){
  const records=[...(view.carry?[view.carry]:[]),...view.records];
  return chartScale(records.map(r=>scoreValue(r.score)),classic,integer);
 }
 const records=view.records.length?view.records:view.carry?[view.carry]:[];
 return chartScale(records.map(r=>scoreValue(r.score)),zoomed?undefined:limit,integer);
}

export function chartScale(values: number[], limit?: number, integer = false) {
 const all = limit===undefined?[...values]:[...values,limit];
 if(!all.length)all.push(0);
 const min = Math.min(...all), max = Math.max(...all);
 const log = min > 0 && max/min > 100;
 if (log) {
  const lo = Math.floor(Math.log10(min)), hi = Math.ceil(Math.log10(max));
  const step = Math.max(1, Math.ceil((hi-lo)/5));
  const ticks = [lo];
  for (let e=lo+step;e<hi;e+=step) ticks.push(e);
  ticks.push(hi);
  return { log, lo: lo-.2, hi: hi+.35, ticks: ticks.map(e=>({value:10**e,tex:e===0?'1':`10^{${e}}`})) };
 }
 const span = max-min || Math.abs(max)*.1 || 1;
 const step = Math.max(integer?1:0, 10**Math.floor(Math.log10(span/4)));
 const nice = [1,2,5,10].map(n=>n*step).find(n=>span/n<=5)!;
 const lo = Math.floor(min/nice)*nice, hi = Math.ceil(max/nice)*nice;
 const ticks = [];
 // Label the same value used for placement. Precision follows the tick step,
 // not a fixed significant-digit cap that can merge nearby tick labels.
 const places=Math.max(0,-Math.floor(Math.log10(nice)));
 for(let i=0;i<=Math.round((hi-lo)/nice);i++){
  const value=Number((lo+i*nice).toFixed(Math.min(100,places)));
  const tex=String(value).replace(/e([+-]?\d+)/,(_,e)=>`\\cdot 10^{${Number(e)}}`);
  ticks.push({value,tex});
 }
 return {log,lo:lo-span*.04,hi:hi+span*.1,ticks};
}

/** Ticks and tooltips show the year only when the plotted range is not all in the current year (as freshness.ts does). */
export const chartShowsYear=(start:number,end:number,now=Date.now()):boolean=>{
  const year=new Date(now).getUTCFullYear();
  return new Date(start).getUTCFullYear()!==year||new Date(end).getUTCFullYear()!==year;
};
