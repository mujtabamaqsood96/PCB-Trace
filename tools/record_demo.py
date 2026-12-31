"""Render the saved offline traces at 20 ticks/s with pauses for inspection."""
from pathlib import Path
import subprocess
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
dest=root/'evidence/PCB-incident.mp4'
def record(page):
    ff=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','image2pipe','-framerate','20','-vcodec','mjpeg','-i','-','-an','-c:v','libx264','-preset','fast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',dest],stdin=subprocess.PIPE)
    def shot(n=1):
        jpeg=page.screenshot(type='jpeg',quality=96)
        for _ in range(n):ff.stdin.write(jpeg)
    def select(case,policy):
        page.evaluate("""([c,k])=>{el('case').value=c;p=k;selectBoard(41);seek(60,true)}""",[case,policy])
    def step(t,n=1):
        page.evaluate('v=>{seek(v)}',t)
        shot(n)
    try:
        page.evaluate("""()=>{let f=document.createElement('div');f.id='subtitle';f.style='position:fixed;bottom:0;left:0;right:0;padding:18px;text-align:center;color:white;background:#10252e;font-size:19px;font-weight:600';document.body.appendChild(f)}""")
        def label(text):
            page.evaluate('s=>el("subtitle").textContent=s',text)
        select('swap','A')
        label('Board 041 arrives first. The first PASS belongs to 042.')
        for t in range(60):step(t)
        page.evaluate('seek(60,true)')
        shot(58)
        label('Arrival order gives 041 the wrong PASS. The exit confirms a defect escaped.')
        for t in range(60,91):step(t,3 if t<72 else 1)
        shot(56)
        select('swap','C')
        label('Replay the same arrivals. This time, wait up to 500 ms for an exact ID.')
        shot(65)
        for t in range(61,67):step(t,5)
        label('The FAIL arrives after 300 ms. Divert 041 to review and release 042.')
        shot(42)
        for t in range(67,90):step(t,2)
        shot(40)
        select('good','B')
        label('Now 041 is good. Immediate matching sends it to review before its PASS arrives.')
        step(60,40)
        for t in range(61,70):step(t,3)
        shot(39)
        select('good','C')
        label('A 300 ms hold saves the good board. Both exits confirm PASS.')
        for t in range(60,90):step(t,3)
        shot(32)
        page.evaluate('window.scrollTo(0,document.body.scrollHeight)')
        label('100 paired workloads. Waiting saved 100 reviews, all in the reordered cases.')
        shot(110)
        page.evaluate('window.scrollTo(0,0)')
        select('false','C')
        label('Limit of ID matching — a false PASS with the correct ID still gets through.')
        step(60,42)
        for t in range(61,87):step(t,2)
        shot(62)
    finally:
        ff.stdin.close()
        if ff.wait():raise RuntimeError('Video encoding failed')
if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1280,'height':720},offline=True)
        page.goto((root/'PCB Replay.html').as_uri())
        page.evaluate('document.fonts.ready')
        page.add_style_tag(content='main{padding-bottom:90px}')
        record(page)
        browser.close()

