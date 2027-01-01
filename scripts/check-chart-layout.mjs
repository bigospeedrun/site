// Build the site and serve dist before running this check.
// node scripts/check-chart-layout.mjs [playwright-core module URL] [origin] [Chrome path]
import assert from 'node:assert/strict';
import {mkdir, readFile} from 'node:fs/promises';
const {chromium} = await import(process.argv[2] ?? 'playwright-core');
const origin = process.argv[3] ?? 'http://127.0.0.1:4334';
const registry = JSON.parse(await readFile(new URL('../src/data/registry.json', import.meta.url), 'utf8'));
// A page per model: the first model of a race is /<slug>, a later one /<slug>/<model> (apsp/randomized-word-ram).
const pages = registry.problems.map((problem, i) => registry.problems.findIndex(other => other.slug === problem.slug) === i ? problem.slug : `${problem.slug}/${problem.problem_id.split('/')[1]}`);
const browser = await chromium.launch({executablePath: process.argv[4] ?? '/usr/bin/google-chrome', headless: true, args: ['--no-sandbox']});
await mkdir('screenshots', {recursive: true});
let checked = 0;
try {
  await Promise.all([390, 1280].map(async width => {
    const page = await browser.newPage({viewport: {width, height: 900}, colorScheme: 'dark', timezoneId: 'America/Los_Angeles'});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    for (const slug of pages) {
      await page.goto(`${origin}/${slug}`, {waitUntil: 'networkidle'});
      await page.evaluate(() => document.fonts.ready);
      // A race that is already at its limit has no plot (directed-sssp).
      if (!await page.locator('progress-chart').count()) { console.log(`${slug}: no plot`); continue; }
      await page.locator('progress-chart').waitFor();
      // A race with both evidence levels has the checkbox "Show claimed results" twice: above the table and below the plot.
      const toggles = page.locator('claimed-toggle input');
      const claimedStates = await toggles.count() ? [true, false] : [true];
      assert.ok([0, 2].includes(await toggles.count()), `${slug}: ${await toggles.count()} checkboxes`);
      for (const range of ['all', 3, 1]) {
        for (const claimed of claimedStates) {
          const context = `${slug}, ${range}, ${claimed ? 'all results' : 'Lean Verified only'}, ${width}px`;
          if (await toggles.count()) {
            // One of the two controls the other, the table and the plot.
            await toggles.nth(claimed ? 0 : 1).setChecked(claimed);
            assert.deepEqual(await toggles.evaluateAll(inputs => inputs.map(input => input.checked)), [claimed, claimed], `${context}: the checkboxes differ`);
            const shown = await page.evaluate(() => [...document.querySelectorAll('evidence-board tbody tr:not([hidden])')].map(row => row.dataset.level));
            assert.ok(shown.length && (claimed || shown.every(level => level === 'lean-verified')), `${context}: table rows`);
            assert.ok(claimed || await page.locator('.plot-point.claimed').count() === 0, `${context}: a claimed mark`);
          }
          // Empty charts still have a title; their date strip is hidden. The first date goes to the end, then back by days.
          const all = page.locator('[data-range-all]');
          if (await all.isVisible()) await all.click();
          const start = page.locator('[data-handle=start]');
          if (range !== 'all' && await start.isVisible()) {
            await start.press('End');
            for (let day = 0; day < range; day++) await start.press('ArrowLeft');
          }
          await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
          const geometry = await page.locator('progress-chart').evaluate(chart => {
            const visible = element => element && element.getClientRects().length && getComputedStyle(element).visibility !== 'hidden';
            const box = element => {
              if (!visible(element)) return null;
              const {left, right, top, bottom, width, height} = element.getBoundingClientRect();
              return {left, right, top, bottom, width, height};
            };
            const title = chart.querySelector('h2');
            // Text ranges include the superscript glyph boxes, unlike the h2 line box.
            const ink = [];
            const walker = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
            for (let node = walker.nextNode(); node; node = walker.nextNode()) {
              if (!/[^\s\u200b]/.test(node.textContent) || node.parentElement.closest('.katex-mathml')) continue;
              const range = document.createRange(); range.selectNodeContents(node);
              for (const rect of range.getClientRects()) {
                if (rect.width && rect.height) ink.push({left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom});
              }
            }
            return {
              chart: box(chart), title: box(title), ink,
              axis: box(chart.querySelector('.plot-axis-title')),
              legend: box(chart.querySelector('.plot-footer')),
              leader: box(chart.querySelector('.plot-leader')),
              card: box(chart.querySelector('.plot-card')),
              ticks: [...chart.querySelectorAll('.axis-tick')].map(box).filter(Boolean),
              plot: box(chart.querySelector('.progress-svg')),
              overflow: document.documentElement.scrollWidth > innerWidth,
            };
          });
          const overlaps = (a, b) => !!a && !!b && a.left < b.right - .5 && b.left < a.right - .5 && a.top < b.bottom - .5 && b.top < a.bottom - .5;
          assert.equal(geometry.overflow, false, `${context}: page overflow`);
          assert.ok(geometry.ink.length, `${context}: title has no visible text`);
          const inside = part => !part || part.left >= geometry.card.left - .5 && part.right <= geometry.card.right + .5 && part.bottom <= geometry.card.bottom + .5;
          assert.ok(inside(geometry.leader) && inside(geometry.legend) && inside(geometry.plot), `${context}: a part is outside the image`);
          assert.equal(overlaps(geometry.legend, geometry.plot), false, `${context}: evidence levels overlap the plot`);
          for (const ink of geometry.ink) {
            assert.ok(ink.top >= geometry.chart.top - .5, `${context}: title superscript clipped above chart`);
            assert.ok(ink.left >= geometry.chart.left - .5 && ink.right <= geometry.chart.right + .5, `${context}: title clipped horizontally`);
            assert.equal(overlaps(ink, geometry.legend), false, `${context}: title overlaps legend`);
            assert.equal(overlaps(ink, geometry.axis), false, `${context}: title overlaps axis title`);
            assert.equal(overlaps(ink, geometry.leader), false, `${context}: title overlaps the best bound`);
            for (const tick of geometry.ticks) assert.equal(overlaps(ink, tick), false, `${context}: title overlaps tick`);
          }
          for (const [i, tick] of geometry.ticks.entries()) {
            assert.ok(tick.left >= geometry.chart.left - .5, `${context}: tick clipped on left`);
            assert.equal(overlaps(tick, geometry.axis), false, `${context}: tick overlaps axis title`);
            assert.equal(overlaps(tick, geometry.title), false, `${context}: tick overlaps plot title`);
            for (const other of geometry.ticks.slice(i + 1)) assert.equal(overlaps(tick, other), false, `${context}: y ticks overlap`);
          }
          assert.equal(overlaps(geometry.axis, geometry.title), false, `${context}: axis title overlaps plot title`);
          if (slug === 'integer-multiplication' && range === 1 && claimed && width === 1280) {
            await page.locator('progress-chart').screenshot({path: 'screenshots/chart-claimed-24h-desktop-dark.png'});
          }
          checked++;
        }
      }
    }
    assert.deepEqual(errors, [], `Browser errors at ${width}px`);
    await page.close();
  }));
  console.log(`PASS: ${checked} chart layouts; all registered problems, all dates and about the last 3 days and 1 day, with and without claimed results, 390/1280px dark.`);
} finally {
  await browser.close();
}
