import {compare,kappaExponentFraction,ranked,boundPrecision,boundExponent,scientificSaving,displayDigits,factoringPlainBound,shortFraction,thetaPlainBound,lPlainBound,constantOrder,thirdKeyText,sameRankKey,rateRounded,ratePlainBound,rateShown,kPlainBound} from './ranking.ts';
import {factorOpen,factorStep,factorText,overheadPlainBound,overheadStep} from './overhead.ts';
import {evidenceName,evidenceLevels} from './evidence.ts';
import {otherBoundLeader} from './other-leader.ts';
import {creditConfirmed,CREDIT_LIMIT} from './post-credit.ts';
import type {DirectNotes} from './post-credit.ts';
import type {ChartLine,Problem,RecordEntry} from './types';
import type {KRelation} from './ranking.ts';
import {parse,plain,D_NAMES,lexCmp} from './sssp.ts';
import {ssspFrontier,ssspRecordRows} from './sssp-board.ts';

// verification: a Claimed direct submission (bigospeedrun/verifier issue or PR) whose Lean check has not
// passed: 'pending' while it runs (since: the submission time), 'failed' after a final failed outcome,
// 'held' while a maintainer reviews it (derivation hold or the verifier's review label).
export interface FeedVerification {state:'pending'|'failed'|'held'; since:string}
// refiledBy: the refiler line of a refile of another author's proof (Nil, 2026-11-09): the post names it on its own line,
// never among the authors.
// lConstant: the constant c of L_N[theta, c] on the randomized integer factoring board (Lead, 2026-11-27). Rows with the same
// theta and different c are different bounds: c is part of the row identity and of the posted bound key. rateConstant: the C
// of an exact DFT rate row O(n sqrt(log n) e^{C sqrt(log log n)}) at the open endpoint 1/2 (Nil, Ask 97536155), the same
// third key (ranking.ts thirdKey). kExponent and kRelation: the k of an exact DFT k row O(n sqrt(log n) (log log n)^k), attained
// or an endpoint (Nil, Ask 3a41d3fe), the third key of the kind k. overhead: the bound text of a full running time on the matrix
// multiplication board, "n^9/4 log^1.5" (Nil, Ask 7fbff652), or on integer multiplication, the third key of the kind overhead.
// factor: the factor behind the power on 3SUM, APSP, Subset Sum and some Other bounds races, "log^1.5" or the division "log^-1" (Lead, 2027-01-02), the third key of the kind factor.
export interface FeedRecord {id:string; score:string; relation:string; evidence:string; authors:string[]; refiledBy?:string; bound:string; display?:string; verification?:FeedVerification; lConstant?:string; rateConstant?:string; kExponent?:string; kRelation?:KRelation; overhead?:string; factor?:string}
// table: the landing-page table of the board. 'big-o' (also when absent, in older
// snapshots) posts to the Big O records channel; 'other-bounds' to the Other bounds one.
export type FeedTable='big-o'|'other-bounds';
// direction: which score is better on the board. Absent in older snapshots: then no row of the board is superseded (see plan).
export type FeedDirection='lower'|'higher';
// frontier: on the directed-sssp board (density-time scores) the ids of the frontier rows, which take the place of the
// one leader (Lead, 2026-11-03, design note sections 7 and 8); leader is then null. recordRows: the frontier rows that are
// records (ssspRecordRows: faster than every row at their density, the function rows too). Only these post as a record and
// go to X; a board with a frontier and no recordRows has no record rows.
// carried: on the board of a later model of a race (apsp/randomized-word-ram), the ids of the rows that come from the model it carries.
// They rank and lead here, but they post on their own board, never on this one. Such a board is seeded when first seen.
export interface FeedBoard {slug:string; name:string; url:string; leader:string|null; records:FeedRecord[]; table?:FeedTable; direction?:FeedDirection; frontier?:string[]; recordRows?:string[]; carried?:string[]}
export interface FeedSnapshot {schema_version:1; boards:FeedBoard[]}
// silent: record ids whose rows never post, written by hand when the exact score of the row is not known yet, so its keys
// cannot be reserved (Lead, 2026-12-26, verifier #436). The planner reserves the row's keys itself, and keeps the list.
// credit: the post waits for the note of its submission (post-credit.ts) since this time; isNew: it was due as a new record.
export interface FeedState {schema_version:1; snapshot:FeedSnapshot; reserved:string[]; deferred?:{key:string;slug:string;authors:string[];hold?:true;lesser?:true;credit?:{since:string;isNew:boolean}}[]; silent?:string[]}
// unconfirmed: the post went out at the limit, without the note of its submission. X waits for that note (xReady).
export interface FeedMessage {key:string; content:string; x_text?:string; authors?:string[]; table?:FeedTable; unconfirmed?:true}
// deleted_at: the post was taken down by hand (or by the x-delete workflow). The planner then treats it as never
// announced: it no longer blocks the same bound (announced) or the same shown value (lastValue).
export interface RecordPost {key:string; text:string; x_text:string; posted_at:string; authors?:string[]; unconfirmed?:true; deleted_at?:string; deleted_reason?:string}
export function appendRecordPost(previous:RecordPost[],entry:FeedMessage,postedAt:string):RecordPost[] {
 if(previous.some(post=>post.key===entry.key))return previous.slice(-500);
 return [...previous,{key:entry.key,text:entry.content,x_text:entry.x_text??entry.content,posted_at:postedAt,...(entry.authors?{authors:entry.authors}:{}),...(entry.unconfirmed?{unconfirmed:true as const}:{})}].slice(-500);
}

// Expand the site's scientific saving into decimal text without floating-point rounding.
function decimalSaving(score:string,digits:number):string {
 const rendered=scientificSaving(score,digits);
 const match=rendered.match(/^(?:(.+)\\cdot )?10\^\{(-?\d+)\}$/);
 if(!match)return rendered;
 const coefficient=match[1]??'1',exponent=Number(match[2]);
 const [whole,fraction='']=coefficient.split('.'),raw=whole+fraction,point=whole.length+exponent;
 if(point<=0)return '0.'+'0'.repeat(-point)+raw;
 if(point>=raw.length)return raw+'0'.repeat(point-raw.length);
 return raw.slice(0,point)+'.'+raw.slice(point);
}
export function plainBound(slug:string,score:string,relation='attained',digits?:number,shown?:string):string {
 if(slug==='integer-factoring')return factoringPlainBound(score);
 // The randomized factoring board scores theta itself (src/lib/data.ts).
 if(slug==='integer-factoring-randomized')return thetaPlainBound(score);
 const kappa=slug==='integer-multiplication'||slug==='exact-dft';
 const precision=digits??boundPrecision([score],kappa);
 // 3-SAT alpha is higher-is-better, so it rounds down; other exponents round up.
 const rounded=shown??(kappa?decimalSaving(score,precision):slug==='3sat'?directedDecimal(score,false,{places:precision}):boundExponent(score,false,precision));
 const value=rounded.includes('.')?rounded.replace(/0+$/,'').replace(/\.$/,''):rounded;
 const epsilon=relation==='strict-upper-bound'?', for every fixed epsilon > 0':'';
 if(kappa){
  // A short exact 1 - kappa shows as the exponent itself (ranking.ts kappaExponentFraction), on the site and here.
  const exponent=kappaExponentFraction(score)??`1 - ${value}`;
  // An attained saving 1/2 shows as a square root, as in the site's table (tableBound) and in the DFT k rows.
  if(exponent==='1/2'&&!epsilon)return 'O(n sqrt(log n))';
  return `O(n log^(${exponent}${epsilon?' + epsilon':''}) n)${epsilon}`;
 }
 if(slug==='matrix-multiplication')return `O(n^(${value} + epsilon)), for every fixed epsilon > 0`;
 // An open endpoint never posts as attained: n^(a+o(1)) is O(n^(a + epsilon)), not O(n^a).
 if(slug==='3sat')return `O*(2^(n/(log n)^(${shortFraction(score)??value} - o(1))))`;
 if(slug==='subset-sum')return epsilon?`O(2^((${value} + epsilon)n))${epsilon}`:`O(2^(${value}n))`;
 return epsilon?`O(n^(${value} + epsilon))${epsilon}`:`O(n^${value})`;
}
// The bound of a power with the factor behind it: O(n^1.999 (log n)^1.5), O(n^2/log n). A row with a factor is attained, so its bound ends after
// the power.
const withFactor=(slug:string,bound:string,factor?:string):string=>factor===undefined?bound:`${bound.slice(0,-1)}${factorText(factor,false,slug==='subset-sum'?'2^n':'n')})${factorOpen(factor)?', for every fixed epsilon > 0':''}`;
export function feedBoard(problem:Pick<Problem,'slug'|'direction'>&Partial<Pick<Problem,'chartLines'>>,records:(Pick<RecordEntry,'id'|'score'|'scoreRelation'|'date'|'repoId'|'evidenceLevel'|'authors'>&Partial<Pick<RecordEntry,'verification'|'refiledBy'|'lConstant'|'rateConstant'|'kExponent'|'kRelation'|'overhead'|'factor'>>)[],name:string):FeedBoard {
 if(problem.slug==='directed-sssp')return ssspFeedBoard(problem,records,name,problem.chartLines??[]);
 const digits=boundPrecision(records.map(r=>r.score),problem.slug==='integer-multiplication'||problem.slug==='exact-dft');
 return {slug:problem.slug,name,url:`https://bigospeedrun.com/${problem.slug}`,leader:ranked(records,problem.direction)[0]?.record.id??null,direction:problem.direction==='higher-is-better'?'higher':'lower',
 records:records.map(r=>({id:r.id,score:r.score,relation:r.scoreRelation??'attained',evidence:evidenceName(r.evidenceLevel),authors:r.authors.map(a=>a.name),...(r.refiledBy?{refiledBy:r.refiledBy}:{}),bound:r.overhead!==undefined?overheadPlainBound(r.overhead):r.kExponent!==undefined?kPlainBound(r.kExponent,r.kRelation??'endpoint'):r.rateConstant!==undefined?ratePlainBound(rateShown(r.rateConstant)):r.lConstant!==undefined?lPlainBound(r.score,r.lConstant):withFactor(problem.slug,plainBound(problem.slug,r.score,r.scoreRelation,digits),r.factor),...(r.lConstant!==undefined?{lConstant:r.lConstant}:{}),...(r.rateConstant!==undefined?{rateConstant:r.rateConstant}:{}),...(r.kExponent!==undefined?{kExponent:r.kExponent,kRelation:r.kRelation??'endpoint'}:{}),...(r.overhead!==undefined?{overhead:r.overhead}:{}),...(r.factor!==undefined?{factor:r.factor}:{}),
  ...(r.verification&&evidenceName(r.evidenceLevel)==='Claimed'?{verification:r.verification}:{})}))};
}
// The board of a later model of a race (Lead, 2026-11-20: the randomized APSP leaderboard). Its slug is <race>/<modelId>, so its
// state and posts stay apart from the race's first board; the bounds are written as on the race. The rows it carries are listed.
export const isModelBoardSlug=(slug:string)=>slug.includes('/');
export function modelFeedBoard(problem:Pick<Problem,'slug'|'direction'|'modelId'>&Partial<Pick<Problem,'chartLines'>>,records:(Parameters<typeof feedBoard>[1][number]&Partial<Pick<RecordEntry,'carried'>>)[],name:string):FeedBoard {
 const board=feedBoard(problem,records,name);
 return {...board,slug:`${problem.slug}/${problem.modelId}`,url:`https://bigospeedrun.com/${problem.slug}/${problem.modelId}`,carried:records.filter(r=>r.carried).map(r=>r.id)};
}
// Directed SSSP (Lead, 2026-11-03): only point rows "D ; T" post; the function rows (classic, papers) never do. A frontier
// row is a point row that no other listed point row dominates and that no Lean Verified line dominates (the line of a
// Lean Verified row, at a density up to its cap: G2). The line does not dominate its own row. A frontier row that a function
// row matches or beats at its density is no record (Lead, 2026-11-06): it posts only when it gains Lean Verified, as a new
// Lean Verified bound, and never on X.
function ssspFeedBoard(problem:Pick<Problem,'slug'|'direction'>,records:Parameters<typeof feedBoard>[1],name:string,lines:ChartLine[]):FeedBoard {
 const points=records.filter(r=>r.score.includes(' ; '));
 return {slug:problem.slug,name,url:`https://bigospeedrun.com/${problem.slug}`,leader:null,direction:'lower',
  frontier:ssspFrontier(points,lines).map(r=>r.id),recordRows:ssspRecordRows(records,lines).map(r=>r.id),
  records:points.map(r=>{const t=parse(r.score);return {id:r.id,score:r.score,relation:'attained',evidence:evidenceName(r.evidenceLevel),authors:r.authors.map(a=>a.name),...(r.refiledBy?{refiledBy:r.refiledBy}:{}),
   bound:`O(${plain(t.slice(2))}) for m <= ${plain(t.slice(0,2),D_NAMES)}`,...(r.verification&&evidenceName(r.evidenceLevel)==='Claimed'?{verification:r.verification}:{})};})};
}
// A post's value never claims more than the proof (Lead, 2026-10-24): rounded down on a higher-is-better
// kappa board, up on a lower-is-better exponent board. sig: significant digits; places: decimal places.
export function directedDecimal(score:string,up:boolean,{sig,places}:{sig?:number;places?:number}):string {
 const [ns,ds='1']=score.split('/');const n=BigInt(ns),d=BigInt(ds);
 if(n===0n)return '0';
 let shift:number;
 if(places!==undefined)shift=places;
 else{
  let e:number;const q=n/d;
  if(q>0n)e=q.toString().length-1;
  else{let k=0,t=n*10n;while(t<d){t*=10n;k++;}e=-(k+1);}
  shift=(sig??3)-1-e;
 }
 const num=shift>=0?n*10n**BigInt(shift):n,den=shift>=0?d:d*10n**BigInt(-shift);
 let m=num/den;if(up&&m*den!==num)m+=1n;
 let text=m.toString();
 if(shift<=0)return text+'0'.repeat(-shift);
 if(text.length<=shift)text='0'.repeat(shift-text.length+1)+text;
 return (text.slice(0,text.length-shift)+'.'+text.slice(text.length-shift)).replace(/0+$/,'').replace(/\.$/,'');
}
// The bound text of a post on a Big O board: at least 3 digits (at least 4 decimal places of an exponent where lower is better:
// Lead, 2026-12-27, APSP 2.85320838 after 2.8543 would post as 2.854), and more while the new bound would look equal to
// ANY other score of the board, up to the site's table cap (displayDigits.table), so rows that agree beyond the cap
// still show the same value. The site tables keep their board precision. Comparing only with the best other row
// failed on #225 (Lead, 2026-11-26): 9999/20000 was kept apart from 0.4875755 at 3 places and posted as 0.5, the
// value of the Lean Verified 1/2 row. Rows with the same exact score (another relation, a refile) never separate,
// so they are skipped.
export function postBound(board:FeedBoard,record:FeedRecord,minDigits=3):string {
 // The randomized factoring board shows theta and c exactly, a DFT rate row its shown C (rateShown) and a k row its exact k
 // (Lead, 2026-12-16; feedBoard). An overhead shows its whole bound: the numbers have two digits.
 if(board.frontier||board.slug==='integer-factoring-randomized'||record.rateConstant!==undefined||record.kExponent!==undefined||record.overhead!==undefined)return record.bound;
 const kappa=board.slug==='integer-multiplication'||board.slug==='exact-dft';
 // Toward the weaker bound: down on a higher-is-better board (kappa, 3-SAT alpha), up otherwise.
 const higher=kappa||board.direction==='higher';
 const up=!higher;
 const same=(a:string,b:string)=>{const [an,ad='1']=a.split('/'),[bn,bd='1']=b.split('/');return BigInt(an)*BigInt(bd)===BigInt(bn)*BigInt(ad);};
 const others=board.records.filter(r=>!same(r.score,record.score));
 const shown=(score:string,digits:number)=>directedDecimal(score,up,kappa?{sig:digits}:{places:digits});
 let digits=Math.min(up?Math.max(minDigits,4):minDigits,displayDigits.table);
 // A saving shows the digits of the site's table (Lead, 2026-11-02, after DFT posts of 0.00302 and 0.00312 for the
 // site's 3.0201659e-3 and 3.1278099e-3): boundPrecision, the fewest digits that keep every score of the board apart.
 // The site rounds a saving down too. When the board is pinned at the cap (old rows that agree for 20+ digits, #5270)
 // the post keeps the rule below, so it does not show 20 digits.
 if(kappa){const site=boundPrecision(board.records.map(r=>r.score),true);if(site<displayDigits.table)digits=Math.max(digits,site);}
 while(digits<displayDigits.table&&others.some(r=>shown(r.score,digits)===shown(record.score,digits)))digits++;
 return withFactor(board.slug,plainBound(board.slug,record.score,record.relation,digits,shown(record.score,digits)),record.factor);
}
// The bound text of a post on an Other bounds board (Lead, 2026-12-02, replaces the rounding rule of 2026-10-24): every
// post (New claim, New record, Record verified) shows the bound as the row displays it on the board. The Catalan #235
// post "μ(G) ≤ 269.782" read worse than the earlier posts of 269.781962 and 269.78126371055721. The one exception is the
// safety net in plan: when that text equals a live post of the board (X refuses an identical text; the #62 post of
// 2026-10-24 got a 403 that way), places > 0 shows the score with that many decimal places, toward the weaker bound
// (up on a lower-is-better board, down on a higher-is-better one). The bound stays as it is when there is no direction,
// no plain decimal display in the bound, or a score that is not a number.
export function otherPostBound(board:FeedBoard,record:FeedRecord,places=0):string {
 const display=record.display,value=ratio(record.score);
 if(!places||!board.direction||!display||!value||!/^\d+\.\d+$/.test(display)||record.bound.split(display).length!==2)return record.bound;
 const text=directedDecimal(`${value[0]}/${value[1]}`,board.direction==='lower',{places:Math.min(places,displayDigits.table)});
 return record.bound.replace(display,text.includes('.')?text:text+'.0');
}
// A plain-text form of a site bound (KaTeX source) for Discord and X posts.
export function plainTex(tex:string):string {
 let s=tex.replace(/\{,\}/g,',');
 s=s.replace(/\\[,;:!]/g,' '); // TeX thin spaces are spacing, not punctuation
 // Delimiter size commands only scale the next delimiter: \exp\bigl(O(n)\bigr) is 'exp(O(n))' (sparse squares).
 s=s.replace(/\\(?:[bB]igg?[lr]?|left|right)(?![A-Za-z])\s*/g,'');
 for(let i=0;i<3;i++){
  s=s.replace(/\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}/g,(all,a,b)=>`${/^[\w.]+$/.test(a)?a:'('+a+')'}/${/^[\w.]+$/.test(b)?b:'('+b+')'}`);
  s=s.replace(/\\mathbb\{([^{}]*)\}/g,' $1').replace(/\\(?:text|mathrm|operatorname|mathbf|mathit)\{([^{}]*)\}/g,'$1');
  // A space only after a letter or digit: 8d\sqrt{n} is '8d sqrt(n)', 777-\sqrt{1081} is '777-sqrt(1081)'.
  s=s.replace(/\\sqrt\{([^{}]*)\}/g,(all,x,at,text)=>(/[A-Za-z0-9]/.test(text[at-1]??'')?' ':'')+`sqrt(${x})`);
 }
 s=s.replace(/\\sqrt\s*([A-Za-z0-9])/g,' sqrt($1)').replace(/\\lfloor\s*/g,' floor(').replace(/\s*\\rfloor/g,')');
 const symbols:Record<string,string>={le:'≤',leq:'≤',ge:'≥',geq:'≥',approx:'≈',cdot:'·',times:' × ',theta:'θ',kappa:'κ',mu:'μ',eta:'η',gamma:'γ',sigma:'σ',dagger:'†',
  varepsilon:'ε',epsilon:'ε',infty:'∞',lt:'<',gt:'>'};
 // A command name right after a letter or digit keeps a space: n\log n is 'n log n', not 'nlog n'.
 s=s.replace(/\\([A-Za-z]+)( ?)/g,(all,w,space,at,text)=>w in symbols?symbols[w]:(/[A-Za-z0-9]/.test(text[at-1]??'')?' ':'')+w+space);
 // A star exponent needs no caret: \kappa^{*} is 'κ*' (critical-line zeros, verifier #330).
 s=s.replace(/\^\{\*\}/g,'*');
 // Innermost first, so a nested exponent keeps its grouping: ^{1-2^{-38}} is ^(1-2^(-38)).
 for(let before='';before!==s;){before=s;s=s.replace(/([_^])\{([^{}]*)\}/g,(all,op,e)=>op+(/^[\w.]+$/.test(e)?e:'('+e+')'));}
 s=s.replace(/[{}\\]/g,'');
 return s.replace(/\s*(≤|≥|≈|<|>|=)\s*/g,' $1 ').replace(/\(\s+/g,'(').replace(/\s+\)/g,')').replace(/\s+/g,' ').trim();
}
// An Other bounds row (src/lib/other-bounds.json) as a feed board. Its slug is 'other-<slug>',
// so it never meets a Big O slug. A claim's id is its author handle and exact value (and factor): a later
// date edit keeps the id. The leader is the row's newest claim by its best author, or an equal claim with a higher evidence level (other-leader.ts).
export interface OtherClaim {handle:string; value:string; display:string; bound:string; evidence:string; date:string; authors:{name:string}[]; refiledBy?:string; attained?:boolean; factor?:string}
export interface OtherRow {slug:string; name:string; bestHandle:string; claims:OtherClaim[]; direction?:string}
export function otherFeedBoard(row:OtherRow):FeedBoard {
 // The factor is a part of the id: one author can have two bounds at one value, and only one of them leads.
 const id=(c:OtherClaim)=>c.handle+':'+c.value+(c.factor!==undefined?' '+c.factor:'');
 const level=(e:string)=>evidenceLevels.some(l=>l.id===e)?evidenceName(e as typeof evidenceLevels[number]['id']):'Claimed';
 const leader=otherBoundLeader(row);
 return {slug:'other-'+row.slug,name:row.name,url:`https://bigospeedrun.com/other/${row.slug}`,leader:leader?id(leader):null,table:'other-bounds',...(row.direction==='lower'||row.direction==='higher'?{direction:row.direction}:{}),
  records:row.claims.map(c=>({id:id(c),score:c.value,relation:c.attained===false||c.display.startsWith('<')?'strict-upper-bound':'attained',evidence:level(c.evidence),
   authors:c.authors.map(a=>a.name),...(c.refiledBy?{refiledBy:c.refiledBy}:{}),bound:plainTex(c.bound),...(c.display?{display:c.display}:{}),...(c.factor!==undefined?{factor:c.factor}:{})}))};
}
const isOther=(slug:string)=>slug.startsWith('other-');
export const HOLD_LIMIT=24*60*60*1000;
// A Claimed exact DFT row above 1/2 contradicts the lower bound that closed the race (closed-boards.ts). It never posts as a
// claim, also after the hold limit and without our check; once it is Lean Verified it posts once (Lead, 2026-12-30).
const claimsAboveLowerBound=(board:FeedBoard,record:FeedRecord):boolean=>
 board.slug==='exact-dft'&&record.evidence==='Claimed'&&compare(record.score,'1/2')>0;
// Claimed rows that wait for our own Lean run (Lead, 2026-12-31): no post as a claim, also after the hold limit. When the same row
// is Lean Verified, it posts once, as a new record.
const waitsForOurRun=(record:FeedRecord):boolean=>record.evidence==='Claimed'&&record.id==='mvp593-sharp-multitape-224c1fe8';
// The key of a row: its third key when it has one (thirdKeyText: the c of L_N[theta, c], the C of a DFT rate row, or
// "k attained 5/2" / "k endpoint 5/2" for a DFT k row, the bound text of an overhead, the text of a factor). Rows before the k key keep their keys.
function identity(board:FeedBoard,record:FeedRecord):string {const third=thirdKeyText(record);return JSON.stringify([board.slug,record.id,record.score,record.relation,...(third!==undefined?[third]:[])]);}
function eventKey(board:FeedBoard,record:FeedRecord):string {return identity(board,record)+':'+(record.evidence==='Lean Verified'?'lean':'record');}
function clean(text:string):string {return text.replace(/[<>@]/g,' ').replace(/\s+/g,' ').trim();}
function discordText(text:string):string {return text.replace(/[\\`*_~|[\]()]/g,'\\$&');}
// recordRow false: a directed-sssp row that is no record (isRecordRow) and gains Lean Verified. Nil's words in the X
// correction of 2026-11-06: "a new Lean Verified bound".
function headline(record:FeedRecord,newRecord:boolean,recordRow=true):string {
 if(!recordRow)return 'New Lean Verified bound';
 return newRecord?(record.evidence==='Claimed'?'New claim':'New record'):'Record verified';
}
export function message(board:FeedBoard,record:FeedRecord,newRecord=true,recordRow=true):string {
 const names=record.authors.map(clean).filter(Boolean);
 const joined=names.length<2?names.join(''):names.slice(0,-1).join(', ')+' and '+names.at(-1);
 const authors=discordText(joined.slice(0,500)||'Unknown author');
 const refiled=record.refiledBy?` | ${discordText(clean(record.refiledBy).slice(0,120))}`:'';
 return `**${headline(record,newRecord,recordRow)}** | **${discordText(clean(board.name))}** | \`${record.bound}\` | by ${authors}${refiled} | ${record.evidence} | [${board.url.replace(/^https?:\/\//,'')}](${board.url})`;
}
// Count each URL as X's fixed 23 characters; count Unicode code points elsewhere.
export function xPostLength(text:string):number {
 return Array.from(text.replace(/https?:\/\/\S+/g,'x'.repeat(23))).length;
}
export function xMessage(board:FeedBoard,record:FeedRecord,newRecord=true,recordRow=true):string {
 return `${headline(record,newRecord,recordRow)}!\n\nProblem: ${board.name}\n${newRecord?'New value':'Value'}: ${record.bound}\n${xCredit(record)}`;
}
// The lines of an X post after the value: players, refiler, status.
function xCredit(record:FeedRecord):string {
 const names=record.authors.map(name=>name.replace(/[\r\n\t]+/g,' ').trim());
 const status=record.evidence==='Claimed'?'Claimed (not verified)':record.evidence;
 return `${names.length>1?'Players':'Player'}: ${names.join(', ')||'Unknown author'}\n${record.refiledBy?record.refiledBy.replace(/[\r\n\t]+/g,' ').trim()+'\n':''}Status: ${status}`;
}
// The posts that X may get now. A post that went out without the note of its submission waits for it, then gets the credit lines of the
// row as it is now: its Discord post can hold another name. One that a later new value of its race, or a later post of the same row, has
// overtaken is out of date: `stale`. "Record verified" for another row does not overtake it.
export function xReady(posts:RecordPost[],snapshot:FeedSnapshot,notes:DirectNotes):{posts:RecordPost[];waiting:Set<string>;stale:Set<string>} {
 const waiting=new Set<string>(),stale=new Set<string>();
 const slugOf=(post:RecordPost)=>(JSON.parse(post.key.slice(0,post.key.lastIndexOf(':'))) as string[])[0];
 const idOf=(post:RecordPost)=>(JSON.parse(post.key.slice(0,post.key.lastIndexOf(':'))) as string[])[1];
 return {waiting,stale,posts:posts.map((post,index)=>{
  if(!post.unconfirmed)return post;
  const board=snapshot.boards.find(b=>b.slug===slugOf(post));
  const record=board?.records.find(r=>eventKey(board,r)===post.key);
  const overtakes=(later:RecordPost)=>/^New value: /m.test(later.x_text)||idOf(later)===idOf(post);
  if(posts.slice(index+1).some(later=>!later.deleted_at&&slugOf(later)===slugOf(post)&&overtakes(later)))stale.add(post.key);
  const head=post.x_text.match(/^[\s\S]*?^(?:New value|Value): .*\n/m)?.[0];
  if(!record||!head||!creditConfirmed(record.id,notes)){waiting.add(post.key);return post;}
  return {...post,x_text:head+xCredit(record)};
 })};
}
// The row leads its board: the leader, or on the directed-sssp board a frontier row.
const leads=(board:FeedBoard,id:string)=>board.frontier?board.frontier.includes(id):id===board.leader;
// The row may post as a record: every row that leads, but on the directed-sssp board only its record rows.
const isRecordRow=(board:FeedBoard,id:string)=>!board.frontier||(board.recordRows??[]).includes(id);
export function baseline(snapshot:FeedSnapshot):FeedState {
 const reserved:string[]=[];
 for(const board of snapshot.boards)for(const r of board.records)if(leads(board,r.id)||r.evidence==='Lean Verified')reserved.push(eventKey(board,r));
 return {schema_version:1,snapshot,reserved};
}
// Accepted posts retain the original event key; omit only the submission ID for deduplication. The third key as it ranks:
// a DFT rate C rounded up (rateRounded), so a row with the same rounded C as a posted one does not post again; a DFT k
// exactly (Lead, 2026-12-16), so only the same k and relation is the same bound. The event key keeps the exact value.
function postedBoundKey(key:string):string {
 const split=key.lastIndexOf(':');
 const [slug,,score,relation,third]=JSON.parse(key.slice(0,split)) as string[];
 const rank=third===undefined||slug.split('/')[0]!=='exact-dft'||third.startsWith('k ')?third:rateRounded(third);
 return JSON.stringify([slug,score,relation,key.slice(split+1),...(rank!==undefined?[rank]:[])]);
}
// The value a post showed: its X 'New value' or 'Value' line, else the bound in the Discord text.
function postedValue(post:Partial<RecordPost>):string|undefined {
 return post.x_text?.match(/^(?:New value|Value): (.*)$/m)?.[1]??post.text?.match(/`([^`]*)`/)?.[1];
}
// A score as a fraction: 'n', 'n/d' or a decimal 'n.m'. null for any other text.
function ratio(score:string):[bigint,bigint]|null {
 const fraction=score.match(/^(\d+)\/(\d+)$/),decimal=score.match(/^(\d+)(?:\.(\d+))?$/);
 if(fraction&&BigInt(fraction[2])>0n)return [BigInt(fraction[1]),BigInt(fraction[2])];
 if(decimal)return [BigInt(decimal[1]+(decimal[2]??'')),10n**BigInt((decimal[2]??'').length)];
 return null;
}
// Two rows of one board have the same bound: an equal score (exact value, or the same "D ; T" point on the directed-sssp
// board), the same relation and the same third key as it ranks (sameRankKey: a rate C rounded up to 4 decimals, Nil, Ask
// 4e460e8c; a k exactly, with the same k relation, Lead, 2026-12-16). A score that is not a number compares as text.
function sameBound(board:FeedBoard,a:FeedRecord,b:FeedRecord):boolean {
 if(a.relation!==b.relation||!sameRankKey(a,b))return false;
 if(board.frontier){const x=parse(a.score),y=parse(b.score);return x.length===y.length&&lexCmp(x,y)===0;}
 const x=ratio(a.score),y=ratio(b.score);
 return x&&y?x[0]*y[1]===y[0]*x[1]:a.score===b.score;
}
// Is the score of row a better than that of b by the direction of the board? Both scores are numbers. At an equal score: an attained
// row beats an open endpoint, then the better third key (constantOrder: a DFT k row first, then the lower c of L_N[theta, c] or C of
// a DFT rate row).
function betterRow(board:FeedBoard,a:FeedRecord,b:FeedRecord):boolean {
 const [an,ad]=ratio(a.score)!,[bn,bd]=ratio(b.score)!,x=an*bd,y=bn*ad;
 if(x!==y)return board.direction==='higher'?x>y:x<y;
 if(a.relation!==b.relation)return a.relation==='attained';
 return constantOrder(a,b,board.direction==='higher')>0;
}
// The Lean Verified row of the board that is ahead of this one, whoever its authors are, or undefined when this row is the best Lean
// Verified row (Lead, 2027-01-01, after verifier #476 and #479: one refresh gave two posts of one race, the second for a row that was
// never the best). Of equal rows, the leader is ahead, then one that was Lean Verified in the saved state, then the first of the board.
// A board without direction, or a score that is not a number, compares nothing.
function betterLean(board:FeedBoard,old:FeedBoard|undefined,record:FeedRecord):FeedRecord|undefined {
 if(!board.direction||!ratio(record.score))return undefined;
 const wasLean=(r:FeedRecord)=>old?.records.some(x=>identity(old,x)===identity(board,r)&&x.evidence==='Lean Verified')??false;
 const place=(r:FeedRecord)=>leads(board,r.id)?-2:wasLean(r)?-1:board.records.indexOf(r);
 const ahead=(a:FeedRecord,b:FeedRecord)=>betterRow(board,a,b)||!betterRow(board,b,a)&&place(a)<place(b);
 return board.records.filter(r=>r!==record&&r.evidence==='Lean Verified'&&ratio(r.score)&&ahead(r,record)).reduce<FeedRecord|undefined>((best,r)=>!best||ahead(r,best)?r:best,undefined);
}
// Burst of sharpenings (darkhipo's average-sensitivity rounds #60-#63, 2026-10-24, Lead): rows of one board with the
// exact same author list that gain Lean Verified post only the best by the board's direction. Returns the event keys
// of the others, which are reserved without a post. Two cases: (1) in one pass, only the best of the rows that gain
// Lean Verified posts; (2) a row that gains Lean Verified does not post when a row with the same author list was
// already Lean Verified in the saved state and is at least as good (so a late row of a burst posts nothing).
// Only rows that would post count as gaining (not reserved, not announced). A board without direction, or a score
// that is not a number, supersedes nothing.
function superseded(board:FeedBoard,old:FeedBoard|undefined,reserved:Set<string>,announced:Set<string>):Set<string> {
 const result=new Set<string>();
 if(!board.direction)return result;
 const wasLean=(record:FeedRecord)=>old?.records.find(r=>identity(old,r)===identity(board,record))?.evidence==='Lean Verified';
 const groups=new Map<string,FeedRecord[]>();
 const existing=new Map<string,FeedRecord[]>();
 for(const record of board.records){
  if(record.evidence!=='Lean Verified')continue;
  const group=JSON.stringify(record.authors);
  if(wasLean(record)){existing.set(group,[...(existing.get(group)??[]),record]);continue;}
  const key=eventKey(board,record);
  if(reserved.has(key)||announced.has(postedBoundKey(key)))continue;
  groups.set(group,[...(groups.get(group)??[]),record]);
 }
 const better=(a:FeedRecord,b:FeedRecord)=>betterRow(board,a,b);
 // At least as good: b is not better. An open endpoint is worse than an attained row of the same score, so the exact bound of
 // the same authors is a new result and posts; the reverse does not, whatever the third key of the open row (2026-12-31).
 const atLeastAsGood=(a:FeedRecord,b:FeedRecord)=>!better(b,a);
 for(const [group,gaining] of groups){
  const prior=(existing.get(group)??[]).filter(r=>ratio(r.score));
  let rows=gaining.filter(r=>ratio(r.score));
  if(rows.length<gaining.length&&gaining.length>1)continue;
  for(const record of rows)if(prior.some(p=>atLeastAsGood(p,record)))result.add(eventKey(board,record));
  rows=rows.filter(r=>!result.has(eventKey(board,r)));
  if(rows.length<2)continue;
  // The best score; at an equal score an attained row beats an open endpoint, then the first row stays.
  let best=0;
  for(let i=1;i<rows.length;i++)if(better(rows[i],rows[best]))best=i;
  rows.forEach((record,i)=>{if(i!==best)result.add(eventKey(board,record));});
 }
 return result;
}
// A row with an overhead posts only when its number is at least 10% below the reference of its shape (Nil, Ask 7fbff652,
// 2026-12-31); a row of a new shape always posts. The scores of the matrix multiplication board are all 9/4, so the 0.1% rule for
// scores cannot apply. The reference is the best posted bound of the shape that a row of the board still has (a withdrawn result
// is no reference). With no such post it is the first Lean Verified row of the shape, which has the largest number, because the
// verifier runs only a better bound. The same proof sent again in a new shape stays silent by hand (FeedState.silent).
// A factor behind a power (3SUM) has the same rule among the rows of its own power.
function smallOverheadStep(board:FeedBoard,record:FeedRecord,live:Pick<RecordPost,'key'>[]):boolean {
 const field=record.factor===undefined?'overhead':'factor',own=record[field],higher=board.direction==='higher',step=(a:string,b:string)=>field==='factor'?factorStep(a,b,higher):overheadStep(a,b);
 if(own===undefined)return false;
 const sameShape=(text:string|undefined):string[]=>text!==undefined&&step(own,text)!==undefined?[text]:[];
 const atPower=board.records.filter(r=>r.score===record.score),onBoard=new Set(atPower.map(r=>r[field]));
 const posted=live.map(post=>JSON.parse(post.key.slice(0,post.key.lastIndexOf(':'))) as (string|undefined)[]).filter(([slug,,score,,third])=>slug===board.slug&&score===record.score&&onBoard.has(third)).flatMap(([,,,,third])=>sameShape(third));
 const verified=atPower.filter(r=>r.id!==record.id&&r.evidence==='Lean Verified').flatMap(r=>sameShape(r[field])).sort((a,b)=>constantOrder({[field]:a},{[field]:b},higher));
 // The largest number of the shape among the Lean Verified rows is the first in this order.
 const references=posted.length?posted:verified.slice(0,1);
 return references.some(text=>step(own,text)==='small');
}
export function plan(previous:FeedState,snapshot:FeedSnapshot,posts:(Pick<RecordPost,'key'>&Partial<RecordPost>)[]=[],now=Date.now(),notes?:DirectNotes):{state:FeedState;messages:FeedMessage[]} {
 const reserved=new Set(previous.reserved),messages:FeedMessage[]=[];
 // A deleted post (Lead, 2026-10-24, after #5270) says nothing public any more, so it is no announcement.
 // It still counts for the 3 h throttle below: the post did reach its channel for a while.
 const live=posts.filter(post=>!post.deleted_at);
 const announced=new Set(live.map(post=>postedBoundKey(post.key)));
 // Shown values have a display cap, so a new leader can show the same value as the last
 // post for its board. That post would say nothing new, and X refuses it as a duplicate.
 const lastValue=new Map<string,string>();
 for(const post of live){const value=postedValue(post);if(value)lastValue.set(JSON.parse(post.key.slice(0,post.key.lastIndexOf(':')))[0],value)}
 const deferred=new Map((previous.deferred??[]).map(entry=>[entry.key,entry]));
 // The throttle group: on a Big O board, the board and its exact author list (3 hours from
 // that group's last accepted post); on an Other bounds board, the board alone (at most one
 // post per race every 3 hours, whoever leads).
 const authorKey=(slug:string,authors:string[])=>isOther(slug)?JSON.stringify([slug]):JSON.stringify([slug,authors]);
 const lastAccepted=new Map<string,number>();
 for(const post of posts){
  const at=Date.parse(post.posted_at??'');
  if(!Number.isFinite(at))continue;
  const [slug,id,score,relation]=JSON.parse(post.key.slice(0,post.key.lastIndexOf(':'))) as string[];
  const oldRecord=[...previous.snapshot.boards,...snapshot.boards].filter(b=>b.slug===slug).flatMap(b=>b.records).find(r=>r.id===id&&r.score===score&&r.relation===relation);
  const authorLine=post.x_text?.match(/^Players?: (.*)$/m)?.[1];
  const authors=post.authors??(authorLine?authorLine.split(', '):oldRecord?.authors)??(isOther(slug)?[]:undefined);
  if(!authors)continue;
  const group=authorKey(slug,authors);
  lastAccepted.set(group,Math.max(lastAccepted.get(group)??-Infinity,at));
 }
 for(const board of snapshot.boards){
  const old=previous.snapshot.boards.find(b=>b.slug===board.slug);
  // An Other bounds board seen for the first time is seeded, as the baseline does: its
  // current leader and Lean records are reserved and nothing posts. Only later leaders post.
  // The directed-sssp board too: its race-start rows post nothing (the announcement covers them). So does a board that carries
  // another model's rows (the randomized APSP board, Lead 2026-11-20): its launch post is made by hand.
  if(!old&&(isOther(board.slug)||board.frontier||board.carried)){
   for(const r of board.records)if(leads(board,r.id)||r.evidence==='Lean Verified')reserved.add(eventKey(board,r));
   continue;
  }
  const lesser=superseded(board,old,reserved,announced);
  for(const record of board.records){
   // A carried row posts on its own board (it is a result of the other model); here it only ranks.
   if(board.carried?.includes(record.id))continue;
   const prior=old?.records.find(r=>identity(old,r)===identity(board,record));
   const oldLeader=old?.records.find(r=>r.id===old.leader);
   // On the directed-sssp board: a row that becomes a frontier row; a row that gains Lean Verified posts only while it is one.
   // Of equal bounds the higher evidence level leads (Nil, 2026-11-04): a row that takes the lead with the bound of the old
   // leader (or of an old frontier row) that is still on the board is no new record. A Lean Verified one posts once as
   // "Record verified" (gainedLean). A row that replaces a removed leader with its bound stays a new leader, as before.
   const tie=(r:FeedRecord)=>identity(old!,r)===identity(board,record)||sameBound(board,r,record)&&board.records.some(x=>identity(board,x)===identity(old!,r));
   const recordRow=isRecordRow(board,record.id);
   const newLeader=board.frontier?leads(board,record.id)&&recordRow&&!(old?.records.some(r=>leads(old,r.id)&&tie(r))):
    record.id===board.leader&&(!oldLeader||!tie(oldLeader));
   const gainedLean=record.evidence==='Lean Verified'&&prior?.evidence!=='Lean Verified'&&(!board.frontier||leads(board,record.id));
   const key=eventKey(board,record);
   if(lesser.has(key)){reserved.add(key);deferred.delete(key);continue;}
   if(previous.silent?.includes(record.id)){
    for(const k of [key,identity(board,record)+':record']){reserved.add(k);deferred.delete(k);}
    continue;
   }
   // A post that waits for its credit note (below). Its row can have lost the lead since, and it gained Lean Verified in an earlier pass.
   const credit=deferred.get(key)?.credit;
   const gained=gainedLean||credit!==undefined&&record.evidence==='Lean Verified'&&(!board.frontier||leads(board,record.id));
   const waiting=leads(board,record.id)&&recordRow&&deferred.has(key)&&credit?.isNew!==false;
   // A claim that did not post yet because of a hold or the wait for its note (below), and now leads with Lean Verified, posts once, as a
   // new record.
   const claim=deferred.get(identity(board,record)+':record');
   const held=leads(board,record.id)&&recordRow&&key!==identity(board,record)+':record'&&(claim?.hold===true||claim?.credit!==undefined);
   // Rows imported from prove2.me (data/prove2me_import.py) are old results. When its
   // LEAN_VERIFIED switch flips, a row that does not lead its board posts nothing.
   if(gainedLean&&!newLeader&&!waiting&&record.id.startsWith('prove2me-')&&!leads(board,record.id)){reserved.add(key);continue;}
   // A row that gains Lean Verified behind another author's better Lean Verified row posts nothing (betterLean). It waits as a
   // 'lesser' entry as long as the better row has not posted: if the better row goes away first, this one posts after all.
   const freed=deferred.get(key)?.lesser===true;
   if((gained||freed)&&!leads(board,record.id)&&!reserved.has(key)&&betterLean(board,old,record)){
    deferred.set(key,{key,slug:board.slug,authors:record.authors,lesser:true});
    const claimKey=identity(board,record)+':record';
    if(deferred.delete(claimKey))reserved.add(claimKey);
    continue;
   }
   if((newLeader||gained||waiting||held||freed)&&!reserved.has(key)){
    const boundKey=postedBoundKey(key);
    if(announced.has(boundKey)){reserved.add(key);deferred.delete(key);continue;}
    const verifiedUpgrade=gained&&announced.has(postedBoundKey(identity(board,record)+':record'));
    if(!verifiedUpgrade&&smallOverheadStep(board,record,live)){reserved.add(key);deferred.delete(key);continue;}
    const isNew=(newLeader||waiting||held)&&!verifiedUpgrade;
    // Nil, 2026-10-23: a direct submission goes to verification automatically, so its new-leader
    // post waits until verification ends: a pass posts once (above), a failure never posts, and a
    // check still running after HOLD_LIMIT posts as Claimed. The hold is a deferred entry, not a
    // reservation, and is decided again on every plan.
    const hold=record.verification;
    const silentClaim=claimsAboveLowerBound(board,record)||waitsForOurRun(record);
    if(isNew&&(hold||silentClaim)&&record.evidence==='Claimed'){
     if(hold?.state==='failed'){reserved.add(key);deferred.delete(key);continue;}
     const since=Date.parse(hold?.since??'');
     // A held submission (a suspected copy under review) never posts as a claim; after approval it
     // gains Lean Verified and posts once as a new record.
     if(silentClaim||hold?.state==='held'||!Number.isFinite(since)||now-since<HOLD_LIMIT){deferred.set(key,{key,slug:board.slug,authors:record.authors,hold:true});continue;}
    }
    // Digits: an Other bounds post shows the bound as the row displays it (otherPostBound, Lead, 2026-12-02). Safety net:
    // when the text equals a live post of the board, one more digit each round; if no round gives a new text, nothing
    // posts (X refuses an identical text; the #62 post of 2026-10-24 got a 403 that way).
    const build=(extra:number)=>{
     const places=extra&&record.display?.includes('.')?record.display.split('.')[1].length+extra:0;
     const row={...record,bound:isOther(board.slug)?otherPostBound(board,record,places):postBound(board,record,3+extra)};
     return {row,content:message(board,row,isNew,recordRow),x_text:xMessage(board,row,isNew,recordRow)};
    };
    let built=build(0);
    const boardPosts=live.filter(post=>JSON.parse(post.key.slice(0,post.key.lastIndexOf(':')))[0]===board.slug);
    const taken=(m:{content:string;x_text:string})=>boardPosts.some(post=>post.text===m.content||post.x_text===m.x_text);
    for(let extra=1;extra<=displayDigits.table&&taken(built);extra++)built=build(extra);
    if(taken(built)){reserved.add(key);deferred.delete(key);continue;}
    const posted=built.row;
    if(isNew&&lastValue.get(board.slug)===posted.bound){reserved.add(key);deferred.delete(key);continue;}
    // The note of the submission must be there first (post-credit.ts). The wait is a deferred entry, as the hold above.
    const unconfirmed=notes!==undefined&&!creditConfirmed(record.id,notes);
    const wait=unconfirmed?credit??{since:new Date(now).toISOString(),isNew}:undefined;
    if(wait&&now-Date.parse(wait.since)<CREDIT_LIMIT){
     deferred.set(key,{key,slug:board.slug,authors:record.authors,credit:{...wait,isNew}});continue;
    }
    const group=authorKey(board.slug,record.authors);
    if(isNew&&now-(lastAccepted.get(group)??-Infinity)<3*60*60*1000){
     deferred.set(key,{key,slug:board.slug,authors:record.authors,...(wait?{credit:wait}:{})});continue;
    }
    reserved.add(key);deferred.delete(key);
    if(!isNew){
     const claimKey=identity(board,record)+':record';
     if(deferred.delete(claimKey))reserved.add(claimKey);
    }
    if(isNew){
     // A Lean Verified row that waits for its note stays: betterLean decides about it in each pass.
     for(const [oldKey,entry] of deferred)if(authorKey(entry.slug,entry.authors)===group&&!(entry.credit&&oldKey.endsWith(':lean'))){
      reserved.add(oldKey);deferred.delete(oldKey);
     }
    }
    messages.push({key,content:built.content,x_text:built.x_text,authors:record.authors,...(board.table?{table:board.table}:{}),...(unconfirmed?{unconfirmed:true as const}:{})});
   }
  }
  // A wait for a note ends with its event: the row left the board or changed, a claim lost the lead or a row the frontier (a later lead
  // defers it again), or its key was reserved by hand (a silent row).
  for(const [key,entry] of deferred){
   if(!entry.credit||entry.slug!==board.slug)continue;
   const record=board.records.find(r=>eventKey(board,r)===key);
   if(!record||reserved.has(key)||(record.evidence==='Claimed'||board.frontier)&&!leads(board,record.id))deferred.delete(key);
  }
  // The better row has posted, or never posts (a reserved key, or a carried row): the lesser row does not wait any more.
  for(const record of board.records){
   const key=eventKey(board,record);
   if(!deferred.get(key)?.lesser)continue;
   const ahead=betterLean(board,old,record);
   if(ahead&&(reserved.has(eventKey(board,ahead))||board.carried?.includes(ahead.id))){reserved.add(key);deferred.delete(key);}
  }
 }
 return {state:{schema_version:1,snapshot,reserved:[...reserved],...(deferred.size?{deferred:[...deferred.values()]}:{}),...(previous.silent?{silent:previous.silent}:{})},messages};
}

const otherBoundsColor=0x64748B;
export const discordRecordColors:Readonly<Record<string,number>>={
 'integer-multiplication':0xF59E0B,
 'matrix-multiplication':0x8B5CF6,
 'exact-dft':0x06B6D4,
 '3sum':0x22C55E,
 'apsp':0xEF4444,
 'subset-sum':0x3B82F6,
 '3sat':0xEC4899,
 'integer-factoring':0x84CC16,
 'integer-factoring-randomized':0x14B8A6,
};
// The webhook of each table's records channel: #records-big-o and #records-other-bounds.
const validWebhook=(url:string|undefined)=>/^https:\/\/discord\.com\/api\/webhooks\/\d+\/[A-Za-z0-9_-]+$/.test(url??'');
// data/discord-unsent.json: each planned post that Discord has not confirmed, by event key. The plan writes it as 'unknown, reserved
// before send', a confirmed post leaves it. What stays is lost without an alert, because a reserved event is never sent again: the
// dead-man check (watch repo, record-posts) tells the lead, who sends it by hand (scripts/discord-records.md; Lead, 2026-12-30).
export interface UnsentPost {status:'unknown'|'failed'; at:string; reason:string; code?:number; text:string; x_text?:string; authors?:string[]; table?:FeedTable; unconfirmed?:true}
export type UnsentLog=Record<string,UnsentPost>;
type SendState=Pick<UnsentPost,'status'|'reason'|'code'>;
export const unsentPost=(entry:FeedMessage,at:string,state:SendState={status:'unknown',reason:'reserved before send'}):UnsentPost=>
 ({...state,at,text:entry.content,...(entry.x_text?{x_text:entry.x_text}:{}),...(entry.authors?{authors:entry.authors}:{}),...(entry.table?{table:entry.table}:{}),...(entry.unconfirmed?{unconfirmed:true as const}:{})});
export async function deliver(webhook:string,messages:FeedMessage[],send:typeof fetch=fetch,onAccepted?:(entry:FeedMessage)=>void,otherWebhook?:string,onUnsent?:(entry:FeedMessage,state:SendState)=>void):Promise<{sent:number;failed:number}> {
 if(!validWebhook(webhook))throw new Error('Missing or invalid records webhook');
 if(messages.some(m=>m.table==='other-bounds')&&!validWebhook(otherWebhook))throw new Error('Missing or invalid Other bounds records webhook');
 let sent=0,failed=0,logFailed=false;
 for(const entry of messages){
  let accepted=false;
  const target=entry.table==='other-bounds'?otherWebhook!:webhook;
  const unsent=(state:SendState)=>{try{onUnsent?.(entry,state);}catch{logFailed=true;}};
  unsent({status:'unknown',reason:'request outcome unknown'});
  try {
   // Event keys start with the board slug. Unrecognized boards get an uncolored embed.
   const slug=entry.key.match(/^\["([^"]+)"/)?.[1]??'';
   const color=discordRecordColors[slug]??(isOther(slug)?otherBoundsColor:undefined);
   const response=await send(target+'?wait=true',{method:'POST',redirect:'error',signal:AbortSignal.timeout(15000),headers:{'Content-Type':'application/json'},body:JSON.stringify({content:'',embeds:[{description:entry.content,color}],allowed_mentions:{parse:[]}})});
   if(response.ok){sent++;accepted=true;}
   // A 4xx is a refusal. After a 5xx the post can still be in the channel.
   else{failed++;unsent(response.status<500?{status:'failed',reason:'refused',code:response.status}:{status:'unknown',reason:'server error',code:response.status});}
  }catch{failed++;} // Never log a URL, response body or exception containing a secret.
  // Keep sending the reserved batch even if the local acceptance log fails.
  if(accepted&&onAccepted){try{onAccepted(entry);}catch{logFailed=true;}}
 }
 if(logFailed)throw new Error('Discord message log could not be saved');
 return {sent,failed};
}
