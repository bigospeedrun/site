// The vertical axis of a plot with classes (bound-classes.ts): one band for each class that has a row, the best class at the
// bottom, and lower is better everywhere. Heights in two bands are not comparable, so a gap separates them. Each band has the
// formula of its class, and the values of the letter in that formula as its scale.
import {chartScale} from './chart.ts';
import {place,type BoundList,type BoundRow} from './bound-classes.ts';
import {scoreNumber} from './ranking.ts';

// digits replace the 88888 of the template, whose KaTeX the build makes. value: the main number of a score or the parameter.
export interface ClassTick {y:number; template:string; digits?:string; value:number}
// A band has a scale with ticks, or it is one bound, whose height is `line`.
export interface ClassRegion {id:string; top:number; bottom:number; formula:string; ticks:ClassTick[]; scale?:'log'|'linear'; line?:number}
export interface ClassAxis {regions:ClassRegion[]; y:(row:BoundRow)=>number}
// inset: the free space for half a mark at both ends of a band. line and scale: the height of a band without and with a scale.
// label: the height of a label. head: on a narrow plot each formula stands at the top of its band, over the full width, and the
// values under it have no letter. It is the height of this part in a band without and with a scale.
export interface ClassSizes {top:number; bottom:number; inset:number; gap:number; line:number; scale:number; label:number; head?:{line:number; scale:number}}

// The signs have less space around them than in a formula, so that the labels are narrow.
const space='\\mkern{2mu}',tight=(sign:string)=>`${space}{${sign}}${space}`,MINUS=tight('-'),TIMES=tight('\\cdot');
const valueTex=(symbol:string,value:string,letters:boolean)=>letters?`${symbol}${tight('=')}${value}`:value;
const DIGITS='88888',POWER=/^(?:(\d+)\\cdot )?10\^\{(-?\d+)\}$/;
// A saving of 10^-4 shows as the power 0.9999, a smaller power of ten as 1-10^{-7}.
function mainLabel(list:BoundList,value:number,tex:string,letters:boolean):Pick<ClassTick,'template'|'digits'> {
 const power=POWER.exec(tex),{symbol,saving}=list.main,label=(text:string)=>valueTex(symbol,text,letters);
 if(!saving)return {template:label(DIGITS),digits:tex};
 if(power&&Number(power[2])<-4){
  const times=power[1]===undefined||power[1]==='1'?undefined:power[1];
  return {template:label(`1${MINUS}${times?DIGITS+TIMES:''}10^{${power[2]}}`),digits:times};
 }
 return {template:label(DIGITS),digits:String(Number((1-value).toFixed(12)))};
}
// The values of the rows themselves, the two ends first, and round values for the case that the rows have less than three.
function parameterValues(values:number[],open:boolean):{own:number[];round:number[]} {
 const max=Math.max(...values),own=[...new Set(values)].filter(v=>Math.abs(Number(v.toFixed(4))-v)<1e-12).sort((a,b)=>a-b);
 if(max===0)return {own,round:[]};
 const unit=10**Math.floor(Math.log10(max));
 return {own:[...own.slice(-1),...own.slice(0,-1)],round:[...(open?[0]:[]),...[1,2,5,.5,3,4,6,7,8,9].map(n=>Number((n*unit).toPrecision(1)))].filter(v=>v<=max)};
}
export function classAxis(list:BoundList,rows:BoundRow[],sizes:ClassSizes):ClassAxis {
 const places=rows.map(row=>place(list,row)),used=[...new Set(places.map(p=>p.index))].sort((a,b)=>a-b);
 const wanted=used.map(index=>index&&!list.classes[index-1].symbol?sizes.line:sizes.scale);
 const free=sizes.bottom-sizes.top-sizes.gap*(used.length-1);
 // The band of the main number takes the height that is left. When it has less than two values, all bands grow.
 const all=wanted.reduce((sum,h)=>sum+h,0),fills=new Set(places.filter(p=>p.index===0).map(p=>scoreNumber(p.value))).size>1;
 const heights=wanted.map((h,i)=>!fills?h*free/all:used[i]===0?free-all+h:h);
 const letters=!sizes.head,at=new Map<number,(value:string)=>number>(),regions:ClassRegion[]=[];
 let top=sizes.top;
 used.forEach((index,i)=>{
  const bottom=top+heights[i],middle=(top+(sizes.head?.line??0)+bottom)/2,item=index?list.classes[index-1]:undefined,mine=places.filter(p=>p.index===index);
  const values=mine.map(p=>scoreNumber(p.value)),open=mine.some(p=>p.open),letter=`\\textcolor{${ACCENT}}{${(item??list.main).symbol??''}}`;
  const formula=item?item.tex(letter,open):list.main.tex(letter),region={id:item?.id??list.main.id,top,bottom,formula};
  top=bottom+sizes.gap;
  if(item&&!item.symbol){at.set(index,()=>middle);regions.push({...region,ticks:[],line:middle});return}
  const a=region.top+(sizes.head?.scale??0)+sizes.inset,b=bottom-sizes.inset;
  let scaleName:'log'|'linear'='linear',ticks:ClassTick[],more:ClassTick[]=[],y:(v:number)=>number;
  if(!item){
   // The band ends at the value where the main number cannot improve any more, also when a round tick is after it.
   const scale=chartScale(values),t=(v:number)=>scale.log?Math.log10(v):v,end=t(scoreNumber(list.main.stuck));
   const lo=list.main.higher?scale.lo:Math.max(scale.lo,end),hi=list.main.higher?Math.min(scale.hi,end):scale.hi;
   if(scale.log)scaleName='log';
   y=v=>{const f=(t(v)-lo)/(hi-lo);return list.main.higher?a+f*(b-a):b-f*(b-a)};
   // A wide range has the value at its end when the range reaches it, the powers of ten down to 10^-4, and then each third one.
   const limit=scoreNumber(list.main.stuck),ends=scale.log&&(list.main.higher?hi:lo)===end?[{value:limit,tex:String(limit)}]:[];
   const round=scale.log?Array.from({length:Math.floor(hi)-Math.ceil(lo)+1},(_,n)=>Math.floor(hi)-n).filter(e=>e>=-4||e%3===-1).map(e=>({value:10**e,tex:`10^{${e}}`})):[...scale.ticks].reverse();
   ticks=[...ends,...round].filter(tick=>t(tick.value)>=lo-1e-9&&t(tick.value)<=hi+1e-9).map(tick=>({y:y(tick.value),value:tick.value,...mainLabel(list,tick.value,tick.tex,letters)}));
  }else{
   // One value alone stands in the middle of its band.
   const max=Math.max(...values),alone=values.every(v=>v===max);
   y=v=>max===0?(a+b)/2:b-v/max*(b-a)*(alone?.5:1);
   const tick=(v:number)=>({y:y(v),value:v,template:valueTex(item.symbol!,DIGITS,letters),digits:String(v)}),{own,round}=parameterValues(values,open);
   ticks=own.map(tick);more=round.map(tick);
  }
  at.set(index,v=>y(scoreNumber(v)));
  // The first ones are the most useful ones. A label that would touch one of them is left out.
  const kept:ClassTick[]=[];
  const keep=(tick:ClassTick)=>{if(kept.every(k=>Math.abs(k.y-tick.y)>=sizes.label))kept.push(tick)};
  ticks.forEach(keep);more.forEach(tick=>{if(kept.length<3)keep(tick)});
  regions.push({...region,scale:scaleName,ticks:kept.sort((x,z)=>x.y-z.y)});
 });
 return {regions,y:row=>{const p=place(list,row);return at.get(p.index)!(p.value)}};
}
// KaTeX takes no CSS variable, so the page replaces this colour with the accent colour of its theme.
export const ACCENT='#2459ba';
// The TeX that the build renders: every formula and every tick label that a period or a filter can show.
export function classTemplates(list:BoundList,rows:BoundRow[]):string[] {
 const {main}=list,letter=(symbol='')=>`\\textcolor{${ACCENT}}{${symbol}}`,formulas=[main.tex(letter(main.symbol))],labels=[[main.symbol,DIGITS]];
 for(const item of list.classes){for(const open of [false,true])formulas.push(item.tex(letter(item.symbol),open));if(item.symbol)labels.push([item.symbol,DIGITS])}
 if(main.saving){
  const sizes=rows.map(row=>place(list,row)).filter(p=>p.index===0).map(p=>scoreNumber(p.value)).filter(v=>v>0).map(v=>Math.floor(Math.log10(v)));
  if(sizes.length)for(let e=Math.min(...sizes)-2;e<=Math.min(-1,Math.max(...sizes)+1);e++)for(const mark of ['',DIGITS+TIMES])labels.push([main.symbol,`1${MINUS}${mark}10^{${e}}`]);
 }
 return [...new Set([...formulas,...labels.flatMap(([symbol,value])=>[valueTex(symbol,value,true),valueTex(symbol,value,false)])])];
}
