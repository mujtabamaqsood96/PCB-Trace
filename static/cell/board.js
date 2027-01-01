/* Synthetic PCB renderer. One source for training images, evidence and the browser demo.
   Python runs this file in an embedded V8 (station/inspection/render.py). No canvas, fonts or DOM.
   Everything is simulated. Units are board pixels: 420 x 300 inside a 480 x 360 camera frame. */
var Board = (function () {
  'use strict';
  const W = 480, H = 360, BW = 420, BH = 300, OX = 30, OY = 30;
  const CODES = {
    41: [10922, 11175, 8904, 12289, 9020, 15471, 9586, 9819, 11202, 15105, 11654, 10021, 9216, 16383],
    42: [10922, 11183, 8920, 12313, 9064, 15569, 9890, 8971, 11194, 14305, 8302, 13109, 9216, 16383],
    43: [10922, 11183, 8916, 12389, 9036, 15425, 10312, 9347, 12026, 9385, 16250, 10661, 9856, 16383],
    44: [10922, 11175, 8900, 12413, 8984, 15615, 11160, 8659, 11906, 10313, 12946, 15797, 9856, 16383]
  };
  // Reference designator, kind, centre, body size. Pins are described per kind.
  const SITES = [
    ['U1', 'qfp', 150, 150, 74, 74], ['U2', 'soic', 290, 130, 74, 40], ['U3', 'soic', 366, 226, 44, 40],
    ['R1', 'res', 66, 42, 28, 14], ['R2', 'res', 108, 42, 28, 14], ['R3', 'res', 236, 212, 28, 14], ['R4', 'res', 236, 246, 28, 14],
    ['C1', 'cer', 150, 42, 26, 15], ['C2', 'cer', 192, 42, 26, 15], ['C3', 'cer', 298, 212, 26, 15],
    ['C4', 'ele', 52, 108, 42, 42], ['C5', 'ele', 52, 176, 42, 42],
    ['D1', 'dio', 240, 42, 36, 17], ['D2', 'dio', 298, 42, 36, 17],
    ['LED1', 'led', 52, 236, 28, 18], ['Y1', 'xtal', 150, 246, 60, 24]
  ].map(a => ({ ref: a[0], kind: a[1], x: a[2], y: a[3], w: a[4], h: a[5] }));
  const POLAR = ['qfp', 'soic', 'ele', 'dio', 'led'], PINNED = ['qfp', 'soic'];
  const TYPES = ['ok', 'missing', 'shifted', 'reversed', 'bridge'];
  const FIDUCIALS = [[16, 16], [16, 284], [404, 284]];
  const LABEL = [374, 46];

  function rng(seed) {                       // mulberry32
    let a = seed >>> 0;
    const u = () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    u.range = (lo, hi) => lo + (hi - lo) * u();
    u.normal = (s, lim) => { let v; do v = Math.sqrt(-2 * Math.log(1 - u())) * Math.cos(6.283185307179586 * u()) * s; while (Math.abs(v) > lim); return v; };
    u.pick = list => list[Math.floor(u() * list.length)];
    return u;
  }
  function mix(seed, stream) { let h = Math.imul(seed ^ 0x9E3779B9, 0x85EBCA6B) ^ Math.imul(stream + 1, 0xC2B2AE35); h ^= h >>> 13; h = Math.imul(h, 0x27D4EB2F); return (h ^ h >>> 15) >>> 0; }

  function pins(s) {                         // Offsets relative to the part centre: [x, y, w, h]
    const out = [];
    if (s.kind === 'qfp') for (let k = 0; k < 4; k++) for (let i = 0; i < 7; i++) {
      const t = (i - 3) * 9.6, d = 42.5;
      out.push(k === 0 ? [t, -d, 4.6, 12] : k === 1 ? [d, t, 12, 4.6] : k === 2 ? [-t, d, 4.6, 12] : [-d, -t, 12, 4.6]);
    }
    if (s.kind === 'soic') {
      const n = s.w > 60 ? 7 : 4;
      for (let k = 0; k < 2; k++) for (let i = 0; i < n; i++) { const t = (i - (n - 1) / 2) * 10; out.push(k ? [-t, 25, 5, 12] : [t, -25, 5, 12]); }
    }
    return out;
  }
  // Adjacent pin pairs a bridge may join. Corners of the QFP are excluded.
  function gaps(s) { const n = s.kind === 'qfp' ? 7 : s.w > 60 ? 7 : 4, p = pins(s), out = []; for (let i = 0; i + 1 < p.length; i++) if ((i + 1) % n) out.push([p[i], p[i + 1]]); return out; }

  function make(seed, opt) {
    opt = opt || {};
    const r = rng(mix(seed, 1)), v = opt.nominal ? 0 : 1;
    const n = (s, lim) => v ? r.normal(s, lim) : 0;
    const spec = { seed, serial: opt.serial || 41, mask: !!opt.mask, tone: 1 + n(.05, .12), hue: n(.02, .05), silk: [n(.4, 1), n(.4, 1)], silkTone: .86 + n(.04, .08), solder: 1 + n(.05, .12), specks: [], parts: [] };
    for (const s of SITES) spec.parts.push({
      ref: s.ref, kind: s.kind, x: s.x + n(.75, 2), y: s.y + n(.75, 2), a: n(.018, .045), w: s.w * (1 + n(.012, .03)), h: s.h * (1 + n(.012, .03)),
      tone: 1 + n(.09, .2), tint: n(.03, .07), ink: .8 + n(.09, .2), wet: 1 + n(.07, .16), print: [n(.5, 1.2), n(.5, 1.2)], lot: v ? Math.floor(r() * 1e6) : 204060, alt: v ? r() < .15 : false, state: 'ok', bridges: []
    });
    if (v) for (let i = Math.floor(r() * 7); i > 0; i--) spec.specks.push([r.range(12, 408), r.range(12, 288), r.range(.5, 1.3), r.range(.35, .8)]);
    for (const d of opt.defects || []) apply(spec, d);
    return spec;
  }
  function apply(spec, d) {
    const p = spec.parts[d.site], s = SITES[d.site];
    if (d.type === 'missing') p.state = 'missing';
    if (d.type === 'shifted') { p.x += d.dx || 0; p.y += d.dy || 0; p.a += d.da || 0; }
    if (d.type === 'reversed') { if (!POLAR.includes(s.kind)) throw Error('Not polarised: ' + s.ref); p.a += Math.PI; }
    if (d.type === 'bridge') { if (!PINNED.includes(s.kind)) throw Error('No pins: ' + s.ref); p.bridges.push(d); }
  }
  function allowed(type) { return SITES.map((s, i) => i).filter(i => type === 'reversed' ? POLAR.includes(SITES[i].kind) : type === 'bridge' ? PINNED.includes(SITES[i].kind) : true); }
  // Exactly one defect. Placement tolerance is 2 px per axis and 0.045 rad. Shifts add 3 to 8 px, or 0.13 rad and more.
  function defect(seed, type, site) {
    const r = rng(mix(seed, 2)), d = { type, site: site === undefined ? r.pick(allowed(type)) : site };
    if (type === 'shifted') {
      if (r() < .75) { const m = r.range(3, 8), a = r.range(0, 6.283185307179586); d.dx = m * Math.cos(a); d.dy = m * Math.sin(a); d.da = r.range(-.05, .05); }
      else { d.dx = r.range(-1, 1); d.dy = r.range(-1, 1); d.da = r.range(.13, .4) * (r() < .5 ? -1 : 1); }
    }
    if (type === 'bridge') { d.gap = Math.floor(r() * gaps(SITES[d.site]).length); d.len = r.range(2, 7); d.along = r.range(-1.5, 3); d.gain = r.range(.6, 1.05); }
    return d;
  }

  const FONT = { A: 'eaeaa', B: 'cacac', C: 'e888e', D: 'caaac', E: 'e8c8e', L: '8888e', M: 'aeeaa', P: 'eae88', R: 'cacaa', T: 'e4444', U: 'aaaae', V: 'aaaa4', Y: 'aa444', '-': '00e00', '0': 'eaaae', '1': '4c44e', '2': 'e2e8e', '3': 'e2e2e', '4': 'aae22', '5': 'e8e2e', '6': 'e8eae', '7': 'e2244', '8': 'eaeae', '9': 'eae2e' };
  function painter(img, w, h) {
    // Signed-distance coverage gives antialiased edges without a graphics library.
    function shape(cx, cy, hw, hh, a, col, o) {
      o = o || {};
      const c = Math.cos(a), s = Math.sin(a), soft = o.soft || 1, rad = o.r || 0, al = o.alpha === undefined ? 1 : o.alpha;
      const ex = Math.abs(hw * c) + Math.abs(hh * s) + soft, ey = Math.abs(hw * s) + Math.abs(hh * c) + soft;
      const x0 = Math.max(0, Math.floor(cx - ex)), x1 = Math.min(w - 1, Math.ceil(cx + ex)), y0 = Math.max(0, Math.floor(cy - ey)), y1 = Math.min(h - 1, Math.ceil(cy + ey));
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const dx = x - cx, dy = y - cy, u = dx * c + dy * s, v = dy * c - dx * s;
        let d;
        if (o.disc) d = Math.sqrt(u * u + v * v) - hw;
        else { const qx = Math.abs(u) - hw + rad, qy = Math.abs(v) - hh + rad; d = Math.min(Math.max(qx, qy), 0) + Math.sqrt(Math.max(qx, 0) ** 2 + Math.max(qy, 0) ** 2) - rad; }
        let k = Math.min(1, Math.max(0, .5 - d / soft)) * al;
        if (k <= 0 || (o.clip && u < o.clip)) continue;
        const g = 1 + (o.gx || 0) * u / hw + (o.gy || 0) * v / hh + (o.dome ? o.dome * (1 - (u * u + v * v) / (hw * hw)) : 0);
        const i = 3 * (y * w + x);
        img[i] += (col[0] * g - img[i]) * k; img[i + 1] += (col[1] * g - img[i + 1]) * k; img[i + 2] += (col[2] * g - img[i + 2]) * k;
      }
    }
    function text(str, cx, cy, px, a, col, alpha) {
      const c = Math.cos(a), s = Math.sin(a), n = str.length * 4 - 1;
      for (let k = 0; k < str.length; k++) { const g = FONT[str[k]]; if (!g) continue;
        for (let r = 0; r < 5; r++) for (let q = 0; q < 3; q++) if (parseInt(g[r], 16) >> (3 - q) & 1) { const u = (k * 4 + q - n / 2 + .5) * px, v = (r - 2) * px; shape(cx + u * c - v * s, cy + u * s + v * c, px / 2, px / 2, a, col, { alpha }); } }
    }
    return { shape, text };
  }

  const mul = (c, k, t) => [c[0] * k * (1 + (t || 0)), c[1] * k, c[2] * k * (1 - (t || 0))];
  function pads(P, s, spec, wet) {
    const tin = mul([.66, .67, .66], spec.solder * wet);
    if (s.kind === 'qfp' || s.kind === 'soic') { for (const p of pins(s)) P.shape(s.x + p[0], s.y + p[1], p[2] / 2 + .7, p[3] / 2 + 1.5, 0, tin, { r: 1, gx: .06, gy: -.08 }); return; }
    if (s.kind === 'ele') { P.shape(s.x - 13, s.y, 9.5, 5.5, 0, tin, { r: 1.5, gy: -.1 }); P.shape(s.x + 13, s.y, 9.5, 5.5, 0, tin, { r: 1.5, gy: -.1 }); return; }
    const e = s.w / 2 - 1.5; for (const k of [-1, 1]) P.shape(s.x + k * e, s.y, 6, s.h / 2 + 1.5, 0, tin, { r: 1.5, gy: -.12 });
  }
  function part(P, s, p, spec) {
    const c = Math.cos(p.a), q = Math.sin(p.a);
    const at = (u, v) => [p.x + u * c - v * q, p.y + u * q + v * c];
    const box = (u, v, w, h, col, o) => { const t = at(u, v); P.shape(t[0], t[1], w / 2, h / 2, p.a, col, o); };
    const ic = mul(p.alt ? [.16, .155, .15] : [.115, .12, .13], p.tone, p.tint), tin = mul([.75, .76, .77], spec.solder * p.wet), ink = mul([.8, .8, .76], p.ink);
    const shadow = (w, h, d) => P.shape(p.x + d, p.y + d * 1.2, w / 2, h / 2, p.a, [.015, .04, .035], { alpha: .42, soft: 5, r: 2 });
    if (s.kind === 'qfp' || s.kind === 'soic') {
      for (const g of pins(s)) box(g[0], g[1], g[2], g[3], tin, { r: .8, gx: g[2] < g[3] ? .16 : 0, gy: g[2] < g[3] ? 0 : .16 });
      shadow(p.w, p.h, 1.6);
      box(0, 0, p.w, p.h, ic, { r: 2.5, gx: -.12, gy: -.16 });
      box(0, 0, p.w - 5, p.h - 5, mul(ic, 1.18), { r: 2, gx: -.08, gy: -.1 });
      box(-p.w / 2 + 9, (s.kind === 'qfp' ? -1 : 1) * (p.h / 2 - 9), 6.4, 6.4, mul(ic, .45), { disc: true });
      box(-p.w / 2 + 9.7, (s.kind === 'qfp' ? -1 : 1) * (p.h / 2 - 9) + .7, 3.6, 3.6, mul(ic, 1.9), { disc: true });
      const t = at(4 + p.print[0], -4 + p.print[1]), l = at(4 + p.print[0], 6 + p.print[1]), big = s.w > 60;
      P.text(s.ref === 'U1' ? (p.alt ? 'ABC-32' : 'MCU-32') : s.ref === 'U2' ? (p.alt ? 'TC-24' : 'PLC-24') : p.alt ? 'E5' : 'A7', t[0], t[1], big ? 1.9 : 1.7, p.a, ink, .85);
      P.text(String(p.lot).padStart(6, '0').slice(0, big ? 6 : 4), l[0], l[1], big ? 1.4 : 1.2, p.a, ink, .7);
      for (const b of p.bridges) {
        const g = gaps(s)[b.gap], mx = (g[0][0] + g[1][0]) / 2, my = (g[0][1] + g[1][1]) / 2, vert = Math.abs(g[0][0] - g[1][0]) > Math.abs(g[0][1] - g[1][1]);
        const out = b.along * (vert ? Math.sign(my) : Math.sign(mx));
        box(mx + (vert ? 0 : out), my + (vert ? out : 0), vert ? 7.5 : b.len, vert ? b.len : 7.5, mul(tin, b.gain), { r: 1.6, dome: .12 });
      }
      return;
    }
    if (s.kind === 'ele') {
      shadow(p.w, p.h, 2.4);
      box(0, 0, p.w, p.h, mul([.12, .125, .14], p.tone), { r: 6 });
      box(0, 0, p.w - 4, p.w - 4, mul([.73, .74, .76], .94 + (p.tone - 1) * .5), { disc: true, gx: -.12, gy: -.16 });
      box(0, 0, p.w - 4, p.w - 4, mul([.13, .13, .16], p.tone), { disc: true, clip: p.w * .25 });
      const t = at(-3 + p.print[0], -4 + p.print[1]), l = at(-3 + p.print[0], 5 + p.print[1]);
      P.text(p.alt ? '470' : '47', t[0], t[1], 1.7, p.a, [.1, .1, .12], .85); P.text('25V', l[0], l[1], 1.3, p.a, [.1, .1, .12], .8);
      return;
    }
    if (s.kind === 'xtal') { shadow(p.w, p.h, 2); box(0, 0, p.w, p.h, mul([.7, .71, .72], p.tone), { r: 11, gy: -.2, gx: -.05 }); box(0, 0, p.w - 8, p.h - 8, mul([.8, .81, .82], p.tone), { r: 8, gy: .1 }); const t = at(p.print[0], p.print[1]); P.text(p.alt ? '16M' : '16-000', t[0], t[1], 1.5, p.a, [.25, .25, .27], .8 * p.ink); return; }
    shadow(p.w, p.h, 1.3);
    const cap = p.w * (s.kind === 'cer' ? .24 : .19);
    for (const k of [-1, 1]) box(k * (p.w - cap) / 2, 0, cap, p.h, tin, { r: 1.2, gy: -.2 });
    if (s.kind === 'res') { box(0, 0, p.w - 2 * cap + 1, p.h, mul([.09, .09, .1], p.tone), { r: .8, gy: -.15 }); const t = at(p.print[0] * .5, p.print[1] * .5); if (!p.alt) P.text('103', t[0], t[1], 1.35, p.a, ink, .85); }
    if (s.kind === 'cer') box(0, 0, p.w - 2 * cap + 1, p.h, mul(p.alt ? [.5, .42, .34] : [.62, .47, .32], p.tone, p.tint), { r: .8, gy: -.16 });
    if (s.kind === 'dio') { box(0, 0, p.w - 2 * cap + 1, p.h, mul([.14, .14, .15], p.tone), { r: 1.2, gy: -.2 }); box(p.w / 2 - cap - 3.6 + p.print[0] * .3, 0, 4, p.h - 1, mul([.74, .74, .72], p.ink * 1.1), {}); }
    if (s.kind === 'led') { box(0, 0, p.w - 2 * cap + 1, p.h, mul([.86, .85, .78], .95 + (p.tone - 1) * .5), { r: 1.2 }); box(0, 0, 11, 11, mul([.9, .74, .28], p.tone), { disc: true, dome: .2 }); box(p.w / 2 - cap - 2, 0, 2.6, p.h - 3, mul([.12, .42, .2], p.tone), {}); }
  }

  // Board surface before the camera. Float RGB, 480 x 360, board origin at (30, 30).
  function albedo(spec, hideParts) {
    const img = new Float32Array(W * H * 3), P0 = painter(img, W, H);
    for (let i = 0; i < img.length; i += 3) { img[i] = .075; img[i + 1] = .085; img[i + 2] = .095; }
    const P = { shape: (x, y, a, b, c, d, e) => P0.shape(x + OX, y + OY, a, b, c, d, e), text: (t, x, y, a, b, c, d) => P0.text(t, x + OX, y + OY, a, b, c, d) };
    const green = mul([.035, .25, .17], spec.tone, spec.hue), copper = mul([.06, .335, .225], spec.tone, spec.hue);
    P.shape(210 + 2, 150 + 3, 213, 153, 0, [.02, .02, .025], { r: 8, soft: 8, alpha: .8 });
    P.shape(210, 150, 210, 150, 0, green, { r: 7, gx: .03, gy: .03 });
    const line = (x0, y0, x1, y1) => { const dx = x1 - x0, dy = y1 - y0, L = Math.sqrt(dx * dx + dy * dy); P.shape((x0 + x1) / 2, (y0 + y1) / 2, L / 2, 1.1, Math.atan2(dy, dx), copper, {}); };
    for (let i = 0; i < 6; i++) { line(204, 121 + i * 9.6, 232, 121 + i * 9.6); line(232, 121 + i * 9.6, 248, 105 + i * 9.6); line(121 + i * 9.6, 96, 121 + i * 9.6, 72 + i * 2); line(121 + i * 9.6, 204, 121 + i * 9.6, 226); line(96, 121 + i * 9.6, 80, 121 + i * 9.6); }
    for (let i = 0; i < 5; i++) { line(262 + i * 14, 166, 262 + i * 14, 184 + i * 3); line(262 + i * 14, 184 + i * 3, 330, 250 + i * 6); line(196 + i * 5, 268 + i * 4, 330, 268 + i * 4); }
    for (const q of [[232, 160], [248, 178], [96, 90], [90, 214], [204, 262], [322, 190], [338, 100], [118, 270], [340, 268], [214, 92]]) { P.shape(q[0], q[1], 3, 3, 0, mul([.62, .5, .27], spec.tone), { disc: true }); P.shape(q[0], q[1], 1.3, 1.3, 0, [.03, .05, .05], { disc: true }); }
    const silk = [spec.silkTone, spec.silkTone, spec.silkTone * .97], sx = spec.silk[0], sy = spec.silk[1];
    for (const f of FIDUCIALS) { P.shape(f[0], f[1], 11, 11, 0, mul([.025, .13, .09], spec.tone), { disc: true }); P.shape(f[0], f[1], 5.6, 5.6, 0, mul([.86, .72, .42], .96 + .04 * spec.solder), { disc: true }); }
    for (const s of SITES) {
      const w = s.w / 2 + (s.kind === 'qfp' ? 15 : 5), h = s.h / 2 + (s.kind === 'qfp' ? 15 : s.kind === 'soic' ? 15 : 4);
      for (const k of [-1, 1]) { P.shape(s.x + sx, s.y + sy + k * h, w, .55, 0, silk, { alpha: .75 }); P.shape(s.x + sx + k * w, s.y + sy, .55, h, 0, silk, { alpha: .75 }); }
      P.text(s.ref, s.x + sx, s.y + sy + h + 6, 1.35, 0, silk, .85);
    }
    P.text('PCB TRACE 1-9', 290 + sx, 288 + sy, 1.5, 0, silk, .8);
    SITES.forEach((s, i) => pads(P, s, spec, spec.parts[i].wet));
    if (!hideParts) SITES.forEach((s, i) => { if (spec.parts[i].state !== 'missing') part(P, s, spec.parts[i], spec); });
    // Data Matrix label. Module grids come from ZXing-C++ and hold only the serial.
    P.shape(LABEL[0], LABEL[1], 38, 38, 0, [.93, .93, .91], { r: 2 });
    CODES[spec.serial].forEach((row, j) => { for (let i = 0; i < 14; i++) if (row >> (13 - i) & 1) P.shape(LABEL[0] + (i - 6.5) * 4, LABEL[1] + (j - 6.5) * 4, 2, 2, 0, [.06, .06, .07], {}); });
    if (spec.mask) P.shape(LABEL[0] + 2, LABEL[1] - 1, 17, 38, .12, [.9, .89, .82], { r: 1, gx: .03 });
    for (const q of spec.specks) P.shape(q[0], q[1], q[2], q[2], 0, [.75, .74, .68], { disc: true, alpha: q[3] });
    return img;
  }

  const FLAT = { dx: 0, dy: 0, rot: 0, scale: 1, exposure: 1, white: [1, 1, 1], grad: [0, 0], vignette: 0, glare: [], blur: 0, noise: 0, noiseSeed: 0 };
  function camera(seed, mode) {
    if (mode === 'flat') return FLAT;
    const r = rng(mix(seed, 3)), hard = mode === 'hard', u = r.range;
    const c = { dx: u(-5, 5), dy: u(-5, 5), rot: u(-.018, .018), scale: u(.99, 1.01), white: [u(.97, 1.03), 1, u(.97, 1.03)], vignette: u(0, .12), noiseSeed: mix(seed, 4) };
    c.exposure = !hard ? u(.7, 1.25) : r() < .6 ? u(.38, .6) : u(1.3, 1.6);
    const g = hard ? u(.4, .65) : u(0, .35), a = u(0, 6.283185307179586); c.grad = [g * Math.cos(a), g * Math.sin(a)];
    c.glare = []; const n = hard ? 1 + Math.floor(r() * 3) : r() < .45 ? 1 : 0;
    for (let i = 0; i < n; i++) c.glare.push([u(40, 440), u(40, 320), hard ? u(18, 55) : u(14, 45), hard ? u(.4, .9) : u(.08, .55)]);
    c.blur = hard ? u(1.3, 1.9) : u(.3, 1.25); c.noise = hard ? u(.024, .045) : u(.005, .022);
    return c;
  }
  let gauss = null;
  function shoot(img, c) {
    const n = W * H, t = new Float32Array(n * 3), out = new Uint8Array(n * 3), k = 1 / c.scale, ca = Math.cos(c.rot) * k, sa = Math.sin(c.rot) * k;
    const lamps = c.glare.map(s => ({ a: s[3], x: Float64Array.from({ length: W }, (_, x) => Math.exp(-((x - s[0]) ** 2) / (2 * s[2] * s[2]))), y: Float64Array.from({ length: H }, (_, y) => Math.exp(-((y - s[1]) ** 2) / (2 * s[2] * s[2]))) }));
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const dx = x - 239.5 - c.dx, dy = y - 179.5 - c.dy;
      const u = Math.min(W - 1.001, Math.max(0, dx * ca + dy * sa + 239.5)), v = Math.min(H - 1.001, Math.max(0, dy * ca - dx * sa + 179.5));
      const x0 = Math.floor(u), y0 = Math.floor(v), fx = u - x0, fy = v - y0, p = 3 * (y0 * W + x0), q = p + 3 * W, o = 3 * (y * W + x);
      const nx = (x - 239.5) / 240, ny = (y - 179.5) / 180;
      const e = c.exposure * Math.max(.05, 1 + c.grad[0] * nx + c.grad[1] * ny - c.vignette * (nx * nx + ny * ny));
      let g = 0; for (let i = 0; i < lamps.length; i++) g += lamps[i].a * lamps[i].x[x] * lamps[i].y[y];
      for (let j = 0; j < 3; j++) t[o + j] = ((img[p + j] * (1 - fx) + img[p + 3 + j] * fx) * (1 - fy) + (img[q + j] * (1 - fx) + img[q + 3 + j] * fx) * fy) * e * c.white[j] + g;
    }
    let a = t;
    if (c.blur > .05) {
      const R = Math.ceil(c.blur * 3), w = []; let sum = 0;
      for (let i = -R; i <= R; i++) { const z = Math.exp(-i * i / (2 * c.blur * c.blur)); w.push(z); sum += z; }
      for (let i = 0; i < w.length; i++) w[i] /= sum;
      const K = Float32Array.from(w), L = K.length, b = new Float32Array(n * 3), d = new Float32Array(n * 3), row = new Float32Array(3 * (W + 2 * R));
      for (let y = 0; y < H; y++) {
        const o = 3 * y * W;
        for (let i = 0; i < R; i++) for (let j = 0; j < 3; j++) { row[3 * i + j] = t[o + j]; row[3 * (W + R + i) + j] = t[o + 3 * (W - 1) + j]; }
        row.set(t.subarray(o, o + 3 * W), 3 * R);
        for (let i = 0; i < 3 * W; i++) { let q = 0; for (let k = 0, m = i; k < L; k++, m += 3) q += K[k] * row[m]; b[o + i] = q; }
      }
      for (let y = 0; y < H; y++) { const o = 3 * y * W; for (let k = 0; k < L; k++) { const z = K[k], m = 3 * W * Math.min(H - 1, Math.max(0, y + k - R)); for (let i = 0; i < 3 * W; i++) d[o + i] += z * b[m + i]; } }
      a = d;
    }
    if (!gauss) { const r = rng(20261231); gauss = new Float32Array(8192); for (let i = 0; i < 8192; i++) gauss[i] = r.normal(1, 4); }
    let z = c.noiseSeed >>> 0 || 1; const amp = c.noise * 255;
    for (let i = 0; i < a.length; i++) { z ^= z << 13; z ^= z >>> 17; z ^= z << 5; const q = a[i] * 255 + amp * gauss[z >>> 19] + .5; out[i] = q < 0 ? 0 : q > 255 ? 255 : q | 0; }
    return out;
  }
  function frame(seed, opt) { opt = opt || {}; return shoot(albedo(make(seed, opt)), camera(opt.cameraSeed === undefined ? seed : opt.cameraSeed, opt.light)); }
  return { W, H, BW, BH, OX, OY, SITES, TYPES, POLAR, PINNED, FIDUCIALS, LABEL, CODES, rng, mix, pins, gaps, make, apply, allowed, defect, albedo, camera, shoot, frame };
})();
