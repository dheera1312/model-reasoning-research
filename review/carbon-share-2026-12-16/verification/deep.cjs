const { chromium }=require(require.resolve('playwright',{paths:[process.env.HOME+'/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules']}));
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path')
const {pathToFileURL}=require('node:url'),D=require('./summary.json')
const playback=path.join(process.env.job,'deploy/www/t',D.base.split('/').at(-2),'index.html')
;(async()=>{
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--no-first-run']})
try{
 const audit=await browser.newPage(), page=await browser.newPage()
 await audit.goto(pathToFileURL(path.resolve('Carbon-evidence.html')).href)
 await audit.waitForSelector('.scale')
 await audit.getByRole('button',{name:'32',exact:true}).click()
 const links=await audit.locator('a.turn').evaluateAll(els=>els.map(a=>[+a.querySelector('.id').textContent,new URL(a.href).search]))
 let results=[]
 for(const [n,s] of links){
 await page.goto(pathToFileURL(playback).href+s)
 await page.waitForSelector('#reasons[data-turn]')
 await page.waitForTimeout(90)
 const actual=+await page.locator('#reasons').getAttribute('data-turn')
 results.push([n,actual])
 }
 console.log('links',results.length,'mismatches',results.filter(([n,a])=>n!==a))
} finally {await browser.close()}
})().catch(e=>{console.error(e.stack.slice(0,500));process.exitCode=1})
