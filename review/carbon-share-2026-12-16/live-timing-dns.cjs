const {chromium}=require(require.resolve('playwright',{paths:[process.env.HOME+'/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
const assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--host-resolver-rules=MAP exabite-traces.fly.dev 66.241.125.77','--disable-background-networking','--no-first-run']});
 const errors=[];
 try{
  const p=await browser.newPage({viewport:{width:1440,height:900}});
  p.setDefaultTimeout(45000);
  p.on('pageerror',e=>errors.push(e.message));
  await p.route(/^https?:/,r=>new URL(r.request().url()).hostname==='exabite-traces.fly.dev'?r.continue():(errors.push('unexpected external traffic'),r.abort()));
  await p.goto('https://exabite-traces.fly.dev/t/hr8mAx5CqNS1vbqefTjZk3xZjd0i/');
  await p.waitForFunction(()=>document.querySelector('#replay').readyState>=2);
  const state=()=>p.evaluate(()=>{
    const el=s=>document.querySelector(s);
    return {dur:+el('#timeline').getAttribute('aria-valuemax'),speed:+el('[data-rate][aria-pressed=true]').dataset.rate,sim:el('#sim-time').textContent,
      clock:el('#clock').textContent,left:el('#time-left').textContent,turn:+el('#reasons').dataset.turn,heading:el('#reason-phase').textContent,
      stamp:el('#turns button[aria-current=true] .info').textContent,mode:el('[data-pace][aria-pressed=true]').dataset.pace,frame:el('#replay').currentTime}
  });
  const flip=pace=>p.locator('[data-pace="'+pace+'"]').click();
  let start=await state();assert.equal(start.mode,'moves');assert.equal(start.speed,1);assert.ok(Math.abs(start.dur-34.37)<.01);
  await p.locator('#turns button').nth(8).click();await p.waitForFunction(()=>!document.querySelector('#replay').seeking);
  let a=await state();await flip('full');let f=await state();
  assert.equal(f.turn,9);assert.equal(f.speed,10);assert.equal(f.dur,435.13);assert.equal(f.stamp,'04:49');
  assert.equal(f.heading,'Turn 9 · Last capture 256.16 s');assert.equal(f.sim,'Sim 289.510 s');
  assert.equal(f.left,'05:10 of 10:00 left');assert.ok(Math.abs(a.frame-f.frame)<1/12);assert.equal(a.stamp,'00:11');
  await p.screenshot({path:'lift-full.png'});
  await p.reload();await p.waitForFunction(()=>document.querySelector('#replay').readyState>=2);
  assert.equal((await state()).mode,'full');assert.equal((await state()).turn,9);
  await p.click('[data-rate="5"]');await flip('moves');let q=await state();
  assert.equal(q.speed,1);assert.equal(q.stamp,'00:11');assert.equal(q.left,f.left);
  await flip('full');assert.equal((await state()).speed,5);await p.click('[data-rate="10"]');
  for(let i=0;i<16;i++){
    await p.locator('#turns button').nth(i).click();
    const at=await state();assert.equal(at.turn,i+1);assert.equal(at.stamp,at.clock.slice(2,7));
  }
  await p.keyboard.press('Home');await p.waitForFunction(()=>!document.querySelector('#replay').seeking);
  await p.click('#play');
  await p.waitForFunction(()=>parseFloat(document.querySelector('#timeline').getAttribute('aria-valuenow'))>.35);
  await flip('moves');assert.equal((await state()).speed,1);
  await flip('full');assert.equal((await state()).speed,10);
  await p.click('#play');await p.keyboard.press('Home');
  await p.waitForFunction(()=>!document.querySelector('#replay').seeking);
  console.log('PASS both modes, exact lift and capture time, all 16 action timestamps, reload, switch during play and paused');
  const check=await p.evaluate(()=>new Promise((resolve,reject)=>{
    const el=s=>document.querySelector(s),time=()=>Number(el('#timeline').getAttribute('aria-valuenow'));
    let prev=0,maxStep=0,off=0,start=performance.now(),turns=[],moves=[];
    const record=()=>{
      let t=time(),turn=+el('#reasons').dataset.turn;
      if(turns.at(-1)!==turn)turns.push(turn);
      if(el('#act-phase').textContent==='Running'&&el('#now .call .name')?.textContent==='apply_end_effector_delta'&&!moves.includes(turn))moves.push(turn);
      if(t<prev)return reject(Error('time reversed'));
      maxStep=Math.max(maxStep,t-prev);
      if(Math.abs(t-parseFloat(el('#sim-time').textContent.slice(4)))>.001)off++;
      prev=t;
      if(el('#play').getAttribute('aria-label')==='Play')return resolve({turns,moves,off,maxStep,elapsed:(performance.now()-start)/1e3,final:t,remaining:el('#time-left').textContent});
      if(performance.now()-start>80000)return reject(Error('stall'));
      requestAnimationFrame(record);
    };
    el('#play').click();record();
  }));
  console.log(JSON.stringify(check));fs.writeFileSync('timing-check.json',JSON.stringify({start,a,f,check},null,2));
  assert.equal(check.turns.length,16);assert.equal(check.moves.length,9);assert.equal(check.off,0);assert.equal(check.final,435.13);assert.equal(check.remaining,'02:44 of 10:00 left');assert(Math.abs(check.elapsed-43.513)<6);assert.deepEqual(errors,[]);
  console.log('PASS full playback 10x');
 }finally{await browser.close()}
})().catch(e=>{console.error((e.stack||e.message).slice(0,540));process.exitCode=1});
