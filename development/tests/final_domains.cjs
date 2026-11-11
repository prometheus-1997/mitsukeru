const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const {chromium}=require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=> {
 const browser=await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe'});
 try {
 const page=await browser.newPage();
 const expected=JSON.parse(fs.readFileSync('deployment/cloudflare/mitsukeru/public/release.json','utf8'));
 const results=[];
 for(const url of ['https://metastability.tech/mitsukeru/','https://mitsukeru.metastability.tech/']){
  const response=await page.goto(url);
  assert.equal(response.headers()['x-mitsukeru-release'],expected.script);
  const script=await page.request.get(url+expected.script);
  assert.ok(script.ok());
  assert.equal(crypto.createHash('sha256').update(await script.body()).digest('hex'),expected.bundleSha256);
  const images=await page.locator('.benchmark-track img').evaluateAll(elements=>elements.map(e=>e.src));
  assert.equal(new Set(images).size,11);
  const checks=await Promise.all(images.map(async image=>{const response=await page.request.head(image);return {ok:response.ok(),type:response.headers()['content-type']};}));
  assert.ok(checks.every(r=>r.ok&&r.type.startsWith('image/')),JSON.stringify(checks));
  results.push({url,script:expected.script,hashVerified:true,galleryMedia:checks.length});
 }
 const local='http://127.0.0.1:4382/';
 await page.goto(local);
 const response=await page.request.get(local+'workbench-layout.js');
 const localJs=await response.text();
 assert.ok(localJs.includes('dock-representation'));
 const health=await page.request.get(local+'api/health');
 assert.ok(health.ok());
 results.push({url:local,frontendVerified:true,engineHealth:health.status()});
 fs.writeFileSync('tests/results/final-product/domain-and-laptop-verification.json',JSON.stringify(results,null,2));
 console.log(JSON.stringify(results));
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
