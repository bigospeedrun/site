import {test} from 'node:test';
import assert from 'node:assert/strict';
import data from './other-bounds.json' with {type: 'json'};
import {boardUrl} from './board.ts';
import {otherBoundLeader} from './other-leader.ts';
import {otherTableRows, isTableBreakthrough} from './other-table.ts';

const race = data.families.find(f => f.slug === 'walsh-hadamard-depth-two')! as any;
const claim = (handle: string) => race.claims.find((c: any) => c.handle === handle);
const value = (handle: string) => { const [n, d] = claim(handle).value.split('/').map(Number); return n / d; };

test('depth-two Walsh-Hadamard ranks lower-is-better exponents of N, and a better exponent leads', () => {
  assert.equal(race.direction, 'lower');
  assert.equal(boardUrl('other-' + race.slug), 'https://board.bigospeedrun.com/other-walsh-hadamard-depth-two');
  const start = ['lixi-ye', 'iizumi', 'alman-guan-padaki', 'josh-alman'];
  assert.deepEqual(otherTableRows(race).map(r => r.claim.handle).filter(h => start.includes(h)), start);
  assert.equal(otherBoundLeader(race)?.handle, race.bestHandle);
  // No source of the first four rows names AI help, so none of them carries a breakthrough label.
  for (const handle of start) assert.equal(isTableBreakthrough(race, claim(handle)), false, handle);
});

test('the first exponents are rounded up from their sources, so each holds with a constant and no epsilon', () => {
  const above = (x: number, exact: number) => assert.ok(x > exact && x - exact < 1e-6, `${x} ${exact}`);
  above(value('lixi-ye'), 1.377857665035446);
  above(value('iizumi'), 1 + 1 / (2 * Math.log2(1 + Math.SQRT2)));
  above(value('alman-guan-padaki'), Math.log2(64 * (1 + 2 * Math.sqrt(7))) / 6);
  assert.equal(value('josh-alman'), 1.47592);
  for (const handle of ['lixi-ye', 'iizumi', 'alman-guan-padaki', 'josh-alman']) {
    assert.equal(Number(claim(handle).display), value(handle));
    assert.equal(claim(handle).bound, `O(N^{${claim(handle).display}})`);
  }
  assert.equal(race.baseline.exactValue, '3/2');
});

test('the page says what counts and names the lower bound as an unchecked result of its author', () => {
  for (const part of ['complex numbers', 'nonzero entries', 'for every \\(n\\ge1\\)', 'finite field']) assert.ok(race.statement.includes(part), part);
  assert.ok(race.note.text.includes('1.2071') && race.note.text.includes('We have not checked this proof'));
});
