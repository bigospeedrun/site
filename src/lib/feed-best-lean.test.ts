import {test} from 'node:test';
import assert from 'node:assert/strict';
import {plan, appendRecordPost} from './records-feed.ts';
import type {FeedBoard, FeedRecord, FeedState} from './records-feed.ts';

// Lead, 2027-01-01: a row that gains Lean Verified and does not lead posts only when it is the best Lean Verified row of its board,
// whoever the authors are. Verifier #476 and #479 (matroid prophet, higher is better) were in one refresh and gave two posts.
const SLUG = 'other-matroid-prophet';
const row = (id: string, score: string, author: string, evidence = 'Lean Verified'): FeedRecord =>
 ({id, score, relation: 'attained', evidence, authors: [author], bound: `E[R] ≥ ${score} E[OPT]`});
const board = (records: FeedRecord[], leader: string, slug = SLUG): FeedBoard =>
 ({slug, name: 'Race', url: `https://bigospeedrun.com/${slug}`, leader, records, direction: 'higher', ...(slug.startsWith('other-') ? {table: 'other-bounds' as const} : {})});
const snapshot = (b: FeedBoard) => ({schema_version: 1 as const, boards: [b]});
const key = (r: FeedRecord, slug = SLUG) => JSON.stringify([slug, r.id, r.score, r.relation]) + (r.evidence === 'Lean Verified' ? ':lean' : ':record');
const state = (b: FeedBoard): FeedState => ({schema_version: 1, snapshot: snapshot(b), reserved: b.records.map(r => key(r, b.slug))});
const NOW = Date.parse('2027-01-01T20:06:00Z'), HOUR = 3600000;
const heads = (result: ReturnType<typeof plan>) => result.messages.map(m => [m.key, m.content.split(' | ')[0]]);

const r437 = row('direct-issue-437', '1/20669', 'Priyam Awasthi');
const r476 = row('direct-issue-476', '1/17970', 'Philip Youssef');
const r479 = row('direct-issue-479', '1/2938', 'skudo492');
const claim = row('claim', '1/1000', 'Ann', 'Claimed');

test('#476 and #479 in one refresh: one post, for the leader', () => {
 for (const rows of [[r437, r476, r479], [r479, r476, r437]]) {
  const result = plan(state(board([r437], r437.id)), snapshot(board(rows, r479.id)), [], NOW);
  assert.deepEqual(heads(result), [[key(r479), '**New record**']]);
  assert.ok(result.state.reserved.includes(key(r476)));
  assert.equal(result.state.deferred, undefined);
  assert.deepEqual(plan(result.state, snapshot(board(rows, r479.id)), [], NOW + 24 * HOUR).messages, []);
 }
 // #476 alone, after #479 is listed: no post either.
 const late = plan(state(board([r437, r479], r479.id)), snapshot(board([r437, r479, r476], r479.id)), [], NOW);
 assert.deepEqual(late.messages, []);
 assert.ok(late.state.reserved.includes(key(r476)));
});

test('a Lean Verified row behind a better Claimed row posts when it is the best Lean Verified row', () => {
 const before = state(board([r437, claim], claim.id));
 assert.deepEqual(heads(plan(before, snapshot(board([r437, claim, r476], claim.id)), [], NOW)), [[key(r476), '**Record verified**']]);
 // Two authors behind the claim: only the better one.
 const both = plan(before, snapshot(board([r437, claim, r476, r479], claim.id)), [], NOW);
 assert.deepEqual(heads(both), [[key(r479), '**Record verified**']]);
 assert.ok(both.state.reserved.includes(key(r476)));
});

test('two authors with equal bounds: one post; a row equal to an older Lean Verified row posts nothing', () => {
 const twin = row('twin', '2/35940', 'Bob');
 const before = state(board([r437, claim], claim.id));
 assert.deepEqual(heads(plan(before, snapshot(board([r437, claim, r476, twin], claim.id)), [], NOW)), [[key(r476), '**Record verified**']]);
 const later = plan(state(board([r437, claim, r476], claim.id)), snapshot(board([r437, claim, twin, r476], claim.id)), [], NOW);
 assert.deepEqual(later.messages, []);
 assert.ok(later.state.reserved.includes(key(twin)));
 // Equal rows of which one leads: the leader posts, in each order of the board.
 for (const rows of [[r437, r476, twin], [r437, twin, r476]])
  assert.deepEqual(heads(plan(state(board([r437], r437.id)), snapshot(board(rows, twin.id)), [], NOW)), [[key(twin), '**New record**']]);
});

test('the better row still waits for the three-hour window: the lesser row waits too, and posts only if the better row goes away', () => {
 const posts = [{key: key(r437), posted_at: '2027-01-01T19:00:00Z', authors: ['Priyam Awasthi']}];
 const all = snapshot(board([r437, r476, r479], r479.id));
 const first = plan(state(board([r437], r437.id)), all, posts, NOW);
 assert.deepEqual(first.messages, []);
 assert.deepEqual(first.state.deferred?.map(e => [e.key, e.lesser]), [[key(r476), true], [key(r479), undefined]]);
 assert.ok(!first.state.reserved.includes(key(r476)));
 // The better row posts after the window; the lesser one never does.
 const window = NOW + 2 * HOUR;
 const done = plan(first.state, all, posts, window);
 assert.deepEqual(heads(done), [[key(r479), '**New record**']]);
 assert.ok(done.state.reserved.includes(key(r476)));
 assert.equal(done.state.deferred, undefined);
 // #479 is withdrawn before its post: #476 leads and posts as the new record.
 const gone = plan(first.state, snapshot(board([r437, r476], r476.id)), posts, window);
 assert.deepEqual(heads(gone), [[key(r476), '**New record**']]);
 // The same when a better claim leads: #476 is then the best Lean Verified row.
 const behind = plan({...first.state, reserved: [...first.state.reserved, key(claim)]}, snapshot(board([r437, r476, claim], claim.id)), posts, window);
 assert.deepEqual(heads(behind), [[key(r476), '**Record verified**']]);
});

test('on a Big O board the lesser row stops waiting when the better row of another author posts; a later loss of the leader posts nothing', () => {
 const a = row('a', '1/300', 'Alice'), b = row('b', '1/200', 'Bob'), old = row('old', '1/400', 'Zoe');
 const posts = [{key: key(row('x', '1/500', 'Bob'), 'exact-dft'), posted_at: '2027-01-01T19:00:00Z', authors: ['Bob']}];
 const all = snapshot(board([old, a, b], 'b', 'exact-dft'));
 const first = plan(state(board([old], 'old', 'exact-dft')), all, posts, NOW);
 assert.deepEqual(first.messages, []);
 const done = plan(first.state, all, posts, NOW + 2 * HOUR);
 assert.deepEqual(heads(done), [[key(b, 'exact-dft'), '**New record**']]);
 assert.ok(done.state.reserved.includes(key(a, 'exact-dft')));
 const log = appendRecordPost([], done.messages[0], new Date(NOW + 2 * HOUR).toISOString());
 assert.deepEqual(plan(done.state, snapshot(board([old, a], 'a', 'exact-dft')), log, NOW + 9 * HOUR).messages, []);
});

test('a claim that waited for its check and is verified behind a better Lean Verified row posts nothing; its entry ends', () => {
 const claimed = {...r476, evidence: 'Claimed'};
 const before = state(board([r437, claimed, r479], r479.id));
 before.deferred = [{key: key(claimed), slug: SLUG, authors: claimed.authors, hold: true}];
 before.reserved = before.reserved.filter(k => k !== key(claimed));
 const result = plan(before, snapshot(board([r437, r476, r479], r479.id)), [], NOW);
 assert.deepEqual(result.messages, []);
 assert.equal(result.state.deferred, undefined);
 assert.ok(result.state.reserved.includes(key(claimed)) && result.state.reserved.includes(key(r476)));
});

test('behind a better Lean Verified row that another model carries, which never posts here, the lesser row does not wait', () => {
 const slug = 'apsp/randomized-word-ram', old = row('old', '1/400', 'Zoe'), mine = row('mine', '1/300', 'Ann'), carried = row('carried', '1/200', 'Bob');
 const at = (records: FeedRecord[]) => ({...board(records, 'carried', slug), carried: ['carried']});
 const result = plan(state(at([old])), snapshot(at([old, mine, carried])), [], NOW);
 assert.deepEqual(result.messages, []);
 assert.equal(result.state.deferred, undefined);
 assert.ok(result.state.reserved.includes(key(mine, slug)));
});
