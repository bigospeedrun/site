import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import {boardUrl} from './board.ts';
import {otherBoundLeader} from './other-leader.ts';
import {otherTableRows, isTableBreakthrough, isAssistedTableBreakthrough} from './other-table.ts';

const race = data.families.find(f => f.slug === 'polynomial-factoring')! as any;

test('polynomial factoring ranks lower-is-better exponents of N, led by Brox below OpenAI\'s 10^12', () => {
  assert.equal(race.direction, 'lower');
  assert.equal(race.family, '142');
  assert.equal(boardUrl('other-' + race.slug), 'https://board.bigospeedrun.com/other-polynomial-factoring');
  const rows = otherTableRows(race);
  assert.equal(rows.length, race.claims.length);
  assert.deepEqual(rows.map(r => r.claim.handle), ['josebrox', 'openai']);
  assert.equal(otherBoundLeader(race)?.handle, 'josebrox');
  assert.equal(race.bestHandle, 'josebrox');
  assert.ok(race.claims.every((c: any) => c.evidence === 'claimed' && c.lean === false));
});

test('the OpenAI baseline row carries the label; the later AI-assisted row is marked agent only, as on other OpenAI boards', () => {
  const labelled = race.claims.filter((c: any) => isTableBreakthrough(race, c)).map((c: any) => c.handle);
  assert.deepEqual(labelled, ['openai']);
  assert.equal(isAssistedTableBreakthrough(race, race.claims.find((c: any) => c.handle === 'openai')), false);
  const brox = race.claims.find((c: any) => c.handle === 'josebrox');
  assert.equal(brox.agent, true);
  assert.equal(brox.assisted, undefined);
});

test('each row note names the inputs of its proof and their status (Lead, 2026-12-19)', () => {
  const brox = race.claims.find((c: any) => c.handle === 'josebrox');
  for (const input of ['CM fields', 'Dirichlet', '9/4', 'ChatGPT Astra']) assert.ok(brox.note.includes(input), input);
  for (const status of ['not refereed', 'formalized in Lean', 'Lean Verified']) assert.ok(brox.note.includes(status), status);
  const openai = race.claims.find((c: any) => c.handle === 'openai');
  assert.ok(openai.note.includes('Hecke') && openai.note.includes('not refereed'));
});
