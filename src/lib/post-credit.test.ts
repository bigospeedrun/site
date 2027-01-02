import {test} from 'node:test';
import assert from 'node:assert/strict';
import {plan,baseline,xReady,appendRecordPost,xMessage} from './records-feed.ts';
import type {FeedBoard,FeedRecord,FeedSnapshot,FeedState,RecordPost} from './records-feed.ts';
import {creditConfirmed,CREDIT_LIMIT,NO_ASSISTANCE,SHOW_ASSISTANCE} from './post-credit.ts';
import type {DirectNotes} from './post-credit.ts';
import {prepare} from './x-posts.ts';

const HOUR=60*60*1000,start=Date.parse('2027-01-05T12:00:00Z');
const row=(id:string,score:string,evidence='Lean Verified',authors=['Alice']):FeedRecord=>({id,evidence,score,relation:'attained',authors,bound:`O(n^${score})`});
const board=(leader:string,...records:FeedRecord[]):FeedBoard=>({slug:'apsp',name:'APSP',url:'https://bigospeedrun.com/apsp',leader,records,direction:'lower'});
const snapshot=(b:FeedBoard):FeedSnapshot=>({schema_version:1,boards:[b]});
const base=row('hand','29/10','Claimed',['Bob']),mine=row('direct-issue-500','28/10');
const first=baseline(snapshot(board('hand',base)));
const noted:DirectNotes={'direct-issue-500':{assistance:'OpenAI Codex'}};
// Runs the passes in order and returns the messages of each.
function passes(steps:{at:number;board:FeedBoard;notes?:DirectNotes;posts?:RecordPost[]}[],state:FeedState=first) {
 return steps.map(step=>{const result=plan(state,snapshot(step.board),step.posts??[],start+step.at*HOUR,step.notes??{});state=result.state;return {state,messages:result.messages};});
}

test('which notes confirm a row: the field since #499, any note before, and no note for a claim by hand',()=>{
 assert.equal(creditConfirmed('direct-issue-500',{}),false);
 assert.equal(creditConfirmed('direct-issue-500',{'direct-issue-500':{}}),false);
 assert.equal(creditConfirmed('direct-issue-500:1/88',noted),true);
 assert.equal(creditConfirmed('direct-pr-500',{'direct-pr-500':{assistance:NO_ASSISTANCE}}),true);
 assert.equal(creditConfirmed('direct-issue-5001',noted),false);
 assert.equal(creditConfirmed('direct-issue-475',{'direct-issue-475':{}}),true);
 assert.equal(creditConfirmed('direct-issue-475',{}),false);
 assert.equal(creditConfirmed('phyous:0.392',{}),true);
});

test('a new record waits for its note, posts once in the first pass after it, and does not wait when the note is there',()=>{
 const lead=board('direct-issue-500',base,mine);
 const [a,b,c,d]=passes([{at:0,board:lead},{at:1,board:lead},{at:2,board:lead,notes:noted},{at:3,board:lead,notes:noted}]);
 assert.deepEqual([a,b,c,d].map(p=>p.messages.length),[0,0,1,0]);
 assert.deepEqual(b.state.deferred?.map(e=>e.credit),[{since:new Date(start).toISOString(),isNew:true}],'the wait starts in the first pass');
 assert.match(c.messages[0].content,/New record/);assert.equal(c.messages[0].unconfirmed,undefined);assert.equal(c.state.deferred,undefined);
 assert.equal(passes([{at:0,board:lead,notes:noted}])[0].messages.length,1);
});

test('at the limit the Discord post goes out, marked as unconfirmed, and only once',()=>{
 const lead=board('direct-issue-500',base,mine),limit=CREDIT_LIMIT/HOUR;
 const [a,b,c,d]=passes([{at:0,board:lead},{at:limit-.1,board:lead},{at:limit,board:lead},{at:limit+1,board:lead,notes:noted}]);
 assert.deepEqual([a,b,c,d].map(p=>p.messages.length),[0,0,1,0]);
 assert.equal(c.messages[0].unconfirmed,true);
});

test('the wait keeps the kind of the post: an upgrade of a posted claim stays Record verified',()=>{
 const claim={...mine,evidence:'Claimed'},posts:RecordPost[]=[{key:'["apsp","direct-issue-500","28/10","attained"]:record',text:'t',x_text:'New claim!\n\nProblem: APSP\nNew value: O(n^2.8)\nPlayer: Alice\nStatus: Claimed (not verified)',posted_at:new Date(start-9*HOUR).toISOString(),authors:['Alice']}];
 const state=baseline(snapshot(board('direct-issue-500',base,claim))),lead=board('direct-issue-500',base,mine);
 const [a,b]=passes([{at:0,board:lead,posts},{at:1,board:lead,posts,notes:noted}],state);
 assert.equal(a.messages.length,0);assert.equal(b.messages.length,1);assert.match(b.messages[0].content,/Record verified/);
});

test('a row that loses the lead while it waits: behind a claim it posts as verified, behind a better Lean Verified row it is silent',()=>{
 const waiting={at:0,board:board('direct-issue-500',base,mine)};
 const claim=row('hand-2','27/10','Claimed',['Alice']),behindClaim=board('hand-2',base,mine,claim);
 const [,a,b]=passes([waiting,{at:1,board:behindClaim},{at:2,board:behindClaim,notes:noted}]);
 assert.deepEqual(a.messages.map(m=>/New claim/.test(m.content)),[true]);
 assert.equal(b.messages.length,1);assert.match(b.messages[0].content,/Record verified/);
 const lean=row('hand-3','27/10','Lean Verified',['Carol']),behindLean=board('hand-3',base,mine,lean);
 const [,c,d]=passes([waiting,{at:1,board:behindLean},{at:2,board:behindLean,notes:noted}]);
 assert.equal(c.messages.length,1);assert.match(c.messages[0].content,/Carol/);assert.equal(d.messages.length,0);assert.equal(d.state.deferred,undefined);
});

test('a wait ends when its row leaves the board',()=>{
 const [,gone]=passes([{at:0,board:board('direct-issue-500',base,mine)},{at:1,board:board('hand',base)}]);
 assert.equal(gone.messages.length,0);assert.equal(gone.state.deferred,undefined);
});

test('a claim that waits for its note and then gets Lean Verified posts once, as a new record',()=>{
 const claim={...mine,evidence:'Claimed'},lead=board('direct-issue-500',base,mine);
 const [a,b,c]=passes([{at:0,board:board('direct-issue-500',base,claim)},{at:1,board:lead},{at:2,board:lead,notes:noted}]);
 assert.deepEqual([a,b,c].map(p=>p.messages.length),[0,0,1]);
 assert.match(c.messages[0].content,/New record/);assert.match(c.messages[0].x_text!,/^New value: /m);assert.equal(c.state.deferred,undefined);
});

test('a key that is reserved by hand ends the wait, so no alert stays',()=>{
 const lead=board('direct-issue-500',base,mine),[a]=passes([{at:0,board:lead}]),key=a.state.deferred![0].key;
 const [b]=passes([{at:1,board:lead,notes:noted}],{...a.state,reserved:[...a.state.reserved,key]});
 assert.equal(b.messages.length,0);assert.equal(b.state.deferred,undefined);
});

test('on the directed-sssp board a waiting row that leaves the frontier posts nothing',()=>{
 const sssp=(frontier:string[],...records:FeedRecord[]):FeedBoard=>({...board(frontier[0],...records),slug:'directed-sssp',name:'SSSP',frontier,recordRows:frontier});
 const old=row('hand','n ; n^3/2 log','Lean Verified',['Bob']),wait=row('direct-issue-500','n ; n^3/2'),next=row('hand-2','n ; n^5/4','Lean Verified',['Carol']);
 const state=baseline(snapshot(sssp(['hand'],old)));
 const [a,b,c]=passes([{at:0,board:sssp(['direct-issue-500'],old,wait)},{at:1,board:sssp(['hand-2'],old,wait,next)},{at:2,board:sssp(['hand-2'],old,wait,next),notes:noted}],state);
 assert.equal(a.state.deferred?.length,1);assert.deepEqual(b.messages.map(m=>/Carol/.test(m.content)),[true]);
 assert.equal(c.messages.length,0);assert.equal(c.state.deferred,undefined);
});

test('the limit and the 3 hour window run at the same time',()=>{
 const lead=board('direct-issue-500',base,mine),recent:RecordPost[]=[{key:'["apsp","old","30/10","attained"]:lean',text:'t',x_text:'x',posted_at:new Date(start+4*HOUR).toISOString(),authors:['Alice']}];
 const [,a,b]=passes([{at:0,board:lead},{at:6,board:lead,posts:recent},{at:7,board:lead,posts:recent}]);
 assert.equal(a.messages.length,0);assert.equal(b.messages.length,1,'the window ended, and the limit did not start again');
});

test('X waits for the note of an unconfirmed post, then gets the credit of the row as it is now; an overtaken post never goes to X',()=>{
 const at=new Date(start).toISOString(),lead=board('direct-issue-500',base,mine),out=passes([{at:0,board:lead},{at:6,board:lead}])[1].messages[0];
 const posts=appendRecordPost([],out,at);assert.equal(posts[0].unconfirmed,true);
 const credited=snapshot(board('direct-issue-500',base,{...mine,authors:['Alice','Dan'],refiledBy:'Refiled by Eve'}));
 const go=(list:RecordPost[],notes:DirectNotes,show=false)=>{const ready=xReady(list,credited,notes,show);
  return prepare(ready.posts,{},at,p=>ready.stale.has(p.key)?'later':undefined,p=>ready.waiting.has(p.key));};
 assert.deepEqual(go(posts,{}),{log:{},batch:[]},'no log entry, so a later plan looks again');
 const text=go(posts,noted).batch[0].x_text!;
 assert.equal(text,xMessage({...lead,name:'APSP'},{...mine,bound:'O(n^2.8)',authors:['Alice','Dan'],refiledBy:'Refiled by Eve'}));
 assert.match(go(posts,noted,true).batch[0].x_text!,/Refiled by Eve\nAI assistance: OpenAI Codex\nStatus: Lean Verified$/);
 const later:RecordPost={key:'["apsp","hand-3","27/10","attained"]:lean',text:'t',x_text:'New record!\n\nProblem: APSP\nNew value: O(n^2.7)\n',posted_at:at};
 const other:RecordPost={key:'["apsp","hand-4","285/100","attained"]:lean',text:'t',x_text:'Record verified!\n\nProblem: APSP\nValue: O(n^2.85)\n',posted_at:at};
 assert.deepEqual(go([...posts,other],noted).batch.map(p=>p.key),[out.key,other.key],'a verified row behind it does not overtake it');
 const both=go([...posts,later],noted);assert.deepEqual(both.batch.map(p=>p.key),[later.key]);assert.equal(both.log[out.key].status,'skipped');
});

test('the AI line is off; switched on it names the tools, and "none stated" adds nothing',()=>{
 assert.equal(SHOW_ASSISTANCE,false,'Nil has not approved the text yet');
 const lead=snapshot(board('direct-issue-500',base,mine));
 const post=(notes:DirectNotes,show?:boolean)=>plan(first,lead,[],start,notes,show).messages[0];
 assert.doesNotMatch(post(noted).content+post(noted).x_text,/AI/);
 assert.match(post(noted,true).content,/by Alice \| AI assistance: OpenAI Codex \| Lean Verified/);
 assert.match(post(noted,true).x_text!,/Player: Alice\nAI assistance: OpenAI Codex\nStatus/);
 assert.doesNotMatch(post({'direct-issue-500':{assistance:NO_ASSISTANCE}},true).content,/AI/);
});
