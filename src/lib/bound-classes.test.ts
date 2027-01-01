import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {boundLists,boundOrder,listFits,place,type BoundList,type BoundRow} from './bound-classes.ts';
import {classAxis,classTemplates,type ClassSizes} from './class-axis.ts';
import {ranked} from './ranking.ts';
import {overheadKey,SHAPES,TAPE_BOUNDS} from './overhead.ts';

type Row=BoundRow&{id:string;date:string;repoId:number};
const board=(slug:string):Row[]=>JSON.parse(readFileSync(new URL(`../../data/${slug}.json`,import.meta.url),'utf8')).records.map((r:any)=>(
 {id:r.id,date:r.submitted_at??'',repoId:0,score:r.score,scoreRelation:r.score_relation,rateConstant:r.rate_constant,kExponent:r.k_exponent,kRelation:r.k_relation,overhead:r.overhead}));
// The sign of two rows in the order that ranks the boards now.
const today=(a:Row,b:Row,direction:string)=>{const [first,second]=ranked([a,b],direction);return second.tie?0:first.record===a?1:-1};
function sameOrder(list:BoundList,rows:Row[],direction:string){
 let pairs=0;
 for(const a of rows)for(const b of rows)if(a!==b){assert.equal(Math.sign(boundOrder(list,a,b)),today(a,b,direction),`${a.id} and ${b.id}`);pairs++}
 return pairs;
}
const made=(score:string,fields:Partial<BoundRow>={}):Row=>({id:JSON.stringify([score,fields]),date:'2026-12-31',repoId:0,score,scoreRelation:'strict-upper-bound',...fields});
// Bounds that no row has yet: equal and near parameters, the same k attained and not, and savings at both sides of 1/2.
const extra=[made('1/2'),made('1/2',{scoreRelation:'attained'}),made('1/3'),made('1/3',{scoreRelation:'attained'}),made('2/3'),made('0',{scoreRelation:'attained'}),
 ...['1/10000','1/100000','168/25','100','2001/1000'].map(rateConstant=>made('1/2',{rateConstant})),
 ...['0','1/1000000','1/2','1','5/2','40'].flatMap(kExponent=>(['attained','endpoint'] as const).map(kRelation=>made('1/2',{kExponent,kRelation})))];

test('the list of the exact DFT board orders every pair of rows as the ranking does',()=>{
 const rows=board('exact-dft');
 assert.ok(rows.length>=10);
 assert.ok(sameOrder(boundLists['exact-dft'],[...rows,...extra],'higher-is-better')>2000);
 const sorted=(order:(a:Row,b:Row)=>number)=>[...rows].sort((a,b)=>order(b,a)||a.id.localeCompare(b.id)).map(r=>r.id);
 assert.deepEqual(sorted((a,b)=>boundOrder(boundLists['exact-dft'],a,b)),sorted((a,b)=>today(a,b,'higher-is-better')));
});
// The hourly refresh can bring a claim above 1/2 (data/validate.py only warns), and it must not stop on it.
test('a row without a place gives the plot the plain axis',()=>{
 const list=boundLists['exact-dft'],unknown=made('1/2',{scoreRelation:'attained',overhead:'n log^1/2'});
 assert.throws(()=>place(list,unknown),/0 classes/);
 for(const row of [unknown,made('51/100'),made('51/100',{scoreRelation:'attained'})])assert.equal(listFits(list,[made('1/3'),row]),false,row.id);
 assert.equal(listFits(list,extra.filter(r=>r.score!=='2/3')),true);
});
// Not in use yet: the same form of list holds the two boards that can move next, with the order that they have now.
test('the lists of integer and matrix multiplication have the same form',()=>{
 const multiplication:BoundList={main:{id:'power',symbol:'p',tex:()=>'',higher:true,stuck:'1/2',saving:true},classes:[
  {id:'epsilon',tex:()=>'',read:r=>r.overhead===undefined&&r.scoreRelation==='strict-upper-bound'?{value:'0',open:true}:undefined},
  {id:'plain',tex:()=>'',read:r=>r.overhead===undefined&&r.scoreRelation!=='strict-upper-bound'?{value:'0',open:false}:undefined},
  ...[...TAPE_BOUNDS].reverse().map(text=>({id:text,tex:()=>'',read:(r:BoundRow)=>r.overhead===text?{value:'0',open:false}:undefined}))]};
 // A sample of the 944 rows, and every row with more than a score.
 const rows=board('integer-multiplication');
 sameOrder(multiplication,rows.filter((r,i)=>i%15===0||r.score==='1/2'||r.overhead!==undefined),'higher-is-better');
 const matrix:BoundList={main:{id:'power',symbol:'p',tex:()=>'',higher:false,stuck:'9/4'},classes:[
  {id:'epsilon',tex:()=>'',read:r=>r.overhead===undefined?{value:'0',open:true}:undefined},
  ...[...SHAPES.keys(),-1].sort((a,b)=>b-a).map(i=>({id:String(i),tex:()=>'',read:(r:BoundRow)=>{
   if(r.overhead===undefined)return;
   const key=overheadKey(r.overhead);
   return key.rank!==i+1?undefined:key.number==='0+'?{value:'0',open:key.rank>0}:{value:String(Math.round(10*Number(key.number)))+'/10',open:false};
  }}))]};
 const texts=['n^9/4','n^9/4 log^1.5','n^9/4 log^0+','n^9/4 log^0.1','n^9/4 loglog^3','n^9/4 loglog^0+','n^9/4 2^(0+ log*)','n^9/4 2^(2.5 log^1/2)','n^9/4 2^(2.6 log^1/2)','n^9/4 2^(1 log/log*)'];
 sameOrder(matrix,[...board('matrix-multiplication'),made('5/2'),...texts.map(overhead=>made('9/4',{overhead,scoreRelation:'attained'}))],'lower-is-better');
});

// The sizes of the plot on a desktop page and on a phone (controller.ts).
const desktop:ClassSizes={top:10,bottom:700,inset:15.5,gap:8,line:42,scale:138,label:20};
const phone:ClassSizes={top:10,bottom:799,inset:14.5,gap:6,line:57,scale:173,label:18,head:{line:25,scale:43}};
// The TeX without the commands that make the spaces narrow.
const wide=(tex:string)=>tex.replace(/\\mkern\{2mu\}\{(.*?)\}\\mkern\{2mu\}/g,'$1');
const label=(tick:{template:string;digits?:string})=>wide(tick.template).replaceAll('88888',tick.digits??'');
test('the plot puts a better bound lower, in bands that do not touch, and the build renders every label',()=>{
 const list=boundLists['exact-dft'],rows=board('exact-dft').filter(r=>r.score!=='0'&&listFits(list,[r]));
 const inOrder=[...rows].sort((a,b)=>boundOrder(list,a,b));
 // Every period and filter shows some part of the rows.
 const templates=new Set(classTemplates(list,rows));
 for(const sizes of [desktop,phone])for(const part of inOrder.flatMap((_,i)=>[inOrder.slice(i),inOrder.slice(0,i+1),inOrder.slice(i,i+3),inOrder.slice(i,i+1)])){
  const axis=classAxis(list,part,sizes),{regions}=axis;
  assert.ok(Math.abs(regions[0].top-sizes.top)<1e-6&&Math.abs(regions.at(-1)!.bottom-sizes.bottom)<1e-6);
  regions.forEach((r,i)=>{if(i)assert.ok(r.top>=regions[i-1].bottom+sizes.gap-1e-6);assert.ok(r.bottom-r.top>=sizes.line-1e-6)});
  part.forEach((row,i)=>{if(i)assert.ok(axis.y(row)>=axis.y(part[i-1])-1e-6,`${part[i-1].id} above ${row.id}`)});
  for(const row of part)assert.ok(regions.some(r=>axis.y(row)>=r.top+(sizes.head?r.line===undefined?sizes.head.scale:sizes.head.line:0)+sizes.inset-1e-6&&axis.y(row)<=r.bottom-sizes.inset+1e-6));
  for(const r of regions){
   assert.ok(templates.has(r.formula),r.formula);
   assert.equal(r.ticks.length===0,r.line!==undefined);assert.equal(r.scale===undefined,r.line!==undefined);
   assert.equal(new Set(r.ticks.map(label)).size,r.ticks.length);
   // On a phone the formula stands at the top of the band, above the values.
   const formulaEnd=r.top+(sizes.head?.scale??0);
   r.ticks.forEach((tick,i)=>{
    assert.ok(templates.has(tick.template),tick.template);
    assert.ok(tick.y-sizes.label/2>=(i?r.ticks[i-1].y+sizes.label/2:formulaEnd)-1e-6&&tick.y<=r.bottom,`${label(tick)} touches its neighbor`);
    // The label is true at its height: a row above its line is not better than it, and a row below is not worse.
    for(const row of part){
     const p=place(list,row);
     if((p.index?list.classes[p.index-1].id:'power')!==r.id)continue;
     const worse:number=(p.index?1:-1)*(Number(p.value.split('/')[0])/Number(p.value.split('/')[1]??1)-tick.value);
     if(Math.abs(worse)>1e-9*tick.value)assert.equal(axis.y(row)<tick.y,worse>0,`${row.id} at ${label(tick)}`);
    }
   });
  }
 }
});
test('each band has its formula and values that a reader can use',()=>{
 const list=boundLists['exact-dft'],bands=(rows:BoundRow[],sizes=desktop)=>classAxis(list,rows,sizes).regions.map(r=>[wide(r.formula).replace(/\\textcolor\{#\w+\}\{(\w)\}/,'<$1>'),...r.ticks.map(label)]);
 const root='n\\sqrt{\\log n}';
 const k=(kExponent:string,kRelation:'attained'|'endpoint')=>made('1/2',{kExponent,kRelation}),C=(rateConstant:string)=>made('1/2',{rateConstant});
 // The values of the rows. A bound that holds at k itself has no epsilon.
 assert.deepEqual(bands([k('5/2','endpoint'),k('1','endpoint'),k('1/2','endpoint'),k('0','endpoint')]),[[`${root}\\,(\\log\\log n)^{<k>+\\varepsilon}`,'k=2.5','k=1','k=0.5','k=0']]);
 assert.equal(bands([k('5/2','attained')])[0][0],`${root}\\,(\\log\\log n)^{<k>}`);
 // Round values when the rows have less than three. C=0 is the bound n sqrt(log n) itself, which is a better class.
 assert.deepEqual(bands([C('11038/5000'),C('1/10000')]),[[`${root}\\,e^{<C>\\sqrt{\\log\\log n}}`,'C=2.2076','C=1','C=0.0001']]);
 // A value with more than four decimals gets no label, because a rounded label is not true.
 assert.ok(!bands([k('1/3','attained')])[0].some(text=>text.startsWith('k=0.33')));
 // The main number has the limit of its band when the results come near to it, and no factor 1 before a power of ten.
 assert.deepEqual(bands([made('1/10000000000000'),made('1/300'),made('499999999999/1000000000000'),made('1/2'),made('1/2',{scoreRelation:'attained'})]),
  [['n(\\log n)^{<p>}','p=1-10^{-13}','p=1-10^{-10}','p=1-10^{-7}','p=0.9999','p=0.999','p=0.99','p=0.9','p=0.5'],['n(\\log n)^{1/2+\\varepsilon}'],[root]]);
 assert.ok(bands([made('1/10000000000000')])[0].includes('p=1-10^{-13}'));
 // One value of the main number does not take the height from the other bands.
 const [main,other]=classAxis(list,[made('499/1000'),k('2','endpoint'),k('0','endpoint')],desktop).regions;
 assert.ok(Math.abs((main.bottom-main.top)-(other.bottom-other.top))<1e-6);
 // A narrow plot has the values without the letter. The name of a scale is that of its values: with few results the top band is linear.
 const rows=[made('1/10000000000000'),made('1/300'),C('2'),C('1'),made('1/2',{scoreRelation:'attained'})],narrow=classAxis(list,rows,phone).regions;
 assert.deepEqual(narrow.map(r=>r.scale),['log','linear',undefined]);
 assert.deepEqual(narrow[0].ticks.slice(0,1).concat(narrow[1].ticks[0]).map(label),['1-10^{-13}','2']);
 assert.equal(classAxis(list,[made('1/300'),made('1/310')],phone).regions[0].scale,'linear');
});
