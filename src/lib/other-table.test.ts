// Nil, 2026-11-04: "the agent breakthrough is missing from the table at /other/snaky". An OpenAI baseline is a table row.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import {rankOtherClaims} from './other-rank.ts';
import {otherTableRows, isTableBreakthrough, isAssistedTableBreakthrough, shownLevel, baselineClaim} from './other-table.ts';
import avatars from './author-avatars.json' with {type: 'json'};
import {isVisibleAtEvidence} from './evidence.ts';

const claim = (handle: string, value: string, date: string, evidence = 'claimed', agent = false) => ({handle, value, display: value, date, evidence, agent});
const openai = (value: string) => ({value, exactValue: value, bound: value, url: 'https://github.com/openai/math', date: '2026-10-06T14:58:00-07:00'});

test('every row with an OpenAI baseline shows it once, as its Agent breakthrough; a Classic baseline row, or a row with no baseline, has no such row', () => {
  for (const family of data.families as any[]) {
    // A row whose OpenAI baseline is also listed as a claim (baseline: true) shows that claim in its place.
    const openai = family.baseline !== undefined && !family.baseline.label && !family.claims.some((c: any) => c.baseline);
    const rows = otherTableRows(family);
    const base = rows.filter(r => 'breakthrough' in r.claim);
    assert.equal(rows.length, family.claims.length + (openai ? 1 : 0), family.slug);
    assert.equal(base.length, openai ? 1 : 0, family.slug);
    if (openai) {
      assert.equal((base[0].claim as {authors: {name: string}[]}).authors[0].name, 'OpenAI', family.slug);
      assert.equal(base[0].claim.evidence, 'claimed', family.slug);
    }
    // The claims keep their order around it.
    assert.deepEqual(rows.map(r => r.claim).filter(c => !('breakthrough' in c)), rankOtherClaims(family.claims, family.direction, family.rankBy).map(r => r.claim), family.slug);
    assert.equal(rows.filter(r => isTableBreakthrough(family, r.claim)).length, !openai && !family.claims.some((c: any) => c.agent || c.baseline) ? 0 : 1, family.slug);
  }
});

test('the baseline row ranks by the normal rules, the evidence tie-break included', () => {
  const family = {baseline: openai('21'), direction: 'lower', claims: [claim('lean', '21', '2026-10-20', 'lean-verified'), claim('claimed', '21', '2026-10-21'), claim('better', '20', '2026-10-22')]};
  assert.deepEqual(otherTableRows(family).map(r => [r.claim.handle, r.rank, r.tie]),
    [['better', 1, false], ['lean', 2, false], ['openai-baseline', 2, true], ['claimed', 2, true]]);
});

test('a baseline whose number cannot be read ranks last and leaves the order of the claims as it is', () => {
  const family = {baseline: openai('+\\infty'), direction: 'lower', claims: [claim('a', '600', '2026-10-10'), claim('b', '500', '2026-10-09')]};
  assert.deepEqual(otherTableRows(family).map(r => [r.claim.handle, r.rank]), [['b', 1], ['a', 2], ['openai-baseline', 3]]);
});

test('on a row with a Classic baseline, the first claim marked agent is the Agent breakthrough', () => {
  const family = {baseline: {...openai('246'), label: 'Classic baseline'}, direction: 'lower', claims: [claim('human', '240', '2026-08-31'), claim('agent', '186', '2026-09-03', 'claimed', true), claim('agent-later', '180', '2026-10-01', 'claimed', true)]};
  assert.deepEqual(otherTableRows(family).filter(r => isTableBreakthrough(family, r.claim)).map(r => r.claim.handle), ['agent']);
});

// Nil, 2026-11-04: "why does the snaky leaderboard not have evidence level filters?". The filters read the level the table
// shows; the Agent breakthrough row stays at every selection, and the ranks are those of all rows.
test('the evidence filters of an Other bounds table hide rows by their shown level, never the Agent breakthrough row', () => {
  assert.equal(shownLevel({evidence: 'lean-verified'}, false), 'lean-verified');
  assert.equal(shownLevel({evidence: 'human-verified'}, true), 'human-verified');
  assert.equal(shownLevel({evidence: 'human-verified'}, false), 'claimed');
  assert.equal(shownLevel({}, false), 'claimed');
  const family = {baseline: openai('21'), direction: 'lower', claims: [claim('a', '20', '2026-10-07'), claim('b', '19', '2026-10-08', 'lean-verified')]};
  const visible = (levels: string[]) => otherTableRows(family)
    .filter(({claim: c}) => isVisibleAtEvidence({isBreakthrough: isTableBreakthrough(family, c), evidenceLevel: shownLevel(c, false)}, levels))
    .map(({claim: c, rank}) => c.handle + ':' + rank);
  assert.deepEqual(visible(['lean-verified', 'human-verified', 'claimed']), ['b:1', 'a:2', 'openai-baseline:3']);
  assert.deepEqual(visible(['lean-verified']), ['b:1', 'openai-baseline:3']);
  assert.deepEqual(visible([]), ['openai-baseline:3']);
});

test('a claim marked baseline stands for the OpenAI baseline row: one row, the Agent breakthrough (van-der-waerden)', () => {
  const family = (data.families as any[]).find(f => f.slug === 'van-der-waerden');
  const rows = otherTableRows(family);
  assert.equal(rows.length, family.claims.length);
  assert.equal(rows.filter(r => 'breakthrough' in r.claim).length, 0);
  const openai = rows.find(r => r.claim.handle === 'openai')!;
  assert.equal(openai.claim.value, family.baseline.exactValue);
  assert.equal(rows.at(-1)!.claim.handle, 'openai');
  assert.deepEqual(rows.filter(r => isTableBreakthrough(family, r.claim)).map(r => r.claim.handle), ['openai']);
});

// site#20 (2026-11-10, "still does not appear in Heilbronn triangle"): the OpenAI baseline row is made by baselineClaim, not
// by other-bounds-data.ts, so it missed the avatar that every other author with a GitHub profile gets. Every OpenAI
// baseline row (table, chart and landing) now shows OpenAI's picture.
test('the OpenAI baseline row of every Other bounds row carries OpenAI\'s avatar', () => {
  const picture = (avatars as Record<string, string>).openai;
  assert.ok(picture?.startsWith('/avatars/openai-'));
  const families = (data as {families: {slug: string; baseline?: Parameters<typeof baselineClaim>[0]; claims: any[]; direction: string}[]}).families;
  const rows = families.filter(f => baselineClaim(f.baseline));
  assert.ok(rows.some(f => f.slug === 'heilbronn-triangle'));
  for (const f of rows) {
    assert.deepEqual(baselineClaim(f.baseline)!.authors, [{name: 'OpenAI', url: 'https://github.com/openai', avatar: picture}], f.slug);
    const row = otherTableRows(f).find(r => (r.claim as {handle: string}).handle === 'openai-baseline');
    if (row) assert.equal((row.claim as {authors: {avatar?: string}[]}).authors[0].avatar, picture, f.slug);
  }
});

// Nil, 2026-11-06: "Agent-assisted breakthrough" when a human is an author and the source does not say that agents did all the
// work. The flag marks a claim of the data; it can only sit on the claim that the table labels as the first result.
test('an assisted claim is the labelled breakthrough row of its race, and only the reviewed claims are marked', () => {
  const marked: string[] = [];
  for (const family of data.families as any[]) {
    for (const c of family.claims as any[]) {
      if (c.assisted === undefined) continue;
      assert.equal(c.assisted, true, family.slug);
      assert.equal(isTableBreakthrough(family, c), true, family.slug + ' ' + c.handle);
      assert.equal(isAssistedTableBreakthrough(family, c), true, family.slug);
      marked.push(family.slug + '/' + c.handle);
    }
  }
  // Árpád Csizmadia and Elliot Glazer: named human authors, work "with substantial AI assistance" / "primarily" by agents.
  // Samuel Korsky: Hexagon labels "A mix of human-written and AI-generated text", Tools used: OpenAI ChatGPT (Lead, 2026-12-18).
  // Simone Costa: "ChatGPT (OpenAI) was used as an aid for ... proof development and checking" (Lead, 2026-12-19: first AI-assisted row that beats the record).
  // Jeff Ketchersid: the source commit names Claude Opus 5.5 as its co-author (loader3229's request, Discord, 2026-12-26).
  assert.deepEqual(marked.sort(), ['binary-polynomial-multiplication/arpcs', 'busy-beaver-zfc/jeff87654', 'sparse-squares/samuel-korsky', 'union-closed/simone-costa', 'z-diophantine-in-q/elliotglazer']);
  // A lab row (OpenAI's baseline, OpenAI's or Anthropic's first claim) keeps the plain label.
  const lab = (data.families as any[]).find(f => f.slug === 'prime-gaps');
  const first = lab.claims.filter((c: any) => c.agent).sort((a: any, b: any) => Date.parse(a.date) - Date.parse(b.date))[0];
  assert.equal(isTableBreakthrough(lab, first), true);
  assert.equal(isAssistedTableBreakthrough(lab, first), false);
});
