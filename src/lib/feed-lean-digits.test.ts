import {test} from 'node:test';
import assert from 'node:assert/strict';
import {plan, message, xMessage} from './records-feed.ts';
import type {FeedBoard, FeedRecord, FeedDirection} from './records-feed.ts';

// Run of 2026-10-24 19:17 UTC: the #62 post (3.76153979) showed 3.76154, the same text as the #58 post (3.76154), and X
// refused it (403). A post never repeats a live text of its board (the safety net in plan).
const SLUG = 'other-average-sensitivity';
const row = (n: number, score: string, display: string, evidence = 'Lean Verified', authors = ['darkhipo']): FeedRecord =>
 ({id: `direct-issue-${n}:${score}`, score, relation: 'attained', evidence, authors, display, bound: `AS(f) ≤ ${display}d sqrt(n)`});
const board = (records: FeedRecord[], leader: string | null, direction: FeedDirection = 'lower', slug = SLUG): FeedBoard =>
 ({slug, name: 'Average sensitivity', url: 'https://bigospeedrun.com/other/average-sensitivity', leader, records, table: 'other-bounds', direction});
const state = (b: FeedBoard) => ({schema_version: 1 as const, snapshot: {schema_version: 1 as const, boards: [b]}, reserved: [] as string[]});
const snapshot = (b: FeedBoard) => ({schema_version: 1 as const, boards: [b]});
const key = (r: FeedRecord, slug = SLUG) => JSON.stringify([slug, r.id, r.score, r.relation]) + ':lean';
const post = (b: FeedBoard, r: FeedRecord) => ({key: key(r, b.slug), text: message(b, r, false), x_text: xMessage(b, r, false), posted_at: '2026-10-24T18:27:52Z', authors: r.authors});
const NOW = Date.parse('2026-10-24T20:00:00Z');

const lead = row(1, '399/125', '3.192', 'Claimed', ['canghaimeng']);
const r58 = row(58, '188077/50000', '3.76154');
const r60 = row(60, '37615399/10000000', '3.76154');
const r62 = row(62, '376153979/100000000', '3.76154');
const r63 = row(63, '188076989/50000000', '3.76154');
const saved = (rows: FeedRecord[], direction: FeedDirection = 'lower') => board([lead, ...rows], lead.id, direction);

// Lead, 2026-12-02: every Other bounds post shows the bound as the row displays it, not a rounded value (the Catalan #235
// post "μ(G) ≤ 269.782"). Only the safety net below adds digits, and only when the text equals a live post of the board.
test('a Lean Verified post shows the row display, whatever the best earlier Lean Verified row is', () => {
 const r64 = row(64, '37615397/10000000', '3.7615397');
 const before = saved([r58]);
 const result = plan(state(before), snapshot(saved([r58, r64])), [post(before, r58)], NOW);
 assert.deepEqual(result.messages.map(m => m.key), [key(r64)]);
 assert.match(result.messages[0].content, /`AS\(f\) ≤ 3\.7615397d sqrt\(n\)`/);
 assert.match(result.messages[0].x_text ?? '', /Value: AS\(f\) ≤ 3\.7615397d sqrt\(n\)\n/);
 // A long display stays whole; a short one is not padded.
 const long = row(65, '3761539791/1000000000', '3.761539791');
 assert.match(plan(state(before), snapshot(saved([r58, long])), [post(before, r58)], NOW).messages[0].content, /≤ 3\.761539791d/);
 const short = row(66, '188/50', '3.76');
 assert.match(plan(state(saved([])), snapshot(saved([short])), [], NOW).messages[0].content, /≤ 3\.76d/);
});

test('a display that rounds to an earlier post still gets digits from the safety net (#62 after #58)', () => {
 const before = saved([r58]);
 const result = plan(state(before), snapshot(saved([r58, r62])), [post(before, r58)], NOW);
 assert.deepEqual(result.messages.map(m => m.key), [key(r62)]);
 // 3.76154 is #58's live text, so one more place: 3.761540 up from 3.76153979, which is 3.76154 again; then 3.7615398.
 assert.match(result.messages[0].content, /`AS\(f\) ≤ 3\.7615398d sqrt\(n\)`/);
});

test('a higher-is-better board shows the display too; the safety net rounds down', () => {
 const hi = (n: number, score: string, display: string) => ({...row(n, score, display), bound: `bs(f) ≥ s(f)^${display}`});
 const a = hi(1, '2131121719/1000000000', '2.131122'), b = hi(2, '2131121719191/1000000000000', '2.131121719191');
 const before = board([a], null, 'higher', 'other-block-sensitivity');
 const result = plan(state(before), snapshot(board([a, b], null, 'higher', 'other-block-sensitivity')), [], NOW);
 assert.match(result.messages[0].content, /s\(f\)\^2\.131121719191`/);
 const c = hi(3, '2131121719191/1000000000000', '2.131122');
 const live = {key: JSON.stringify(['other-block-sensitivity', a.id, a.score, 'attained']) + ':lean', text: message(before, a, false), x_text: xMessage(before, a, false), posted_at: '2026-10-24T18:27:52Z', authors: a.authors};
 const net = plan(state(before), snapshot(board([a, c], null, 'higher', 'other-block-sensitivity')), [live], NOW);
 assert.match(net.messages[0].content, /s\(f\)\^2\.1311217`/);
});

test('a Claimed post shows the row display as before', () => {
 const claimed = row(67, '37615397/10000000', '3.7615397', 'Claimed', ['someone']);
 const result = plan(state(saved([r58])), snapshot(board([lead, r58, claimed], claimed.id)), [], NOW);
 assert.match(result.messages[0].content, /3\.7615397d/);
});

test('safety net: a text equal to a live post of the board gets one more digit; at its end nothing posts', () => {
 const before = saved([]);
 // No earlier Lean row, so the bound is the site's 3.76154. A live post of the same board has exactly that text.
 // (Another row's key: a post under the row's own key would mean it was announced already.)
 const same = {...post(before, r62), key: key(r58)};
 const result = plan(state(before), snapshot(saved([r62])), [same], NOW);
 assert.match(result.messages[0].content, /3\.7615398d/);
 assert.notEqual(result.messages[0].x_text, same.x_text);
 // An exact value has no more digits to show: the identical text is not posted, and the row is reserved.
 const exact = plan(state(before), snapshot(saved([r58])), [{...post(before, r58), key: key(r60)}], NOW);
 assert.deepEqual(exact.messages, []);
 assert.ok(exact.state.reserved.includes(key(r58)));
 // The same text on another board does not count.
 const elsewhere = {...same, key: JSON.stringify(['other-block-sensitivity', r62.id, r62.score, 'attained']) + ':lean'};
 assert.match(plan(state(before), snapshot(saved([r62])), [elsewhere], NOW).messages[0].content, /3\.76154d/);
 // A deleted post is gone.
 assert.match(plan(state(before), snapshot(saved([r62])), [{...same, deleted_at: '2026-10-24'}], NOW).messages[0].content, /3\.76154d/);
});
