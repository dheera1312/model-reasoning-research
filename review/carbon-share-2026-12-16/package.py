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
html=html.replace('<h2>Reasoning <span','<h2>Native CoT reconstruction <span')
html=html.replace('</style></head>',"""
.stage .panel h2:has(#reason-phase){flex-wrap:wrap;gap:3px 10px;height:auto;min-height:33px}
#reason-phase{margin-left:auto}
@media(max-width:420px){nav button{font-size:12px;padding-inline:8px}nav{column-gap:6px}}
</style></head>""")
html, footer_count = re.subn(r'<footer>.*?</footer>', '', html, flags=re.S)
assert footer_count==1
a=app.index("    const label=create(parent,'div',null,'turn-label');",app.index("function replayText("))
b=app.index("    literal(parent,t.replay,'replay');",a)
app=app[:a]+app[b:]
app=app.replace("'reason','Reasoning','Turn '","'reason','Native CoT reconstruction','Turn '")
app=app.replace("+' output tokens'","+' original output tokens'")
app=app.replace("'Model is generating…'","'Recorded generation interval'").replace("'Reading context…'","'Recorded input interval'")
app=app.replace("if(data && mode==='continuous') renderCameras();","if(data && mode==='continuous'){cameraSource.hidden=false;setCamera('observed');}")
html=html.replace('__APP__',app)
assert 'Native CoT reconstruction' in html
assert not any(x.lower() in html.lower() for x in (
    '<footer', 'Turn 2 was edited', 'Model replay', 'simulation playback', 'same-model reconstruction',
    'Generated after the run', 'Reconstructed after the run', 'media-bundle', 'provenance'))
new=json.loads(re.search(r'window\.RUNS=(.*?);\n',app)[1])
original=json.loads(re.search(r'window\.RUNS=(.*?);\n',(src/'app.js').read_text())[1])
assert original==new and list(new)==['bowl-carbon']
assert not any(s in html for s in ['http://127.0.0.1','/Users/','secret_key','/private/tmp','api_key','OpenRouter','cot_harvest','localhost:'])
# Use only the two verified longer saved excerpts. All timings and events stay identical.
changes=json.loads((job/'restored.json').read_bytes())
assert [c['turn'] for c in changes]==[1,13]
for change in changes:
    row=new['bowl-carbon']['turns'][change['turn']-1]
    before=row['replay']
    after=change['text']
    assert hashlib.sha256(before.encode()).hexdigest()==change['before']
    assert hashlib.sha256(after.encode()).hexdigest()==change['after']
    assert after.startswith(before)
    encode=lambda t:json.dumps(t,ensure_ascii=False)
    if encode(before) not in html:encode=lambda t:json.dumps(t)
    assert html.count(encode(before))==1
    html=html.replace(encode(before),encode(after))
    row['replay']=after
assert new==json.loads(re.search(r'window\.RUNS=(.*?);\n',html)[1])
(public/'index.html').write_text(html)
cfg=(old/'default.conf').read_text()
cfg=re.sub(r'location \^~ /t/[^/]+/', 'location ^~ /t/'+key+'/',cfg)
cfg=cfg.replace('    autoindex off;', '    autoindex off;\n    etag on;\n    add_header X-Permitted-Cross-Domain-Policies "none" always;')
(deploy/'default.conf').write_text(cfg)
(deploy/'fly.toml').write_text((old/'fly.toml').read_text().replace('"exabite-replay"', '"exabite-traces"'))
(deploy/'Dockerfile').write_text((old/'Dockerfile').read_text())
(deploy/'.dockerignore').write_text('*\n!www/\n!www/**\n!default.conf\n!Dockerfile\n')
# Separate unlisted evidence page. The playback does not link to it.
audit_source=job/'verification'
audit_address=(audit_source/'address.txt').read_text().strip().split('/')[-2]
assert re.fullmatch(r'[a-zA-Z0-9_-]{32}',audit_address)
audit_public=deploy/'www'/'v'/audit_address
audit_public.mkdir(exist_ok=True,parents=True)
audit_html=(audit_source/'Carbon-evidence.html').read_text()
assert hashlib.sha256(html.encode()).hexdigest()==json.loads((audit_source/'summary.json').read_bytes())['site']
assert audit_address not in html and 'exabite-traces.fly.dev' not in html
assert not any(s in audit_html.lower() for s in ['/users/','openrouter','api_key','secret_key','cot_harvest','operator_note','decision_explanation','encrypted_content','signature_sha256','scratchpad','127.0.0.1','localhost:','file:///','/private/tmp'])
(audit_public/'index.html').write_text(audit_html)
needle='    location / {return 404;}'
assert cfg.count(needle)==1
rule='    location = /v/'+audit_address+'/ { limit_except GET { deny all; } try_files /v/'+audit_address+'/index.html =404; }\n'
cfg=cfg.replace(needle,rule+needle)
(deploy/'default.conf').write_text(cfg)
files=[p for p in deploy.rglob('*') if p.is_file()]
assert len(files)==19 and len(list(public.iterdir()))==14
for p in [deploy,*deploy.rglob('*')]: p.chmod(0o755 if p.is_dir() else 0o644)
(job/'files.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in public.iterdir()},indent=2))
print('Files',len(files),'page',len(html))
