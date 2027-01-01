// One ordered list of running times for a race (Nil, 2026-12-31). A race has a main number, for example the power p of log n.
// When the main number cannot improve any more (`stuck`), the race goes on in the factor behind it. The list names each class of
// such factors that a row has, the worst first. Each class has at most one parameter. So every row has one place. A plot with a row
// that has none (listFits) gets the plain axis, so that the hourly refresh goes on: first find its place, then add the class here.
// The classes do not stand above each other in general: n^1.81 log n is worse than n^1.81 and better than n^1.82. That is why all
// classes after the first one belong to the one value `stuck` of the main number.
// Now only the plot of the exact DFT page reads the list. ranking.ts still ranks the rows, and bound-classes.test.ts shows that the
// order is the same. The same test holds the lists of integer and matrix multiplication, which can move here next.
import {compare,rankKey,type ThirdFields} from './ranking.ts';

export type BoundRow={score:string;scoreRelation?:string}&ThirdFields;
// The parameter of a row in its class, exact. open: the bound holds for every larger value, but not for this one.
export interface Parameter {value:string; open:boolean}
export interface BoundClass {
 id:string;
 // The letter of the parameter. A smaller parameter is a better bound. Without one, the class is one bound.
 symbol?:string;
 // The bound with the parameter as `letter`. open: the bound holds for every larger value, so its text has an epsilon.
 tex(letter:string,open:boolean):string;
 // The parameter of a row whose main number is `stuck`, or undefined when the row belongs to another class.
 read(row:BoundRow):Parameter|undefined;
}
export interface BoundList {
 // The class of the main number itself. The score of a row can be a saving: then a higher score is better.
 main:{id:string;symbol:string;tex(letter:string):string;higher:boolean;stuck:string;
  // The main number of a score, when the score is not that number itself.
  saving?:boolean};
 classes:readonly BoundClass[];
}
// index 0 is the main class; index i is classes[i-1].
export interface Place {score:string; index:number; value:string; open:boolean}

const isOpen=(row:BoundRow)=>row.scoreRelation==='strict-upper-bound';
const single=(takes:(row:BoundRow)=>boolean)=>(row:BoundRow):Parameter|undefined=>takes(row)?{value:'0',open:false}:undefined;

export function place(list:BoundList,row:BoundRow):Place {
 if(compare(row.score,list.main.stuck)!==0)return {score:row.score,index:0,value:row.score,open:isOpen(row)};
 const found=list.classes.flatMap((item,i)=>{const parameter=item.read(row);return parameter?[{score:row.score,index:i+1,...parameter}]:[]});
 if(found.length!==1)throw new Error(`${found.length} classes take the row ${JSON.stringify(row)}`);
 return found[0];
}
// True when each row has a place. A claim better than `stuck` has none: it contradicts the limit, and a band for it would stand above
// bounds that are worse.
export const listFits=(list:BoundList,rows:readonly BoundRow[]):boolean=>rows.every(row=>{
 const side=compare(row.score,list.main.stuck)*(list.main.higher?1:-1);
 return side<0||side===0&&list.classes.filter(item=>item.read(row)).length===1;
});
// Positive when a is the better bound, 0 when they are equal: the main number, then the class, then the parameter, and at an equal
// parameter the bound that holds at the value itself.
export function boundOrder(list:BoundList,a:BoundRow,b:BoundRow):number {
 const x=place(list,a),y=place(list,b);
 return (list.main.higher?1:-1)*compare(x.score,y.score)||x.index-y.index||(x.index?compare(y.value,x.value):0)||Number(y.open)-Number(x.open);
}

// The exact DFT board. Its score is the saving kappa = 1 - p, and no linear algorithm gets below n sqrt(log n).
const root='n\\sqrt{\\log n}';
const dft:BoundList={
 main:{id:'power',symbol:'p',tex:p=>`n(\\log n)^{${p}}`,higher:true,stuck:'1/2',saving:true},
 classes:[
  {id:'epsilon',tex:()=>'n(\\log n)^{1/2+\\varepsilon}',read:single(row=>isOpen(row)&&rankKey(row)===undefined)},
  // C ranks rounded up to four decimals (rankKey).
  {id:'rate',symbol:'C',tex:C=>`${root}\\,e^{${C}\\sqrt{\\log\\log n}}`,
   read:row=>{const key=rankKey(row);return key?.kind==='C'?{value:key.value,open:false}:undefined}},
  {id:'loglog',symbol:'k',tex:(k,open)=>`${root}\\,(\\log\\log n)^{${k}${open?'+\\varepsilon':''}}`,
   read:row=>{const key=rankKey(row);return key?.kind==='k'?{value:key.value,open:key.relation==='endpoint'}:undefined}},
  {id:'root',tex:()=>root,read:single(row=>!isOpen(row)&&rankKey(row)===undefined)},
 ],
};
export const boundLists:Readonly<Record<string,BoundList>>={'exact-dft':dft};
