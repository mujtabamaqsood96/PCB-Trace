"""Exercise the portable review and film real UI states with explanatory captions."""
import json
from pathlib import Path
import subprocess
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/trace'
SCENES=[
    ('swap',None,'Would you release it?', 'A PASS arrives for 041. The label at the gate reads 042. Check the two IDs before moving the carrier.'),
    ('swap',None,'The PLC blocks the swap.', 'Alarm 20 latches on the mismatch. The sorter stays off and neither exit counter changes.'),
    ('reader',1,'Read the label.', 'The reader decodes a generated Data Matrix image. Each trial offers the same PASS for board 041.'),
    ('reader',32,'Test the wrong board.', 'All 20 visible swaps stopped in CODESYS simulation, including this dimmed image of 042.'),
    ('reader',57,'Handle a missing ID.', 'All 20 masked labels went to review. Across 60 trials, the reader cut wrong-board release requests from 40 to zero.'),
    ('freeze',None,'Freeze the inputs.', 'Polling continues, but frame 31 stops advancing. The 400 ms watchdog trips. The client observed the stop after 406 ms.'),
    ('batch',41,'Check the exit.', 'The reader matches 041. Its inspection fails. A review command is followed by a separate exit signal.'),
    ('batch',42,'Reconcile the batch.', 'Four sorter strokes. Three pass exits and one review. The Open Industry Project bin counts agree with the PLC.'),
]


def main():
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':1344,'height':950})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((ROOT/'PCB Trace.html').as_uri())
        page.evaluate('document.fonts.ready')
        page.screenshot(path=OUT/'station.png')
        page.locator('#search').fill('043')
        assert page.locator('tbody tr:visible').count()==1
        page.locator('tbody button:visible').click()
        assert page.locator('h3').inner_text()=='PCB 043'
        page.locator('[data-mode=swap]').click()
        assert 'Identity mismatch' in page.inner_text('main')
        with page.expect_download() as info:page.locator('#export').click()
        rec=json.loads(info.value.path().read_text())
        assert rec['boards'][0]['confirmed'] is None and rec['events'][-1]['kind']==20
        page.set_viewport_size({'width':390,'height':844})
        for tab in ['batch','reader','freeze','swap']:
            page.locator('[data-mode='+tab+']').click()
            assert page.evaluate('document.body.scrollWidth<=innerWidth')
        page.set_viewport_size({'width':1920,'height':1080})
        page.add_style_tag(content="""
        body{background:#102d31;padding-left:520px}
        main{background:#f1f4f3;min-height:1014px}main.wrap,header .wrap{max-width:100%;padding-inline:60px}
        header{background:#174447} aside{position:absolute;left:0;top:0;bottom:0;width:520px;color:white;padding:65px 47px}
        aside h1{font-size:58px;line-height:1.09;letter-spacing:-2px;margin:36px 0}
        aside p{font-size:26px;line-height:1.53;color:#d6eae4}
        aside span{color:#90e9c2;font-weight:650;letter-spacing:2px;font-size:18px}
        aside .count{margin-top:106px;color:#90e9c2;font-size:25px}
        aside .end{position:absolute;bottom:64px;left:47px}
        .accent{outline:4px solid #039c80;outline-offset:4px}
        .progress{height:6px;position:fixed;bottom:0;left:0;background:#62e5b0}
        """)
        page.evaluate("""()=>{document.body.insertAdjacentHTML('beforeend','<aside></aside><div class="progress"></div>')}""")
        video=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','image2pipe','-framerate','5',
                  '-vcodec','mjpeg','-i','-','-an','-c:v','libx264','-preset','fast','-crf','15',
                  '-pix_fmt','yuv420p','-movflags','+faststart',str(OUT/'walkthrough.mp4')],stdin=subprocess.PIPE)
        try:
            for i,(tab,item,title,story) in enumerate(SCENES):
                page.locator('[data-mode='+tab+']').click()
                if tab=='reader':
                    page.locator('.tiles button').nth(item-1).click()
                if tab=='batch':page.locator('tbody button').nth(item-41).click()
                page.mouse.move(4,4)
                page.evaluate("""([i,title,story])=>{
                    document.querySelector('aside').innerHTML='<span>PCB TRACE &nbsp; / &nbsp; 01</span><div class="count">0'+(i+1)+' &nbsp; / &nbsp; 08</div><h1>'+title+'</h1><p>'+story+'</p><div class="end"><span>VIRTUAL COMMISSIONING</span></div>';
                    document.querySelector('.progress').style.width=(i+1)*12.5+'%';
                    document.querySelector(['.grid section:last-child','.strip','.tiles .sel','.tiles .sel','.tiles .sel','.grid section:first-child','.log','.grid section:first-child'][i]).classList.add('accent')
                }""",[i,title,story])
                page.evaluate('Promise.all([...document.images].map(i=>i.decode()))')
                assert page.evaluate('document.querySelector("footer").getBoundingClientRect().bottom <= innerHeight')
                frame=page.screenshot(type='jpeg',quality=97)
                for _ in range(30):video.stdin.write(frame)
        finally:
            video.stdin.close()
            if video.wait()!=0:raise RuntimeError('Encoding failed')
        browser.close()
        assert not errors,errors
        print('Browser checks passed and eight chapters rendered.')

if __name__=='__main__':main()

