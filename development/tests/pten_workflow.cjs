const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium}=require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe'});
 try{
  const p=await browser.newPage();
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.goto('https://metastability.tech/mitsukeru/#science/capabilities');
  await p.locator('.variant-assessment > summary').click();
  await p.locator('#variant-input').fill('R130Q\nC124S\nG129E');
  const start=Date.now();
  await p.getByRole('button',{name:'Assess variants',exact:true}).click();
  await p.locator('#variant-results table').waitFor({timeout:180000});
  const rows=await p.locator('#variant-results tr').allTextContents();
  assert.equal(rows.length,4);
  const endpoint=await p.locator('#variant-status').textContent();
  await p.locator('#variant-clear').click();
  assert.equal(await p.locator('#variant-results table').count(),0);
  await p.locator('#variant-input').fill('R999Q');
  await p.getByRole('button',{name:'Assess variants',exact:true}).click();
  await p.waitForFunction(()=>!document.querySelector('#variant-status').hasAttribute('data-busy'));
  const invalid=await p.locator('#variant-status').textContent();
  assert.equal(await p.locator('#variant-results table').count(),0);
  assert.match(invalid,/variant|position|sequence|substitution/i);
  assert.deepEqual(errors,[]);
  const report={endpoint,rows,browserMs:Date.now()-start,invalid};
  fs.writeFileSync('tests/results/pten-live.json',JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});