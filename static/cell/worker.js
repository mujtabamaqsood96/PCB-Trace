/* Draws a board, reads its label and inspects it. Runs in a Web Worker, or on the page if workers are blocked. */
var Inspection = (function () {
  'use strict';
  const { W, H } = Board; let net, reader = false, last = null;
  const bytes = s => { const raw = atob(s), out = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i); return out; };
  async function init(d) {
    net = Vision.reference(Vision.load(d.model), Board.frame(0, { light: 'flat', nominal: true }), W, H);
    await ZXingWASM.prepareZXingModule({ overrides: { wasmBinary: bytes(d.wasm).buffer }, fireImmediately: true });
    reader = true; return { ready: true };
  }
  async function label(f) {
    const px = new Uint8ClampedArray(W * H * 4);
    for (let i = 0, j = 0; j < px.length; i += 3, j += 4) { px[j] = px[j + 1] = px[j + 2] = Math.round(.299 * f[i] + .587 * f[i + 1] + .114 * f[i + 2]); px[j + 3] = 255; }
    const found = await ZXingWASM.readBarcodes(new ImageData(px, W, H), { formats: ['DataMatrix'] }), m = found.length === 1 && /^PCB-(04[1-4])$/.exec(found[0].text);
    return m ? +m[1] : 0;
  }
  const rgba = (f, x0, y0, w, h, k) => { const o = new Uint8ClampedArray(w * h * 4); for (let y = 0, j = 0; y < h; y++) for (let x = 0, i = 3 * ((y + y0) * W + x0); x < w; x++, i += 3, j += 4) { o[j] = f[i] * k; o[j + 1] = f[i + 1] * k; o[j + 2] = f[i + 2] * k; o[j + 3] = 255; } return o; };
  /* recipe: {seed, serial, defects, mask, light, lamp}. lamp scales the exposure: 1 is the normal lamp. */
  async function run(recipe) {
    const key = JSON.stringify([recipe.seed, recipe.serial, recipe.defects, recipe.mask]), fresh = !last || last.key !== key;
    if (fresh) last = { key, img: Board.albedo(Board.make(recipe.seed, recipe)) };
    const cam = Object.assign({}, Board.camera(recipe.seed, recipe.light || 'normal'));
    if (recipe.lamp !== undefined) cam.exposure *= recipe.lamp;
    const frame = Board.shoot(last.img, cam), t = performance.now(), r = Vision.inspect(net, frame, W, H), ms = performance.now() - t;
    r.label = await label(frame); r.ms = ms;
    if (recipe.check) { let h = 2166136261; for (let i = 0; i < frame.length; i++) h = Math.imul(h ^ frame[i], 16777619); r.hash = h >>> 0; return r; }
    r.frame = rgba(frame, 0, 0, W, H, 1); r.top = rgba(last.img, Board.OX, Board.OY, Board.BW, Board.BH, 255);
    return r;
  }
  return { init, run };
})();
if (typeof document === 'undefined' && typeof onmessage !== 'undefined') onmessage = async e => {
  try { const r = await Inspection[e.data.call](e.data.arg); postMessage({ id: e.data.id, r }, r.frame ? [r.frame.buffer, r.top.buffer] : []); }
  catch (x) { postMessage({ id: e.data.id, error: String(x && x.stack || x) }); }
};
