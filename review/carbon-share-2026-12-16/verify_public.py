from pathlib import Path
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
import hashlib, json
from curl_cffi import requests, CurlOpt
requests = requests.Session(curl_options={CurlOpt.DOH_URL: b'https://dns.google/dns-query'})
root=Path('address.txt').read_text()
files=json.loads(Path("files.json").read_text())
def get(name):
    url=urljoin(root,'' if name=='index.html' else name)
    r=requests.get(url,timeout=65,impersonate="chrome")
    assert r.status_code==200,(name,r.status_code)
    assert 'noindex' in r.headers.get('x-robots-tag','') and r.headers.get('referrer-policy')=='no-referrer'
    assert hashlib.sha256(r.content).hexdigest()==files[name],name
    if name.endswith('.mp4'):
        assert r.content[4:8]==b'ftyp'
        check=requests.get(url,headers={'Range':'bytes=0-99'},timeout=15,impersonate='chrome')
        assert check.status_code==206 and check.content==r.content[:100]
        print('Video byte ranges OK',flush=True)
    if name.endswith('.png'):assert r.content[:8]==b'\x89PNG\r\n\x1a\n'
    print(name,r.status_code,len(r.content),flush=True)
with ThreadPoolExecutor(2) as pool:
    list(pool.map(get,files))
for path in ['/','/t/','/index.html','/client.html','/t/no-such-task/']:
    assert requests.get(urljoin(root,path),timeout=15,impersonate='chrome').status_code==404,path
print('PASS. Exact files, nonindexed, no listing.')
