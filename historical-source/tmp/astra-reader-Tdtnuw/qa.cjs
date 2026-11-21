const {chromium}=require('/Users/dheeraj/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path');
(async()=>{
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
try {
 const page=await browser.newPage({viewport:{width:1120,height:900},acceptDownloads:true});
 const errors=[],network=[];page.on('pageerror',e=>errors.push(e.toString()));page.on('request',r=>{if(/^https?:/.test(r.url())) network.push(r.url())});
 await page.goto('file:///Users/dheeraj/Documents/ChatGPT/f/review/astra-sample/astra-full-outputs.html');
 const data=await page.locator('#records').textContent().then(JSON.parse);
 for(const r of data.records) {
  const article=page.locator('#'+r.key);assert.equal(await article.locator('blockquote').textContent(),r.task_prompt);
  const fields=await article.locator('pre.field').allTextContents();
  assert.equal(fields[0],r.provider_summary??r.scratchpad);assert.equal(fields[1],r.same_call_answer);
  if(r.kind==='requested_scratchpad') assert.equal(fields[2],r.full_user_message_from_collector_code);
 }
 await page.screenshot({path:'/tmp/astra-reader-Tdtnuw/desktop.png'});
 await page.getByRole('link',{name:'Warehouse deadline'}).click();
 await page.locator('#warehouse details summary').first().click();
 assert(await page.locator('#warehouse pre').first().isVisible());
 const downloaded=page.waitForEvent('download');await page.getByRole('button',{name:'Download exact records as JSON'}).click();
 const d=await downloaded;const local=await d.path();assert.deepEqual(JSON.parse(await fs.readFile(local,'utf8')),data);
 assert.equal(d.suggestedFilename(),'astra-sample-records.json');
 await page.setViewportSize({width:390,height:844});await page.goto(page.url().split('#')[0]+'#replay');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:'/tmp/astra-reader-Tdtnuw/mobile.png'});
 assert.deepEqual(errors,[]);assert.deepEqual(network,[]);console.log('All source fields match rendered text and JSON export; navigation, expansion and mobile widths pass. No external requests.');
} finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
