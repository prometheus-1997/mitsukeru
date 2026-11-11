const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {chromium} = require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const origin = process.env.MITSUKERU_TEST_URL || 'http://127.0.0.1:4384/';
const out = path.join(__dirname, 'results');
const check = (page, fn, args) => page.waitForFunction(fn, args, {timeout:90000});
const flags = ['--enable-unsafe-swiftshader'];

async function pages(page, label) {
    await page.goto(origin);
    const video = await check(page, () => {
        const v = document.querySelector('video#hero-video');
        if (!v?.videoWidth || v.currentTime <= 0) return null;
        const box = v.getBoundingClientRect();
        return {source:v.videoWidth/v.videoHeight, box:box.width/box.height, fit:getComputedStyle(v).objectFit, width:box.width, page:document.documentElement.clientWidth};
    });
    const framing = await video.jsonValue();
    assert.equal(framing.fit, 'contain');
    assert.ok(Math.abs(framing.box-framing.source) < .015, JSON.stringify(framing));
    assert.ok(Math.abs(framing.width-framing.page) < 2, JSON.stringify(framing));
    await page.screenshot({path:path.join(out, 'repair-home-'+label+'.png')});
    const gallery = page.locator('.benchmark-track');
    await gallery.scrollIntoViewIfNeeded();
    assert.equal(await gallery.locator('figure').count(),9);
    await page.locator('[data-gallery-step="1"]').click();
    await check(page, () => document.querySelector('#benchmark-position').textContent.startsWith('2 / 9'));
    await gallery.focus();
    await gallery.press('End');
    await check(page, () => document.querySelector('#benchmark-position').textContent.startsWith('9 / 9'));
    await page.goto(origin+'#science/engines/learn');
    await check(page, () => document.querySelector('#science-panel-3 img')?.complete && document.querySelector('#science-panel-3 img')?.naturalWidth);
    await page.screenshot({path:path.join(out, 'repair-engines-'+label+'.png')});
    await page.locator('[data-science-step="0"]').click();
    assert.equal(await page.locator('#science-panel-0').isVisible(),true);
    await page.goto(origin+'#science/capabilities');
    await page.locator('[data-science-step="2"]').click();
    assert.equal(await page.locator('#science-panel-2').isVisible(),true);
    await page.screenshot({path:path.join(out, 'repair-capabilities-'+label+'.png')});
    await page.locator('.mk2-science-nav a[href="#science/comparison"]').click();
    assert.equal(await page.locator('.comparison-evidence-figure').count(),3);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth+2));
    return framing;
}

async function workbench(page) {
    await page.goto(origin+'#workbench/docking');
    await check(page, () => document.querySelector('#dock-site-summary')?.textContent.includes('Choose and save'));
    assert.equal(await page.locator('#docking-tab').isVisible(),true);
    await page.locator('#dock-add-molecule').click();
    await page.locator('#add-reference-ligand').click({timeout:90000});
    await check(page, () => document.querySelector('#candidate-list')?.textContent.includes('Gefitinib'));
    await page.locator('#open-candidate-docking').click();
    assert.ok(await page.locator('#dock-molecule').inputValue());
    assert.equal(await page.locator('#dock-candidate').isEnabled(),false);
    await page.locator('#dock-pick-site').click();
    await check(page, () => document.querySelector('#structure-loading')?.hidden);
    const construct = await page.locator('#structure-coverage').textContent();
    assert.match(construct,/Experimental construct/);
    await page.locator('#pocket-select').selectOption('1');
    await page.locator('#use-pocket').click();
    await check(page, () => document.querySelector('#dock-site-summary')?.textContent.includes('2ITY · pocket 1'));
    await page.locator('#open-structure-docking').click();
    await page.screenshot({path:path.join(out,'repair-docking-ready.png')});
    assert.equal(await page.locator('#dock-candidate').isEnabled(),true);
    const submitted = page.waitForResponse(r => r.request().method()==='POST' && r.url().endsWith('/dock'), {timeout:90000});
    await page.locator('#dock-candidate').click();
    const response = await submitted;
    assert.equal(response.status(),202,await response.text());
    const job = await response.json();
    await page.waitForFunction(() => {
        const status = document.querySelector('#docking-status');
        return status?.textContent && !status.hasAttribute('data-busy');
    }, null, {timeout:420000});
    assert.equal(await page.locator('#docking-status').textContent(),'Docking complete');
    const poseCount = await page.locator('#docking-result select option').count();
    assert.ok(poseCount > 0);
    await page.getByRole('button',{name:'View pose in structure'}).click();
    await check(page, () => document.querySelector('#hide-docked-pose') && !document.querySelector('#hide-docked-pose').hidden);
    await page.locator('#protein-viewer').screenshot({path:path.join(out,'repair-real-docked-pose.png')});
    let design;
    if (process.env.MITSUKERU_PUBLIC_EXTRAS === '1') {
        await page.locator('[data-tab="candidates"]').click();
        await page.locator('#fragment-design summary').click();
        await page.locator('#fragment-design-form [name="scaffold"]').fill('c1ccc([*:1])cc1');
        await page.locator('#fragment-design-form [name="fragments"]').fill('[*:1]C\n[*:1]OC');
        await page.locator('#fragment-design-form button').click();
        await page.getByRole('button',{name:'Use selected designs'}).waitFor({timeout:180000});
        design = await page.locator('#fragment-design-output .molecule-row').count();
        assert.equal(design,2);
        await page.getByRole('button',{name:'Use selected designs'}).click();
        await page.locator('#import-molecules').click();
        await check(page, () => document.querySelectorAll('#candidate-list .molecule-row').length===3);
        await page.locator('#evaluate').click();
        await check(page, () => document.querySelector('#run-status')?.textContent==='Evaluation complete.');
        await page.locator('[data-tab="structure"]').click();
    }
    await page.locator('#full-length-reference').click();
    await check(page, () => document.querySelector('#structure-loading')?.hidden &&
        document.querySelector('#structure-coverage')?.textContent.includes('Full-length AlphaFold'));
    await page.locator('#fit-structure').click();
    const predicted = await page.locator('#structure-coverage').textContent();
    assert.match(predicted,/1210/);
    await page.locator('#open-structure-docking').click();
    assert.equal(await page.locator('#dock-candidate').isEnabled(),false);
    return {construct,predicted,poseCount,job:job.id,design};
}

(async()=>{
    const browser = await chromium.launch({headless:true, executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe',args:flags});
    try {
        const report = {};
        const workbenchOnly = process.env.MITSUKERU_WORKBENCH_ONLY==='1';
        const viewports = workbenchOnly ? [['desktop',1366,768]] : [['desktop',1366,768],['narrow',390,844]];
        for (const [label,width,height] of viewports) {
            const page = await browser.newPage({viewport:{width,height}});
            const errors = [];
            page.on('pageerror', error => errors.push(error.message));
            if (workbenchOnly) {
                await page.goto(origin);
                report.before = await page.evaluate(async()=>{
                    const response = await fetch('/api/engine/status');
                    return {status:response.status,...await response.json()};
                });
            } else report[label] = await pages(page,label);
            if (label==='desktop' && process.env.MITSUKERU_STATIC_ONLY!=='1') report.docking = await workbench(page);
            assert.deepEqual(errors,[]);
            await page.close();
        }
        const runType = process.env.MITSUKERU_STATIC_ONLY==='1' ? 'static' : new URL(origin).hostname==='127.0.0.1' ? 'local' : 'public';
        fs.writeFileSync(path.join(out,'repair-browser-'+runType+'.json'),JSON.stringify(report,null,2));
        console.log(JSON.stringify(report));
    } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
