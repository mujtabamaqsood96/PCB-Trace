"""Record the captioned demo video and README GIF from the real page.

python tools/record_demo.py   needs Edge and FFmpeg
Page time is stepped frame by frame, so the film runs at true simulation speed on any PC.
"""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'evidence/inspection/demo/walkthrough.mp4'
GIF = ROOT/'docs/media/break-the-cell.gif'
FPS = 20
CSS = '''header{display:none}main{padding-top:14px!important}body{padding-bottom:140px}#tryout,#ms{display:none}#line{align-self:start}#stage{flex:none!important;height:424px!important;min-height:0!important}
#cap{position:fixed;left:0;right:0;bottom:0;height:112px;background:#0b2428;color:#fff;padding:17px 34px;z-index:9;font:400 21px/1.35 Inter}
#cap b{display:block;font-size:27px;letter-spacing:-.01em;margin-bottom:2px}#cap small{position:absolute;right:34px;top:22px;font-size:15px;color:#a9c6c0}
#dot{pointer-events:none;position:fixed;width:30px;height:30px;margin:-15px;border-radius:50%;border:4px solid #ffb02e;background:#ffb02e55;z-index:10;opacity:0}
#end{position:fixed;inset:0;background:#0b2428;color:#fff;z-index:11;padding:86px 110px;font:400 27px/1.45 Inter}#end h1{font-size:52px;margin:0 0 34px;white-space:normal}#end table{width:100%}#end td,#end th{border-color:#36575a;padding:15px 0;color:#fff;font-size:27px}#end p{color:#a9c6c0;margin-top:34px}'''


class Film:
    def __init__(self, page, folder):
        self.page, self.folder, self.n = page, folder, 0

    def frames(self, seconds):
        for _ in range(round(seconds*FPS)):
            self.page.wait_for_function('demo.idle')          # The model runs in real time between frames.
            self.page.clock.run_for(1000//FPS)
            self.page.screenshot(path=self.folder/f'{self.n:05}.jpg', type='jpeg', quality=93)
            self.n += 1

    def until(self, js, limit=14):
        for _ in range(limit*FPS):
            if self.page.evaluate(js):
                return
            self.frames(1/FPS)
        raise RuntimeError('Not reached: '+js)

    def say(self, title, text):
        self.page.evaluate('([a,b])=>{cap.innerHTML="<small>Simulation</small><b></b><span></span>";cap.children[1].textContent=a;cap.children[2].textContent=b}', [title, text])

    def click(self, selector):
        at = self.page.locator(selector).bounding_box()
        self.page.evaluate('([x,y])=>{dot.style.left=x+"px";dot.style.top=y+"px";dot.style.opacity=1}', [at['x']+at['width']/2, at['y']+at['height']/2])
        self.frames(.35)
        self.page.mouse.click(at['x']+at['width']/2, at['y']+at['height']/2)
        assert self.page.evaluate('scrollY') == 0, ('Out of frame', selector, at)
        self.frames(.25)
        self.page.evaluate('dot.style.opacity=0')


SETUP = 'demo.boards[1].defects=[Board.defect(3,"reversed",12)];demo.boards[2].defects=[];demo.changed(1);demo.changed(2)'


def old(f):
    f.page.evaluate(SETUP)
    f.click('#tabs button:nth-child(2)')
    f.say('Board 042 has a reversed diode', 'The model has seen it and filed a FAIL under 042.')
    f.frames(3.6)
    f.click('[data-fault=swap]')
    f.click('[data-rule=order]')
    f.say('Two boards have swapped places', 'The old method ignores labels. It assumes boards arrive in order.')
    f.click('[data-key=Start]')
    f.until('demo.cell.plc.Passed===1')
    f.say('The wrong board escapes', 'Defective 042 ships under the ID and verdict of 041.')
    f.frames(5.2)
    assert f.page.evaluate('demo.escaped().join()') == '1,1'


def new(f):
    f.page.evaluate(SETUP)
    f.click('[data-fault=swap]')
    f.say('Same boards, new method', 'The camera reads the label and inspects the board at the gate.')
    f.frames(1.2)
    f.click('[data-key=Start]')
    f.until('demo.cell.plc.State===5')
    f.say('The line stops', 'The label says 042. The PLC logic expected 041. Alarm 20.')
    f.frames(3.8)
    f.say('Restarting takes four deliberate steps', 'Acknowledge, confirm the line is clear, reset, then a separate start.')
    for key in ('Ack', 'Confirm', 'Reset'):
        f.click(f'[data-key={key}]')
        f.frames(.7)
    f.frames(.6)
    assert f.page.evaluate('demo.cell.plc.State') == 0


def defect(f):
    f.page.evaluate('demo.boards[2].defects=[];demo.changed(2)')
    f.say('Now damage a board yourself', 'Click a component. The trained model runs live in the browser.')
    f.frames(1)
    f.click('#marks g[aria-label^="C1,"]')
    f.click('[data-do=missing]')
    f.frames(2)
    f.click('[data-key=Start]')
    f.until('demo.cell.plc.State===3')
    f.say('A real defect is caught', 'The model finds the missing capacitor. The board goes to review.')
    f.until('demo.cell.plc.Reviewed===1')
    f.frames(3.6)


def freeze(f):
    f.page.evaluate('demo.boards[2].defects=[];demo.changed(2)')
    f.say('What if the camera freezes?', 'Old frames could hide a moving board.')
    f.frames(1.2)
    f.click('[data-key=Start]')
    f.frames(2)
    f.click('[data-fault=freeze]')
    f.until('demo.cell.plc.State===5')
    f.say('A frozen camera stops the line', 'No new frame for 400 ms. Alarm 22, and nothing moves.')
    f.frames(4)
    assert f.page.evaluate('demo.cell.plc.Alarm') == 22


def end(f):
    s = json.loads((ROOT/'evidence/inspection/summary.json').read_text())['sets']
    def row(title, name, part, key):
        return f'<tr><td>{title}</td>'+''.join(f"<td>{s[name][m][part][key]} of {s[name][m][part]['boards']}</td>" for m in ('cnn', 'diff'))+'</tr>'
    rows = (row('Defective boards passed', 'test', 'defective', 'passed')+row('Good boards rejected', 'test', 'good', 'rejected')
            + row('Good boards rejected, unfamiliar light', 'hard', 'good', 'rejected'))
    f.page.evaluate('h=>document.body.insertAdjacentHTML("beforeend",h)', '<div id="end"><h1>Results on unseen simulated boards</h1><table><tr><th></th><th>Trained model</th><th>Image differencing</th></tr>'
                    + rows+'</table><p>Boards, camera and motion are simulated. Unfamiliar light is still a weakness.<br>Open Break the Cell.html and try it.</p></div>')
    f.frames(8)


SCENES = [old, new, defect, freeze, end]


def film(job):
    k, folder = job
    path = Path(folder)/str(k)
    path.mkdir()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge', args=['--ignore-gpu-blocklist'])
        page = browser.new_page(viewport=dict(width=1440, height=810), device_scale_factor=4/3)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.clock.install(time=0)
        page.goto((ROOT/'Break the Cell.html').as_uri()+'#wait')
        for _ in range(400):
            page.clock.run_for(50)
            if page.evaluate('demo.idle'):
                break
            page.wait_for_timeout(50)
        page.clock.pause_at(page.evaluate('Date.now()')/1000+1)  # From here only frames() moves page time.
        page.add_style_tag(content=CSS)
        page.evaluate('document.body.insertAdjacentHTML("beforeend",\'<div id="cap"></div><div id="dot"></div>\')')
        f = Film(page, path)
        SCENES[k](f)
        if errors:
            raise RuntimeError(errors)
        browser.close()
    return f.n


def main():
    GIF.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/'.cache') as folder:
        with ProcessPoolExecutor(len(SCENES)) as pool:
            counts = list(pool.map(film, [(k, folder) for k in range(len(SCENES))]))
        print({s.__name__: n/FPS for s, n in zip(SCENES, counts)}, 'total', sum(counts)/FPS, 's')
        whole = Path(folder)/'all'
        whole.mkdir()
        n = 0
        for k, count in enumerate(counts):
            for i in range(count):
                (Path(folder)/str(k)/f'{i:05}.jpg').rename(whole/f'{n:05}.jpg')
                n += 1
        ff = ['ffmpeg', '-loglevel', 'error', '-y']
        subprocess.run(ff+['-framerate', str(FPS), '-i', str(whole/'%05d.jpg'), '-c:v', 'libx264', '-preset', 'slow', '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(OUT)], check=True)
        # GIF: the new method stopping the swap, then the live defect.
        a, b, c = counts[0], counts[0]+round(FPS*10), counts[0]+counts[1]
        clip = f"[0]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[x];[0]trim=start_frame={c}:end_frame={c+counts[2]},setpts=PTS-STARTPTS[y];[x][y]concat,setpts=PTS/1.5,fps=9,scale=880:-1:flags=lanczos,split[p][q];[p]palettegen=max_colors=112:stats_mode=diff[r];[q][r]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
        subprocess.run(ff+['-framerate', str(FPS), '-i', str(whole/'%05d.jpg'), '-filter_complex', clip, str(GIF)], check=True)
    for p in (OUT, GIF):
        print(p.relative_to(ROOT), f'{p.stat().st_size/1e6:.1f} MB')


if __name__ == '__main__':
    main()
