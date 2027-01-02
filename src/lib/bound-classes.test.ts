import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {boundLists,boundOrder,hasPlace,place,plotList,rowsWithoutPlace,type BoundList,type BoundRow} from './bound-classes.ts';
import {math} from './math.ts';
import {classAxis,classHeight,classSizes,classTemplates,tickText,type ClassTick} from './class-axis.ts';
import {ranked} from './ranking.ts';
import {ownBounds} from './own-bounds.ts';

type Row=BoundRow&{id:string;date:string;repoId:number};
const board=(slug:string):Row[]=>JSON.parse(readFileSync(new URL(`../../data/${slug}.json`,import.meta.url),'utf8')).records.map((r:any)=>(
 {id:r.id,date:r.submitted_at??'',repoId:0,score:r.score,scoreRelation:r.score_relation,rateConstant:r.rate_constant,lConstant:r.l_constant,kExponent:r.k_exponent,kRelation:r.k_relation,overhead:r.overhead}));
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
// The hourly refresh must not stop on a row with a new form of bound: the plot leaves it out.
test('a row that no class takes has no place, and every other row has one',()=>{
 const unknown=made('1/2',{scoreRelation:'attained',overhead:'n log^2/5'});
 for(const [slug,row] of [['exact-dft',unknown],['integer-multiplication',unknown],['integer-multiplication',made('1/2',{scoreRelation:'attained'})]] as const){
  assert.equal(hasPlace(boundLists[slug],row),false,slug);assert.throws(()=>place(boundLists[slug],row),/0 classes/);
 }
 assert.deepEqual(rowsWithoutPlace('integer-multiplication',[made('1/3'),made('1/2',{overhead:'n log^1/2'}),unknown]),[unknown.id]);assert.deepEqual(rowsWithoutPlace('3sum',[unknown]),[]);
 for(const row of [...extra,made('51/100')])assert.equal(hasPlace(boundLists['exact-dft'],row),true,row.id);
});
test('the lists of integer and matrix multiplication order the rows as the ranking does',()=>{
 // A sample of the 944 rows, and every row with more than a score.
 const rows=board('integer-multiplication').filter(r=>hasPlace(boundLists['integer-multiplication'],r));
 sameOrder(boundLists['integer-multiplication'],[made('2/3'),made('1/2',{scoreRelation:'attained',overhead:'n log^1/2'}),...rows.filter((r,i)=>i%15===0||r.score==='1/2'||r.overhead!==undefined)],'higher-is-better');
 const texts=['n^9/4','n^9/4 log^1.5','n^9/4 log^0+','n^9/4 log^0.1','n^9/4 loglog^3','n^9/4 loglog^0+','n^9/4 2^(0+ log*)','n^9/4 2^(2.5 log^1/2)','n^9/4 2^(2.6 log^1/2)','n^9/4 2^(1 log/log*)'];
 sameOrder(boundLists['matrix-multiplication'],[...board('matrix-multiplication').map(r=>({...r,scoreRelation:undefined})),made('5/2',{scoreRelation:undefined}),made('11/5',{scoreRelation:undefined}),...texts.map(overhead=>made('9/4',{overhead,scoreRelation:'attained'}))],'lower-is-better');
});

// The sizes of the plot on a desktop page and on a phone (controller.ts).
const desktop=classSizes(false,740),phone=classSizes(true,856);
// The TeX without the commands that make the spaces narrow.
const wide=(tex:string)=>tex.replace(/\\mkern\{2mu\}\{(.*?)\}\\mkern\{2mu\}/g,'$1');
const label=(tick:ClassTick)=>tickText(wide(tick.template),tick);
// The hourly refresh can bring claims above 1/2, and no test may stop on them: they have their own band after the classes.
const better=[made('51/100'),made('3/5',{scoreRelation:'attained'})];
test('the plot puts a better bound lower, in bands that do not touch, and the build renders every label',()=>{
 const list=boundLists['exact-dft'],rows=[...board('exact-dft').filter(r=>r.score!=='0'&&hasPlace(list,r)),...better];
 const inOrder=[...rows].sort((a,b)=>boundOrder(list,a,b));
 // Every period and filter shows some part of the rows.
 const templates=new Set(classTemplates(list,rows));
 for(const sizes of [false,true].map(mobile=>classSizes(mobile,classHeight(list,rows,mobile))))for(const part of inOrder.flatMap((_,i)=>[inOrder.slice(i),inOrder.slice(0,i+1),inOrder.slice(i,i+3),inOrder.slice(i,i+1)])){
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
     const item=list.classes[p.index-1];
     if((item?.id??(p.index?'better':'power'))!==r.id)continue;
     const worse:number=(item?1:-1)*(Number(p.value.split('/')[0])/Number(p.value.split('/')[1]??1)-tick.value);
     if(Math.abs(worse)>1e-9*tick.value)assert.equal(axis.y(row)<tick.y,worse>0,`${row.id} at ${label(tick)}`);
    }
   });
  }
 }
});
test('each band has its formula and values that a reader can use',()=>{
 const list=boundLists['exact-dft'],bands=(rows:BoundRow[],sizes=desktop)=>classAxis(list,rows,sizes).regions.map(r=>[wide(r.formula).replace(/\\textcolor\{#\w+\}\{(\\?\w+)\}/,'<$1>'),...r.ticks.map(label)]);
 const root='n\\sqrt{\\log n}';
 const k=(kExponent:string,kRelation:'attained'|'endpoint')=>made('1/2',{kExponent,kRelation}),C=(rateConstant:string)=>made('1/2',{rateConstant});
 // The values of the rows. A bound that holds at k itself has no epsilon.
 assert.deepEqual(bands([k('5/2','endpoint'),k('1','endpoint'),k('1/2','endpoint'),k('0','endpoint')]),[[`${root}\\,(\\log\\log n)^{<k>+\\varepsilon}`,'k=2.5','k=1','k=0.5','k=0']]);
 // One value alone is one line with the value in the formula (Lead, 2027-01-01); 0 with epsilon is epsilon.
 assert.deepEqual(bands([k('5/2','attained')]),[[`${root}\\,(\\log\\log n)^{2.5}`]]);
 assert.deepEqual(bands([k('0','endpoint')]),[[`${root}\\,(\\log\\log n)^{\\varepsilon}`]]);
 // Round values only when the rows give less than two labels. C=0 is the bound n sqrt(log n) itself, which is a better class.
 assert.deepEqual(bands([C('11038/5000'),C('1/10000')]),[[`${root}\\,e^{<C>\\sqrt{\\log\\log n}}`,'C=2.2076','C=0.0001']]);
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
test('the bands of integer and matrix multiplication',()=>{
 const bands=(slug:string,rows:BoundRow[])=>classAxis(boundLists[slug],rows,desktop).regions.map(r=>[wide(r.formula).replace(/\\textcolor\{#\w+\}\{(\\?\w+)\}/,'<$1>'),...r.ticks.map(label)]);
 // At most five labels below 10^-4, for a range of any size.
 const integers=[...board('integer-multiplication').filter(r=>r.score!=='0'&&hasPlace(boundLists['integer-multiplication'],r)),...better],[power,...rest]=bands('integer-multiplication',integers);
 assert.ok(power.filter(text=>text.includes('10^')).length<=5&&power.length>=3,power.join());
 assert.ok(rest.slice(0,-1).every(r=>r.length===1));assert.equal(rest.at(-1)![0],'n(\\log n)^{<p>}');
 const attained=(overhead:string)=>made('9/4',{overhead,scoreRelation:'attained'});
 // The exponent 9/4 is in the top band, so it stands there one time. A bound below 9/4 has its own band after the factors.
 assert.deepEqual(bands('matrix-multiplication',[made('2371177/1000000'),made('9/4'),attained('n^9/4 log^1.5'),attained('n^9/4 log^0.5'),attained('n^9/4 2^(0+ log*)'),attained('n^9/4'),made('11/5'),made('21/10')]),
  [['n^{<\\omega>+\\varepsilon}','\\omega=2.4','\\omega=2.35','\\omega=2.3','\\omega=9/4'],['n^{9/4}\\,(\\log n)^{<C>}','C=1.5','C=0.5'],['n^{9/4}\\,2^{\\varepsilon\\,\\log^{*}n}'],['n^{9/4}'],['n^{<\\omega>+\\varepsilon}','\\omega=2.2','\\omega=2.15','\\omega=2.1']]);
 // Every row and every label has its KaTeX, and the plot has space for the bands.
 for(const [slug,rows] of Object.entries({'integer-multiplication':integers,'matrix-multiplication':[...board('matrix-multiplication'),attained('n^9/4 log^1.5')]})){
  const list=boundLists[slug],templates=new Set(classTemplates(list,rows));
  for(const mobile of [false,true])for(const r of classAxis(list,rows,classSizes(mobile,classHeight(list,rows,mobile))).regions){
   assert.ok(templates.has(r.formula)&&r.ticks.every(t=>templates.has(t.template)),r.formula);assert.ok(r.bottom-r.top>=(mobile?57:42)-1e-6);
  }
 }
});
test('a plot has bands when its rows have two classes',()=>{
 const dated=(slug:string)=>board(slug).filter(r=>r.date);
 // One row behind the limit is enough. The boards can lose theirs in a refresh, so the test adds it.
 const behind={'exact-dft':made('1/2',{rateConstant:'2'}),'integer-multiplication':made('1/2',{scoreRelation:'attained',overhead:'n log^1/2'})};
 for(const [slug,row] of Object.entries(behind))assert.equal(plotList(slug,[...dated(slug),made('1/3'),row]),boundLists[slug],slug);
 // Exponents alone stay on the plain axis, also below 9/4. The first factor behind n^{9/4} brings the bands.
 const now=[...dated('matrix-multiplication').filter(r=>r.overhead===undefined),made('9/4')],all=[...now,made('2371177/1000000'),made('11/5')];
 assert.equal(plotList('matrix-multiplication',now),undefined);assert.equal(plotList('matrix-multiplication',all),undefined);
 for(const overhead of ['n^9/4 log^1.5','n^9/4 2^(2.5 log^1/2)','n^9/4'])
  assert.equal(plotList('matrix-multiplication',[...now,made('9/4',{overhead,scoreRelation:'attained'})]),boundLists['matrix-multiplication'],overhead);
 assert.equal(plotList('3sum',all),undefined);assert.equal(plotList('exact-dft',[]),undefined);
 // A plain axis has a place for every row.
 assert.deepEqual(rowsWithoutPlace('integer-multiplication',[made('1/3'),made('1/2',{scoreRelation:'attained'})]),[]);
});

test('the classic bound of polynomial multiplication over F2 has the first band',()=>{
 const slug='binary-polynomial-multiplication',classic=boundLists[slug].classic!,rows=[made('1/274877906944'),made('1/1302',{scoreRelation:undefined}),made('1/2')],list=plotList(slug,rows)!;
 for(const row of [...rows,made('0',{scoreRelation:undefined}),made('2/3'),made('1/2',{scoreRelation:undefined})]){assert.ok(hasPlace(list,row));assert.ok(boundOrder(list,row,classic)>0);assert.ok(boundOrder(list,classic,row)<0)}
 const {regions}=classAxis(list,[classic,...rows],desktop);
 assert.deepEqual(regions.map(r=>r.id),['log-star','power','epsilon']);assert.ok(regions[0].line!==undefined);
 const templates=new Set(classTemplates(list,[classic,...rows]));
 assert.ok(regions.every(r=>templates.has(r.formula)&&r.ticks.every(t=>templates.has(t.template))));
 assert.equal(plotList(slug,[]),undefined);
});
// A row's own finer bound (own-bounds.ts) can move it in the plot (Lead, 2027-01-01), never past a row that ranks before it.
test('the plot place of an own bound keeps the order of the ranking',()=>{
 const list=boundLists['exact-dft'],rows=board('exact-dft').filter(r=>r.score!=='0');
 const own=Object.entries(ownBounds['exact-dft']).filter(([,o])=>o.plotAs);
 assert.ok(own.length>=2);
 const moved=rows.map(r=>{const o=ownBounds['exact-dft'][r.id];return o?.plotAs?{...r,plotAs:o.plotAs}:r});
 for(const [id] of own)assert.ok(rows.some(r=>r.id===id),id);
 for(const a of moved)for(const b of moved)if(a!==b){
  const plotted=Math.sign(boundOrder(list,a,b)),ranked=today(a,b,'higher-is-better');
  assert.ok(plotted===0||plotted===ranked,`${a.id} and ${b.id}`);
 }
 // 2^(C log* n) has its own band below every (log log n)^(k+epsilon), above n sqrt(log n).
 const star=made('1/2',{plotAs:{logStar:'69'},kExponent:'0',kRelation:'endpoint'});
 assert.equal(place(list,star).index,list.classes.findIndex(c=>c.id==='logstar')+1);
 assert.ok(boundOrder(list,star,made('1/2',{kExponent:'0',kRelation:'endpoint'}))>0);
 assert.ok(boundOrder(list,made('1/2',{scoreRelation:'attained'}),star)>0);
 const regions=classAxis(list,[made('1/3'),star,made('1/2',{scoreRelation:'attained'})],desktop).regions.map(r=>r.id);
 assert.deepEqual(regions,['power','logstar','root']);
 assert.equal(place(list,made('1/2',{rateConstant:'1/10000',plotAs:{kExponent:'5/2',kRelation:'endpoint'}})).index,list.classes.findIndex(c=>c.id==='loglog')+1);
});
// The lists state these two classic bounds by hand, next to the baseline that the page shows.
test('the classic bound of a list is the baseline of its race',()=>{
 const {families}=JSON.parse(readFileSync(new URL('./other-bounds.json',import.meta.url),'utf8')) as {families:{slug:string;baseline:{value:string}}[]};
 const baseline=(slug:string)=>families.find(f=>f.slug===slug)!.baseline.value;
 assert.equal(`O(${boundLists['binary-polynomial-multiplication'].before![0].tex('',false)})`.replace('^{*}','^*'),baseline('binary-polynomial-multiplication'));
 const [,a,b]=/^O\(n\^\{\\log (\d+)\/\\log (\d+)\}\)$/.exec(baseline('sparse-squares'))!;
 assert.equal(boundLists['sparse-squares'].classic!.score,`${Math.ceil(1e10*(1+Math.log(+a)/Math.log(+b)))}/10000000000`);
});
test('a class with named values is one line for one value, and every part of the rows has its KaTeX',()=>{
 for(const [slug,scores] of [['sparse-squares',['3/2','5/4','123456789/100000000','3/4','2/3','271828/1000000','1/7']],['integer-factoring',['-1/5','-1/7','0','1/2','2/3','401/4','301/3']]] as const){
  const rows=scores.map(score=>made(score,{scoreRelation:undefined})),list=plotList(slug,rows)!,templates=new Set(classTemplates(list,rows));
  for(let i=0;i<rows.length;i++)for(let j=i+1;j<=rows.length;j++)for(const mobile of [false,true]){
   const part=rows.slice(i,j),sizes=classSizes(mobile,classHeight(list,part,mobile)),{regions,y}=classAxis(list,part,sizes);
   assert.ok(regions.every(r=>templates.has(r.formula)&&r.ticks.every(t=>templates.has(t.template))));
   part.forEach((row,n)=>{if(n)assert.ok(y(row)>y(part[n-1]),`${row.score} is better`)});
   for(const r of regions)r.ticks.forEach((tick,n)=>{if(n)assert.ok(tick.y-r.ticks[n-1].y>=sizes.label)});
   assert.ok(regions.every(r=>r.ticks.every(t=>!/undefined|Infinity|NaN/.test(String(t.digits)))));
  }
 }
 assert.deepEqual(classAxis(boundLists['sparse-squares'],[made('123456/1000000')],desktop).regions.map(r=>r.formula),['\\exp(O((\\log n)^{0.1235}))']);
 assert.deepEqual(classAxis(boundLists['sparse-squares'],[made('2/3')],desktop).regions.map(r=>[r.formula,r.ticks.length]),[['\\exp(O((\\log n)^{2/3}))',0]]);
});
// Nobody has such a bound yet. The plot must be ready, and no text may stop the build.
test('a race on one power keeps its plain axis until a row has a factor',()=>{
 for(const [slug,direction] of [['3sum','lower'],['apsp','lower'],['subset-sum','lower']] as const)assert.equal(plotList(slug,board(slug)),undefined,slug+direction);
 const formulas=(slug:string,rows:BoundRow[])=>classAxis(plotList(slug,rows)!,rows,desktop).regions.map(r=>wide(r.formula).replace(/\\textcolor\{#\w+\}\{(\\?\w+)\}/,'<$1>'));
 const row=(score:string,factor?:string,scoreRelation?:string):BoundRow=>({score,factor,scoreRelation});
 const sum=[row('2'),row('19/10','log^1.5'),row('9/5',undefined,'strict-upper-bound'),row('9/5','log^2'),row('9/5','log^1'),row('9/5','loglog^3'),row('9/5'),row('17/10')];
 assert.deepEqual(formulas('3sum',sum),['n^{<\\alpha>}','n^{9/5+\\varepsilon}','n^{9/5}\\,(\\log n)^{<C>}','n^{9/5}\\,(\\log\\log n)^{3}','n^{9/5}','n^{<\\alpha>}']);
 // One value alone stands in the formula, and the value 0 of an open bound is the epsilon alone.
 assert.equal(formulas('3sum',[row('2'),row('9/5','log^0+')])[1],'n^{9/5}\\,(\\log n)^{\\varepsilon}');
 // Divisions come after the power alone. On Subset Sum the size is 2^n, so its log is n.
 assert.deepEqual(formulas('3sum',[row('2'),row('2','log^-1'),row('2','2^(-0.5 log^1/2)')]),['n^{2}','n^{2}/\\log n','n^{2}/2^{0.5\\,(\\log n)^{1/2}}']);
 assert.deepEqual(formulas('subset-sum',[row('1/2','log^2'),row('1/2'),row('1/2','loglog^-1')]),['2^{(1/2)n}\\,n^{2}','2^{(1/2)n}','2^{(1/2)n}/\\log n']);
 // A long power shows as a bound that is not better than the proof.
 assert.equal(formulas('3sum',[row('1814566046703/1000000000000','log^1'),row('2')])[1],'n^{1.814567}\\,\\log n');
 // In a lower bound a larger factor is better.
 const area=[row('1/6549'),row('1/10','log^-1'),row('1/10','log^-0+'),row('1/10'),row('1/10','loglog^1'),row('1/10','log^1'),row('1/10','log^2')],list=plotList('heilbronn-triangle',area)!;
 assert.deepEqual(formulas('heilbronn-triangle',area),['n^{-2+<\\eta>}','n^{-2+1/10}/(\\log n)^{(<C>+\\varepsilon)}','n^{-2+1/10}','n^{-2+1/10}\\,\\log\\log n','n^{-2+1/10}\\,(\\log n)^{<C>}']);
 area.forEach((a,i)=>area.forEach((b,j)=>assert.equal(Math.sign(boundOrder(list,a,b)),Math.sign(i-j))));
 for(const [slug,rows] of [['3sum',sum],['heilbronn-triangle',area]] as const){
  const found=plotList(slug,rows)!,templates=new Set(classTemplates(found,rows)),{regions,y}=classAxis(found,rows,classSizes(false,classHeight(found,rows,false)));
  assert.ok(regions.every(r=>templates.has(r.formula)&&r.ticks.every(t=>templates.has(t.template))));
  rows.forEach((r,i)=>{if(i)assert.ok(y(r)>y(rows[i-1]),`${slug} ${i}`)});
 }
 const unknown={...row('9/5','sqrt(log n)'),id:'new'};
 assert.deepEqual(rowsWithoutPlace('3sum',[{...row('2'),id:'a'},{...row('9/5','log^2'),id:'b'},unknown]),['new']);
 assert.deepEqual(rowsWithoutPlace('3sum',[{...row('2'),id:'a'},unknown]),['new']);
});
test('every formula and every label of a race on one power renders',()=>{
 for(const slug of ['3sum','apsp','subset-sum','polynomial-factoring','walsh-hadamard-depth-two','heilbronn-triangle'])for(const score of ['1/2','4877/10000']){
  const rows:BoundRow[]=[{score:`1/1${'0'.repeat(40)}`},{score:`1${'0'.repeat(12)}`},{score},{score,scoreRelation:'strict-upper-bound'},...['log^2',slug==='heilbronn-triangle'?'loglog^-0+':'loglog^0+','2^(3 log/log*)','log^-1','2^(-3 log/log*)'].map(factor=>({score,factor}))];
  const list=plotList(slug,rows)!,templates=classTemplates(list,rows);templates.forEach(tex=>math(tex));
  const {regions}=classAxis(list,rows,classSizes(false,classHeight(list,rows,false)));
  for(const r of regions){assert.ok(templates.includes(r.formula));for(const t of r.ticks)assert.ok(templates.includes(t.template)&&!/[\\^]/.test(t.digits??''),`${slug} ${t.digits}`)}
  if(slug==='subset-sum')assert.ok(regions.some(r=>r.formula===`2^{(${score==='1/2'?score:'0.4877'}+\\varepsilon)n}`));
 }
});
test('randomized integer factoring has a band for theta and one for the constant at theta = 1/3',()=>{
 const slug='integer-factoring-randomized',list=boundLists[slug],row=(score:string,lConstant?:string):Row=>({...made(score,{scoreRelation:'attained',lConstant}),date:'2026-12-31'});
 const rows=[row('1/2','1'),row('2/5'),row('1/3'),row('1/3','105'),row('1/3','297/100'),row('1/3','19431417/10000000'),row('1/3','19018836119/10000000000'),row('1/4')];
 sameOrder(list,rows,'lower-is-better');
 const {regions,y}=classAxis(list,rows,classSizes(false,classHeight(list,rows,false)));
 assert.deepEqual(regions.map(r=>[r.id,r.scale]),[['theta','linear'],['no-constant',undefined],['constant','log'],['better',undefined]]);
 assert.deepEqual(regions[2].ticks.map(label),['c=100','c=10','c=2']);
 rows.forEach((r,i)=>{if(i)assert.ok(y(r)>y(rows[i-1]))});
 const templates=new Set(classTemplates(list,rows));
 for(let i=0;i<rows.length;i++)for(let j=i+1;j<=rows.length;j++)for(const mobile of [false,true]){
  const part=rows.slice(i,j),axis=classAxis(list,part,classSizes(mobile,classHeight(list,part,mobile)));
  assert.ok(axis.regions.every(r=>templates.has(r.formula)&&r.ticks.every(tick=>templates.has(tick.template)&&!/NaN|Infinity/.test(String(tick.digits)))));
  for(const r of part)assert.ok(Number.isFinite(axis.y(r)));
 }
 // The constants of one period can be near each other, with more than four decimals each.
 const near=[row('1/3','19431417/10000000'),row('1/3','19229994271/10000000000'),row('1/3','19018836119/10000000000')];
 for(const part of [near,near.slice(1),[rows[4],...near]])for(const mobile of [false,true])assert.ok(classAxis(list,part,classSizes(mobile,classHeight(list,part,mobile))).regions[0].ticks.length>1);
 assert.ok(board(slug).filter(r=>r.score!=='1/2').every(r=>hasPlace(list,r)));
});
