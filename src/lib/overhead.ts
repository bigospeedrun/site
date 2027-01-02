// The bounds of the matrix multiplication board: the full running time behind n^(9/4) (Nil, Ask 7fbff652, 2026-12-31). A port of
// data/overhead.py, which is the verifier's scripts/overhead.py and explains the forms; overhead.test.ts compares the two.
// "n^9/4 log^1.5" is work O(n^(9/4) (log n)^1.5). 203 shapes; a smaller shape first, then a smaller number, "0+" before 0.1.
const LOG_POWERS=['0','1/5','1/4','1/3','1/2','2/3','3/4','4/5','1'];
const ratio=(text:string):number=>{const [n,d='1']=text.split('/').map(Number);return Number(n)/Number(d)};
const LOGLOG_POWERS=[...new Set([2,3,4].flatMap(d=>Array.from({length:4*d+1},(_,i)=>i-2*d).map(n=>{
 const gcd=(a:number,b:number):number=>b?gcd(b,a%b):Math.abs(a),g=gcd(n,d);return d/g===1?`${n/g}`:`${n/g}/${d/g}`;
})))].sort((a,b)=>ratio(a)-ratio(b));
interface Shape {name:string; a?:string; b?:string}
const powers:Shape[]=LOG_POWERS.flatMap(a=>LOGLOG_POWERS.filter(b=>a==='0'?ratio(b)>0:a!=='1'||ratio(b)<0).map(b=>(
 {name:[['log',a],['loglog',b]].filter(([,p])=>p!=='0').map(([name,p])=>p==='1'?name:`${name}^${p}`).join(' '),a,b})));
export const SHAPES:readonly Shape[]=[{name:'log*'},{name:'logloglog'},...powers,{name:'log/logloglog'},{name:'log/log*'}];
const RANK=new Map(SHAPES.map((shape,i)=>[shape.name,i+1]));
const NUMBER='0\\+|0\\.[1-9]|[1-9](?:\\.[1-9])?|[1-9][0-9]0{0,2}';
// A factor alone: "log^1.5" or "2^(3 log^1/2)". A minus sign makes it a division: "log^-1", "2^(-0.5 log^1/2)".
const FACTOR=new RegExp(`^(?:(loglog|log)\\^(-?)(${NUMBER})|2\\^\\((-?)(${NUMBER}) ([^()]+)\\))$`);
// rank 0: no factor. rank below 0: a division by the shape -rank. number: the text of C without its sign, "0+" for every C > 0.
export interface OverheadKey {rank:number; number:string}
// The integer multiplication board (Nil, 2026-12-31): the full running time behind n sqrt(log n), the best first. Only these two texts
// for now; the full form follows when an author has a finished proof. C is a constant that the statement does not name ("for some C"),
// so the bound shows it as an O() in the exponent. KaTeX can break the line after \cdot, for phones. data/validate.py TAPE_BOUNDS holds the same texts.
export const TAPE_EXACT='n log^1/2';
const TAPE=[
 {text:TAPE_EXACT,tex:'O(n\\sqrt{\\log n})',plain:'O(n sqrt(log n))'},
 {text:'n log^1/2 2^(C loglog^5/6 logloglog^1/3)',tex:'O(n\\sqrt{\\log n}\\cdot 2^{O((\\log\\log n)^{5/6}(\\log\\log\\log n)^{1/3})})',
  plain:'O(n sqrt(log n) 2^(O((log log n)^(5/6) (log log log n)^(1/3))))'},
];
export const TAPE_BOUNDS:readonly string[]=TAPE.map(bound=>bound.text);
// The 3-SAT board (Nil, 2027-01-01): the full running time of a row with the score 1/2, in the same way. A row with no text proves
// 2^{n/(log n)^{1/2-o(1)}} only, so it ranks after every row with one. data/validate.py SAT_BOUNDS holds the same texts.
const SAT=[
 {text:'2^(C n loglog log^-1/2)',tex:'O^*(2^{O(n\\log\\log n/\\sqrt{\\log n})})',plain:'O*(2^(O(n log log n / sqrt(log n))))'},
];
export const SAT_BOUNDS:readonly string[]=SAT.map(bound=>bound.text);
// A fixed bound of one of these two boards. A board has the texts of its own list only.
const FIXED=[...TAPE,...SAT];
const fixedAt=(text:string)=>FIXED.findIndex(bound=>bound.text===text);
// The key of a bound text. Any other text is an error: a row that the site cannot rank must stop the build, not rank last.
export function overheadKey(text:string):OverheadKey {
 if(text==='n^9/4')return {rank:0,number:'0+'};
 const key=text.startsWith('n^9/4 ')&&text.length<=60?readFactor(text.slice(6)):undefined;
 if(!key||key.rank<0)throw new Error('Invalid overhead '+JSON.stringify(text));
 return key;
}
function readFactor(text:string):OverheadKey|undefined {
 const match=FACTOR.exec(text);
 if(!match)return;
 const [,base,minus,power,under,c,name]=match,number=(power??c)!,down=!!(minus||under);
 const rank=RANK.get(name??(base==='log'?'loglog':'logloglog'));
 if(rank===undefined||name==='loglog'||name==='logloglog')return;
 return {rank:down?-rank:rank,number};
}
// The factor behind the power of a race on one power (3SUM: n^alpha), as the field `factor` of a row has it. A row without the field
// has no factor. data/factor.py reads the same texts; factor.test.ts compares the two. In a lower bound (`higher`: a higher score is better,
// Heilbronn triangle) a larger factor is better. "0+" makes a bound weaker by every C > 0: a factor in an upper bound, a division in a lower one.
// A number is rounded so that the bound stays true (data/factor.py): in a lower bound a factor down and a division up.
export function factorKey(text:string,higher=false):OverheadKey {
 const key=anyFactor(text);
 if(key.number==='0+'&&key.rank<0!==higher)throw new Error('Invalid factor '+JSON.stringify(text));
 return key;
}
function anyFactor(text:string):OverheadKey {
 const key=text.length<=60?readFactor(text):undefined;
 if(!key)throw new Error('Invalid factor '+JSON.stringify(text));
 return key;
}
const NO_FACTOR:OverheadKey={rank:0,number:'0+'};
// Positive when a running time with the factor a beats one with the factor b at the same power, 0 when they are equal. The best first:
// the largest division, the smaller ones, no factor (undefined), the small factors, the large ones. In a lower bound (`higher`) the other way round.
export function factorOrder(a:string|undefined,b:string|undefined,higher=false):number {
 const [x,y]=(higher?[b,a]:[a,b]).map(text=>text===undefined?NO_FACTOR:anyFactor(text)),signed=(key:OverheadKey)=>Math.sign(key.rank)*value(key);
 return y.rank-x.rank||signed(y)-signed(x);
}
export const factorOpen=(text:string):boolean=>anyFactor(text).number==='0+';
// Two rows of one shape at one power: a posts only when its number is 10% better than that of b, as overheadStep.
export function factorStep(a:string,b:string,higher=false):'large'|'small'|undefined {
 const x=anyFactor(a),y=anyFactor(b),[low,high]=x.rank<0!==higher?[y,x]:[x,y];
 return x.rank!==y.rank?undefined:10*value(low)<=9*value(high)&&value(low)<value(high)?'large':'small';
}
// C as a number; "0+" is 0. Every value has two significant digits, so ten times it is a small whole number.
const value=(key:OverheadKey):number=>Math.round(10*Number(key.number.replace('+','')));
// Positive when bound a beats bound b, 0 when they are equal.
export function overheadOrder(a:string,b:string):number {
 if(fixedAt(a)>=0&&fixedAt(b)>=0)return fixedAt(b)-fixedAt(a);
 const x=overheadKey(a),y=overheadKey(b);return y.rank-x.rank||value(y)-value(x);
}
// The bound holds for every number above 0, and its text shows epsilon in place of the number.
export const overheadOpen=(text:string):boolean=>{if(fixedAt(text)>=0)return false;const key=overheadKey(text);return key.rank>0&&key.number==='0+'};
// Two rows of one shape: a posts only at 10% or more below b (records-feed.ts). undefined when the shapes differ.
export function overheadStep(a:string,b:string):'large'|'small'|undefined {
 if(fixedAt(a)>=0&&fixedAt(b)>=0)return a===b?'small':undefined;
 const x=overheadKey(a),y=overheadKey(b);return x.rank!==y.rank?undefined:10*value(x)<=9*value(y)&&value(x)<value(y)?'large':'small';
}
// The bound as KaTeX (tex) or as plain text for posts. All logarithms have base 2. 2^{C log n / s} shows as n^{9/4 + C/s}.
function render(text:string,tex:boolean):string {
 const fixed=FIXED[fixedAt(text)];if(fixed)return tex?fixed.tex:fixed.plain;
 const {rank,number}=overheadKey(text);
 return shapeBound(rank,number==='0+'?tex?'\\varepsilon':'epsilon':number,tex);
}
// The bound of a shape (rank 0: no factor) with the text c in the place of its number.
export function shapeBound(rank:number,c:string,tex=true):string {
 const size=tex?'n^{9/4}':'n^(9/4)';
 if(rank===0)return `O(${size})`;
 const {over,times}=shapeText(rank,c,tex);
 return over===undefined?`O(${size}${tex?'\\,':' '}${times})`:`O(n${tex?`^{9/4+${over}}`:`^(9/4 + ${over})`})`;
}
// The factor of a shape with the text c in the place of its number, as it stands behind a power of `size`: with a space, or with a slash
// for a division (rank below 0). On Subset Sum the size is 2^n, so its log is n: the factor log^2 of the data is n^2 on the page.
export function shapeFactor(rank:number,c:string,tex=true,size='n'):string {
 const {over,times}=shapeText(Math.abs(rank),c,tex,size);
 return (rank<0?'/':tex?'\\,':' ')+(over===undefined?times:`${size}${tex?`^{${over}}`:`^(${over})`}`);
}
// The factor of a row for its bound: "\,(\log n)^{1.5}" or "/\log n".
export function factorText(text:string,tex=true,size='n'):string {
 const {rank,number}=anyFactor(text);
 return shapeFactor(rank,number==='0+'?tex?'\\varepsilon':'epsilon':number,tex,size);
}
// A factor is n^over or `times`.
function shapeText(rank:number,c:string,tex:boolean,size='n'):{over?:string;times?:string} {
 const {name,a,b}=SHAPES[rank-1];
 const shifted=size==='2^n',n=shifted?'n':size,ln=tex?'\\log':'log ',logs=(count:number)=>ln.repeat(count)+(tex&&count?' ':'')+n;
 const log=logs(shifted?0:1),loglog=logs(shifted?1:2),logloglog=logs(shifted?2:3),star=tex?`\\log^{*}${n}`:`log* ${n}`;
 const sup=(p:string)=>tex?`^{${p}}`:/^[\d.]+$|^epsilon$/.test(p)?`^${p}`:`^(${p})`;
 const power=(base:string,p:string)=>p==='1'?base:`${base==='n'?base:`(${base})`}${sup(p)}`;
 const times=(first:string,rest:string)=>first==='1'?rest:`${first}${tex?'\\,':' '}${rest}`;
 const all=(times:string)=>({times});
 const over=(rest:string)=>{const under='/'+(/^\(.*\)\^/.test(rest)||tex&&rest===star?rest:`(${rest})`);return shifted?all(`2${sup(times(c,n)+under)}`):{over:c+under}};
 if(name==='logloglog')return all(power(loglog,c));
 if(name==='loglog')return all(power(log,c));
 if(name==='log/logloglog')return over(logloglog);
 if(name==='log/log*')return over(star);
 if(name==='log*')return all(`2${sup(times(c,star))}`);
 const down=b!.startsWith('-');
 if(a==='1')return over(power(loglog,b!.slice(1)));
 const parts=[a==='0'?'':power(log,a!),b==='0'||down?'':power(loglog,b!)].filter(Boolean);
 return all(`2${sup(times(c,parts.join(tex?'\\,':' '))+(down?`/${b==='-1'?`(${loglog})`:power(loglog,b!.slice(1))}`:''))}`);
}
export const overheadBound=(text:string):string=>render(text,true);
export const overheadPlainBound=(text:string):string=>render(text,false)+(overheadOpen(text)?', for every fixed epsilon > 0':'');
