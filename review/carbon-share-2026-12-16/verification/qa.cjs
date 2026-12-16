const { chromium }=require(require.resolve('playwright',{paths:[process.env.HOME+'/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path')
const {pathToFileURL}=require('node:url'),D=require('./summary.json')
const remote=process.argv[2]
const playback=path.join(process.env.job,'deploy/www/t',D.base.split('/').at(-2),'index.html')
const target=remote||pathToFileURL(path.resolve('Carbon-evidence.html')).href
async function test(){
 const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--no-first-run']})
 try{
 const p=await browser.newPage({viewport:{width:1440,height:1000}})
 let errs=[];p.on('pageerror',e=>errs.push(e.message.slice(0,120)))
 p.on('request',e=>{if(!e.url().startsWith('file:')&&![remote,D.base].includes(e.url().split('#')[0]))errs.push('unapproved request')})
 p.setDefaultTimeout(10000)
 await p.goto(target);await p.waitForSelector('h1')
 const body=()=>p.locator('body').innerText()
 const nav=async id=>{await p.locator('nav a[href="#'+id+'"]').click();await p.locator('nav a[href="#'+id+'"][aria-current=page]').waitFor()}
 const ss=async name=>p.screenshot({path:(remote?'deployed-':'')+name+'.png'})
 assert.match(await body(),/11 \/ 11/);assert.match(await body(),/2 \/ 11/)
 for(let n of [32,48,64,96,128]){
 await p.getByRole('button',{name:String(n),exact:true}).click()
 assert.equal(await p.locator('.data').count(),({32:15,48:12,64:11,96:8,128:7})[n])
 }
 await p.getByRole('button',{name:'64',exact:true}).click()
 await ss('style')
 await nav('motion')
 assert.match(await body(),/8 \/ 9/)
 await p.getByRole('button',{name:'Explicit grip mode'}).click()
 assert.match(await body(),/6 \/ 9/)
 await ss('motion')
 await nav('controls');assert.match(await body(),/0\.989/);assert.match(await body(),/0\.485/)
 await p.getByText('Without turn 2',{exact:true}).click()
 assert.match(await body(),/2 \/ 8/)
 await nav('verify')
 if(remote)await p.getByText('Check live playback').click()
 else await p.locator('input[type="file"]').setInputFiles(playback)
 await p.locator('h2').filter({hasText:/Playback matches|Check unavailable/}).waitFor({timeout:38000})
 console.log(await p.getByRole('status').innerText())
 assert.match(await body(),/Playback matches/)
 await ss('verify')
 await nav('motion')
 assert.match(await p.locator('blockquote').innerText(),/0.5/)
 for(let n=0;n<9;n++)await p.locator('.motionRow.line').nth(n).click()
 await nav('verify')
 for(const b of ['Download score table','Download audit data']){
 let [dl]=await Promise.all([p.waitForEvent('download'),p.getByText(b,{exact:false}).click()])
 const f=fs.readFileSync(await dl.path(),'utf8')
 if(b.includes('table'))assert.equal(f.split('\n').length,81)
 else assert.equal(JSON.parse(f).turns.length,16)
 }
 await p.locator('input[type="file"]').setInputFiles({name:'changed.html',mimeType:'text/html',buffer:Buffer.from(fs.readFileSync(playback,'utf8')+' ')})
 await p.getByText(/This page differs/).waitFor()
 for(const width of [1440,768,375,320]){
 await p.setViewportSize({width,height:840})
 for(const tab of ['style','motion','controls','verify']){
 await nav(tab)
 await p.evaluate(()=>document.querySelectorAll('details').forEach(el=>el.open=true))
 const overflow=await p.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth)
 assert.ok(overflow<=1,[width,tab,overflow].join(' / '))
 if(width===375&&tab==='style')await ss('mobile')
 }
 }
 assert.deepEqual(errs,[]);console.log('PASS. 5 window sizes, 9 motion rows, controls, playback check, tamper detection, downloads, widths 320–1440')
 }finally{await browser.close()}
}
test().catch(e=>{console.error(e.stack.slice(0,620));process.exitCode=1})
