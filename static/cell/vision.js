/* Browser version of station/inspection/pipeline.py. Same steps, same weights as defects.onnx. */
var Vision = (function () {
  'use strict';
  const N = 48, REACH = 13, TYPES = ['ok', 'missing', 'shifted', 'reversed', 'bridge'], disc = [], ring = [];
  for (let y = -10; y <= 10; y++) for (let x = -10; x <= 10; x++) { const r = Math.hypot(x, y); if (r <= 4.5) disc.push([y, x]); if (r >= 8.5 && r <= 10) ring.push([y, x]); }

  function register(f, W, H, fid) {
    const pts = [], S = 2 * REACH + 1;
    const gray = (x, y) => { const i = 3 * (y * W + x); return (.3 * f[i] + .59 * f[i + 1] + .11 * f[i + 2]) / 255; };
    for (const q of fid) {
      const cx = q[0] + 30, cy = q[1] + 30, score = new Float64Array(S * S), mean = new Float64Array(S * S); let best = 0;
      for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
        const x = cx + i - REACH, y = cy + j - REACH; let a = 0, b = 0;
        for (const p of disc) a += gray(x + p[1], y + p[0]); for (const p of ring) b += gray(x + p[1], y + p[0]);
        a /= disc.length; const k = j * S + i; mean[k] = a; score[k] = a - b / ring.length; if (score[k] > score[best]) best = k;
      }
      const i = best % S, j = (best - i) / S, peak = score[best];
      if (!(i > 0 && i < S - 1 && j > 0 && j < S - 1) || peak < .06 || peak < .25 * mean[best]) return null;
      const vertex = (a, b, c) => a - 2 * b + c < 0 ? .5 * (a - c) / (a - 2 * b + c) : 0;
      pts.push([cx + i - REACH + vertex(score[best - 1], peak, score[best + 1]), cy + j - REACH + vertex(score[best - S], peak, score[best + S])]);
    }
    const [a, b, c] = fid, det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]), m = [];
    for (let k = 0; k < 2; k++) {
      const p = pts[1][k] - pts[0][k], q = pts[2][k] - pts[0][k];
      const u = (p * (c[1] - a[1]) - q * (b[1] - a[1])) / det, v = (q * (b[0] - a[0]) - p * (c[0] - a[0])) / det;
      m.push([u, v, pts[0][k] - u * a[0] - v * a[1]]);
    }
    const scale = Math.sqrt(Math.abs(m[0][0] * m[1][1] - m[0][1] * m[1][0]));
    return Math.abs(scale - 1) > .03 || Math.abs(m[1][0]) > .045 || Math.abs(m[0][1]) > .045 ? null : m;
  }
  const extent = s => (s.kind === 'qfp' ? 97 : s.kind === 'soic' ? Math.max(s.w, 62) : Math.max(s.w, s.h)) + 10;

  // One normalised crop as three 48 x 48 planes.
  function crop(f, W, H, m, s) {
    const side = extent(s), M = 2 * N, out = new Float64Array(3 * N * N);
    for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) {
      const bx = s.x + ((i + .5) / M - .5) * side, by = s.y + ((j + .5) / M - .5) * side;
      const u = Math.min(W - 1.001, Math.max(0, m[0][0] * bx + m[0][1] * by + m[0][2])), v = Math.min(H - 1.001, Math.max(0, m[1][0] * bx + m[1][1] * by + m[1][2]));
      const x = Math.floor(u), y = Math.floor(v), fx = u - x, fy = v - y, p = 3 * (y * W + x), q = p + 3 * W, o = (j >> 1) * N + (i >> 1);
      for (let k = 0; k < 3; k++) out[k * N * N + o] += ((f[p + k] * (1 - fx) + f[p + 3 + k] * fx) * (1 - fy) + (f[q + k] * (1 - fx) + f[q + 3 + k] * fx) * fy) / 1020;
    }
    let sum = 0, sq = 0; for (const v of out) sum += v; const mean = sum / out.length; for (const v of out) sq += (v - mean) * (v - mean);
    const d = Math.sqrt(sq / out.length) + .02; for (let i = 0; i < out.length; i++) out[i] = (out[i] - mean) / d;
    return out;
  }

  function conv(x, c, size, L, w) {
    const { out, k, stride } = L, pad = k >> 1, n = Math.floor((size + 2 * pad - k) / stride) + 1, y = new Float32Array(out * n * n);
    for (let o = 0; o < out; o++) {
      const bias = w[L.bias + o], base = o * n * n; for (let i = 0; i < n * n; i++) y[base + i] = bias;
      for (let ch = 0; ch < c; ch++) for (let a = 0; a < k; a++) for (let b = 0; b < k; b++) {
        const z = w[L.weight + ((o * c + ch) * k + a) * k + b];
        const r0 = Math.max(0, Math.ceil((pad - a) / stride)), r1 = Math.min(n - 1, Math.floor((size - 1 + pad - a) / stride)), c0 = Math.max(0, Math.ceil((pad - b) / stride)), c1 = Math.min(n - 1, Math.floor((size - 1 + pad - b) / stride));
        for (let r = r0; r <= r1; r++) { let s = ch * size * size + (r * stride + a - pad) * size + c0 * stride + b - pad, t = base + r * n + c0; for (let q = c0; q <= c1; q++, s += stride, t++) y[t] += z * x[s]; }
      }
    }
    return [y, out, n];
  }
  function forward(net, x) {
    let c = 6, n = N; const w = net.weights;
    for (const L of net.layers) {
      if (L.op === 'conv') [x, c, n] = conv(x, c, n, L, w);
      else if (L.op === 'relu') { for (let i = 0; i < x.length; i++) if (x[i] < 0) x[i] = 0; }
      else if (L.op === 'pool') { const h = n >> 1, y = new Float32Array(c * h * h); for (let k = 0; k < c; k++) for (let j = 0; j < h; j++) for (let i = 0; i < h; i++) { const p = k * n * n + 2 * j * n + 2 * i; y[k * h * h + j * h + i] = Math.max(x[p], x[p + 1], x[p + n], x[p + n + 1]); } x = y; n = h; }
      else if (L.op === 'head') {
        const g = new Float32Array(2 * c); for (let k = 0; k < c; k++) { let hi = -Infinity, s = 0; for (let i = 0; i < n * n; i++) { const v = x[k * n * n + i]; if (v > hi) hi = v; s += v; } g[k] = hi; g[c + k] = s / (n * n); }
        const z = []; for (let o = 0; o < L.out; o++) { let s = w[L.bias + o]; for (let i = 0; i < 2 * c; i++) s += w[L.weight + o * 2 * c + i] * g[i]; z.push(s); }
        const top = Math.max(...z), e = z.map(v => Math.exp(v - top)), sum = e.reduce((a, b) => a + b); return e.map(v => v / sum);
      }
    }
  }
  function load(model) {                     // {layers, weights(base64 float32), layout, thresholds}
    const raw = atob(model.weights), bytes = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return Object.assign({}, model, { weights: new Float32Array(bytes.buffer) });
  }
  function reference(net, golden, W, H) { const m = register(golden, W, H, net.layout.fiducials); net.golden = net.layout.sites.map(s => crop(golden, W, H, m, s)); return net; }
  function site(net, f, W, H, m, k) { const x = new Float32Array(6 * N * N); x.set(crop(f, W, H, m, net.layout.sites[k])); x.set(net.golden[k], 3 * N * N); return forward(net, x); }
  function decide(p, t) {
    let k = 0; p.forEach((q, i) => { if (1 - q[0] > 1 - p[k][0]) k = i; });
    const score = 1 - p[k][0], rest = p[k].slice(1);
    return { code: score >= t.fail ? 2 : score < t.pass ? 1 : 3, score, site: k, kind: TYPES[1 + rest.indexOf(Math.max(...rest))], probabilities: p };
  }
  function inspect(net, f, W, H) {
    const m = register(f, W, H, net.layout.fiducials);
    if (!m) return { code: null, score: 1, site: -1, kind: '', probabilities: [], map: null };
    return Object.assign(decide(net.layout.sites.map((_, k) => site(net, f, W, H, m, k)), net.thresholds), { map: m });
  }
  return { N, TYPES, register, extent, crop, forward, load, reference, site, decide, inspect };
})();
