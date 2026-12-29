"""Replay recorded SQLite updates through actual local HTTP and OPC UA connections."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing, suppress
import uvicorn
from asyncua import Client, ua
from playwright.async_api import async_playwright
from station import dashboard
from station.gateway import gateway, ENDPOINT, NAMESPACE
from station.history import connect, append, ARCHIVE, snapshot


class Listener:
    def __init__(self):
        self.values=[]
        self.changed=asyncio.Event()

    def datachange_notification(self,node,val,data):
        self.values.append(val)
        self.changed.set()


async def check(path):
    dashboard.DB=path
    incoming=[json.loads(line) for line in ARCHIVE.read_text().splitlines()]
    with closing(connect(path)) as db:
        for rec in incoming:
            if rec['scenario']=='swap':append(db,rec)
        config=uvicorn.Config(dashboard.app,host='127.0.0.1',port=8178,log_level='error')
        server=uvicorn.Server(config)
        web=asyncio.create_task(server.serve())
        ready=asyncio.Event()
        opc=asyncio.create_task(gateway(path,ready))
        try:
            await asyncio.wait_for(ready.wait(),15)
            async with async_playwright() as p,Client(ENDPOINT) as client:
                browser=await p.chromium.launch(channel='msedge',headless=True)
                page=await browser.new_page()
                await page.goto('http://127.0.0.1:8178/')
                await page.wait_for_function("document.querySelector('h3')?.textContent==='PCB 042'",timeout=6000)
                assert (await page.request.post('http://127.0.0.1:8178/history')).status==405
                ns=await client.get_namespace_index(NAMESPACE)
                handler=Listener()
                sub=await client.create_subscription(100,handler)
                try:
                    await sub.subscribe_data_change(client.get_node(ua.NodeId('Cell.passed',ns)))
                    await asyncio.wait_for(handler.changed.wait(),4)
                    assert handler.values==[0]
                    handler.changed.clear()
                    for rec in incoming:
                        if rec['scenario']!='swap':append(db,rec)
                    await asyncio.wait_for(handler.changed.wait(),5)
                    await page.wait_for_function("document.querySelector('h3')?.textContent==='PCB 041'",timeout=6000)
                    assert handler.values[-1]==3
                    assert await page.locator('tbody tr').count()==4
                    assert (await (await page.request.get('http://127.0.0.1:8178/history')).json())==snapshot(path)
                    return dict(opc_pass_notifications=handler.values,browser_board_rows=4,http_post_status=405)
                finally:
                    await sub.delete()
                    await browser.close()
        finally:
            server.should_exit=True
            opc.cancel()
            with suppress(asyncio.CancelledError):await opc
            await web


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    with TemporaryDirectory() as d:
        print(json.dumps(asyncio.run(check(Path(d)/'test.sqlite')),indent=2))

