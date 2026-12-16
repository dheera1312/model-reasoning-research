from pathlib import Path
import base64, secrets, os, re, json, hashlib, shutil
job=Path(__file__).resolve().parent
src=Path(os.environ['release'])
deploy=job/'deploy'
old=Path(os.environ['root'])/'deploy'
link=job/'address.txt'
if not link.exists():link.write_text('https://exabite-traces.fly.dev/t/'+secrets.token_urlsafe(21)+'/')
key=link.read_text().split('/')[-2]
public=deploy/'www'/'t'/key
public.mkdir(exist_ok=True,parents=True)
html=(src/'client.html').read_text()
app=(src/'app.js').read_text()
assert html.count(app)==1
html=html.replace(app,'__APP__')
start=html.index('<script type="application/json" id="media-bundle">')
end=html.index('</script>',start)+len('</script>')
media=json.loads(html[html.index('>',start)+1:end-9])
assert len(media)==13
html=html[:start]+html[end:]
mapping={}
for k,(mime,data) in media.items():
    name=k+{'image/png':'.png','video/mp4':'.mp4','image/webp':'.webp','image/jpeg':'.jpg'}[mime]
    assert re.fullmatch(r'm\d+\.[a-z0-9]+',name)
    content=base64.b64decode(data,validate=True)
    if mime=='video/mp4':
        print('Movie bytes, moov, mdat',len(content),content.index(b'moov'),content.index(b'mdat'))
    (public/name).write_bytes(content)
    mapping[k]=name
app='const assetsById='+json.dumps(mapping)+';\nfunction resource(id){return assetsById[id]}\n'+app[app.index('window.CATALOGUE='):]
html=html.replace('media-src blob: data:',"media-src 'self' blob: data:").replace('img-src data: blob:',"img-src 'self' data: blob:")
html=html.replace('<h2>Reasoning <span','<h2>Reasoning replay <span')
html=html.replace('<button id="tools"', '<button id="provenance" type="button" aria-haspopup="dialog">Provenance</button>\n      <button id="tools"')
html=html.replace('</style></head>',"""
#provenance{order:1}
#dialog-body .scope{max-width:65ch;line-height:1.55;font-size:15px;margin:2px auto 16px;overflow-wrap:anywhere}
#dialog-body .scope h3{font-size:15px;letter-spacing:-.01em;margin:18px 0 5px}
#dialog-body .scope p{margin:0}
#dialog-body .scope h3:first-child{margin-top:0}
@media(max-width:420px){nav button{font-size:12px;padding-inline:8px}nav{column-gap:6px}}
</style></head>""")
app=app.replace("'Native replay'","'Reconstruction'").replace("'Generated after the run'","t.n===2?'Post-run · Edited excerpt':'Post-run excerpt'")
app=app.replace("'reason','Reasoning','Turn '","'reason','Reasoning replay','Turn '")
app=app.replace("+' output tokens'","+' original output tokens'")
app=app.replace("'Model is generating…'","'Recorded generation interval'").replace("'Reading context…'","'Recorded input interval'")
app=app.replace("if(data && mode==='continuous') renderCameras();","if(data && mode==='continuous'){cameraSource.hidden=false;setCamera('observed');}")
app=app.replace("$('#tools').onclick=tools;", """$('#tools').onclick=tools;
  $('#provenance').onclick=()=>{
    const wrap=create(dialog('Provenance'),'div',null,'scope');
    const blocks=[
      ['Recorded simulation','One Gemini 4 Carbon run with 16 turns and 28 tool calls. The bowl finished 5.56 mm from the plate center. The tool arguments, observations and results come from that run. The continuous video shows the simulated motion.'],
      ['Reasoning replay','These passages were reconstructed after the run using saved model state and supplied opening text. We selected excerpts by length and removed formatting instructions from turn 2. They are not authenticated transcripts of the model’s private reasoning.'],
      ['Decision check','The displayed passages describe the recorded translation and gripper setting on 7 of 9 moves. Six also match the duration. These checks measure agreement with the tool log. Original wording cannot be verified from the log.'],
      ['Playback','Watch moves shortens waiting periods. Full timeline includes them. The split between reading input and generating a response is estimated. Token counts in Transcript refer to the original responses.']
    ];
    for(const [heading,copy] of blocks){create(wrap,'h3',heading);create(wrap,'p',copy);}
  };""")
html=html.replace('__APP__',app)
assert 'Native replay' not in html and 'media-bundle' not in html and 'id="provenance"' in html
new=json.loads(re.search(r'window\.RUNS=(.*?);\n',app)[1])
original=json.loads(re.search(r'window\.RUNS=(.*?);\n',(src/'app.js').read_text())[1])
assert original==new and list(new)==['bowl-carbon']
assert not any(s in html for s in ['http://127.0.0.1','/Users/','secret_key','/private/tmp','api_key','OpenRouter','cot_harvest','localhost:'])
(public/'index.html').write_text(html)
cfg=(old/'default.conf').read_text()
cfg=re.sub(r'location \^~ /t/[^/]+/', 'location ^~ /t/'+key+'/',cfg)
cfg=cfg.replace('    autoindex off;', '    autoindex off;\n    etag on;\n    add_header X-Permitted-Cross-Domain-Policies "none" always;')
(deploy/'default.conf').write_text(cfg)
(deploy/'fly.toml').write_text((old/'fly.toml').read_text().replace('"exabite-replay"', '"exabite-traces"'))
(deploy/'Dockerfile').write_text((old/'Dockerfile').read_text())
(deploy/'.dockerignore').write_text('*\n!www/\n!www/**\n!default.conf\n!Dockerfile\n')
files=[p for p in deploy.rglob('*') if p.is_file()]
assert len(files)==18 and len(list(public.iterdir()))==14
for p in [deploy,*deploy.rglob('*')]: p.chmod(0o755 if p.is_dir() else 0o644)
(job/'files.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in public.iterdir()},indent=2))
print('Files',len(files),'page',len(html))
