import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {breakthroughBar,otherBreakthroughBar,productValue,worseThanBreakthrough,DISCORD_ONLY} from './x-skip.ts';
import {prepare} from './x-posts.ts';
import type {XEntry,XLog} from './x-posts.ts';
import type {FeedSnapshot,FeedBoard} from './records-feed.ts';
const row=(id:string,score:string,authors:string[]=['Alice'])=>({id,score,relation:'attained',evidence:'Claimed',authors,bound:''});
const board=(slug:string,direction:'lower'|'higher',records:FeedBoard['records']):FeedBoard=>({slug,name:slug,url:'',leader:null,records,direction});
const snapshot:FeedSnapshot={schema_version:1,boards:[
 board('subset-sum','lower',[row('subset-sum-2026','49/100',['OpenAI']),row('a-claim','12/25')]),
 board('exact-dft','higher',[row('exact-dft-2026','1/10000000000000',['OpenAI'])]),
 board('3sum','lower',[row('anthropic-2026','2499/1250',['Josh Alman and Virginia Vassilevska Williams','Anthropic'])]),
 board('apsp','lower',[row('anthropic-2026','149971/50000',['Anthropic'])]),
 board('integer-factoring','higher',[row('rudich-rousseau-2026','0',['Isaac Rudich','Louis-Martin Rousseau'])]),
 board('other-catalan','lower',[row('a-claim','1/2')])]};
const lean=(slug:string,id:string,score:string)=>({key:JSON.stringify([slug,id,score,'attained'])+':lean',x_text:`Record verified!\n\nProblem: ${slug}\nValue: x\nPlayer: Bob\nStatus: Lean Verified`});
test('a Lean Verified bound worse than the breakthrough bound has no X post',()=>{
 for(const score of ['3/4','1/2'])assert.match(worseThanBreakthrough(lean('subset-sum','direct-issue-1',score),snapshot)!,/worse than the breakthrough bound 49\/100/);
});
test('a Lean Verified bound equal to or better than the breakthrough bound posts',()=>{
 for(const score of ['49/100','12/25'])assert.equal(worseThanBreakthrough(lean('subset-sum','direct-issue-1',score),snapshot),undefined);
});
test('a higher-is-better board compares the other way',()=>{
 assert.ok(worseThanBreakthrough(lean('exact-dft','direct-pr-1','1/100000000000000'),snapshot));
 assert.equal(worseThanBreakthrough(lean('exact-dft','direct-pr-1','1/10000000000000'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('exact-dft','direct-pr-1','1/1000000000000'),snapshot),undefined);
});
test('an Anthropic race-start row is a bar too (3SUM, APSP): worse is held back, equal or better posts',()=>{
 assert.match(worseThanBreakthrough(lean('3sum','direct-issue-2','9/4'),snapshot)!,/worse than the breakthrough bound 2499\/1250/);
 assert.equal(worseThanBreakthrough(lean('3sum','direct-issue-2','2499/1250'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('3sum','direct-issue-92','96013971/50000000'),snapshot),undefined);
 assert.ok(worseThanBreakthrough(lean('apsp','direct-issue-4','3/1'),snapshot));
 assert.equal(worseThanBreakthrough(lean('apsp','direct-issue-4','149971/50000'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('apsp','direct-issue-4','29/10'),snapshot),undefined);
});
test('boards whose race-start row has another author, other boards and unknown boards are unchanged',()=>{
 assert.equal(worseThanBreakthrough(lean('integer-factoring','direct-issue-5','0'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('other-catalan','direct-issue-3','9/1'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('unknown-board','direct-issue-4','9/1'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('subset-sum','direct-issue-1','3/4'),undefined),undefined);
});
test('a score that is not a rational logs a warning and leaves the post unchanged',t=>{
 const warn=t.mock.method(console,'warn',()=>{});
 assert.equal(worseThanBreakthrough(lean('subset-sum','direct-issue-1','not a score'),snapshot),undefined);
 assert.equal(warn.mock.callCount(),1);
 assert.match(String(warn.mock.calls[0].arguments[0]),/cannot compare the score/);
});
test('only Lean Verified events are held back; a Claimed post is not',()=>{
 const claim={key:JSON.stringify(['subset-sum','x','3/4','attained'])+':record',x_text:'New claim!\n\nStatus: Claimed (not verified)'};
 assert.equal(worseThanBreakthrough(claim,snapshot),undefined);
 // A new-record post of a row that already has Lean Verified (key ends :record) is held back as well.
 assert.ok(worseThanBreakthrough({...claim,x_text:'New record!\n\nStatus: Lean Verified'},snapshot));
 assert.equal(worseThanBreakthrough({key:'not json:lean'},snapshot),undefined);
});
test('prepare logs the skip with its reason, uses no batch slot, and never posts it later',()=>{
 const at='2026-11-02T00:00:00.000Z',worse=lean('subset-sum','direct-issue-94','3/4'),better=lean('subset-sum','direct-issue-9','12/25');
 const skip=(post:{key:string;x_text?:string})=>worseThanBreakthrough(post,snapshot);
 const first=prepare([worse,better],{},at,skip);
 assert.deepEqual(first.batch,[better]);
 assert.equal(first.log[worse.key].status,'skipped');assert.match(first.log[worse.key].reason!,/worse than the breakthrough bound/);
 assert.equal(first.log[better.key].status,'unknown');
 // Even without the rule later (or with another snapshot), the logged entry stays skipped.
 assert.deepEqual(prepare([worse],first.log,at).batch,[]);
 // The first run still baselines everything without calling the rule.
 assert.equal(prepare([worse],undefined,at,skip).log[worse.key].reason,'before API start');
});
test('the real feed names the breakthrough bar of each board from its own data',()=>{
 const real=JSON.parse(readFileSync('data/discord-records.json','utf8')).snapshot as FeedSnapshot;
 assert.deepEqual(breakthroughBar(real,'subset-sum'),{score:'49/100',direction:'lower'});
 assert.equal(breakthroughBar(real,'exact-dft')?.direction,'higher');
 assert.equal(breakthroughBar(real,'3sum')?.score,'2499/1250');
 assert.equal(breakthroughBar(real,'apsp')?.direction,'lower');
 assert.equal(breakthroughBar(real,'integer-factoring'),undefined);
 assert.equal(breakthroughBar(real,'other-catalan'),undefined);
});
test('an Other bounds row: the bar is its Agent breakthrough by OpenAI or Anthropic (Lead, 2026-11-07)',()=>{
 // Prime gaps has a Classic baseline (Polymath, 246); its Agent breakthrough is OpenAI's 186, its first claim by agents.
 assert.deepEqual(otherBreakthroughBar('other-prime-gaps'),{score:'186',direction:'lower',same:'186'});
 assert.match(worseThanBreakthrough(lean('other-prime-gaps','direct-issue-200','246'),snapshot)!,/worse than the breakthrough bound 186/);
 for(const score of ['186','182'])assert.equal(worseThanBreakthrough(lean('other-prime-gaps','direct-issue-200',score),snapshot),undefined);
 // A row with an OpenAI baseline: the baseline is its Agent breakthrough (Snaky: 21 Maker moves; van der Waerden: higher is better).
 assert.deepEqual(otherBreakthroughBar('other-snaky'),{score:'21',direction:'lower',same:'21'});
 assert.ok(worseThanBreakthrough(lean('other-snaky','direct-issue-201','22'),snapshot));
 for(const score of ['21','20'])assert.equal(worseThanBreakthrough(lean('other-snaky','direct-issue-201',score),snapshot),undefined);
 assert.ok(worseThanBreakthrough(lean('other-van-der-waerden','openai','1/200000'),snapshot));
 assert.equal(worseThanBreakthrough(lean('other-van-der-waerden','openai','1/100000'),snapshot),undefined);
 // A Claimed post is not held back; a breakthrough at +infinity (Catalan: every finite bound beats it) or a row whose
 // breakthrough has another author (binary polynomial multiplication: Árpád Csizmadia) gives no bar; no snapshot, no bar.
 assert.equal(worseThanBreakthrough({key:JSON.stringify(['other-prime-gaps','x','246','attained'])+':record',x_text:'Status: Claimed (not verified)'},snapshot),undefined);
 assert.equal(otherBreakthroughBar('other-catalan'),undefined);
 assert.equal(otherBreakthroughBar('other-binary-polynomial-multiplication'),undefined);
 assert.equal(otherBreakthroughBar('other-unknown'),undefined);
 assert.equal(worseThanBreakthrough(lean('other-prime-gaps','direct-issue-200','246'),undefined),undefined);
 // A fixed family list: an Anthropic Agent breakthrough on a Classic-baseline row counts too.
 const fam=[{slug:'row',direction:'higher',baseline:{label:'Classic baseline',value:'1/3',exactValue:'1/3',bound:'',url:'',date:'2020'},
  claims:[{handle:'a',display:'1/2',value:'1/2',date:'2026-10-01T00:00:00Z',agent:true,authors:[{name:'Anthropic (Claude)'}]},
          {handle:'b',display:'2/3',value:'2/3',date:'2026-10-02T00:00:00Z',agent:true,authors:[{name:'OpenAI'}]}]}];
 assert.deepEqual(otherBreakthroughBar('other-row',fam),{score:'1/2',direction:'higher',same:'1/2'});
});
test('fail closed (Lead, 2026-11-08): the Heilbronn Lean Verified 7.21e-237 of verifier #184 is worse than the reviewed xBar',()=>{
 const id='direct-issue-184:x';
 const s184='1/138611120630192845449848501984762489503949180120972521287304259199089718296986575839672803644586516021090063092820239685405507227054093124597541492458051962596474875313132928055153805949190893429472432269634916029759500562026384000100000';
 assert.match(otherBreakthroughBar('other-heilbronn-triangle')!.score,/^2\/62977962658328119330138666876776837106/);
 assert.match(worseThanBreakthrough(lean('other-heilbronn-triangle',id,s184),snapshot)!,/worse than the breakthrough bound about 3\.175714e-236/);
 // A value above the bar posts (1e-235 > 3.18e-236).
 assert.equal(worseThanBreakthrough(lean('other-heilbronn-triangle',id,'1/'+10n**235n),snapshot),undefined);
});
test('a decimal score and an A d^p score compare with the bar; a score that cannot be compared is held back on an Other row',()=>{
 // Block sensitivity: OpenAI's log B/log A, about 2.000252; prove2.me scores are decimals.
 assert.equal(worseThanBreakthrough(lean('other-block-sensitivity','prove2me-2-007','2.007'),snapshot),undefined);
 assert.ok(worseThanBreakthrough(lean('other-block-sensitivity','prove2me-2-0002','2.0002'),snapshot));
 // Contingency tables: by the exponent first, then the constant (98,560 d^126).
 assert.equal(worseThanBreakthrough(lean('other-contingency-tables','a','80{,}000d^{17}'),snapshot),undefined);
 assert.ok(worseThanBreakthrough(lean('other-contingency-tables','a','99{,}000d^{126}'),snapshot));
 // The verifier's own wording in the keys of #370, #381, #438 and #477: each better than the bar. A larger exponent is worse
 // with any constant, and at p = 126 the constant decides. A bare constant has no exponent on another row.
 for(const score of ['20400','10000*d^17','1013211837/1000000*d^17','38630371/250000*d^11','98560*d^126'])
  assert.equal(worseThanBreakthrough(lean('other-contingency-tables','direct-issue-1:'+score,score),snapshot),undefined,score);
 for(const score of ['1*d^127','197121/2*d^126'])
  assert.match(worseThanBreakthrough(lean('other-contingency-tables','direct-issue-1:'+score,score),snapshot)!,/is worse than the breakthrough bound/,score);
 for(const score of ['0*d^17','10000*d^0','10000 d^17','1/0'])
  assert.match(worseThanBreakthrough(lean('other-contingency-tables','a',score),snapshot)!,/cannot be compared/,score);
 assert.match(worseThanBreakthrough(lean('other-haldane-gap','a','\\approx0.2'),snapshot)!,/cannot be compared with the breakthrough bound/);
 // The Lean Verified row of the breakthrough itself (its own value text) is the same bound and posts.
 assert.equal(worseThanBreakthrough(lean('other-critical-line-zeros','anthropic','\\tfrac32-\\tfrac{1}{\\sqrt2}\\cot\\tfrac{1}{\\sqrt2}'),snapshot),undefined);
 // Catalan: OpenAI's bound is +infinity, so every finite bound posts.
 assert.equal(worseThanBreakthrough(lean('other-catalan','a','9999'),snapshot),undefined);
});
test('a hand row "a\\cdot b=c" compares by c (Lead, 2026-12-05, unit-distance grid); a wrong product stays held back',()=>{
 assert.equal(productValue('8\\cdot4=32'),'32');
 assert.equal(productValue('6 \\cdot 5 = 30'),'30');
 assert.equal(productValue('2\\cdot3\\cdot5=30'),'30');
 for(const bad of ['8\\cdot4=33','8\\cdot4','x\\cdot4=32','8\\cdot4=32=33','8\\times4=32','8\\cdot4=032','8\\cdot4.5=36'])assert.equal(productValue(bad),undefined,bad);
 // The bar is OpenAI's Nj = 20 * 5 = 100 (xBar 100), lower is better.
 assert.deepEqual(otherBreakthroughBar('other-unit-distance-grid'),{score:'100',direction:'lower',same:'20\\cdot5=100'});
 assert.equal(worseThanBreakthrough(lean('other-unit-distance-grid','max:6\\cdot5=30','6\\cdot5=30'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('other-unit-distance-grid','rohanarun:8\\cdot4=32','8\\cdot4=32'),snapshot),undefined);
 assert.equal(worseThanBreakthrough(lean('other-unit-distance-grid','openai','20\\cdot5=100'),snapshot),undefined);
 assert.match(worseThanBreakthrough(lean('other-unit-distance-grid','a','20\\cdot6=120'),snapshot)!,/is worse than the breakthrough bound 100/);
 assert.match(worseThanBreakthrough(lean('other-unit-distance-grid','a','8\\cdot4=33'),snapshot)!,/cannot be compared/);
 // No catch-up: the logged Lean Verified 8\cdot4=32 of verifier #256 (skipped before this rule) is never queued again,
 // and no other logged key changes.
 const posts=JSON.parse(readFileSync('data/records-posts.json','utf8')) as XEntry[];
 const log=JSON.parse(readFileSync('data/x-posts.json','utf8')) as XLog;
 const k256=JSON.stringify(['other-unit-distance-grid','rohanarun:8\\cdot4=32','8\\cdot4=32','attained'])+':lean';
 assert.equal(log[k256]?.status,'skipped');
 const {batch,log:next}=prepare(posts.filter(p=>log[p.key]),log,'2026-12-05T20:00:00Z',post=>worseThanBreakthrough(post,undefined));
 assert.deepEqual(batch,[]);
 assert.deepEqual(next[k256],log[k256]);
});
test('a breakthrough by OpenAI or Anthropic without a comparable bar holds back every Lean Verified post',()=>{
 const fam=(extra:object)=>[{slug:'row',direction:'higher',baseline:{value:'\\approx1',exactValue:'\\sqrt2/3',bound:'',url:'',date:'2026'},claims:[],...extra}];
 assert.equal(otherBreakthroughBar('other-row',fam({})),null);
 assert.equal(otherBreakthroughBar('other-row',fam({xBar:{value:'not a rational',source:''}})),null);
 assert.deepEqual(otherBreakthroughBar('other-row',fam({xBar:{value:'47/100',source:''}})),{score:'47/100',direction:'higher',same:'\\sqrt2/3'});
});
test('every Other bounds row with a breakthrough by OpenAI or Anthropic has a comparable bar (add an xBar), Catalan aside',()=>{
 const families=(JSON.parse(readFileSync('src/lib/other-bounds.json','utf8')) as {families:{slug:string}[]}).families;
 const none=families.filter(f=>otherBreakthroughBar('other-'+f.slug)===null).map(f=>f.slug);
 assert.deepEqual(none,[]);
 for(const slug of ['heilbronn-triangle','matroid-prophet','block-sensitivity','haldane-gap','critical-line-zeros','unit-distance-grid','contingency-tables'])
  assert.ok(otherBreakthroughBar('other-'+slug),slug);
});

// Nil, 2026-12-05: the matroid prophet race is too niche for X. Every post of the row (a claim, a Lean Verified upgrade)
// is skipped on X by its key; Discord is not touched. The entries X already posted stay in the log.
test('the matroid prophet row posts to Discord only',()=>{
 assert.ok(DISCORD_ONLY.includes('other-matroid-prophet'));
 const key=JSON.stringify(['other-matroid-prophet','someone:1/1000','1/1000','attained']);
 for(const kind of ['record','lean'])
  assert.match(worseThanBreakthrough({key:key+':'+kind,x_text:kind==='lean'?'Record verified!\n\nStatus: Lean Verified':'New claim!'},undefined)!,/Discord only/);
 assert.equal(worseThanBreakthrough({key:JSON.stringify(['other-snaky','someone:17','17','attained'])+':record',x_text:'New claim!'},undefined),undefined);
 const posts=JSON.parse(readFileSync('data/records-posts.json','utf8')) as XEntry[];
 const log=JSON.parse(readFileSync('data/x-posts.json','utf8')) as XLog;
 const mine=posts.filter(p=>p.key.startsWith('["other-matroid-prophet",'));
 assert.ok(mine.some(p=>log[p.key]?.status==='posted'));
 const {batch,log:next}=prepare(mine,log,'2026-12-05T12:00:00Z',post=>worseThanBreakthrough(post,undefined));
 assert.deepEqual(batch,[]);
 for(const p of mine)assert.deepEqual(next[p.key],log[p.key]);
 const fresh={key:key+':lean',x_text:'Record verified!\n\nStatus: Lean Verified'};
 const after=prepare([...mine,fresh],log,'2026-12-05T12:00:00Z',post=>worseThanBreakthrough(post,undefined));
 assert.deepEqual(after.batch,[]);
 assert.equal(after.log[fresh.key].status,'skipped');
});
