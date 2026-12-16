import React,{useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import D from './summary.json'
const tabs={style:'Reasoning style',motion:'Movement audit',controls:'Control tests',verify:'Verify'}
const movements=D.turns.filter(t=>t.judged)
const lead=n=>String(n).padStart(2,'0')
const delta=a=>a[1]-a[0]
const fmt=a=>(a>0?'+':'')+a.toFixed(3).replace('-','−')
const pct=(a,b)=>parseFloat((100*a/b).toFixed(1))+'%'
const url=t=>D.base+'?run=bowl-carbon&t='+(t.at-(t.judged||t.n===16?0:0.25)).toFixed(3)+'&speed=1&pace=moves&camera=continuous'
const w=(t,k)=>t.style[k]
const eligible=k=>D.turns.filter(t=>w(t,k)[0]&&w(t,k)[1])
const compare=(ts,k=64,idx=1)=>ts.filter(t=>w(t,k)[idx]&&delta(w(t,k)[idx])>delta(w(t,k)[0])).length
const above=(ts,k=64,idx=1)=>ts.filter(t=>w(t,k)[idx]&&delta(w(t,k)[idx])>0).length
const auct=(a,b)=>D.bench.reduce((s,x)=>s+D.bench.reduce((p,y)=>p+(x[a]>y[b]?1:x[a]===y[b]?.5:0),0),0)/D.bench.length**2
function Out({href,children,cls=''}){return <a className={cls} href={href} target="_blank" rel="noopener noreferrer">{children} <span aria-hidden="true">↗</span></a>}
function Switch({items,state,set,label}){return <div className="seg" aria-label={label} role="group">{items.map(([a,b])=><button key={a} onClick={()=>set(a)} aria-pressed={state===a}>{b}</button>)}</div>}
function Name({t}){return <Out cls="turn" href={url(t)}><span className="id">{lead(t.n)}</span> {t.name}</Out>}
function Intro({title,children}){return <div className="intro"><h1>{title}</h1><p>{children}</p></div>}
function Score({a,b,children}){return <div><div className="figure">{a}<small> / {b}</small></div><div className="description">{children}</div></div>}
function Style(){
 const [k,K]=useState(64)
 const ts=eligible(k),total=ts.length,more=compare(ts,k),pos=above(ts,k),ref=above(ts,k,0)
 const low=Math.min(-.6,Math.floor(Math.min(...ts.flatMap(t=>w(t,k).slice(0,2).map(delta)))*10)/10)
 const high=Math.max(.3,Math.ceil(Math.max(...ts.flatMap(t=>w(t,k).slice(0,2).map(delta)))*10)/10)
 const loc=a=>(100*(a-low)/(high-low))+'%'
 return <>
 <Intro title="Does the replay read more like reasoning?">We compared the reconstruction with Carbon’s provider summary from the same turn. A statistical test compares the style of each excerpt with an open model’s working and final answers. Carbon’s private transcript is unavailable, so we can compare style only.</Intro>
 <div className="styleGrid">
 <aside aria-live="polite">
 <div className="kicker">Paired comparison</div>
 <Score a={more} b={total}>replay excerpts scored higher than their corresponding summaries.</Score>
 <div className="asideRule"/>
 <div className="kicker">Above the model’s threshold</div>
 <Score a={pos} b={total}>replay excerpts scored above zero. {ref} of {total} provider excerpts did.</Score>
 <p className="tip">A higher score can still fall below zero. Neither count estimates how many original words were recovered.</p>
 <a className="next" href="#controls">See the known-text control →</a>
 </aside>
 <section className="plot" aria-label="Style scores in bits per character">
 <div className="flex flex-wrap justify-between items-center gap-3"><h2>Matched excerpts</h2><Switch items={[32,48,64,96,128].map(n=>[n,n])} state={k} set={K} label="Words per excerpt"/></div>
 <div className="legend"><span><i className="dot ref"/>Provider summary</span><span><i className="dot replay"/>Replay</span><span className="ml-auto">{k} words each</span></div>
 <div className="scoreRow axis"><span>Turn</span><div className="scale"><span>{low.toFixed(1)}</span><span className="zero" style={{left:loc(0)}}>0</span><span>+{high.toFixed(1)}</span></div><span>Change</span></div>
 {ts.map(t=>{let [a,b]=w(t,k).slice(0,2).map(delta);return <div className="scoreRow data" key={t.n} title={t.name+' · Provider '+fmt(a)+' · Replay '+fmt(b)}>
 <Name t={t}/><div className="track"><i className="mid" style={{left:loc(0)}}/><i className="bridge" style={{left:loc(Math.min(a,b)),right:100-parseFloat(loc(Math.max(a,b)))+'%'}}/><i className="dot ref" style={{left:loc(a)}}/><i className="dot replay" style={{left:loc(b)}}/><span className="sr-only">Summary {fmt(a)}, replay {fmt(b)}</span></div><span className={'mono '+(b>a?'bright':'down')}>{fmt(b-a)}</span></div>})}
 <p className="caption">Bits per character · Higher scores favor the working style. Turn links open the matching moment in playback.</p>
 </section></div>
 <details><summary>What was measured and which turns were excluded?</summary>
 <p>We take the middle {k} words from each text after lowercasing and splitting it into letter and number groups. Each excerpt gets two cross-entropy scores from character models trained on 25 Qwen3-1.7B examples. The displayed score is answer cross-entropy minus working cross-entropy. Values above zero favor the working model. The relationship may change across models, tasks and formats. This is a text statistic, separate from the provider’s internal probability distribution.</p>
 <p>Turn 5 has no provider summary. {D.turns.filter(t=>!ts.includes(t)&&t.n!==5).length>0?'At least one side was too short on turns '+D.turns.filter(t=>!ts.includes(t)&&t.n!==5).map(t=>t.n).join(', ')+'.':''} Each pair has equal weight. We chose the original 64-word setting in our earlier open-model study. The other windows test sensitivity.</p>
 <p>At 64 words, shifting the center by removing the supplied opening first changes the result to {compare(eligible(64),64,2)}/11 higher, with {above(eligible(64),64,2)}/11 above zero. The original central excerpts already excluded the supplied opening words. Moving the sample window changes what is measured. All turns come from one episode.</p>
 <table><thead><tr><th>Turn</th><th>Summary</th><th>Replay</th><th>Change</th></tr></thead><tbody>{ts.map(t=>{const [a,b]=w(t,k).slice(0,2).map(delta);return <tr key={t.n}><td>{lead(t.n)}</td><td>{fmt(a)}</td><td>{fmt(b)}</td><td>{fmt(b-a)}</td></tr>})}</tbody></table>
 </details>
 <details><summary>Can a text detector verify the original words?</summary><p>No. Both passages are model-generated. <Out href="https://www.pangram.com/knowledge-hub/how-does-pangram-work">Pangram’s documentation</Out> describes a classifier for human and AI writing. We did not submit the trace to Pangram. Our <a href="#controls">open-model control</a> tests whether the style score identifies the original among two model outputs.</p></details>
 </>}
const vec=a=>'('+a.map(x=>x<0?'−'+Math.abs(x):x>0?'+'+x:'0').join(', ')+')'
function Motion({live}){
 const [mode,set]=useState(0)
 const [expanded,expand]=useState(13)
 const marks=t=>mode&&t.n===12?[0,0,0]:t.judged
 const count=i=>movements.filter(t=>marks(t)[i]).length
 return <>
 <Intro title="Does the text match the move?">We checked what the reconstruction recommends against the command the simulator executed. Each column adds a requirement. These nine movements come from one successful bowl placement, 5.56 mm from center.</Intro>
 <div className="flex flex-wrap items-center justify-between gap-3 my-5"><h2>Command agreement</h2><Switch state={mode} set={set} label="Gripper interpretation" items={[[0,'Physical action'],[1,'Explicit grip mode']]}/></div>
 <p className="caption mb-5">Turn 12 says the fingers stay closed. Physical action credits that description for holding. Explicit grip mode requires it to distinguish holding from issuing a new close command.</p>
 <div className="stats">{[0,1,2].map((i)=><Score key={i} a={count(i)} b={9}>{['Translation and grip','Also the duration','Also the rejected translation and grip'][i]} · {pct(count(i),9)}</Score>)}</div>
 <div className="motionRow base"><span>Turn and action</span><span>Move</span><span>+ Time</span><span>+ Alt.</span><span/></div>
 {movements.map(t=><React.Fragment key={t.n}>
 <button className="motionRow line" aria-expanded={expanded===t.n} onClick={()=>expand(expanded===t.n?null:t.n)}><span><span className="id">{lead(t.n)}</span>{t.name}</span>
 {marks(t).map((a,i)=><span key={i} className={a?'bright':'dim'}>{a?'✓':'—'}<span className="sr-only">{a?'Matches':'Missing or conflicts'}</span></span>)}<span>{expanded===t.n?'−':'+'}</span></button>
 {expanded===t.n&&<section className="explainer">
 <div><div className="kicker">Executed · XYZ in mm</div><p className="mono">{vec(t.xyz)} · {t.grip} · {t.seconds} s</p></div>
 <div><div className="kicker">Recorded alternative · XYZ in mm</div><p className="mono">{vec(t.alt)} · {t.ag}</p></div>
 <p className="col-span-full">{t.note}</p>
 {live&&t.bounds.length>0&&<div className="col-span-full"><div className="kicker">Replay excerpts</div>{t.bounds.map(([i,j])=><blockquote key={i}>{Array.from(live[t.n-1]).slice(i,j).join('')}</blockquote>)}</div>}
 <div className="col-span-full"><Out href={url(t)}>Review turn {t.n} in playback</Out></div></section>}
 </React.Fragment>)}
 <p className="caption mt-4">✓ Match &nbsp; · &nbsp; — Missing, ambiguous or conflicting. Movement scores omit wrist rotation. All alternatives were recorded separately at decision time. They are comparison targets, not executed movements.</p>
 <details><summary>How were the matches graded?</summary><p>A reviewer read each displayed passage against the original record. We credit the immediate recommendation, including clear equivalents. The recorded alternative has to be identifiable. On turn 6 the two grip choices refer to the same descent. Requiring the second vector to be written again would reduce the final column to 2/9. No score here certifies every assertion or a hidden transcript.</p><p>All 28 calls remain in playback. This table scores the nine movement commands. It excludes observations and the final completion signal. Two excerpts, on turns 1 and 13, were extended from saved text after review. The model generated these reconstructions after the run. Their displayed lengths were guided by the original token counts. This is a retrospective audit.</p></details>
 </>}
function Controls(){
 const [pop,popset]=useState('moves')
 const p=D.pairs[pop]
 const comps=[['Working vs. final answer',auct('working','answer')],['Original working vs. new continuation',auct('known','continuation')]]
 const trials=movements.flatMap(t=>t.trials)
 return <>
 <Intro title="Can style identify the original?">We tested this on an open model where the exact words were available. The style score separated working from final answers. It was near chance at distinguishing the original from a new continuation.</Intro>
 <div className="two">
 <section className="panel"><div className="kicker">Known reference · Qwen3-1.7B</div><h2>Style discrimination</h2>
 {comps.map(([label,val])=><div className="bar" key={label}><div className="flex justify-between gap-4"><span>{label}</span><b className="mono">{val.toFixed(3)}</b></div><div className="ruler"><i style={{width:val*100+'%'}}/></div></div>)}
 <div className="flex justify-between caption"><span>0</span><span>0.5 · chance</span><span>1 · perfect</span></div>
 <p className="caption mt-5">AUROC measures how well the score ranks two groups. Each test uses 25 pairs across five related task families. The scoring model held out the family it tested.</p></section>
 <aside className="panel"><div className="kicker">Exact sequence check</div><Score a={D.bench.filter(b=>b.exact).length} b={D.bench.length}>new continuations exactly matched the 192 held-out tokens.</Score>
 <p>We gave the same open model the first 160 tokens of its recorded reasoning and sampled again. Twenty of the 25 continuations still scored above zero for working style.</p>
 <p className="caption">This illustrates a limitation of the test. It gives no estimate of Carbon’s word accuracy.</p></aside></div>
 <section className="section">
 <div className="kicker">Carbon · Separate replay trials</div><h2>Can a new reply identify the original action?</h2>
 <p>For each of the nine movements, three new replies were scored against the recorded choice. The original command and visible decision text were held back. These trials are separate from the passages in playback.</p>
 <div className="stats"><Score a={trials.filter(t=>t>=2).length} b={27}>matched translation, grip and duration</Score><Score a={trials.filter(t=>t===3).length} b={27}>also matched the rejected translation and grip</Score><Score a={0} b={27}>matched with no saved state or task context</Score></div>
 <p className="caption">All blank controls abstained. That baseline is much weaker than a reviewer with the task and video. The trials repeat nine decisions from a single run. They cannot establish original wording or performance on other tasks.</p>
 <details><summary>View the 27 outcomes and limitations</summary>
 <table><thead><tr><th>Turn</th><th>Trial 1</th><th>Trial 2</th><th>Trial 3</th></tr></thead><tbody>{movements.map(t=><tr key={t.n}><td>{lead(t.n)} · {t.name}</td>{t.trials.map((g,i)=><td key={i}>{['Abstain','Miss','Timed','Both'][g]}</td>)}</tr>)}</tbody></table>
 <p>Timed includes the motion, grip and duration. Both also includes the alternative. No rotation was scored. The reviewer could see the reference. Timed matches by trial were 9, 9 and 5. Three trial-three replies abstained, and the usage records leave it uncertain whether their saved state was processed. All three count as misses.</p>
 <p>Five requests overlapped during collection. Four earlier outputs could not be scored. One earlier output would change the stricter count from 17 to 16. The table shows the retained set. A separate shorter question with a different rubric including rotation scored 9/27. We did not pool these studies.</p></details>
 </section>
 <section className="section">
 <div className="kicker">Carbon · Source matching</div><h2>Can words alone identify the right turn?</h2>
 <p>For each passage, we ranked candidate provider summaries by shared vocabulary. The comparison excludes the supplied opening, numerical quantities, tool records and turn labels. Topic similarity can drive a match.</p>
 <Switch label="Comparison group" items={[['moves','9 moves'],['without2','Without turn 2'],['all','All paired turns']]} state={pop} set={popset}/>
 <div className="flex items-start flex-wrap gap-7 my-6"><Score a={p.correct} b={p.ids.length}>correct first choices</Score>
 <div className="flex flex-wrap gap-1.5 matches">{p.ids.map((n,i)=><div key={n} className={'mono pair '+(n===p.picks[i]?'bright':'dim')}>{lead(n)} → {lead(p.picks[i])}</div>)}</div></div>
 <p className="caption">Replay turn → best matching summary. {pop==='all'?'Turn 5 had no provider summary.':p.atLeast.toLocaleString('en-US')+' of '+p.permutations.toLocaleString('en-US')+' possible label assignments did at least as well ('+(100*p.atLeast/p.permutations).toFixed(2)+'%).'} Excluding turn 2 and refitting drops the movement result from 4/9 to 2/8. This exploratory comparison is sensitive to the candidate set.</p>
 <details><summary>How does the source check work?</summary><p>The test uses TF–IDF cosine similarity on lowercased alphabetic terms of three letters or more. It fits the vocabulary on the candidate summaries only. Each row is ranked independently, so several passages can pick the same summary. The shuffle holds those choices fixed and permutes labels. It is a descriptive check on this episode. The texts share source context and are not independent.</p></details>
 </section></>}
function download(data,name,type='application/json'){
 const url=URL.createObjectURL(new Blob([data],{type}))
 const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)
}
function csv(){
 const rows=[['turn','action','window_words','summary_word_count','replay_word_count','summary_score','replay_score','replay_minus_summary','xyz_grip','with_duration','with_alternative','displayed_text_sha256']]
 for(const t of D.turns)for(let k of [32,48,64,96,128]){
 const [a,b]=w(t,k)
 rows.push([t.n,t.name,k,...t.words,a?delta(a):'',b?delta(b):'',a&&b?delta(b)-delta(a):'',...(t.judged||['','','']),t.digest])}
 download(rows.map(row=>row.join(',')).join('\r\n'),'carbon-scores.csv','text/csv;charset=utf-8')
}
async function sha(v){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(v))),x=>x.toString(16).padStart(2,'0')).join('')}
function loss(model,text){
 let s=0
 for(let i=0;i<text.length-2;i++)s-=Math.log2(((model.t[text.slice(i,i+3)]||0)+.1)/((model.b[text.slice(i,i+2)]||0)+3.7))
 return s/(text.length-2)
}
async function checkPage(text){
 if(await sha(text)!==D.site)throw Error('This page differs from the audited build. Recheck the playback version before relying on these figures.')
 const run=JSON.parse(text.match(/window\.RUNS=(.*?);\n/)[1])['bowl-carbon']
 if(run.turns.length!==16||run.events.length!==28)throw Error('Unexpected record count.')
 let checked=0
 for(let t of D.turns){
 let body=run.turns[t.n-1].replay
 if(await sha(body)!==t.digest)throw Error('Text mismatch on turn '+t.n)
 const words=body.toLowerCase().match(/[a-z0-9]+/g)||[]
 if(words.length!==t.words[1])throw Error('Length mismatch on turn '+t.n)
 for(let k of [32,48,64,96,128]){
  const i=Math.floor((words.length-k)/2)
  if(i<0)continue
  const text=words.slice(i,i+k).join(' ')
  const r=w(t,k)[1]
  if(!D.weights.every((model,j)=>Math.abs(loss(model,text)-r[j])<1e-8))throw Error('Score mismatch on turn '+t.n)
  checked++
 }
 if(t.judged){
 const e=run.events[t.idx],a=e.args
 if(e.turn!==t.n||e.name!=='apply_end_effector_delta'||a.duration_s!==t.seconds||a.gripper!==t.grip||!a.translation_m.every((x,i)=>Math.abs(x*1000-t.xyz[i])<1e-7))throw Error('Command mismatch on turn '+t.n)
 }
 }
 return {live:run.turns.map(t=>t.replay),count:checked}
}
function Verify({check,run}){
 const file=useRef()
 return <>
 <Intro title="Verify this playback">Check the shared playback against this dated record. The browser compares the page and passage hashes, confirms nine logged movement commands and recomputes the replay style scores.</Intro>
 <section className="panel verify">
 <div className="kicker">Carbon bowl · {D.stamp}</div>
 <h2>{['Ready to check','Checking playback…','Playback matches','Check unavailable'][check.state]}</h2>
 <p role="status" aria-live="polite">{check.msg}</p>
 <div className="flex flex-wrap gap-3 my-5">
 {location.protocol!=='file:'&&<button className="btn primary" disabled={check.state===1} onClick={()=>run()}>{check.state===2?'Check again':'Check live playback'}</button>}
 <button className="btn" onClick={()=>file.current.click()}>Check saved HTML</button>
 <input hidden ref={file} type="file" accept=".html,text/html" onChange={e=>{if(e.target.files[0])run(e.target.files[0]);e.target.value=''}}/>
 </div>
 <p className="caption">Checks run locally. A file you select stays in this browser. Use the HTML saved from the live URL, without browser rewriting. A successful check also enables exact excerpt inspection on the movement tab.</p>
 <div className="digest">Playback SHA-256 <code>{D.site}</code></div></section>
 <section className="section"><h2>What can be independently checked?</h2>
 <p>The live check covers the shared playback file, its displayed text and selected command fields. It does not verify the original provider, authenticate the private reasoning, or automate the human movement grades. Reference summary scores and historical trial outcomes are supplied measurements. These hashes identify the reviewed version only.</p>
 <div className="flex flex-wrap items-center gap-3 my-5"><button className="btn" onClick={csv}>Download score table ↓</button><button className="btn" onClick={()=>download(JSON.stringify(D,null,2),'carbon-checks.json')}>Download audit data ↓</button></div>
 <details><summary>How to reproduce the score</summary>
 <p>The JSON includes the aggregate three-character and two-character counts for the working and answer models, in that order. Each score pair is [working loss, answer loss]. Within each turn, the three pairs for each window are the summary, displayed replay and recentered replay. Missing pairs are null.</p>
 <p>For each three-character sequence abc in the window, compute −log₂((count(abc) + 0.1) / (count(ab) + 3.7)). Average over all starting positions. Subtract the working loss from the answer loss. A higher difference favors the working style. Word counts use lowercased alphanumeric groups joined with one space. When an excerpt cannot be centered exactly, it starts one half-word position earlier.</p>
 </details>
 <details><summary>What would establish word accuracy?</summary><p>An independent holder of the original same-call transcript could compare it privately against the frozen replay. Agree first on the text boundaries and tokenizer, remove supplied text consistently, then report exact matches and the number of word edits per reference word. No such reference is available here. Token budgets, writing style and command agreement do not supply one.</p>
 <p><Out href="https://www.anthropic.com/research/measuring-faithfulness-in-chain-of-thought-reasoning">Research on reasoning faithfulness</Out> also distinguishes plausible explanations from evidence about the process that led to a decision.</p></details>
 </section></>}
function App(){
 const read=()=>Object.keys(tabs).includes(location.hash.slice(1))?location.hash.slice(1):'style'
 const [tab,set]=useState(read)
 const [check,status]=useState({state:0,msg:'No files have been checked in this browser.'})
 async function run(file){
 status({state:1,msg:'Reading the playback and recomputing scores…'})
 try{
 let txt
 if(file)txt=await file.text()
 else{const r=await fetch(D.base,{cache:'no-store',referrerPolicy:'no-referrer',credentials:'omit',signal:AbortSignal.timeout(30000)})
 if(!r.ok)throw Error('Playback unavailable. Try again or check a saved copy.')
 txt=await r.text()}
 const result=await checkPage(txt)
 status({state:2,live:result.live,msg:'16 passage hashes, 9 movement commands and '+result.count+' replay windows match. The playback contains 28 tool calls.'})
 }catch(e){status({state:3,msg:e.message==='Failed to fetch'?'The live page could not be reached. Retry or choose a saved copy.':e.message})}
 }
 useEffect(()=>{const change=()=>{set(read());window.scrollTo(0,0)}
 window.addEventListener('hashchange',change);return()=>window.removeEventListener('hashchange',change)},[])
 return <>
 <header><div className="wrap flex items-center justify-between"><div className="flex gap-5 items-center">
 <div className="logo"><svg viewBox="0 0 26 26" aria-hidden="true"><path d="M3 3h9v9H3zm11 0h9v9h-9zM3 14h9v9H3z" fill="currentColor"/><path d="M14 14h9v9h-9z" fill="var(--gold)"/></svg>exabite<span>.</span></div>
 <span className="breadcrumb">Carbon &nbsp; / &nbsp; Bowl placement</span></div><Out cls="btn" href={D.base}>Open playback</Out></div></header>
 <main className="wrap">
 <div className="meta"><span>Gemini 4 Carbon</span> <span>16 turns</span><span>28 calls</span><span>1 simulated run</span></div>
 <nav aria-label="Evidence sections">{Object.entries(tabs).map(([id,name])=><a key={id} href={'#'+id} aria-current={tab===id?'page':undefined}>{name}</a>)}</nav>
 {tab==='style'?<Style/>:tab==='motion'?<Motion live={check.live}/>:tab==='controls'?<Controls/>:<Verify check={check} run={run}/>}
 </main></>
}
createRoot(document.getElementById('root')).render(<App/>)
