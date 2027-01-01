// One ordered list of running times for a race (Nil, 2026-12-31). A race has a main number, for example the power p of log n.
// When the main number cannot improve any more (`stuck`), the race goes on in the factor behind it. The list names each class of
// such factors that a row has, the worst first. Each class has at most one parameter. So every row has one place. A plot leaves
// out a row that has none (hasPlace), so that the hourly refresh goes on. The build log and chat-knowledge.json (plotLeavesOut) name such
// a row: find its place, then add the class here.
// The classes do not stand above each other in general: n^1.81 log n is worse than n^1.81 and better than n^1.82. That is why all
// classes after the first one belong to the one value `stuck` of the main number.
// A row with a better main number than `stuck` comes after all classes: a later bound can get below n^{9/4}.
// The plots of the exact DFT, integer multiplication and matrix multiplication pages read the lists (plotList). ranking.ts still ranks
// the rows, and bound-classes.test.ts shows that the order is the same.
import {overheadBound,overheadKey,SHAPES,shapeBound,TAPE_BOUNDS,TAPE_EXACT} from './overhead.ts';
import {compare,rankKey,type ThirdFields} from './ranking.ts';

// The place in the plot of a finer bound than the key (own-bounds.ts): a k of the loglog band, or the C of the band 2^(C log* n).
export type PlotAs={kExponent:string;kRelation:'endpoint'|'attained'}|{logStar:string};
// form: the class of `before` that has the row, for a classic bound without a score on the scale of its race.
export type BoundRow={score:string;scoreRelation?:string;form?:string;plotAs?:PlotAs}&ThirdFields;
// The fields that the classes read: those of the plot place when the row has one.
type View=BoundRow&{logStar?:string};
const view=(row:BoundRow):View=>!row.plotAs?row:'logStar' in row.plotAs?{...row,rateConstant:undefined,kExponent:undefined,kRelation:undefined,logStar:row.plotAs.logStar}:{...row,rateConstant:undefined,...row.plotAs};
// The parameter of a row in its class, exact. open: the bound holds for every larger value, but not for this one.
export interface Parameter {value:string; open:boolean}
export interface BoundClass {
 id:string;
 // The letter of the parameter. A smaller parameter is a better bound, but with `higher` a larger one is. Without a letter, the
 // class is one bound.
 symbol?:string;
 higher?:true;
 // While all rows of the class have one value, the band is one line, and its formula has the value in the place of the letter.
 named?:true;
 // The bound with the parameter as `letter`. open: the bound holds for every larger value, so its text has an epsilon.
 tex(letter:string,open:boolean):string;
 // The parameter of a row, or undefined when the row belongs to another class. With a main number, the row has the value `stuck`.
 read(row:View):Parameter|undefined;
}
export interface AxisWords {measure:string;axis:string;worse:string;better:string}
// A value with a small denominator as a fraction: 2/3.
export function fraction(value:number):string|undefined {
 for(let d=1;d<=12;d++){const n=Math.round(value*d);if(n&&Math.abs(value*d-n)<1e-9)return d===1?String(n):`${n}/${d}`}
}
export const RUNNING_TIME:AxisWords={measure:'Running time',axis:'Running time',worse:'slower',better:'faster'};
export interface BoundList {
 // What the axis shows, in the heading and beside the axis, and the words at its two ends. The default is RUNNING_TIME.
 words?:AxisWords;
 // The classic bound of an Other bounds race, for its dashed line.
 classic?:BoundRow;
 // Classes that are worse than every value of the main number, the worst first.
 before?:readonly BoundClass[];
 // The class of the main number itself. The score of a row can be a saving: then a higher score is better. A list has no main number
 // when its classes do stand above each other: each score belongs to one class, and every bound of a class beats the classes before it.
 main?:{id:string;symbol:string;tex(letter:string):string;higher:boolean;stuck:string;
  // The main number of a score, when the score is not that number itself.
  saving?:boolean;
  // True for a row at `stuck` whose bound has the form of the main class: n^{9/4+epsilon} is n^{omega+epsilon} at omega = 9/4.
  holds?(row:BoundRow):boolean};
 classes:readonly BoundClass[];
}
// index 0 is the main class; index i is classes[i-1]; after the last one comes the main class again, for a main number better than `stuck`.
// The classes of `before` have the indexes below 0.
export interface Place {score:string; index:number; value:string; open:boolean}

const isOpen=(row:BoundRow)=>row.scoreRelation==='strict-upper-bound';
const single=(takes:(row:View)=>boolean)=>(row:View):Parameter|undefined=>takes(row)?{value:'0',open:false}:undefined;

export const classAt=({before=[],classes}:BoundList,index:number):BoundClass|undefined=>index<0?before[before.length+index]:classes[index-1];
export function place(list:BoundList,shown:BoundRow):Place {
 const row=view(shown);
 if(row.form!==undefined){
  const before=list.before??[],i=before.findIndex(item=>item.id===row.form);
  if(i<0)throw new Error(`No class ${row.form}`);
  return {score:row.score,index:i-before.length,value:'0',open:false};
 }
 if(list.main){
  const side=(list.main.higher?1:-1)*compare(row.score,list.main.stuck);
  if(side||list.main.holds?.(row))return {score:row.score,index:side<=0?0:list.classes.length+1,value:row.score,open:isOpen(row)};
 }
 const found=list.classes.flatMap((item,i)=>{const parameter=item.read(row);return parameter?[{score:row.score,index:i+1,...parameter}]:[]});
 if(found.length!==1)throw new Error(`${found.length} classes take the row ${JSON.stringify(row)}`);
 return found[0];
}
export const hasPlace=(list:BoundList,shown:BoundRow):boolean=>{const row=view(shown);return row.form!==undefined||!!list.main&&(compare(row.score,list.main.stuck)!==0||!!list.main.holds?.(row))||list.classes.filter(item=>item.read(row)).length===1;}
// Positive when a is the better bound, 0 when they are equal: the main number, then the class, then the parameter, and at an equal
// parameter the bound that holds at the value itself.
export function boundOrder(list:BoundList,a:BoundRow,b:BoundRow):number {
 const x=place(list,a),y=place(list,b),{main}=list,item=classAt(list,x.index);
 if(main&&x.index>=0&&y.index>=0){const sign=(main.higher?1:-1)*compare(x.score,y.score);if(sign)return sign}
 return x.index-y.index||(item?(item.higher?-1:1)*compare(y.value,x.value):0)||Number(y.open)-Number(x.open);
}

// The exact DFT board. Its score is the saving kappa = 1 - p, and no linear algorithm gets below n sqrt(log n).
const root='n\\sqrt{\\log n}';
const dft:BoundList={
 main:{id:'power',symbol:'p',tex:p=>`n(\\log n)^{${p}}`,higher:true,stuck:'1/2',saving:true},
 classes:[
  {id:'epsilon',tex:()=>'n(\\log n)^{1/2+\\varepsilon}',read:single(row=>isOpen(row)&&rankKey(row)===undefined&&row.logStar===undefined)},
  // C ranks rounded up to four decimals (rankKey).
  {id:'rate',symbol:'C',tex:C=>`${root}\\,e^{${C}\\sqrt{\\log\\log n}}`,
   read:row=>{const key=rankKey(row);return key?.kind==='C'?{value:key.value,open:false}:undefined}},
  {id:'loglog',symbol:'k',tex:(k,open)=>`${root}\\,(\\log\\log n)^{${open?k==='0'?'\\varepsilon':k+'+\\varepsilon':k}}`,
   read:row=>{const key=rankKey(row);return key?.kind==='k'?{value:key.value,open:key.relation==='endpoint'}:undefined}},
  // Below every (log log n)^epsilon (Lead, 2027-01-01): 2^(C log* n) = O((log log n)^epsilon) for every epsilon > 0.
  {id:'logstar',symbol:'C',tex:C=>`${root}\\,2^{${C}\\log^{*}n}`,read:row=>row.logStar===undefined?undefined:{value:row.logStar,open:false}},
  {id:'root',tex:()=>root,read:single(row=>!isOpen(row)&&rankKey(row)===undefined&&row.logStar===undefined)},
 ],
};
// A band has the bound without its O( ), as the powers do.
const inside=(bound:string)=>bound.slice(2,-1);
// The integer multiplication board. Its score is the saving kappa = 1 - p too. Behind n sqrt(log n) a row states one of two fixed bounds.
const integers:BoundList={
 main:{id:'power',symbol:'p',tex:p=>`n(\\log n)^{${p}}`,higher:true,stuck:'1/2',saving:true},
 classes:[
  {id:'epsilon',tex:()=>'n(\\log n)^{1/2+\\varepsilon}',read:single(row=>isOpen(row)&&row.overhead===undefined)},
  ...[...TAPE_BOUNDS].reverse().map(text=>({id:text,tex:()=>text===TAPE_EXACT?root:inside(overheadBound(text)),read:single(row=>row.overhead===text)})),
 ],
};
// The matrix multiplication board: the exponent omega, and behind n^{9/4} the factors of overhead.ts, each with one number C.
const matrices:BoundList={
 main:{id:'power',symbol:'\\omega',tex:omega=>`n^{${omega}+\\varepsilon}`,higher:false,stuck:'9/4',holds:row=>row.overhead===undefined},
 classes:[
  ...[...SHAPES.keys()].reverse().map((i):BoundClass=>({id:SHAPES[i].name,symbol:'C',tex:(C,open)=>inside(shapeBound(i+1,open?C==='0'?'\\varepsilon':`(${C}+\\varepsilon)`:C)),
   read:row=>{
    if(row.overhead===undefined)return;
    const {rank,number}=overheadKey(row.overhead);
    return rank!==i+1?undefined:number==='0+'?{value:'0',open:true}:{value:`${Math.round(10*Number(number))}/10`,open:false};
   }})),
  {id:'none',tex:()=>'n^{9/4}',read:single(row=>row.overhead!==undefined&&overheadKey(row.overhead).rank===0)},
 ],
};
// Polynomial multiplication over F2 (an Other bounds race). Its value is the saving kappa = 1 - p too. The classic bound has a factor
// behind p = 1, so it is worse than every saving.
const binary:BoundList={
 classic:{score:'0',form:'log-star'},
 before:[{id:'log-star',tex:()=>'n\\log n\\,4^{\\log^{*}n}',read:()=>undefined}],
 main:{id:'power',symbol:'p',tex:p=>`n(\\log n)^{${p}}`,higher:true,stuck:'1/2',saving:true},
 classes:[
  {id:'epsilon',tex:()=>'n(\\log n)^{1/2+\\varepsilon}',read:single(isOpen)},
  {id:'root',tex:()=>root,read:single(row=>!isOpen(row))},
 ],
};
// Sparse squares (an Other bounds race). The score is the growth key of the race: 1 + e for a bound O(n^e), and alpha < 1 for
// exp(O((log n)^alpha)), which is better than every power of n. Constant factors do not count.
const less=(a:string,b:string)=>compare(a,b)<0;
const minusOne=(score:string)=>{const [n,d='1']=score.split('/');return `${BigInt(n)-BigInt(d)}/${d}`};
const squares:BoundList={
 words:{measure:'Terms in the square',axis:'Terms',worse:'more',better:'fewer'},
 // log 6 / log 9, rounded up to ten decimals.
 classic:{score:'18154648768/10000000000'},
 classes:[
  {id:'power',symbol:'e',named:true,tex:e=>`O(n^{${e}})`,read:row=>less('1',row.score)?{value:minusOne(row.score),open:false}:undefined},
  {id:'exponential',symbol:'\\alpha',named:true,tex:alpha=>`\\exp(O((\\log n)^{${alpha}}))`,read:row=>less(row.score,'1')&&!less(row.score,'0')?{value:row.score,open:false}:undefined},
 ],
};
// Integer factoring, deterministic. Its score has one range for each class (data/integer-factoring.json): -c, 0, alpha, 101 - theta.
// Two rows with one theta tie, also when one states a smaller factor: they count time on different machines.
const factoring:BoundList={
 classes:[
  {id:'power',symbol:'c',named:true,tex:c=>`N^{${c}+o(1)}`,read:row=>less(row.score,'0')?{value:row.score.slice(1),open:false}:undefined},
  {id:'subpower',tex:()=>'N^{o(1)}',read:single(row=>compare(row.score,'0')===0)},
  {id:'rate',symbol:'\\alpha',named:true,higher:true,tex:alpha=>`N^{1/(\\log\\log N)^{${alpha}-o(1)}}`,read:row=>less('0',row.score)&&!less('100',row.score)?{value:row.score,open:false}:undefined},
  {id:'theta',symbol:'\\theta',named:true,tex:theta=>`2^{(\\log N)^{${theta}+o(1)}}`,
   read:row=>{const [n,d='1']=row.score.split('/');return less('100',row.score)?{value:`${101n*BigInt(d)-BigInt(n)}/${d}`,open:false}:undefined}},
 ],
};
// The boards have their slug as the key, and so have the Other bounds races.
export const boundLists:Readonly<Record<string,BoundList>>={'exact-dft':dft,'integer-multiplication':integers,'matrix-multiplication':matrices,
 'binary-polynomial-multiplication':binary,'sparse-squares':squares,'integer-factoring':factoring};
// The list for the plot of a board with these dated rows. Bands need rows of two classes (Lead, 2027-01-01). The main number and the
// epsilon class count as one: both are a power alone. So the matrix multiplication plot has one plain axis for the
// exponent until the first row with a factor behind n^{9/4} comes, and then it changes to bands by itself.
export function plotList(slug:string,rows:readonly BoundRow[]):BoundList|undefined {
 const list=boundLists[slug];
 if(!list)return;
 const all=[...rows,...(list.classic&&rows.length?[list.classic]:[])];
 const kinds=new Set(all.filter(row=>hasPlace(list,row)).map(row=>classAt(list,place(list,row).index)?.id??'epsilon'));
 // Without a main number there is no plain axis.
 return kinds.size>1||!list.main&&kinds.size?list:undefined;
}
// The ids of the dated rows that the plot of a board leaves out.
export const rowsWithoutPlace=(slug:string,rows:readonly (BoundRow&{id:string})[]):string[]=>{const list=plotList(slug,rows);return list?rows.filter(row=>!hasPlace(list,row)).map(row=>row.id):[]};
