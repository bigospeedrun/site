import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

// Nil, ask 5252aa63: a header link "Sponsor" on every page (the shared layout), with its own class so the GA4 outbound
// click event (link_classes) tells it apart from the footer link. The footer and /about links stay.
const layout=readFileSync('src/layouts/Layout.astro','utf8');
const URL='https://github.com/sponsors/bigospeedrun';
test('the header has one Sponsor link with class nav-sponsor; the footer keeps its own',()=>{
 const header=/<header class="site-header">[\s\S]*?<\/header>/.exec(layout)?.[0]??'';
 const links=[...header.matchAll(/<a [^>]*class="nav-sponsor"[^>]*>([^<]*)<\/a>/g)];
 assert.equal(links.length,1);
 assert.equal(links[0][1],'Sponsor');
 assert.ok(links[0][0].includes(`href="${URL}"`));
 const footer=/<p class="footer-links">[\s\S]*?<\/p>/.exec(layout)?.[0]??'';
 assert.ok(footer.includes(`<a href="${URL}" target="_blank" rel="noopener">Sponsor</a>`));
 assert.ok(!footer.includes('nav-sponsor'));
 assert.ok(readFileSync('src/pages/about.astro','utf8').includes(`'${URL}'`));
});
