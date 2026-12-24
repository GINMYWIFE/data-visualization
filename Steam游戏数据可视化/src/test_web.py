from pathlib import Path
import subprocess, tempfile, time, json, requests, websocket

root=Path(__file__).resolve().parents[1]
edge=Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
with tempfile.TemporaryDirectory() as profile:
    p=subprocess.Popen([str(edge),'--headless=new','--disable-gpu','--remote-debugging-port=9227','--remote-allow-origins=*',f'--user-data-dir={profile}','--window-size=1440,1000',(root/'web/index.html').as_uri()],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                tabs=requests.get('http://127.0.0.1:9227/json',timeout=1).json(); tab=next(t for t in tabs if t['type']=='page'); break
            except Exception: time.sleep(.5)
        ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=30)
        seq=0
        def call(method,params={}):
            global seq
            seq+=1; ws.send(json.dumps({'id':seq,'method':method,'params':params}))
            while True:
                x=json.loads(ws.recv())
                if x.get('id')==seq:return x
        def run(js):
            x=call('Runtime.evaluate',{'expression':js,'returnByValue':True}); assert 'exceptionDetails' not in x['result'],x; return x['result']['result'].get('value')
        for _ in range(30):
            if run('typeof current !== "undefined" && current.length')==8836:break
            time.sleep(.5)
        print(run('({count:current.length,charts:Object.keys(C),summary:document.getElementById("summary").innerText})'))
        assert run('current.length===8836 && Object.keys(C).length===15')
        import base64
        output=root/'docs'/'magazine-preview'
        output.mkdir(exist_ok=True)
        screenshot=call('Page.captureScreenshot',{'format':'png'})['result']['data']
        (output/'home.png').write_bytes(base64.b64decode(screenshot))
        for chart in ['hist','bandScore','bandHeat','priceScatter','freeScore','freeHeat','quadrant','mediaScatter','genreBubble','years','yearScore','tree','network','parallel','missing']:
            url=run(f'C[{json.dumps(chart)}].getDataURL({{pixelRatio:2,backgroundColor:"#fffcf5"}})'); (output/f'{chart}.png').write_bytes(base64.b64decode(url.split(',')[1]))
        assert run('document.getElementById("scope").value="all";render();current.length===10941')
        assert run('document.getElementById("genreFilter").value="动作";render();current.length===4806')
        assert run('document.getElementById("yearMin").value=2023;document.getElementById("yearMax").value=1984;render();current.length===0')
        assert run('document.getElementById("reset").click();current.length===8836')
        print('PASS: 15 charts, default/all scope, genre filter, empty filter, reset; chart snapshots exported.')
        ws.close()
    finally:
        p.terminate();p.wait(timeout=10);time.sleep(1)
