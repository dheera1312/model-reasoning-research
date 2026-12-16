import urllib.request,json,os,hashlib
from pathlib import Path
sd=json.load(open('summary.json'))
for k,url in [('playback',sd['base']),('evidence',Path('address.txt').read_text())]:
 with urllib.request.urlopen(url,timeout=25) as r:
  a=r.read()
  digest=hashlib.sha256(a).hexdigest()
  print(k,r.status,digest,r.headers.get_content_type(),r.headers.get('x-robots-tag'))
  assert r.headers.get_content_type()=='text/html'
  assert 'noindex' in r.headers.get('x-robots-tag','')
  assert r.headers.get('referrer-policy')=='no-referrer'
  if k=='playback':assert digest==sd['site']
  else:assert digest==hashlib.sha256(Path('Carbon-evidence.html').read_bytes()).hexdigest()
