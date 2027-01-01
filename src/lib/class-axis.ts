// The vertical axis of a plot with classes (bound-classes.ts): one band for each class that has a row, the best class at the
// bottom, and lower is better everywhere. Heights in two bands are not comparable, so a gap separates them. Each band has the
// formula of its class, and the values of the letter in that formula as its scale.
import {chartScale} from './chart.ts';
import {classAt,fraction,place,type BoundClass,type BoundList,type BoundRow,type Place} from './bound-classes.ts';
import {scoreNumber} from './ranking.ts';

// digits replace the 88888 of the template, whose KaTeX the build makes, and power replaces its 77777. value: the main number of a score or the parameter.
export interface ClassTick {y:number; template:string; digits?:string; power?:string; value:number}
// A band has a scale with ticks, or it is one bound, whose height is `line`.
export interface ClassRegion {id:string; top:number; bottom:number; formula:string; ticks:ClassTick[]; scale?:'log'|'linear'; line?:number}
export interface ClassAxis {regions:ClassRegion[]; y:(row:BoundRow)=>number}
// inset: the free space for half a mark at both ends of a band. line and scale: the height of a band without and with a scale.
// label: the height of a label. head: on a narrow plot each formula stands at the top of its band, over the full width, and the
// values under it have no letter. It is the height of this part in a band without and with a scale.
export interface ClassSizes {top:number; bottom:number; inset:number; gap:number; line:number; scale:number; label:number; head?:{line:number; scale:number}}
// The plot on a desktop page and on a phone (ProgressChart.astro has the same limit of 600 px). bottom is that of a plot with days
// under it; a year or the time of the day under the day takes more.
export const classSizes=(mobile:boolean,height:number,below=mobile?57:40):ClassSizes=>({top:10,bottom:height-below,...(mobile?
 {inset:14.5,gap:6,line:57,scale:173,label:18,head:{line:25,scale:43}}:{inset:15.5,gap:8,line:42,scale:138,label:20})});

// The signs have less space around them than in a formula, so that the labels are narrow.
const space='\\mkern{2mu}',tight=(sign:string)=>`${space}{${sign}}${space}`,MINUS=tight('-'),TIMES=tight('\\cdot');
const valueTex=(symbol:string,value:string,letters:boolean)=>letters?`${symbol}${tight('=')}${value}`:value;
const DIGITS='88888',EXPONENT='77777',POWER=/^(?:(\d+)\\cdot )?10\^\{(-?\d+)\}$/;
const tenTex=(times:boolean,below:boolean)=>`${times?DIGITS+TIMES:''}10^{${below?'-':''}${EXPONENT}}`;
// A saving of 10^-4 shows as the power 0.9999, a smaller power of ten as 1-10^{-7}.
function mainLabel(list:BoundList,value:number,tex:string,letters:boolean):Pick<ClassTick,'template'|'digits'|'power'> {
 const power=POWER.exec(tex),{symbol,saving}=list.main!,label=(text:string)=>valueTex(symbol,text,letters);
 if(!saving){
  // A power of ten has its own template, because its exponent needs KaTeX. So has a product with one: 9.8\cdot 10^{-41}.
  const [,times,exponent]=/^([\d.]+)\\cdot 10\^\{(-?\d+)\}$/.exec(tex)??/^(1)e\+?(-?\d+)$/.exec(value.toExponential())??[];
  if(Math.abs(Number(exponent??0))>4)return {template:label(tenTex(times!=='1',exponent.startsWith('-'))),power:exponent.replace('-',''),...(times==='1'?{}:{digits:times})};
  return {template:label(DIGITS),digits:value===scoreNumber(list.main!.stuck)?fraction(value)??String(Number(value.toFixed(6))):power?String(value):tex};
 }
 if(power&&Number(power[2])<-4){
  const times=power[1]===undefined||power[1]==='1'?undefined:power[1];
  return {template:label(`1${MINUS}${times?DIGITS+TIMES:''}10^{-${EXPONENT}}`),digits:times,power:power[2].slice(1)};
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
const short=(value:number)=>Math.abs(Number(value.toFixed(4))-value)<1e-12;
// The value in the formula of a band that is one line (Lead, 2027-01-01): '' for a class without a letter, else the one value of all
// its rows. A named class takes every value, with at most four decimals and rounded to the weaker side. Another class takes only a
// value that has at most four decimals. undefined: the band has a scale.
const lineValue=(item:BoundClass|undefined,mine:readonly Place[]):string|undefined=>{
 if(!item?.symbol)return item&&'';
 const [value,...more]=new Set(mine.map(p=>scoreNumber(p.value)));if(more.length)return;
 if(item.named)return fraction(value)??String((item.higher?Math.floor(value*1e4+1e-6):Math.ceil(value*1e4-1e-6))/1e4);
 return short(value)?String(value):undefined;
};
// Each band of a class has its own height, and the band of the main number has 8 px for each power of ten in its range, at least 300.
export function classHeight(list:BoundList,rows:BoundRow[],mobile:boolean):number {
 const {top,bottom,gap,line,scale,head}=classSizes(mobile,0),places=rows.map(row=>place(list,row)),used=[...new Set(places.map(p=>p.index))];
 const heights=used.map(index=>{
  const item=classAt(list,index),mine=places.filter(p=>p.index===index);if(item)return lineValue(item,mine)===undefined?scale:line;
  const values=mine.map(p=>scoreNumber(p.value)),range=new Set(values).size>1?chartScale(values):undefined;
  return range?(head?.scale??0)+Math.min(440,Math.max(head?262:298,range.log?8*(range.hi-range.lo):0)):scale;
 });
 return Math.max(330,Math.ceil(top-bottom+gap*(used.length-1)+heights.reduce((a,b)=>a+b,0)));
}
export function classAxis(list:BoundList,rows:BoundRow[],sizes:ClassSizes):ClassAxis {
 const places=rows.map(row=>place(list,row)),used=[...new Set(places.map(p=>p.index))].sort((a,b)=>a-b);
 const wanted=used.map(index=>lineValue(classAt(list,index),places.filter(p=>p.index===index))===undefined?sizes.scale:sizes.line);
 const free=sizes.bottom-sizes.top-sizes.gap*(used.length-1);
 // The band of the main number takes the height that is left. When it has less than two values, all bands grow.
 const all=wanted.reduce((sum,h)=>sum+h,0),fills=new Set(places.filter(p=>p.index===0).map(p=>scoreNumber(p.value))).size>1;
 const heights=wanted.map((h,i)=>!fills?h*free/all:used[i]===0?free-all+h:h);
 const letters=!sizes.head,at=new Map<number,(value:string)=>number>(),regions:ClassRegion[]=[];
 let top=sizes.top;
 used.forEach((index,i)=>{
  const bottom=top+heights[i],middle=(top+(sizes.head?.line??0)+bottom)/2,item=classAt(list,index),mine=places.filter(p=>p.index===index);
  const values=mine.map(p=>scoreNumber(p.value)),open=mine.some(p=>p.open),letter=`\\textcolor{${ACCENT}}{${(item??list.main!).symbol??''}}`,one=lineValue(item,mine);
  const formula=item?item.tex(one??letter,open):list.main!.tex(letter),region={id:item?.id??(index?'better':list.main!.id),top,bottom,formula};
  top=bottom+sizes.gap;
  if(one!==undefined){at.set(index,()=>middle);regions.push({...region,ticks:[],line:middle});return}
  const a=region.top+(sizes.head?.scale??0)+sizes.inset,b=bottom-sizes.inset;
  let scaleName:'log'|'linear'='linear',ticks:ClassTick[],more:ClassTick[]=[],y:(v:number)=>number;
  if(!item){
   // The band ends at the value where the main number cannot improve any more, also when a round tick is after it.
   const beyond=index>0,main=list.main!,scale=chartScale(values),t=(v:number)=>scale.log?Math.log10(v):v,end=t(scoreNumber(main.stuck));
   // For a main number better than `stuck`, that value is at the other end.
   const low=main.higher===beyond,lo=low?Math.max(scale.lo,end):scale.lo,hi=low?scale.hi:Math.min(scale.hi,end);
   if(scale.log)scaleName='log';
   y=v=>{const f=(t(v)-lo)/(hi-lo);return main.higher?a+f*(b-a):b-f*(b-a)};
   // A wide range has the value at its end when the range reaches it, the powers of ten down to 10^-4, and then at most five
   // that are three or more powers apart.
   const limit=scoreNumber(main.stuck),ends=scale.log&&(low?lo:hi)===end?[{value:limit,tex:String(limit)}]:[];
   const step=3*Math.max(1,Math.ceil((-4-lo)/15));
   const round=scale.log?Array.from({length:Math.floor(hi)-Math.ceil(lo)+1},(_,n)=>Math.floor(hi)-n).filter(e=>e>=-4||(-4-e)%step===0).map(e=>({value:10**e,tex:`10^{${e}}`})):[...scale.ticks].reverse();
   ticks=[...ends,...round].filter(tick=>t(tick.value)>=lo-1e-9&&t(tick.value)<=hi+1e-9).map(tick=>({y:y(tick.value),value:tick.value,...mainLabel(list,tick.value,tick.tex,letters)}));
  }else if(item.log&&Math.min(...values)>0&&new Set(values).size>1){
   const lo=Math.min(...values),hi=Math.max(...values),round:number[]=[];
   for(let e=Math.floor(Math.log10(lo));e<=Math.log10(hi);e++)round.push(...[1,2,5].map(n=>Number((n*10**e).toPrecision(1))).filter(v=>v>=lo&&v<=hi));
   scaleName='log';y=v=>b-Math.log(v/lo)/Math.log(hi/lo)*(b-a);
   // The two ends, then the powers of ten. A narrow range has the values of its rows.
   const shown=round.length>1?[round[0],round.at(-1)!,...round.filter(v=>Number.isInteger(Math.log10(v)))]:[...new Set([lo,hi,...values])].filter(short);
   // Less than two labels: round values between the two ends, 1.91 and 1.92.
   if(shown.length<2)shown.push(...chartScale([lo,hi]).ticks.map(tick=>tick.value).filter(v=>v>=lo&&v<=hi));
   ticks=shown.map(v=>({y:y(v),value:v,template:valueTex(item.symbol!,DIGITS,letters),digits:String(v)}));
  }else if(item.named){
   // The ends of the band are the best and the worst value of its rows. The best one gets its label first.
   const lo=Math.min(...values),hi=Math.max(...values),named=(v:number)=>({y:y(v),value:v,template:valueTex(item.symbol!,DIGITS,letters),digits:own.every(short)?String(v):fraction(v)??String(v)});
   const own=[...new Set(values)].filter(v=>short(v)||fraction(v)!==undefined),unit=10**Math.floor(Math.log10(hi));
   y=v=>{const f=(hi-v)/(hi-lo);return a+(item.higher?1-f:f)*(b-a)};
   own.sort((v,u)=>item.higher?u-v:v-u);ticks=own.map(named);
   // Round values for a band that has less than two labels.
   if(new Set(own).size<2)more=[1,2,3,4,5,6,7,8,9].map(n=>Number((n*unit).toPrecision(1))).filter(v=>v>=lo&&v<=hi).map(named);
  }else{
   // One value alone stands in the middle of its band.
   const max=Math.max(...values),alone=values.every(v=>v===max);
   y=v=>max===0?(a+b)/2:item.higher?a+v/max*(b-a)*(alone?.5:1):b-v/max*(b-a)*(alone?.5:1);
   const tick=(v:number)=>({y:y(v),value:v,template:valueTex(item.symbol!,DIGITS,letters),digits:String(v)}),{own,round}=parameterValues(values,open);
   ticks=own.map(tick);more=round.map(tick);
  }
  at.set(index,v=>y(scoreNumber(v)));
  // The first ones are the most useful ones. A label that would touch one of them is left out.
  const kept:ClassTick[]=[];
  const keep=(tick:ClassTick)=>{if(kept.every(k=>Math.abs(k.y-tick.y)>=sizes.label))kept.push(tick)};
  // Round values only while the band has less than two labels (Lead, 2027-01-01).
  ticks.forEach(keep);more.forEach(tick=>{if(kept.length<2)keep(tick)});
  regions.push({...region,scale:scaleName,ticks:kept.sort((x,z)=>x.y-z.y)});
 });
 return {regions,y:row=>{const p=place(list,row);return at.get(p.index)!(p.value)}};
}
// KaTeX takes no CSS variable, so the page replaces this colour with the accent colour of its theme.
export const ACCENT='#2459ba';
// The label of a tick, from the template or from its KaTeX.
export const tickText=(template:string,{digits='',power=''}:Pick<ClassTick,'digits'|'power'>)=>template.replaceAll(DIGITS,digits).replaceAll(EXPONENT,power);
// The TeX that the build renders: every formula and every tick label that a period or a filter can show.
export function classTemplates(list:BoundList,rows:BoundRow[]):string[] {
 const {main}=list,letter=(symbol='')=>`\\textcolor{${ACCENT}}{${symbol}}`,places=rows.map(row=>place(list,row)),formulas=main?[main.tex(letter(main.symbol))]:[],labels=main?[[main.symbol,DIGITS]]:[];
 for(const index of new Set(places.map(p=>p.index))){
  const item=classAt(list,index),mine=places.filter(p=>p.index===index);if(!item)continue;
  for(const open of new Set(mine.map(p=>p.open))){formulas.push(item.tex(letter(item.symbol),open));if(item.symbol)labels.push([item.symbol,DIGITS])}
  // A period or a filter can leave one value of the class: its band is then one line with that value.
  for(const p of mine){const one=lineValue(item,[p]);if(one)formulas.push(item.tex(one,p.open))}
 }
 if(main?.saving){
  for(const mark of ['',DIGITS+TIMES])labels.push([main.symbol,`1${MINUS}${mark}10^{-${EXPONENT}}`]);
 }else if(main)for(const times of [false,true])for(const below of [false,true])labels.push([main.symbol,tenTex(times,below)]);
 return [...new Set([...formulas,...labels.flatMap(([symbol,value])=>[valueTex(symbol,value,true),valueTex(symbol,value,false)])])];
}
