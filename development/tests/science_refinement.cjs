const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {chromium}=require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe',args:['--enable-unsafe-swiftshader']});
 const report={};const url=process.env.MITSUKERU_TEST_URL||'https://metastability.tech/mitsukeru/';
 try{
  const p=await browser.newPage();const errors=[];
  p.on('pageerror',error=>errors.push(error.message));
  if(process.env.MITSUKERU_STAGE_ASSETS==='1')await p.route('**/*',async route=>{
   const u=new URL(route.request().url());
   const root=path.resolve(__dirname,'../app/web');
   let relative=u.pathname.startsWith('/mitsukeru/')?u.pathname.slice('/mitsukeru/'.length):u.pathname.slice(1);
   const filename=path.resolve(root,relative);
   if(!u.pathname.startsWith('/api/')&&filename.startsWith(root+path.sep)&&fs.existsSync(filename)&&fs.statSync(filename).isFile()&&!relative.startsWith('vendor/'))
    await route.fulfill({path:filename});
   else await route.continue();
  });
  for(const [width,height] of [[1366,768],[390,720]]){
   await p.setViewportSize({width,height});
   await p.goto(url);
   await p.locator('#benchmark-select').waitFor();
   assert.equal(await p.locator('.benchmark-track img').count(),11);
   const images=await p.locator('.benchmark-track img').evaluateAll(images=>images.map(image=>image.src));
   assert.equal(new Set(images).size,11);
   await p.locator('#benchmark-select').selectOption('1');
   await p.waitForFunction(()=>document.querySelector('#benchmark-position').textContent.includes('EGFR'));
   await p.goto(url+'#science/engines');
   await p.locator('[data-source-view=construct]').click();
   assert.match(await p.locator('[data-source-count]').textContent(),/300/);
   await p.locator('[data-source-view=full]').click();
   assert.match(await p.locator('[data-source-count]').textContent(),/1,210/);
   for(const i of [1,2,3]){
    await p.locator('[data-science-step="'+i+'"]').click();
    assert.equal(await p.locator('.science-feature:visible').count(),1);
   }
   await p.locator('[data-science-step="2"]').click();
   await p.locator('[data-contact-toggle]').click();
   assert.equal(await p.locator('.science-contact-lines').isVisible(),false);
   await p.screenshot({path:'tests/results/science-physics-'+width+'.png',fullPage:true});
   await p.goto(url+'#science/comparison');
   await p.locator('#comparison-cohort').selectOption('known');
   assert.equal(await p.locator('.docking-case-matrix>div').count(),7);
   for(const value of ['unknown','mapk','erlotinib']){
    await p.locator('#comparison-cohort').selectOption(value);
    assert.equal(await p.locator('.evidence-bar-row').count(),2);
   }
   await p.screenshot({path:'tests/results/science-comparison-'+width+'.png',fullPage:true});
   await p.goto(url+'#science/capabilities');
   for(const i of [0,1,2,3]){
    await p.locator('[data-science-step="'+i+'"]').click();
    assert.equal(await p.locator('.science-feature:visible .capability-process li').count(),3);
   }
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth)<=2);
   report[width]={gallery:11,distinctImages:11,engines:4,comparisons:4,capabilityFlows:4};
  }
  await p.setViewportSize({width:1366,height:768});
  await p.locator('.variant-assessment>summary').click();
  await p.locator('#variant-input').fill('R130Q\nC124S\nG129E');
  const started=Date.now();
  await p.getByRole('button',{name:'Assess variants',exact:true}).click();
  try {await p.locator('#variant-results table').waitFor({timeout:90000});}
  catch(error){console.log(JSON.stringify({ptenStatus:await p.locator('#variant-status').textContent(),pageErrors:errors}));throw error;}
  assert.match(await p.locator('#variant-results').textContent(),/Review catalytic-site substitution/);
  report.pten={rows:await p.locator('#variant-results tr').allTextContents(),browserMs:Date.now()-started,time:await p.locator('#variant-time').textContent()};
  await p.screenshot({path:'tests/results/pten-assessment-current.png',fullPage:true});
  await p.locator('#variant-clear').click();
  assert.equal(await p.locator('#variant-results table').count(),0);
  await p.locator('#variant-input').fill('R999Q');
  await p.getByRole('button',{name:'Assess variants',exact:true}).click();
  await p.waitForFunction(()=>!document.querySelector('#variant-status').hasAttribute('data-busy'));
  report.pten.invalid=await p.locator('#variant-status').textContent();
  assert.match(report.pten.invalid,/canonical PTEN sequence/);
  assert.deepEqual(errors,[]);
  fs.writeFileSync('tests/results/science-refinement-'+(process.env.MITSUKERU_STAGE_ASSETS==='1'?'stage':'live')+'.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});