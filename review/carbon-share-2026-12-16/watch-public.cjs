'use strict';
// Run with node playthrough.cjs [path/to/standalone.html]. Only the CLI's stdout is written.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {chromium} = require(require.resolve('playwright', {paths: [
  __dirname, path.join(process.env.HOME,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules')
]}));
const source = fs.readFileSync('/Users/dheeraj/Documents/ChatGPT/Bowl-web-2026-12-15/client12/site/data/ramekin-carbon-whole-cot.js','utf8');
const truth = JSON.parse(source.slice(source.indexOf('=')+1).trim().replace(/;\s*$/,''));
const target = fs.readFileSync('address.txt','utf8');
const moves = truth.events.map(({turn,name,start,end},i)=>({n:i+1,turn,name,start,end}))
  .filter(e=>e.name==='apply_end_effector_delta');
const expectedTurns = truth.turns.map(t=>t.n);
assert.equal(expectedTurns.length,16);
assert.equal(truth.events.length,28);
assert.equal(moves.length,9);
assert.ok(truth.finished && truth.finish.pass);
const canon = url => url.replace(/[?#].*$/,'');
const allowed = url => /^(?:blob:|data:|about:blank$)/i.test(url) || canon(url).startsWith(target);

(async()=>{
  const browser=await chromium.launch({headless:true,
    executablePath:process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args:['--host-resolver-rules=MAP exabite-traces.fly.dev 66.241.125.77','--disable-background-networking','--no-first-run']});
  try {
    const ctx=await browser.newContext({viewport:{width:1440,height:900},serviceWorkers:'block'});
    const errors=[], blocked=new Set();
    const note = u => blocked.add(canon(u).slice(0,180));
    ctx.on('request',req=>{if(!allowed(req.url()))note(req.url());});
    await ctx.route('**/*',route=>{
      const u=route.request().url();
      if(allowed(u))return route.continue();
      note(u);return route.abort();
    });
    if(ctx.routeWebSocket)await ctx.routeWebSocket('**/*',socket=>{note(socket.url());return socket.close();});
    const page=await ctx.newPage();
    page.setDefaultTimeout(44000);
    page.on('pageerror',e=>errors.push(e.message.slice(0,250)));
    page.on('websocket',w=>note(w.url()));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,210));});
    await page.goto(target,{waitUntil:'domcontentloaded',timeout:30000});
    await page.waitForFunction(()=>{
      const v=document.querySelector('#replay'),r=document.querySelector('#reasons');
      return v && v.readyState>=2 && !v.seeking && Number(r?.dataset.turn)===1 &&
        document.querySelectorAll('#cameras canvas').length===2;
    });
    // The page exposes only rendered DOM, media, and QA-owned observations to this check.
    await page.evaluate(({moves,fps})=>{
      const $=s=>document.querySelector(s), v=$('#replay'),tl=$('#timeline'),play=$('#play');
      const measured=window.__playthroughQA={turns:[],moves:[],settled:[],errors:[],samples:{},
        duration:Number(tl.getAttribute('aria-valuemax')),movie:v.duration,started:false,done:false,
        startTime:v.currentTime,maxGap:0};
      const scratch=document.createElement('canvas');scratch.width=scratch.height=72;
      const ctx=scratch.getContext('2d',{willReadFrequently:true});
      const cameraPixels=el=>{
        ctx.drawImage(el,0,0,72,72);
        return ctx.getImageData(0,0,72,72).data;
      };
      const baseline={}, pads={17:1.5,18:5,22:5};
      const remember=(a,k)=>{if(a.at(-1)!==k)a.push(k);};
      const problem=msg=>{if(measured.errors.length<8)measured.errors.push(msg);};
      let at=0,previous=-1,priorClock=-1,lastChange=0;
      const tick=now=>{
        try {
          const turn=Number($('#reasons').dataset.turn),playing=play.getAttribute('aria-label')==='Pause';
          if(!measured.started){
            if(!playing){requestAnimationFrame(tick);return;}
            measured.started=true;at=lastChange=now;
          }
          const t=v.currentTime,clock=Number(tl.getAttribute('aria-valuenow'));
          const call=$('#call-picker') ? Number($('#call-picker').value)+1 : null;
          remember(measured.turns,turn);
          if(clock<priorClock-.01)problem(['timeline rewind',priorClock,clock]);
          if(clock!==priorClock){measured.maxGap=Math.max(measured.maxGap,now-lastChange);lastChange=now;}
          priorClock=clock;
          if(v.error)throw Error('Media error '+v.error.code);
          if(!v.seeking && v.readyState>=2){
            if(t<previous-1/fps)problem(['video rewind',previous,t]);
            previous=t;
            if(playing && !v.paused && Math.abs(v.playbackRate-1)>.001)problem(['speed',v.playbackRate]);
            for(const e of moves){
              const moving=t>=e.start+.08 && t<=e.end-.08;
              const pad=pads[e.n];
              const settling=pad && t>e.end+pad-.55 && t<e.end+pad-.1;
              if(!moving && !settling)continue;
              if(turn!==e.turn || (call!==null && call!==e.n))
                problem(['wrong turn or call',e.n,e.turn,t,turn,call]);
              if(settling){remember(measured.settled,e.n);continue;}
              remember(measured.moves,e.n);
              const name=$('#now .call .name')?.textContent.trim();
              if(name!==e.name)problem(['wrong active tool',e.n,t,name]);
              const r=measured.samples[e.n]??={count:0,first:t,last:t,change:[0,0]};
              r.count++;r.last=t;
              const tiles=Array.from(document.querySelectorAll('#cameras canvas'));
              if(tiles.length!==2 || tiles.some(c=>c.hidden || !c.offsetWidth || !c.offsetHeight))
                problem(['camera not visible',e.n,t]);
              const current=tiles.map(cameraPixels);
              if(!baseline[e.n])baseline[e.n]=current;
              current.forEach((pixels,k)=>{
                let total=0;
                for(let i=0;i<pixels.length;i+=4)total+=Math.abs(pixels[i]-baseline[e.n][k][i]);
                r.change[k]=Math.max(r.change[k],total/(72*72));
              });
            }
          }
          if(!playing){
            measured.elapsed=(now-at)/1000;measured.done=true;
            return;
          }
          requestAnimationFrame(tick);
        }catch(err){problem(err.message);measured.done=true;}
      };
      requestAnimationFrame(tick);
    },{moves,fps:truth.fps});
    await page.click('#play');
    await page.waitForFunction(()=>window.__playthroughQA.done,null,{timeout:65000});
    await page.waitForFunction(()=>!document.querySelector('#replay').seeking);
    const record=await page.evaluate(()=>{
      const $=s=>document.querySelector(s),result=$('#outcome');
      return {...window.__playthroughQA, finalTime:$('#replay').currentTime,
        finalTimeline:Number($('#timeline').getAttribute('aria-valuenow')),
        finalTurn:Number($('#reasons').dataset.turn),lastCall:$('#call-picker') ? Number($('#call-picker').value)+1:null,
        outcome:[result?.innerText,result?.title,result?.getAttribute('aria-label')].join(' '),
        finished:$('#play').getAttribute('aria-label')==='Play'};
    });
    console.log(JSON.stringify({file:path.basename(target),...record,errors:[...record.errors,...errors],
      externalRequests:[...blocked]},(k,v)=>typeof v==='number'?Number(v.toFixed(4)):v,2));
    assert.deepEqual([...blocked],[],'External or sidecar resource request');
    assert.deepEqual([...errors,...record.errors],[],'Viewer failed during playback');
    assert.deepEqual(record.turns,expectedTurns,'Turn order or coverage');
    assert.deepEqual(record.moves,moves.map(e=>e.n),'Movement order or coverage');
    assert.deepEqual(record.settled,[17,18,22],'Missing follow-through');
    for(const e of moves){
      const row=record.samples[e.n];
      assert.ok(row.count>=2 && row.last-row.first>=.18,'Insufficient time on call '+e.n);
      assert.ok(row.change.every(v=>v>0),'No pixel change on one or both cameras for call '+e.n);
    }
    assert.ok(Math.abs(record.movie-truth.frames/truth.fps)<.02,'Unexpected movie duration');
    assert.ok(record.startTime<.1 && record.finished && record.finalTurn===16);
    assert.ok(Math.abs(record.finalTime-truth.duration)<2/truth.fps,'Did not reach the end of the archived simulation');
    assert.ok(Math.abs(record.finalTimeline-record.duration)<.02,'Timeline incomplete');
    assert.ok(record.duration<truth.duration && Math.abs(record.elapsed-record.duration)<Math.max(3,record.duration*.20),
      'Watch moves did not play through at real 1x speed');
    if(record.lastCall!==null)assert.equal(record.lastCall,truth.events.length);
    assert.match(record.outcome,/pass/i);
    assert.ok(record.outcome.includes(truth.finish.offset.toFixed(2)),'Wrong final offset');
    console.log('PASS · 16 turns · 9 movements · 3 settling windows · 1× · '+truth.finish.offset.toFixed(2)+' mm · deployed');
  }finally{await browser.close();}
})().catch(e=>{console.error(String(e.stack||e).slice(0,1400));process.exitCode=1;});
