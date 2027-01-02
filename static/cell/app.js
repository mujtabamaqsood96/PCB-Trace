/* Page logic. It changes the state of boards and faults. Verdicts come from the model, routes from plc.js. */
(function () {
  'use strict';
  const $ = id => document.getElementById(id), DATA = JSON.parse($('data').textContent), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const KIND = { qfp: 'IC', soic: 'IC', res: 'resistor', cer: 'capacitor', ele: 'electrolytic capacitor', dio: 'diode', led: 'LED', xtal: 'crystal' };
  const DONE = { missing: 'removed', shifted: 'shifted', reversed: 'reversed', bridge: 'bridged' }, SITES = Board.SITES, id3 = n => n ? '0' + n : 'None', pct = p => (p > .9995 ? '>99.9' : (100 * p).toFixed(1)) + '%';
  const seeds = DATA.seeds, random = Math.floor(Math.random() * 1e9); let roll = 0;
  const boards = seeds.map((seed, i) => ({ seed, serial: 41 + i, defects: [], mask: false, rev: 0, view: null }));
  boards[2].defects = [Board.defect(random, 'missing', 5)];   // The first batch starts with one part gone.
  let rule = 'label', order = [0, 1, 2, 3], selected = 0, site = null, follow = true, dim = false, taken = 0, batch = 0, started = 0, freezeAt = 0, scene = null, ready = false;

  // Model calls run one at a time. A board at the gate goes ahead of a preview.
  let call; const queue = []; let running = false;
  function boot() {
    const lib = ['lib', 'zxing', 'worker'].map(i => $(i).textContent).join('\n'), arg = { model: DATA.model, wasm: $('wasm').textContent.trim() };
    const local = (name, a) => new Promise((ok, no) => setTimeout(() => Inspection[name](a).then(ok, no), 20));
    try {
      const w = new Worker(URL.createObjectURL(new Blob([lib], { type: 'text/javascript' }))), open = new Map(); let n = 0;
      w.onmessage = e => { const p = open.get(e.data.id); open.delete(e.data.id); e.data.error ? p.no(Error(e.data.error)) : p.ok(e.data.r); };
      call = (name, a) => new Promise((ok, no) => { open.set(++n, { ok, no }); w.postMessage({ id: n, call: name, arg: a }); });
      const blocked = new Promise((_, no) => { w.onerror = e => no(Error(e.message || 'worker blocked')); });
      return Promise.race([call('init', arg), blocked]).catch(() => { call = local; return call('init', arg); });
    } catch (e) { call = local; return call('init', arg); }
  }
  const recipe = b => ({ seed: b.seed, serial: b.serial, defects: b.defects, mask: b.mask, lamp: dim ? DATA.dim : 1 });
  function inspect(k, first) { return new Promise((ok, no) => { queue[first ? 'unshift' : 'push']({ k, ok, no }); pump(); }); }
  async function pump() {
    if (running || !ready) return; const job = queue.shift(); if (!job) { compare(); return; }
    running = true; const b = boards[job.k], rev = b.rev;
    try { const r = await call('run', recipe(b)); r.rev = rev; if (rev === b.rev) { b.view = r; if (scene) scene.setBoard(job.k, r.top, Board.make(b.seed, b)); if (job.k === selected) show(); tabs(); } job.ok(r); }
    catch (e) { console.error(e); job.no(e); }
    running = false; pump();
  }
  function changed(k) { boards[k].rev++; for (let i = queue.length; i--;) if (queue[i].k === k && queue[i].preview) queue.splice(i, 1); inspect(k).catch(() => {}); tabs(); if (k === selected) show(); compare(); }

  // Line
  const cell = new Line.Cell([0, 1, 2, 3].map(slot => ({ slot })), (body, pocket) => {
    const k = order[body.slot], b = boards[k], run = batch; taken = body.slot + 1; if (scene) scene.flash(); if (follow) pick(k);
    inspect(k, true).then(r => {
      if (run !== batch) return; const s = r.site >= 0 ? SITES[r.site].ref : '';
      if (rule === 'order') {                // The old method: assume position k holds board 040+k and use the verdict filed under that ID.
        const f = boards[pocket - 1], v = f.view.rev === f.rev ? Promise.resolve(f.view) : inspect(pocket - 1, true);
        v.then(q => { note(`Label ignored. Using the verdict filed for ${id3(40 + pocket)}: ${q.code ? ['', 'pass', 'fail', 'uncertain'][q.code] : 'none'}`); cell.deliver(pocket, q.code === null ? null : { observed: 40 + pocket, code: q.code }); }, () => cell.deliver(pocket, null)); return;
      }
      note(r.code === null ? 'Camera: no usable image, nothing sent' : `Camera: label ${r.label ? id3(r.label) : 'unreadable'}, ${r.code === 1 ? 'no defect found' : r.code === 2 ? `${s} ${r.kind} ${pct(r.score)}` : `unsure about ${s} (${pct(r.score)})`}`);
      cell.deliver(pocket, r.code === null ? null : { observed: r.label, code: r.code });
    }, () => { if (run === batch) cell.deliver(pocket, null); });
  }, e => note(e.text, e.mark >= 20 ? 'bad' : ''));
  function note(text, kind) { const li = document.createElement('li'), t = document.createElement('time'), s = document.createElement('span'); t.textContent = (cell.now / 1000).toFixed(2) + ' s'; s.textContent = text; li.className = kind || ''; li.append(t, s); $('log').prepend(li); while ($('log').children.length > 60) $('log').lastChild.remove(); }
  const sorted = () => order.every((k, i) => k === i), busyLine = () => cell.plc.State >= 1 && cell.plc.State <= 3, locked = k => cell.plc.State !== 0 && cell.plc.State !== 6 && order.indexOf(k) < taken;

  // Scoring only. The release logic never sees this.
  const escaped = () => cell.done.filter(x => x.route === 'pass').reduce((n, x) => { const b = boards[order[x.slot]]; n[0] += !!b.defects.length; n[1] += b.serial !== 41 + x.slot; return n; }, [0, 0]);
  const score = () => { const [d, w] = escaped(); return (d ? ` ${d} defective board${d > 1 ? 's' : ''} escaped.` : '') + (w ? ` ${w} shipped under the wrong ID.` : ''); };
  function press(name) {
    const s = cell.plc.State;
    if (name === 'Start' && (s === 0 || s === 6)) { cell.load(cell.tray); taken = 0; batch++; started = cell.now + 200; follow = true; }
    if (name === 'Confirm' && s === 5 && cell.plc.Acked) { if (cell.remove().length) note('Boards removed from the line', 'you'); }
    if (name === 'Confirm' && s === 5 && !cell.plc.Acked) note('Clearance ignored: acknowledge the alarm first', 'bad');
    if (name === 'Reset' && s === 5 && cell.plc.Checked && !sorted()) { order = [0, 1, 2, 3]; note('Tray reloaded in serial order', 'you'); compare(); }
    cell.press(name);
  }
  function fault(name) {
    const b = boards[selected];
    if (name === 'swap') {
      const live = busyLine(), i = live ? taken : 0; if (i > 2) { note('Too late to swap: fewer than two boards are left', 'bad'); return; }
      [order[i], order[i + 1]] = [order[i + 1], order[i]]; note(`Boards ${id3(41 + order[i])} and ${id3(41 + order[i + 1])} changed places`, 'you'); if (cell.plc.State === 0 || cell.plc.State === 6) pick(order[0]); compare();
    }
    if (name === 'mask') { b.mask = !b.mask; note(`Label on ${id3(b.serial)} ${b.mask ? 'masked' : 'uncovered'}`, 'you'); changed(selected); }
    if (name === 'dim') { dim = !dim; note(dim ? `Ring light dimmed to ${100 * DATA.dim}%` : 'Ring light restored', 'you'); boards.forEach((_, k) => changed(k)); }
    if (name === 'freeze') { cell.frozen = !cell.frozen; note(cell.frozen ? 'Camera frozen' : 'Camera running again', 'you'); }
    if (name === 'jam') { cell.jam = !cell.jam; note(cell.jam ? 'Sorter jammed' : 'Sorter freed', 'you'); }
  }
  function damage(type) {
    const b = boards[selected]; b.defects = b.defects.filter(d => d.site !== site);
    if (type !== 'ok') b.defects.push(Board.defect(random + ++roll, type, site));
    note(`${SITES[site].ref} on ${id3(b.serial)} ${type === 'ok' ? 'repaired' : DONE[type]}`, 'you'); changed(selected);
  }
  function clean() { boards.forEach((b, k) => { if (b.defects.length || b.mask || dim) { b.defects = []; b.mask = false; b.rev++; } }); dim = false; cell.jam = cell.frozen = false; order = [0, 1, 2, 3]; boards.forEach((_, k) => changed(k)); }
  // Shortcuts set up boards and faults. They do not set any result.
  function tryout(name) {
    if (busyLine() || cell.plc.State === 5) { cell.load(cell.tray); cell.plc = new Plc.Controller(); }
    clean(); follow = true; freezeAt = 0; rule = 'label';
    if (name === 'escape') { boards[1].defects = [Board.defect(random + ++roll, 'reversed', 12)]; order = [1, 0, 2, 3]; note('Diode D1 on 042 reversed. 042 and 041 changed places', 'you'); changed(1); }
    if (name === 'freeze') { freezeAt = 1; note('The camera will freeze after the first board', 'you'); }
    if (name === 'clean') { note('All four boards restored', 'you'); pick(0); return; }
    pick(order[0]); press('Start'); $('line').scrollIntoView({ block: 'start', behavior: still ? 'auto' : 'smooth' });
  }

  // Camera panel
  let stamped = '';
  function pick(k) { if (k !== selected) site = null; selected = k; show(); tabs(); }
  function tabs() { boards.forEach((b, k) => { const t = $('tabs').children[k]; t.setAttribute('aria-selected', k === selected); const v = b.view && b.view.rev === b.rev ? b.view : null, c = v ? v.code || 0 : '', lost = c === 1 && !v.label; t.dataset.c = lost ? 2 : c; t.lastChild.textContent = lost ? 'No label' : ['No image', 'Pass', 'Fail', 'Unsure'][c] || ''; }); }
  function show() {
    const b = boards[selected], r = b.view, old = !r || r.rev !== b.rev; $('busy').hidden = !old;
    if (r) $('image').getContext('2d').putImageData(new ImageData(r.frame, 480, 360), 0, 0);
    const map = r && r.map || [[1, 0, 30], [0, 1, 30]], g = [...$('marks').children], place = (el, x, y, w, h) => { const cx = map[0][0] * x + map[0][1] * y + map[0][2], cy = map[1][0] * x + map[1][1] * y + map[1][2]; const q = el.firstChild; q.setAttribute('x', cx - w / 2); q.setAttribute('y', cy - h / 2); q.setAttribute('width', w); q.setAttribute('height', h); return [cx - w / 2, cy - h / 2 > 24 ? cy - h / 2 - 20 : cy + h / 2 + 2]; };
    const tag = (el, xy, text) => { const [, box, t] = el.children; t.textContent = text; box.style.display = text ? '' : 'none'; if (text) { const w = t.getComputedTextLength() + 10, x = Math.min(478 - w, Math.max(2, xy[0])); box.setAttribute('x', x); box.setAttribute('y', xy[1]); box.setAttribute('width', w); box.setAttribute('height', 20); t.setAttribute('x', x + 5); t.setAttribute('y', xy[1] + 15); } };
    SITES.forEach((s, i) => {
      const pad = s.kind === 'qfp' || s.kind === 'soic' ? 26 : 6, xy = place(g[i], s.x, s.y, s.w + (s.kind === 'qfp' ? 26 : 6), s.h + pad), p = !old && r.probabilities[i], risk = p ? 1 - p[0] : 0, t = DATA.model.thresholds, kind = p ? Vision.TYPES[1 + p.slice(1).indexOf(Math.max(...p.slice(1)))] : '';
      const bad = risk >= t.fail, unsure = !bad && risk >= t.pass; g[i].setAttribute('class', (bad ? 'bad ' : unsure ? 'unsure ' : '') + (i === site ? 'on' : '')); tag(g[i], xy, bad ? `${s.ref} ${kind}` : unsure ? `${s.ref} unsure` : '');
      g[i].setAttribute('aria-label', `${s.ref}, ${KIND[s.kind]}${bad ? ', model says ' + kind : ''}`); g[i].setAttribute('aria-pressed', i === site);
    });
    const el = g[16]; if (r && !old && r.map) { el.style.display = ''; tag(el, place(el, Board.LABEL[0], Board.LABEL[1], 78, 78), r.label ? id3(r.label) : 'unreadable'); el.setAttribute('class', r.label ? 'id' : 'id lost'); } else el.style.display = 'none';
    const c = $('code'), truth = b.defects.map(d => `${SITES[d.site].ref} ${DONE[d.type]}`).join(', ');
    $('ms').textContent = old || r.code === null ? '' : `Model time ${Math.round(r.ms)} ms.`;
    if (old) { c.textContent = 'Inspecting'; c.dataset.c = ''; $('why').textContent = ''; }
    else {
      c.dataset.c = r.code || 0; c.textContent = r.code === null ? 'No usable image' : ['', 'Pass', 'Fail', 'Uncertain'][r.code];
      const hits = r.probabilities.filter(p => 1 - p[0] >= DATA.model.thresholds.fail).length, s = r.site >= 0 && SITES[r.site].ref;
      $('why').textContent = r.code === null ? 'The camera cannot find the board markers.' : (r.code === 1 ? `Highest defect score ${pct(r.score)} at ${s}.` : `${s} looks ${r.kind === 'bridge' ? 'bridged' : r.kind}, ${pct(r.score)}${hits > 1 ? `, and ${hits - 1} more` : ''}.`) + (r.code === 1 && truth ? ` The model missed your change: ${truth}.` : '') + (r.label && r.label !== b.serial ? ' Label misread.' : '');
    }
    const mark = old ? '' : `${selected}/${b.rev}`; if (mark !== stamped) { stamped = mark; c.classList.remove('hit'); if (mark) { void c.offsetWidth; c.classList.add('hit'); } }
    const shut = locked(selected), s = site === null ? null : SITES[site], d = s && b.defects.find(d => d.site === site);
    $('picked').textContent = shut ? `Board ${id3(b.serial)} has already been photographed. Pick a later board or start a new batch.` : !s ? 'Click any component in the image or on the 3D board to damage it.' : `${s.ref}, ${KIND[s.kind]}${d ? ', ' + DONE[d.type] : ''}. ${Board.POLAR.includes(s.kind) ? '' : 'It has no polarity to reverse.'}`;
    for (const x of $('damage').children) { const t = x.dataset.do; x.disabled = shut || !s || (t === 'ok' ? !d : !Board.allowed(t).includes(site)); }
    document.querySelector('[data-fault=mask]').disabled = shut;
  }

  // Two rules, one set of model results
  function compare() {
    const fresh = boards.every(b => b.view && b.view.rev === b.rev); if (!fresh) { $('compare').style.opacity = .55; return; } $('compare').style.opacity = 1;
    const tray = order.map(k => ({ key: k, serial: boards[k].serial })), results = boards.map(b => ({ observed: b.view.label, code: b.view.code })), out = ['order', 'label'].map(rule => Line.replay(tray, results, rule)), body = $('rows'); body.textContent = '';
    const score = [[0, 0, 0], [0, 0, 0]];
    order.forEach((k, i) => {
      const b = boards[k], tr = body.insertRow(), hurt = b.defects.length, cellText = (t, c) => { const td = tr.insertCell(); td.textContent = t; td.className = c || ''; };
      cellText(id3(41 + i)); cellText(`${id3(b.serial)}, ${hurt ? 'defective' : 'good'}`);
      out.forEach((o, n) => {
        const r = o.routes[k], wrong = b.serial !== 41 + i, bad = r === 'pass' && (hurt || wrong); if (r === 'pass') { score[n][0] += !!hurt; score[n][1] += wrong; } if (r === 'review' && !hurt) score[n][2]++;
        cellText(r === 'pass' ? hurt && wrong ? `Shipped defective, recorded as ${id3(41 + i)}` : hurt ? 'Shipped defective' : wrong ? `Shipped, recorded as ${id3(41 + i)}` : 'Shipped' : r === 'review' ? 'Sent to review' : wrong && o.alarm === 20 && order.slice(0, i).every(q => o.routes[q] !== 'held') ? 'Line stopped: wrong label' : 'Held on the line', bad ? 'no' : r === 'pass' ? 'yes' : '');
      });
    });
    const many = (n, a) => `${n} ${a}${n === 1 ? '' : 's'}`;
    out.forEach((o, n) => { const [d, w, g] = score[n], t = [d && `${many(d, 'defective board')} shipped`, w && `${many(w, 'board')} shipped under the wrong ID`, o.alarm && `stopped with alarm ${o.alarm}`, g && `${many(g, 'good board')} sent to review`].filter(Boolean); $(n ? 'sumB' : 'sumA').textContent = t.length ? t.join(', ').replace(/^./, c => c.toUpperCase()) : 'All good boards shipped, nothing escaped'; });
    demo.compared = { order: order.slice(), results, out };
  }

  // PLC panel
  const put = (id, t) => { const e = $(id); if (e.textContent !== t) e.textContent = t; };
  function panel() {
    const p = cell.plc, s = p.State, fix = cell.frozen ? 'Unfreeze the camera' : cell.jam ? 'Free the sorter' : '';
    const why = { 20: p.Observed && p.Observed !== p.GateID ? `The label says ${id3(p.Observed)} but the line expected ${id3(p.GateID)}.` : 'The boards arrived out of sequence.', 21: cell.jam || p.Alarm === 21 ? 'The sorter or an exit did not respond in time.' : '', 22: 'No new camera frame for 400 ms.', 24: 'Stopped by the operator.' }[p.Alarm] || '';
    const next = s !== 5 ? (s === 0 || s === 6 ? 'Start' : '') : !p.Acked ? 'Ack' : fix ? '' : !p.Checked ? 'Confirm' : 'Reset';
    const name = !ready ? 'Loading' : { 0: 'Ready', 1: 'Running', 2: 'Board at the gate', 3: p.ToReview ? 'Sending to review' : 'Passing', 5: `Stopped, alarm ${p.Alarm}`, 6: 'Batch complete' }[s];
    const say = !ready ? 'Loading the model.' : s === 5 ? `${why} ${!p.Acked ? 'Acknowledge the alarm.' : fix ? fix + ' before clearing.' : !p.Checked ? 'Remove the boards and confirm the line is clear.' : 'Press Reset. The line will wait for a separate Start.'}` : s === 0 || s === 6 ? (fix ? `${fix} before starting.` : s === 6 ? `${p.Passed} passed, ${p.Reviewed} went to review.${score() || ' Break something and start again.'}` : 'Damage a board or start the batch.') : s === 2 ? (cell.waiting ? 'The model is inspecting the image.' : 'Waiting for a result.') : s === 3 ? `Board ${id3(p.GateID)}: ${Line.REASONS[p.Reason]}.` : 'Boards are moving to the camera.';
    put('state', name); put('say', say); $('status').dataset.tone = s === 5 ? 'fault' : ready && s ? 'run' : 'idle';
    document.querySelectorAll('[data-key]').forEach(b => { b.classList.toggle('next', ready && !(fix && next === 'Start') && b.dataset.key === next); b.disabled = !ready; });
    const on = { swap: !sorted(), mask: boards[selected].mask, dim, freeze: cell.frozen, jam: cell.jam }; document.querySelectorAll('[data-fault]').forEach(b => b.setAttribute('aria-pressed', on[b.dataset.fault]));
    document.querySelectorAll('[data-rule]').forEach(b => { b.setAttribute('aria-pressed', b.dataset.rule === rule); b.disabled = !ready || (s !== 0 && s !== 6); });
    document.querySelectorAll('#steps li').forEach(l => l.classList.toggle('on', +l.dataset.s === s));
    put('passed', String(p.Passed)); put('reviewed', String(p.Reviewed)); put('gate', id3(p.GateID)); put('read', p.HasRead ? p.Observed ? id3(p.Observed) : 'Unreadable' : 'None');
    put('msg', p.HasRead ? ['0', '1, pass', '2, fail', '3, uncertain'][p.LastVerdict] : 'None'); put('hold', `${Math.round(p.WaitMs)} ms`); put('reason', s === 3 || s === 1 || s === 6 ? Line.REASONS[p.Reason] || 'None' : 'None'); put('alarm', p.Alarm ? String(p.Alarm) : 'None');
  }

  let before = 0, owed = 0, lastState = 0, unseen = 0, drawn = 0, rest = 0, drawing = false;
  function tick(t) {
    const dt = Math.min(.1, (t - before) / 1000 || 0); before = t; const hold = !ready || (cell.waiting && !cell.frozen); let moving = false;
    if (!hold) { owed = Math.min(owed + dt * demo.speed, .3 * demo.speed); while (owed >= .02) { owed -= .02; cell.scan(); moving = true; if (freezeAt && cell.plc.State === 1 && cell.plc.Passed + cell.plc.Reviewed >= freezeAt) { freezeAt = 0; cell.frozen = true; note('Camera frozen', 'you'); } if (cell.waiting && !cell.frozen) break; } }
    if (started && cell.now >= started) { started = 0; if (cell.plc.State === 0 || cell.plc.State === 6) note(`Start refused: ${cell.frozen ? 'no fresh camera frames' : cell.jam ? 'the sorter is jammed' : 'the line is not ready'}`, 'bad'); }
    if (cell.plc.State !== lastState) { lastState = cell.plc.State; show(); }
    panel(); unseen += dt;
    // Software 3D: finish one frame before starting the next, then leave the CPU free for twice as long as it took.
    if (drawing && !scene.busy()) { drawing = false; rest = t + Math.max(60, 2 * (t - drawn)); }
    if (scene && (!scene.soft || (!drawing && t >= rest && (t - drawn >= 1000 || (ready && !running))))) { drawn = t; drawing = scene.soft; scene.draw({ cell, order, selected, lamp: dim ? .12 : 1, dt: unseen, moving }); unseen = 0; } requestAnimationFrame(tick);
  }

  // Build the static parts of the page and connect the controls.
  const demo = window.demo = { speed: 1, cell, boards, escaped, changed, inspect: a => call('run', a), get idle() { return ready && !running && !queue.length; }, get order() { return order; }, get soft() { return !!scene && scene.soft; } };
  boards.forEach((b, k) => { const t = document.createElement('button'); t.setAttribute('role', 'tab'); t.append('0' + b.serial, document.createElement('small')); t.setAttribute('aria-label', `Board 0${b.serial}`); t.onclick = () => { follow = false; pick(k); }; $('tabs').append(t); });
  const NS = 'http://www.w3.org/2000/svg';
  for (let i = 0; i <= SITES.length; i++) {
    const g = document.createElementNS(NS, 'g'); for (const [n, c] of [['rect', 'hit'], ['rect', 'tag'], ['text', '']]) { const e = document.createElementNS(NS, n); if (c) e.setAttribute('class', c); g.append(e); } g.children[1].setAttribute('rx', 3); g.firstChild.setAttribute('rx', 3);
    if (i < SITES.length) { g.setAttribute('role', 'button'); g.setAttribute('tabindex', 0); g.addEventListener('click', () => choose(i)); g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(i); } }); } else g.style.pointerEvents = 'none';
    $('marks').append(g);
  }
  function choose(i) { follow = false; site = i; show(); }
  const hit = (e, k) => { const b = e.target.closest(`button[data-${k}]`); return b && b.dataset[k]; };
  $('controls').onclick = e => { const k = hit(e, 'key'); if (k) press(k); }; $('faults').onclick = e => { const k = hit(e, 'fault'); if (k && ready) fault(k); }; $('rules').onclick = e => { const k = hit(e, 'rule'); if (k) { rule = k; note(k === 'order' ? 'Rule: trust board order' : 'Rule: check label and inspect', 'you'); } }; $('damage').onclick = e => { const k = hit(e, 'do'); if (k) damage(k); }; $('tryout').onclick = e => { const k = hit(e, 'try'); if (k && ready) tryout(k); };
  $('check').onclick = () => { const out = Plc.vectors(DATA.trials.inputs.map(([observed, code]) => ({ observed, code }))), same = DATA.trials.rows.filter((row, i) => DATA.trials.fields.every((f, j) => out[i][f] === row[j])).length; $('checked').textContent = `${same} of ${DATA.trials.rows.length} trials match on state, alarm, reason, pass, review and discarded.`; };
  try { scene = Scene3D($('view'), p => { follow = false; pick(p.k); const i = SITES.findIndex(s => Math.abs(p.x - s.x) <= s.w / 2 + 5 && Math.abs(p.y - s.y) <= s.h / 2 + (s.kind === 'qfp' || s.kind === 'soic' ? 14 : 5)); if (i >= 0) choose(i); }, still); }
  catch (e) { console.warn('No 3D view:', e.message); $('view').hidden = true; $('nogl').hidden = false; }
  tabs(); show(); requestAnimationFrame(tick);
  boot().then(async () => { ready = true; note('043 starts with resistor R3 removed', 'you'); await Promise.all(boards.map((_, k) => inspect(k))); if (!still && !boards.some(b => b.rev) && cell.plc.State === 0 && !batch && sorted() && !cell.frozen && !cell.jam && !/[?&#]wait/.test(location.href)) press('Start'); })
    .catch(e => { console.error(e); $('say').textContent = 'The model could not start in this browser.'; });
})();
