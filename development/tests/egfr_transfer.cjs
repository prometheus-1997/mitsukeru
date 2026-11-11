const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('C:/Users/YASH/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'C:/Users/YASH/AppData/Local/ms-playwright/chromium-1234/chrome-win64/chrome.exe',args:['--enable-unsafe-swiftshader']});
 const reports=[];
 const out='tests/results/egfr-transfer';
 try{
  const p=await browser.newPage();
  await p.goto('https://metastability.tech/mitsukeru/#workbench/docking');
  await p.waitForFunction(()=>document.querySelector('#structure-loading')?.hidden,null,{timeout:180000});
  await p.waitForFunction(()=>[...document.querySelector('#dock-reference').options].some(o=>o.value==='2ITY'));
  await p.locator('#dock-reference').selectOption('2ITY');
  await p.waitForFunction(()=>[...document.querySelector('#dock-pocket').options].some(o=>o.value==='1'));
  await p.locator('#dock-pocket').selectOption('1');
  await p.waitForFunction(()=>document.querySelector('#dock-site-summary').textContent.includes('Pocket 1 saved'));
  for(const [ccd,name] of [['FMM','Lapatinib'],['03P','TAK-285']]){
   await p.locator('#dock-library').selectOption(ccd);
   await p.locator('#dock-import-reference').click();
   await p.waitForFunction(name=>document.querySelector('#dock-molecule').selectedOptions[0].text===name,name);
   for(const method of ['search','template']){
    const previous=await p.locator('#dock-history').inputValue();
    await p.locator('#dock-method').selectOption(method);
    const start=Date.now();
    await p.locator('#dock-candidate').click();
    await p.waitForFunction(previous=>document.querySelector('#dock-history').value!==previous&&
      !document.querySelector('#docking-status').hasAttribute('data-busy')&&document.querySelector('#dock-cancel').hidden,previous,{timeout:900000});
    const state=await p.locator('#docking-status').textContent();
    const id=await p.locator('#dock-history').inputValue();
    const report={name,ccd,method,state,browserMs:Date.now()-start};
    const response=await p.request.get(new URL('/api/jobs/'+id,p.url()).href);
    const job=await response.json();
    report.status=job.status;
    report.computeSeconds=job.receipt?.resource_usage?.wall_seconds;
    report.error=job.error;
    if(job.status==='complete'){
      const poses=job.receipt.result.result.poses;
      report.poses=poses.length;
      fs.writeFileSync(path.join(out,name+'-'+method+'.sdf'),poses.map(p=>p.molfile.trimEnd()+'\n$$$$\n').join(''));
      fs.writeFileSync(path.join(out,name+'-'+method+'-record.json'),JSON.stringify(job,null,2));
    }
    reports.push(report);
    fs.writeFileSync(path.join(out,'execution.json'),JSON.stringify(reports,null,2));
    console.log(JSON.stringify(report));
   }
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});