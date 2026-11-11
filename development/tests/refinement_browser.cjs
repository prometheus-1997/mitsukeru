const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const url = process.env.MITSUKERU_TEST_URL || 'http://127.0.0.1:4384/';
const check = (p, fn, arg) => p.waitForFunction(fn,arg,{timeout:120000});

async function checkPublicPages(p, width, height) {
    await p.setViewportSize({width,height});
    await p.goto(url);
    await check(p,()=>document.querySelector('#hero-video')?.currentTime>0);
    const hero=await p.evaluate(()=>{
        const frame=document.querySelector('#hero-video'), video=frame.getBoundingClientRect();
        const nav=document.querySelector('#site-header').getBoundingClientRect();
        const headline=document.querySelector('#hero-title').getBoundingClientRect();
        const cta=document.querySelector('.hero-actions .mk2-primary').getBoundingClientRect();
        return {gap:headline.top-nav.bottom, width:video.width, ratio:video.width/video.height,
                source:frame.videoWidth, cta:cta.bottom, behind:video.left<cta.right&&video.right>cta.left&&video.top<cta.bottom&&video.bottom>cta.top, fit:getComputedStyle(frame).objectFit, overflow:document.documentElement.scrollWidth-innerWidth};
    });
    assert.ok(hero.gap>=0 && hero.gap<100,JSON.stringify(hero));
    assert.ok(hero.width<=hero.source && Math.abs(hero.ratio-16/9)<.02 && hero.fit==='contain', JSON.stringify(hero));
    assert.ok(hero.cta<height && hero.overflow<=2 && hero.behind,JSON.stringify(hero));
    await p.screenshot({path:path.join(__dirname,'results/refinement-home-'+width+'.png')});
    assert.equal(await p.locator('.benchmark-track img').count(),9);
    await p.getByRole('button',{name:'See benchmarks'}).click();
    await check(p,()=>document.querySelector('#benchmark-title').getBoundingClientRect().top<200);
    await p.goto(url+'#science/engines');
    assert.equal(await p.locator('.science-diagram').count(),4);
    for(const i of [0,1,2,3]){
        await p.locator('[data-science-step="'+i+'"]').click();
        assert.equal(await p.locator('.science-feature:visible').count(),1);
        assert.equal(await p.locator('.science-feature:visible img').count(),0);
    }
    await p.goto(url+'#science/capabilities');
    assert.equal(await p.locator('.capability-route').count(),4);
    await p.goto(url+'#science/comparison');
    assert.equal(await p.locator('.comparison-summary > div').count(),3);
    assert.equal(await p.locator('.mk2-comparison img').count(),0);
    return hero;
}
async function checkWorkflows(p) {
    await p.goto(url+'#workbench/design');
    await check(p,()=>document.querySelector('#structure-loading')?.hidden);
    assert.match(await p.locator('#structure-coverage').textContent(),/1210/);
    assert.equal(await p.locator('#design-tab').isVisible(),true);
    assert.equal(await p.getByRole('button',{name:'Generate in pocket'}).isEnabled(),false);
    await p.locator('#structure').selectOption('2ITY');
    await check(p,()=>document.querySelector('#structure-loading')?.hidden && document.querySelector('#structure-coverage')?.textContent.includes('300 observed'));
    await p.locator('#design-pick-pocket').click();
    await p.locator('#pocket-select').selectOption('1');
    await p.locator('#use-pocket').click();
    await check(p,()=>document.querySelector('#design-site')?.textContent.includes('Saved pocket 1'));
    await p.locator('#open-structure-design').click();
    await p.locator('#design-example').click();
    await p.getByRole('button',{name:'Generate in pocket'}).click();
    await p.locator('#workbench-activity').getByRole('status').filter({hasText:'Pocket design'}).waitFor({timeout:30000});
    await p.getByRole('button',{name:'Use selected designs'}).waitFor({timeout:180000});
    assert.equal(await p.locator('#fragment-design-output .molecule-row').count(),2);
    await p.getByRole('button',{name:'Use selected designs'}).click();
    assert.equal(await p.locator('#candidates-tab').isVisible(),true);
    await p.locator('#import-molecules').click();
    await check(p,()=>document.querySelectorAll('#candidate-list .molecule-row').length===2);
    await p.locator('#add-reference-ligand').click();
    await check(p,()=>document.querySelectorAll('#candidate-list .molecule-row').length===3);
    await p.locator('#open-candidate-hit').click();
    await p.getByRole('button',{name:'Run binding screen'}).click();
    await check(p,()=>document.querySelector('#run-status')?.textContent==='Evaluation complete.');
    assert.match(await p.locator('#hit-summary').textContent(),/3 screened/);
    const screen=await p.locator('#hit-summary').textContent();
    await p.locator('#only-hits').check();
    assert.ok(await p.locator('#comparison-body tr').count()<=3);
    await p.locator('[data-tab="docking"]').click();
    await p.locator('#dock-molecule').selectOption({label:'Gefitinib'});
    await p.locator('#dock-candidate').click();
    await p.locator('#workbench-activity').getByRole('status').filter({hasText:'Docking'}).waitFor({timeout:30000});
    await p.screenshot({path:path.join(__dirname,'results/refinement-docking-active.png')});
    if(process.env.MITSUKERU_COMPLETE_DOCK==='1'){
        await p.waitForFunction(()=>document.querySelector('#docking-status')?.textContent==='Docking complete',null,{timeout:420000});
        assert.equal(await p.locator('#docking-result select option').count(),40);
    }else{
        await p.locator('#dock-cancel').click({timeout:90000});
        await check(p,()=>document.querySelector('#docking-status')?.textContent.toLowerCase().includes('cancelled'));
    }
    return {fullEGFR:1210, designs:2,screen,dock:process.env.MITSUKERU_COMPLETE_DOCK==='1'?'40 poses':'submitted and cancelled'};
}
(async()=>{
    const browser = await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe',args:['--enable-unsafe-swiftshader']});
    try{
        const page=await browser.newPage();
        const errors=[];
        page.on('pageerror',error=>errors.push(error.message));
        const report={};
        if(process.env.MITSUKERU_WORKBENCH_ONLY!=='1') for(const [w,h] of [[1366,641],[390,720]]) report[w]=await checkPublicPages(page,w,h);
        if(process.env.MITSUKERU_STATIC_ONLY!=='1'){
            await page.setViewportSize({width:1366,height:768});
            report.workflow=await checkWorkflows(page);
        }
        assert.deepEqual(errors,[]);
        fs.writeFileSync(path.join(__dirname,'results',new URL(url).hostname==='127.0.0.1'?'refinement-local.json':process.env.MITSUKERU_STATIC_ONLY==='1'?'refinement-live-layout.json':'refinement-live.json'),JSON.stringify(report,null,2));
        console.log(JSON.stringify(report));
    }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
