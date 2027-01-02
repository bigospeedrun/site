import test from 'node:test';
import assert from 'node:assert/strict';
import {authorFromProfile,dependencyLinkUrl,paperPageUrl,recordEvidenceUrl} from './record-links.ts';
test('authors use only published profile names and X handles, with login fallback',()=>{
 assert.deepEqual(authorFromProfile({name:'Unverified name',url:'https://github.com/Example/repo'},{}),{name:'Example',login:'Example',url:'https://github.com/Example',twitterUsername:undefined});
 assert.equal(authorFromProfile({name:'old',url:'https://github.com/Example'},{example:{name:'Published name',login:'example',twitter_username:'published'}}).twitterUsername,'published');
});
test('a profile name that is only punctuation gives the login, so every post and page names the author',()=>{
 const author=authorFromProfile({name:'-',url:'https://github.com/Wang-jiong-han/x'},{'wang-jiong-han':{name:'-',login:'Wang-jiong-han',twitter_username:null}});
 assert.equal(author.name,'Wang-jiong-han');
 assert.equal(authorFromProfile({name:'-',url:'https://github.com/Example'},{example:{name:'.',login:'example',twitter_username:null}}).name,'Example');
});
test('evidence links distinguish publication and verifier receipt',()=>{
 const record={submission_url:'https://github.com/CrocSwap/integer-mult-bounds/pull/42',rerun_status:{receipt_path:'sources/receipt.json'}};
 assert.equal(recordEvidenceUrl('claimed',record,'https://example.org/paper'),'https://example.org/paper');
 // A check of ours links its receipt page on the site, not the raw file or the Actions run.
 assert.equal(recordEvidenceUrl('lean-verified',record),'/receipts/receipt');
 assert.equal(recordEvidenceUrl('lean-verified',{}),undefined);
 assert.equal(recordEvidenceUrl('lean-verified',record,undefined,'https://github.com/bigospeedrun/verifier/actions/runs/123'),'/receipts/receipt');
 // Only a run and no receipt file: the run is all there is.
 assert.equal(recordEvidenceUrl('lean-verified',{},undefined,'https://github.com/bigospeedrun/verifier/actions/runs/123'),'https://github.com/bigospeedrun/verifier/actions/runs/123');
 // prove2.me rows link the human-readable theorem page; other hosts fall back to the receipt page.
 assert.equal(recordEvidenceUrl('lean-verified',record,undefined,'https://prove2.me/theorems/abc'),'https://prove2.me/theorems/abc');
 assert.equal(recordEvidenceUrl('lean-verified',record,undefined,'https://example.org/run'),'/receipts/receipt');
 // A prove2.me import's own receipt file is not a proof check receipt.
 assert.equal(recordEvidenceUrl('lean-verified',{rerun_status:{receipt_path:'sources/prove2me-3sum-1-99913.json'}}),'/sources/prove2me-3sum-1-99913.json');
});
test('a dependency that says "linked" shows its source_url, and no other dependency does',()=>{
 const url='https://bigospeedrun.com/other/quasi-riemann';
 assert.equal(dependencyLinkUrl({statement:'which Alpöge proved (Lean Verified on our quasi-Riemann board, linked), enters as a theorem',source_url:url}),url);
 assert.equal(dependencyLinkUrl({statement:'The bound rests on the written proof.',source_url:url}),undefined);
 assert.equal(dependencyLinkUrl({statement:'a linked page',source_url:'javascript:alert(1)'}),undefined);
 assert.equal(dependencyLinkUrl({statement:'an unlinked page',source_url:url}),undefined);
});

test('a Big O row shows the page of its paper when its link opens a file on another site', () => {
 const pdf = 'https://github.com/a/b/blob/c/paper.pdf', page = 'https://hexagonmath.org/2612.03304v1';
 assert.equal(paperPageUrl({kind: 'paper', url: page}, pdf), page);
 assert.equal(paperPageUrl({kind: 'paper', url: page}, page), undefined);
 assert.equal(paperPageUrl({kind: 'paper', url: 'https://github.com/a/b'}, pdf), undefined);
 assert.equal(paperPageUrl({kind: 'github', url: page}, pdf), undefined);
 assert.equal(paperPageUrl(undefined, pdf), undefined);
 assert.equal(paperPageUrl({kind: 'paper', url: page}, '/sources/x.json'), undefined);
});
