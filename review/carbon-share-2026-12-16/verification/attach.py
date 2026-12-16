import hashlib,json,os,shutil,re,secrets
from pathlib import Path
v=Path(__file__).resolve().parent
job=v.parent
pack=job/'package.py'
p=pack.read_text()
url=v/'address.txt'
if not url.exists():url.write_text('https://exabite-traces.fly.dev/v/'+secrets.token_urlsafe(24)+'/')
assert url.read_text().startswith('https://exabite-traces.fly.dev/v/')
if "audit_source=job/'verification'" not in p:
 original="files=[p for p in deploy.rglob('*') if p.is_file()]"
 assert p.count(original)==1
 (v/'package-before-evidence.py').write_text(p)
 extra=r'''# Separate unlisted evidence page. The playback does not link to it.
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
'''
 pack.write_text(p.replace(original,extra+original).replace('len(files)==18','len(files)==19'))
