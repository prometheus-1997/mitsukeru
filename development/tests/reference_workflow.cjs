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
                source:frame.videoWidth, heroWidth:frame.closest('.mk2-hero').getBoundingClientRect().width, ctaLeft:cta.left, cta:cta.bottom, behind:video.left<cta.right&&video.right>cta.left&&video.top<cta.bottom&&video.bottom>cta.top, fit:getComputedStyle(frame).objectFit, overflow:document.documentElement.scrollWidth-innerWidth};
    });
    assert.ok(hero.gap>=0 && hero.gap<100,JSON.stringify(hero));
    assert.ok(Math.abs(hero.width-hero.heroWidth)<2 && hero.fit==='cover' && hero.ctaLeft<65, JSON.stringify(hero));
    assert.ok(hero.cta<height && hero.overflow<=2 && hero.behind,JSON.stringify(hero));
    await p.screenshot({path:path.join(__dirname,'results/reference-home-'+width+'.png')});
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

async function checkWorkflow(page) {
    const option = (id, value) => check(page,([id,value])=>[...document.querySelector(id).options].some(o=>o.value===value),[id,value]);
    const click = id => page.locator(id).click();
    const stage = text => page.locator('#workbench-activity').getByRole('status').filter({hasText:text});
    const receipts={};
    page.on('response',async response=>{
        if(!/\/api\/jobs\/[^/?]+$/.test(response.url())||!response.ok())return;
        const data=await response.json().catch(()=>null);
        if(data?.status==='complete')receipts[data.id]=data;
    });
    await page.goto(url+'#workbench');
    await check(page,()=>document.querySelector('#structure-loading')?.hidden);
    assert.match(await page.locator('#structure-coverage').textContent(),/1210/);
    await click('[data-tab=docking]');
    await option('#dock-reference','2ITY');
    const library=await page.locator('#dock-library option').allTextContents();
    assert.equal(library.length,5);
    await page.locator('#dock-reference').selectOption('2ITY');
    await option('#dock-pocket','1');
    await page.locator('#dock-pocket').selectOption('1');
    await check(page,()=>document.querySelector('#dock-site-summary').textContent.includes('Pocket 1 saved'));
    assert.equal(await page.locator('#dock-candidate').isEnabled(),false);
    for(const [ccd,name] of [['IRE','Gefitinib'],['AQ4','Erlotinib']]){
        await page.locator('#dock-library').selectOption(ccd);
        await click('#dock-import-reference');
        await check(page,name=>document.querySelector('#dock-molecule').selectedOptions[0].text===name,name);
    }
    await click('[data-tab=hit]');
    assert.match(await page.locator('#hit-selected').textContent(),/2 selected/);
    const screenAt=Date.now();
    await click('#evaluate');
    await check(page,()=>document.querySelector('#run-status')?.textContent==='Evaluation complete.');
    const screenMs=Date.now()-screenAt;
    const screen=await page.locator('#hit-summary').textContent();
    const screenContext=await page.locator('#results-context').textContent();
    assert.match(screen,/2 screened/);
    assert.equal(await page.locator('#comparison-body tr').count(),2);
    assert.equal(await page.locator('#comparison-body tr').first().locator('td').count(),5);
    const screenId=await page.locator('#screen-history').inputValue();
    await click('#clear-screen');
    assert.equal(await page.locator('#results-content').isVisible(),false);
    await page.locator('#screen-history').selectOption(screenId);
    await check(page,()=>!document.querySelector('#results-content')?.hidden);
    console.log(JSON.stringify({phase:'screen history restored',library,screen,screenContext,screenMs}));
    if(process.env.MITSUKERU_TEST_DOCK_ONLY!=='1'){
        await click('[data-tab=design]');
        await page.locator('#design-scaffold').selectOption('phenyl');
        await page.locator('#design-fragments').selectOption('starter');
        assert.equal(await page.locator('[name=fragments]').inputValue(),'[*:1]C\n[*:1]OC');
        await click('#design-clear');
        assert.equal(await page.locator('[name=scaffold]').inputValue(),'');
        await page.locator('#design-scaffold').selectOption('phenyl');
        await page.locator('#design-fragments').selectOption('starter');
        await page.getByRole('button',{name:'Generate in pocket'}).click();
        await stage('Pocket design').waitFor({timeout:30000});
        await page.getByRole('button',{name:'Use selected designs'}).waitFor({timeout:150000});
        assert.equal(await page.locator('#fragment-design-output .molecule-row').count(),2);
        await click('#design-clear');
        assert.equal(await page.locator('#fragment-design-output .molecule-row').count(),0);
        console.log('Pocket design calculated and cleared');
    }
    await click('[data-tab=docking]');
    await page.locator('#dock-molecule').selectOption({label:'Erlotinib'});
    const dockAt=Date.now();
    await click('#dock-candidate');
    await stage('Docking').waitFor({timeout:30000});
    await page.screenshot({path:path.join(__dirname,'results/reference-docking-active.png')});
    console.log('Erlotinib job submitted');
    await page.waitForFunction(()=>document.querySelector('#docking-status')?.textContent==='Docking complete',null,{timeout:420000});
    const dockMs=Date.now()-dockAt;
    const poseCount=await page.locator('#docking-result select option').count();
    assert.ok(poseCount>0);
    const download=page.waitForEvent('download');
    await page.getByRole('button',{name:'Export ranked poses'}).click();
    await (await download).saveAs(path.join(__dirname,'results/erlotinib-2ity-poses.sdf'));
    const dockId=await page.locator('#dock-history').inputValue();
    await click('#dock-clear');
    assert.equal(await page.locator('#dock-molecule').inputValue(),'');
    assert.equal(await page.locator('#docking-result select').count(),0);
    assert.equal(await page.locator('#dock-candidate').isEnabled(),false);
    await page.locator('#dock-history').selectOption(dockId);
    await check(page,()=>document.querySelectorAll('#docking-result select option').length>0);
    await page.getByRole('button',{name:'View pose in structure'}).click();
    await page.locator('#hide-docked-pose').waitFor({timeout:60000});
    await page.screenshot({path:path.join(__dirname,'results/reference-erlotinib-pose.png')});
    let template;
    if(process.env.MITSUKERU_TRY_TEMPLATE==='1'){
        await click('[data-tab=docking]');
        await page.locator('#dock-molecule').selectOption({label:'Erlotinib'});
        await page.locator('#dock-method').selectOption('template');
        const start=Date.now();
        await click('#dock-candidate');
        await page.waitForFunction(previous=>document.querySelector('#dock-history').value!==previous&&document.querySelector('#docking-status')?.textContent==='Docking complete',dockId,{timeout:420000});
        const templateId=await page.locator('#dock-history').inputValue();
        assert.notEqual(templateId,dockId);
        const exportTemplate=page.waitForEvent('download');
        await page.getByRole('button',{name:'Export ranked poses'}).click();
        await (await exportTemplate).saveAs(path.join(__dirname,'results/erlotinib-2ity-template-poses.sdf'));
        template={poseCount:await page.locator('#docking-result select option').count(),wallMs:Date.now()-start,seconds:receipts[templateId]?.receipt?.resource_usage?.wall_seconds};
        console.log(JSON.stringify({phase:'template-guided docking complete',template}));
    }
    const job=receipts[dockId];
    const screenJob=receipts[screenId];
    const jobSeconds=record=>record?.receipt?.resource_usage?.wall_seconds??null;
    return {library,screen,screenContext,template,screenMs,screenSeconds:jobSeconds(screenJob),poseCount,dockMs,dockSeconds:jobSeconds(job),dockingProtocol:job?.receipt?.result?.result?.search_protocol};
}
(async()=>{
    const browser=await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe',args:['--enable-unsafe-swiftshader']});
    try{
        const page=await browser.newPage();
        const errors=[];
        page.on('pageerror',error=>errors.push(error.message));
        page.on('console',event=>{if(event.type()==='error')console.log(event.text());});
        if(process.env.MITSUKERU_STAGE_ASSETS==='1'){
            const files=new Set(['workbench.js','workbench-layout.js','docking-panel.js','fragment-design.js','reference-ligands.js','repair.css']);
            await page.route('**/*',async route=>{
                const file=new URL(route.request().url()).pathname.split('/').at(-1);
                if(files.has(file))await route.fulfill({path:path.join(__dirname,'../app/web',file)});
                else await route.continue();
            });
        }
        const report={};
        if(process.env.MITSUKERU_TEST_DOCK_ONLY!=='1')for(const [w,h] of [[1366,641],[390,720]]) report[w]=await checkPublicPages(page,w,h);
        if(process.env.MITSUKERU_STATIC_ONLY!=='1'){
            await page.setViewportSize({width:1366,height:768});
            report.workflow=await checkWorkflow(page);
        }
        assert.deepEqual(errors,[]);
        fs.writeFileSync(path.join(__dirname,'results',process.env.MITSUKERU_STAGE_ASSETS==='1'?'reference-staged-e2e.json':'reference-live-e2e.json'),JSON.stringify(report,null,2));
        console.log(JSON.stringify(report));
    }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
