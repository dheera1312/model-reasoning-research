import {build} from 'esbuild'
import fs from 'node:fs'
const [js]= (await build({entryPoints:['app.jsx'],bundle:true,write:false,format:'iife',charset:'utf8',minify:true,define:{'process.env.NODE_ENV':'"production"'},legalComments:'inline'})).outputFiles
const s=js.text.replace(/<\/script/ig,'<\\/script')
const html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow,noarchive,noimageindex"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; connect-src \'self\'; img-src data:; base-uri \'none\'; form-action \'none\'"><title>Carbon · Reasoning evidence | exabite</title><style>'+fs.readFileSync('compiled.css','utf8')+'</style></head><body><div id="root"></div><script>'+s+'</script></body></html>'
fs.writeFileSync('Carbon-evidence.html',html)
