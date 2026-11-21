import asyncio
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.request import urlopen
import websockets

study=Path('review/reasoning-study-2026-11-19').resolve()
file=(Path(__file__).parent/'bin-reasoning-demo.html').resolve()
browser=next((Path.home()/'Library/Caches/ms-playwright').glob('chromium_headless_shell-*/chrome-headless-shell-mac-arm64/chrome-headless-shell'))
async def check(ws,downloads):
    async with websockets.connect(ws,max_size=8_000_000) as sock:
        seq=0
        async def call(method,params):
            nonlocal seq
            seq+=1;await sock.send(json.dumps({'id':seq,'method':method,'params':params}))
            while True:
                obj=json.loads(await sock.recv())
                if obj.get('id')==seq:
                    assert 'error' not in obj,obj
                    return obj['result']
        async def js(code):
            r=await call('Runtime.evaluate',{'expression':code,'returnByValue':True,'userGesture':True})
            assert 'exceptionDetails' not in r,r
            return r['result'].get('value')
        await call('Browser.setDownloadBehavior',{'behavior':'allow','downloadPath':str(downloads)})
        for _ in range(100):
            if await js("document.readyState==='complete' && document.querySelectorAll('#tasks button').length===4"): break
            await asyncio.sleep(.1)
        else: raise RuntimeError("Viewer did not initialize")

        assert await js("!el('own-view').hidden && el('exact-view').hidden && el('sample-view').hidden && el('bench-view').hidden")
        assert await js("model==='carbon' && el('panels').lastElementChild.querySelector('h2').textContent==='Replay output'")
        for width in (1350,390):
            await call('Emulation.setDeviceMetricsOverride',{'width':width,'height':910,'deviceScaleFactor':1,'mobile':False})
            await js("document.querySelector('#tasks button').click();document.querySelector('[data-model=gemini]').click();el('view').value='both';el('view').dispatchEvent(new Event('change'))")
            if width==1350:
                await call('Page.enable',{})
                img=await call('Page.captureScreenshot',{'format':'png'})
                (Path(__file__).parent/'desktop-qa.png').write_bytes(base64.b64decode(img['data']))
            for idx in range(4):
                await js(f"el('tasks').children[{idx}].click()")
                for model in ['gemini','carbon']:
                    await js(f"document.querySelector('[data-model={model}]').click()")
                    for view in ['both','scratchpad','reasoning']:
                        await js(f"el('view').value='{view}';el('view').dispatchEvent(new Event('change'))")
                        state=await js("""(()=>{const keys=el('view').value==='both'?['scratchpad','reasoning']:[el('view').value];
                          const cards=Array.from(el('panels').children);return [document.documentElement.scrollWidth<=innerWidth,
                          cards.length===keys.length,cards.every((c,i)=>{const r=task[model][keys[i]];
                           c.querySelector('details').open=true;
                           return c.querySelector('.reading').innerHTML===el(r.key+'-text').innerHTML&&
                           c.querySelector('.answer-text').innerHTML===el(r.key+'-answer').innerHTML&&
                           c.querySelector('.reading').textContent.length>100&&c.querySelector('.answer-text').textContent.length>300
                          })]})()""")
                        assert all(state),(idx,model,view,width,state)
        await js("el('tasks').children[0].click();document.querySelector('[data-model=gemini]').click();el('view').value='reasoning';el('view').dispatchEvent(new Event('change'));el('panels').querySelector('.save').click()")
        target=downloads/'bins-gemini-replay-output.txt'
        for i in range(100):
            if target.exists():break
            await asyncio.sleep(.05)
        original=Path('review/reasoning-study-2026-11-19/gemini-3.8-bin-replay-output.txt').read_text()
        assert original in target.read_text() and len(original)==23116
        assert await js("JSON.parse(el('data').textContent).length")==4
        exported=[]
        for idx,task_id in enumerate(['task-15','task-0','task-22','task-16']):
            await js(f"el('tasks').children[{idx}].click();document.querySelector('[data-model=carbon]').click();el('view').value='reasoning';el('view').dispatchEvent(new Event('change'))")
            slug=await js("task.slug")
            assert await js("el('panels').querySelector('.card-head h2').textContent==='Replay output' && el('panels').querySelector('summary').textContent.startsWith('Answer from the original Carbon run')")
            await js("el('panels').querySelector('.save').click()")
            target=downloads/(slug+'-carbon-replay-output.txt')
            for _ in range(100):
                if target.exists():break
                await asyncio.sleep(.04)
            opts=await js("({title:task.title,question:task.prompt,answer:task.carbon.scratchpad.answer})")
            original=(study/'carbon-replays'/task_id/'output.txt').read_text()
            expected='Gemini 4 Carbon · '+opts['title']+'\n\nOriginal task\n\n'+opts['question']+'\n\nReplay output\n\n'+original+'\n\nAnswer from the original Carbon run\n\n'+opts['answer']
            assert target.read_bytes()==expected.encode()
            exported.append(slug)
        data=json.loads((study/'carbon-replays/fixed-bin-pairs/results.json').read_bytes())
        for width in (1350,390):
            await call('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':False})
            await js("el('benchmark-nav').click()")
            assert await js("!el('bench-view').hidden && el('sample-view').hidden && document.documentElement.scrollWidth <= innerWidth")
            if width==1350:
                img=await call('Page.captureScreenshot',{'format':'png'})
                (Path(__file__).parent/'benchmark-qa.png').write_bytes(base64.b64decode(img['data']))
            for j in range(1,6):
                await js(f"el('bench-pair').value='{j}';el('bench-pair').dispatchEvent(new Event('change'))")
                for index,arm in enumerate(('with','without')):
                    card=f"el('bench-panels').children[{index}]"
                    assert await js(card+".querySelector('.reading').textContent.length>300")
                    if width==1350:
                        await asyncio.sleep(0.65)
                        await js(card+".querySelector('.save').click()")
                        fname=downloads/f'carbon-bin-pair-{j}-{arm}-block.txt'
                        for _ in range(100):
                            if fname.exists():break
                            await asyncio.sleep(.05)
                        trial=data['pairs'][j-1][arm]['trial']
                        assert fname.read_bytes()==(study/'carbon-replays/fixed-bin-pairs'/trial/'output.txt').read_bytes()
            await js("el('tasks').children[0].click()")
            assert await js("el('bench-view').hidden && !el('sample-view').hidden")
        fresh=json.loads((study/'carbon-replays/fixed-bin-no-readable/results.json').read_text())
        for width in (1350,390):
            await call('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':False})
            await js("el('exact-nav').click()")
            assert await js("!el('exact-view').hidden && el('bench-view').hidden && el('sample-view').hidden && document.documentElement.scrollWidth<=innerWidth")
            for n in range(1,6):
                await js(f"el('exact-pair').value='{n}';el('exact-pair').dispatchEvent(new Event('change'))")
                for ix,arm in enumerate(('with','without')):
                    card=f"el('exact-panels').children[{ix}]"
                    rendered=await js(card+".querySelector('.reading').textContent")
                    assert len(rendered)>300 if fresh['pairs'][n-1][arm]['chars'] else 'token limit' in rendered
                    verdict=await js(card+".querySelector('.verdict').textContent")
                    assert ('Exact match.' in verdict)==fresh['pairs'][n-1][arm]['exact']
                    if width==1350:
                        await asyncio.sleep(.65)
                        await js(card+".querySelector('.save').click()")
                        download=downloads/f'carbon-exact-route-pair-{n}-{arm}-block.txt'
                        for _ in range(120):
                            if download.exists():break
                            await asyncio.sleep(.05)
                        assert download.read_bytes()==(study/f'carbon-replays/fixed-bin-no-readable/pair-{n:02}'/arm/'output.txt').read_bytes()
            await js("el('benchmark-nav').click()")
            assert await js("el('exact-view').hidden && !el('bench-view').hidden")
            await js("el('tasks').children[0].click()")
            assert await js("el('exact-view').hidden && el('bench-view').hidden && !el('sample-view').hidden")
        fresh=json.loads((study/'carbon-replays/fixed-bin-own-block/results.json').read_text())
        for width in (1350,390):
            await call('Emulation.setDeviceMetricsOverride',{'width':width,'height':900,'deviceScaleFactor':1,'mobile':False})
            await js("el('own-nav').click()")
            assert await js("!el('own-view').hidden && el('bench-view').hidden && el('sample-view').hidden && document.documentElement.scrollWidth<=innerWidth")
            for n in range(1,6):
                await js(f"el('own-pair').value='{n}';el('own-pair').dispatchEvent(new Event('change'))")
                for ix,arm in enumerate(('with','without')):
                    card=f"el('own-panels').children[{ix}]"
                    rendered=await js(card+".querySelector('.reading').textContent")
                    assert len(rendered)>300 if fresh['pairs'][n-1][arm]['chars'] else 'token limit' in rendered
                    verdict=await js(card+".querySelector('.verdict').textContent")
                    assert ('Exact match.' in verdict)==fresh['pairs'][n-1][arm]['exact']
                    if width==1350:
                        await asyncio.sleep(.65)
                        await js(card+".querySelector('.save').click()")
                        download=downloads/f'carbon-own-block-pair-{n}-{arm}-block.txt'
                        for _ in range(120):
                            if download.exists():break
                            await asyncio.sleep(.05)
                        assert download.read_bytes()==(study/f'carbon-replays/fixed-bin-own-block/pair-{n:02}'/arm/'output.txt').read_bytes()
            await js("el('benchmark-nav').click()")
            assert await js("el('own-view').hidden && !el('bench-view').hidden")
            await js("el('tasks').children[0].click()")
            assert await js("el('own-view').hidden && el('bench-view').hidden && !el('sample-view').hidden")
        print("All ten route-producing block exports verified.")
        print("All ten no-readable-text responses and exact-match labels verified on desktop and mobile.")
        print("Verified both screen widths and all ten complete matched-pair exports.")
        print('Verified four complete Carbon text exports:',exported)
        print('48 desktop/mobile view combinations verified; full 23,116-character replay download verified.')
with tempfile.TemporaryDirectory() as tmp:
    profile=Path(tmp)/'profile'; downloads=Path(tmp)/'downloads';downloads.mkdir()
    proc=subprocess.Popen([str(browser),'--remote-debugging-port=0','--user-data-dir='+str(profile),file.as_uri()],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            port=profile/'DevToolsActivePort'
            if port.exists():
                tabs=json.load(urlopen('http://127.0.0.1:'+port.read_text().splitlines()[0]+'/json/list'))
                tab=next((t for t in tabs if t['url']==file.as_uri()),None)
                if tab:break
            time.sleep(.1)
        else:raise RuntimeError('Browser could not load the reader')
        asyncio.run(check(tab['webSocketDebuggerUrl'],downloads))
    finally:proc.terminate();proc.wait(timeout=8)
