import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {movedRepoUrl} from './moved-repos.ts';

const read = (path: string) => readFileSync(new URL('../../' + path, import.meta.url), 'utf8');
const {moved} = JSON.parse(read('data/moved-repos.json')) as {moved: Record<string, string>};

test('a merged repository gives its new address, any other address gives none', () => {
  assert.equal(movedRepoUrl('https://github.com/darkhipo/subset-sum-mitm', moved), 'https://github.com/BigO-Hunter/subset-sum');
  assert.equal(movedRepoUrl('https://github.com/Darkhipo/Subset-Sum-MITM', moved), 'https://github.com/BigO-Hunter/subset-sum');
  for (const url of ['https://github.com/darkhipo/subset-sum', 'https://example.org/darkhipo/subset-sum-mitm', undefined])
    assert.equal(movedRepoUrl(url, moved), undefined);
});

test('no hand row links a merged repository by its old name, and no new name is itself an old one', () => {
  const rows = read('src/lib/other-bounds.json').toLowerCase();
  for (const [old, now] of Object.entries(moved)) {
    assert.match(old + ' ' + now, /^[A-Za-z0-9-]+\/[A-Za-z0-9._-]+ [A-Za-z0-9-]+\/[A-Za-z0-9._-]+$/);
    assert.ok(!rows.includes('github.com/' + old.toLowerCase() + '/'), old);
    assert.equal(movedRepoUrl('https://github.com/' + now, moved), undefined);
  }
});
