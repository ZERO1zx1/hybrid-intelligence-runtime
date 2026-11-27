const assert = require('node:assert/strict');
(async () => {
 const browserPath = process.env.HIR_CHROMIUM_PATH;
 const { chromium } = require(process.env.HIR_PLAYWRIGHT_CORE || 'playwright-core');
 const browser = await chromium.launch({ executablePath: browserPath, chromiumSandbox: true });
 try {
   const page = await browser.newPage({ viewport:{width:1280,height:800} });
   const url = process.env.HIR_STUDIO_URL || 'http://127.0.0.1:18094';
   await page.goto(url);
   await page.getByRole('heading',{name:'HIR Studio'}).waitFor();
   await page.getByText('0 active, 0 waiting',{exact:true}).waitFor();
   await page.locator('#prompt').focus();
   await page.keyboard.insertText('studio task');
   await page.keyboard.press('Tab');
   assert.equal(await page.locator('#submit').evaluate(n=>n===document.activeElement),true);
   await page.keyboard.press('Enter');
   await page.locator('#cancel').waitFor();
   await page.waitForFunction(()=>!document.querySelector('#cancel').disabled);
   await page.locator('#cancel').click();
   await page.getByText('Request cancelled or conflicted',{exact:true}).waitFor();
   await page.getByRole('cell',{name:'cancelled',exact:true}).waitFor();
   await page.getByText('Model inventory',{exact:true}).click();
   await page.getByText('Qwen3-1.7B-Q4_K_M.gguf',{exact:false}).waitFor();
   await page.getByText('Training quality gate',{exact:true}).click();
   await page.getByText('Adapter activation is disabled.',{exact:false}).waitFor();
   await page.getByText('Historical benchmark',{exact:true}).click();
   await page.getByText('210/210 correct',{exact:false}).waitFor();
   await page.getByText('Gateway diagnostics',{exact:true}).click();
   await page.getByText('8 threads',{exact:false}).waitFor();
   await page.screenshot({path:'reports/studio-desktop.png'});
   await page.setViewportSize({width:390,height:844});
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
   await page.screenshot({path:'reports/studio-mobile.png'});
   console.log(JSON.stringify({rendered:true, keyboard_submit:true,cancelled:true,mobile_no_horizontal_overflow:true,journal_events:true,model_catalog:true,training_gate:true,benchmark_evidence:true,diagnostics:true}));
 } finally { await browser.close() }
})().catch(error=>{console.error(error);process.exitCode=1});
