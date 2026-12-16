const {chromium}=require(require.resolve('playwright',{paths:[process.env.HOME+'/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
const assert=require('node:assert/strict'),crypto=require('node:crypto'),path=require('node:path'),{pathToFileURL}=require('node:url');
const sha=t=>t?crypto.createHash('sha256').update(t,'utf8').digest('hex'):null;
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--no-first-run']});
 try{
  const p=await b.newPage({viewport:{width:1440,height:900}}),errors=[];
  p.setDefaultTimeout(28000);
  p.on('pageerror',e=>{errors.push(e.message);console.log('JS',e.message.slice(0,130))});
  p.on('response',r=>{if(r.status()>=400 && !r.url().endsWith('favicon.ico'))errors.push(r.status()+' '+r.url().slice(0,120))});
  await p.route(/^https?:/,r=>['127.0.0.1','exabite-traces.fly.dev'].includes(new URL(r.request().url()).hostname)?r.continue():(errors.push('external'),r.abort()));
  const target=process.argv[2]||'client.html';
  await p.goto(target.startsWith('http')?target:pathToFileURL(path.resolve(target)).href);
  await p.waitForSelector('#reasons[data-turn]');
  await p.waitForFunction(()=> document.querySelector('#replay').readyState>1);
  await p.waitForTimeout(220);
  assert.equal(await p.locator('#reasons').getAttribute('data-turn'),'2');
  assert.equal(await p.locator('#now .call .name').first().textContent(),'apply_end_effector_delta');
  assert.ok((await p.locator('#reason-phase').textContent()).startsWith('Turn 2 '));
  assert.equal(await p.getByRole('heading',{name:/Native CoT/i}).count(),1);
  assert.equal(await p.locator('footer,#reasons .source-context,#reasons .turn-label').count(),0);
  assert.equal(await p.locator('#provenance').count(),0);
  assert.equal(await p.locator('[data-pace="moves"]').getAttribute('aria-pressed'),'true');
  assert.ok((await p.locator('#sim-time').textContent()).includes('105.138'));
  assert.equal((await p.locator('#reasons [data-field="replay"]').textContent()).length,36473);
  console.log("PASS: turn 2 at the first motion, all passage text, label and timing");
  await p.screenshot({path:"turn2-live.png"});
  await p.reload();
  await p.waitForSelector('#reasons[data-turn="2"]');
  console.log('source',p.url().split('/').pop(),'nav',await p.locator('nav').innerText());
  await p.screenshot({path:'first.png'});
  assert.equal(await p.locator('#provenance').count(),0);assert.equal((await p.content()).toLowerCase().includes('supplied opening text'),false);
  const evidence=require('./evidence.json');
  assert.equal(await p.locator('#turns button').count(),16);
  const check=async(r,base)=>{
    assert.equal(await p.locator(base+' [data-field=provider], '+base+' [data-field=scratchpad], '+base+' .omission').count(),0);
    assert.equal(await p.locator(base+' .turn-label, '+base+' .source-context, footer').count(),0);
    for(const field of ['replay']){
      const x=p.locator(base+' [data-field="'+field+'"]');
      const count=await x.count();
      assert.equal(count,r[field]?1:0);
      const text=await x.textContent();
      assert.equal(sha(text),r[field],base+' '+r.turn+' '+field);
      assert.equal([...text].length,r.native_chars);
      assert(!/\[…\]|\{\.\.\.\}|\b(?:operator_note|scratchpad|decision_explanation|characters?|chars?|verbatim|paragraphs?)\b/i.test(text));
      assert.equal(r.source===r.replay,![1,2,13].includes(r.turn));
    }
  };
  for(const r of evidence){
    await p.locator('#turns button').nth(r.turn-1).click();
    assert.equal(await p.locator('#reasons').getAttribute('data-turn'),String(r.turn));
    await check(r,'#reasons');
    if(r.turn===9){
      await p.waitForTimeout(200);await p.screenshot({path:'lift.png'});
      await p.locator('#now .call .name').first().click();await p.waitForSelector('dialog[open] [data-field=command]');await p.click('#close');
    }
    for(const i of r.events){
      const state=await p.evaluate(i=>{const pick=document.querySelector('#call-picker');pick.value=String(i);pick.dispatchEvent(new Event('change'));
        const q=s=>document.querySelector(s);
        const e=window.RUNS['bowl-carbon'].events[i];
        return {turn:+q('#reasons').dataset.turn,visible:[...document.querySelectorAll('#now .call .name')].some(el=>el.textContent===e.name),picker:+pick.value,menu:[...document.querySelectorAll('button,summary,select')].filter(b=>b.getClientRects().length&&/compare|blind|at decision|inversion|scratchpad/i.test(b.textContent)).length}
      },i);
      assert.deepEqual(state,{turn:r.turn,visible:true,picker:i,menu:0});
    }
  }
  await p.click('#transcript-tab'); assert.equal(await p.getByText('Native CoT reconstruction',{exact:true}).count(),16);
  for(const r of evidence)await check(r,'#transcript-turn-'+r.turn);
  assert.equal(await p.locator('#transcript [data-field=command]').count(),28);
  assert.equal(await p.locator('#transcript [data-field=result]').count(),28);
  await p.click('#tools');assert.equal(await p.locator('#modal .tool').count(),7);await p.click('#close');
  await p.click('#playback-tab');
  await p.locator('#turns button').nth(8).click();
  for(const [width,height] of [[1280,740],[1100,770],[825,890],[390,844]]){
    await p.setViewportSize({width,height});await p.waitForTimeout(150);
    const widthExtra=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    console.log(width,'overflow',widthExtra);assert(widthExtra<2);
    if(width!==1100)await p.screenshot({path:'size'+width+'.png'});
  }
  assert.deepEqual(errors,[]);
  console.log('PASS 28 calls and results, 16 replay selections (T1 and T13 extended, T2 formatting cuts), no provider fields in both playback and transcript. 7 tools.');
 }finally{await b.close()}
})().catch(e=>{console.error((e.stack||e.message).slice(0,630));process.exitCode=1});
