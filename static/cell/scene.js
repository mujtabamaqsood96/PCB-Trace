/* The 3D line. Draws what line.js and plc.js report. It holds no logic of its own. */
var Scene3D = function (canvas, onPick, still) {
  'use strict';
  const T = THREE, small = innerWidth < 700, Y = .82, S = .4 / 420, INK = 0x1b3fc4;
  // Without a GPU the browser draws 3D on the CPU, which the model also needs. Draw a lighter scene there.
  const soft = (() => { const g = document.createElement('canvas').getContext('webgl2'), e = g && g.getExtension('WEBGL_debug_renderer_info'), name = e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : ''; if (g) { const l = g.getExtension('WEBGL_lose_context'); if (l) l.loseContext(); } return /swiftshader|llvmpipe|softpipe|basic render|software/i.test(name); })();
  const renderer = new T.WebGLRenderer({ canvas, antialias: !soft, powerPreference: 'high-performance' });
  renderer.setPixelRatio(soft ? 1 : Math.min(devicePixelRatio || 1, small ? 1.75 : 2)); renderer.shadowMap.enabled = !soft; renderer.shadowMap.type = T.PCFShadowMap;
  renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = .92;
  const scene = new T.Scene(), BG = 0xffcb05; scene.background = new T.Color(BG);   // The same yellow as the page, so the floor has no edge.
  const pm = new T.PMREMGenerator(renderer); scene.environment = pm.fromScene(new T.RoomEnvironment(), .04).texture; scene.environmentIntensity = .42;
  const cam = new T.PerspectiveCamera(33, 1.6, .1, 40), orbit = new T.OrbitControls(cam, canvas);
  Object.assign(orbit, { enableDamping: true, enablePan: false, enableZoom: false, minPolarAngle: .35, maxPolarAngle: 1.42 });
  if (small) canvas.style.touchAction = 'pan-y';
  const mat = (color, roughness, metalness) => new T.MeshStandardMaterial({ color, roughness: roughness === undefined ? .6 : roughness, metalness: metalness || 0 });
  const steel = mat(0xc3cbc9, .32, .85), frame = mat(INK, .5, .2), dark = mat(0x1a2224, .75), white = mat(0xf4f5f1, .5), rubber = mat(0x2b3537, .9);
  const add = (geo, m, x, y, z, parent) => { const o = new T.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; (parent || scene).add(o); return o; };
  const box = (w, h, d, m, x, y, z, parent) => add(Math.min(w, h, d) > .02 ? new T.RoundedBoxGeometry(w, h, d, 2, Math.min(w, h, d) * .18) : new T.BoxGeometry(w, h, d), m, x, y, z, parent);
  const drawn = (w, h, paint) => { const c = document.createElement('canvas'); c.width = w; c.height = h; paint(c.getContext('2d')); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; };

  scene.add(new T.HemisphereLight(0xffffff, 0x9fb0a8, .45));
  const sun = new T.DirectionalLight(0xfff6e8, 2.3); sun.position.set(-1.5, 6.5, 3.5); sun.target.position.set(1.8, 0, 0); scene.add(sun, sun.target);
  sun.castShadow = true; sun.shadow.mapSize.set(small ? 1024 : 2048, small ? 1024 : 2048); Object.assign(sun.shadow.camera, { left: -5, right: 5, top: 4.5, bottom: -4.5, far: 14 }); sun.shadow.bias = -.0004; sun.shadow.normalBias = .02;
  // The floor keeps the page colour exactly and only darkens where the sun is blocked.
  const ground = mat(0xffffff, 1), full = 2.3 * .9 * sun.position.y / sun.position.distanceTo(sun.target.position) / Math.PI; ground.toneMapped = false;
  ground.onBeforeCompile = s => { s.uniforms.page = { value: new T.Color(BG) }; s.fragmentShader = 'uniform vec3 page;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `outgoingLight = page * mix(.66, 1., clamp(reflectedLight.directDiffuse.g / ${full.toFixed(4)}, 0., 1.));\n#include <opaque_fragment>`); };
  const floor = new T.Mesh(new T.PlaneGeometry(50, 50), soft ? new T.MeshBasicMaterial({ color: BG, toneMapped: false }) : ground); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const paint = (text, colour, x, z) => { const m = new T.Mesh(new T.PlaneGeometry(1.5, .42), new T.MeshBasicMaterial({ transparent: true, toneMapped: false, map: drawn(720, 200, g => { g.fillStyle = colour; g.font = '700 170px Bahnschrift,"DIN Alternate",Inter,Arial'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, 360, 108); }) })); m.rotation.x = -Math.PI / 2; m.position.set(x, .006, z); scene.add(m); };

  // Main belt from the loading end to the gate.
  const X0 = -4.95, X1 = 3.68, L = X1 - X0, MID = (X0 + X1) / 2;
  const belt = drawn(256, 64, g => { g.fillStyle = '#2f3b3d'; g.fillRect(0, 0, 256, 64); g.fillStyle = '#364446'; for (let i = 0; i < 8; i++) g.fillRect(i * 32, 0, 14, 64); g.fillStyle = '#6f8583'; g.fillRect(120, 0, 5, 64); });
  belt.wrapS = belt.wrapT = T.RepeatWrapping; belt.repeat.set(L / .5, 1);
  const beltTop = new T.Mesh(new T.PlaneGeometry(L, .4), new T.MeshStandardMaterial({ map: belt, roughness: .85 })); beltTop.rotation.x = -Math.PI / 2; beltTop.position.set(MID, Y + .001, 0); beltTop.receiveShadow = true; scene.add(beltTop);
  box(L, .1, .4, rubber, MID, Y - .051, 0);
  for (const z of [-.235, .235]) { box(L, .13, .05, frame, MID, Y - .04, z); box(L, .018, .03, steel, MID, Y + .035, z); }
  for (const x of [-4.5, -3.1, -1.7, -.3, 1.1, 2.5]) { for (const z of [-.22, .22]) box(.06, Y - .1, .06, steel, x, (Y - .1) / 2, z); box(.05, .05, .44, steel, x, .22, 0); }
  // Cross sorter with driven rollers and two exit lanes.
  const GX = 3.95, rollers = [], rg = new T.CylinderGeometry(.021, .021, .44, 14); rg.rotateZ(Math.PI / 2);
  for (let i = 0; i < 74; i++) { const z = -2.42 + i * .0663, r = add(rg, steel, GX, Y - .02, z); r.castShadow = false; rollers.push(r); }
  for (const x of [GX - .25, GX + .25]) for (const s of [-1, 1]) { box(.05, .13, 2.18, frame, x, Y - .04, s * 1.34); for (const z of [.55, 2.2]) box(.06, Y - .1, .06, steel, x, (Y - .1) / 2, s * z); }
  box(.05, .13, .5, frame, GX + .25, Y - .04, 0); box(.03, .1, .44, mat(0xc8201a, .6), GX + .232, Y + .07, 0);
  for (const s of [-1, 1]) box(.5, .12, .05, mat(s > 0 ? 0x17181c : 0xc8201a, .55), GX, Y + .03, s * 2.46);
  paint('PASS', '#17181c', GX - 1.2, 1.7); paint('REVIEW', '#c8201a', GX + 1.95, -1.25);
  // Camera gantry over the gate.
  for (const z of [-.36, .36]) box(.07, 1.72, .07, frame, GX - .34, .86, z);
  box(.07, .07, .79, frame, GX - .34, 1.7, 0); box(.4, .06, .08, frame, GX - .17, 1.7, 0);
  box(.13, .24, .13, dark, GX, 1.62, 0); add(new T.CylinderGeometry(.05, .058, .12, 24), steel, GX, 1.45, 0); add(new T.CylinderGeometry(.04, .04, .02, 24), mat(0x0a1418, .08, .4), GX, 1.385, 0);
  const glow = new T.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff4dd, emissiveIntensity: 2.4 });
  const ring = add(new T.TorusGeometry(.17, .024, 12, 48), glow, GX, 1.4, 0); ring.rotation.x = Math.PI / 2; ring.castShadow = false;
  const housing = add(new T.TorusGeometry(.17, .034, 10, 48), white, GX, 1.422, 0); housing.rotation.x = Math.PI / 2;
  const lamp = new T.SpotLight(0xfff1d6, 9, 2.2, .5, .7, 1.4); lamp.position.set(GX, 1.42, 0); lamp.target.position.set(GX, Y, 0); scene.add(lamp, lamp.target);
  const beam = add(new T.CylinderGeometry(.17, .29, .54, 40, 1, true), new T.MeshBasicMaterial({ color: 0xfff3cf, transparent: true, opacity: .1, side: T.DoubleSide, depthWrite: false }), GX, 1.12, 0); beam.castShadow = beam.receiveShadow = false;
  // Cabinet and stack light. They stand clear of the page title.
  const CX = 2.95, CZ = -1.35;
  box(.55, 1.15, .34, white, CX, .58, CZ); box(.36, .26, .02, dark, CX, .85, CZ + .175);
  const pole = add(new T.CylinderGeometry(.018, .018, .35, 12), steel, CX, 1.32, CZ); pole.castShadow = true;
  const lights = [[0x18a070, 1.52], [0xf0a51c, 1.65], [0xc80a04, 1.78]].map(([c, y]) => { const m = new T.MeshStandardMaterial({ color: new T.Color(c).multiplyScalar(.28), emissive: c, emissiveIntensity: 0, roughness: .35 }); add(new T.CylinderGeometry(.055, .055, .115, 24), m, CX, y, CZ); return m; });
  const halo = new T.PointLight(0xff3010, 0, 3); halo.position.set(CX, 2.05, CZ + .35); scene.add(halo);

  // Boards: the page passes the drawn board surface, so the 3D board shows the same parts as the camera image.
  const HIGH = { qfp: 9, soic: 9, res: 5, cer: 8, ele: 30, dio: 9, led: 9, xtal: 15 }, TINT = { res: 0x26282a, cer: 0x9a7550, dio: 0x26282a, led: 0xd9d4bd, xtal: 0xb6b9ba, ele: 0xb3b6b8 };
  const carrier = mat(0x56696b, .55, .3), edge = mat(0x0d4a37, .6), sides = new T.MeshStandardMaterial({ vertexColors: true, roughness: .55, side: T.DoubleSide });
  const boards = [0, 1, 2, 3].map(k => {
    const g = new T.Group(), c = document.createElement('canvas'); c.width = 420; c.height = 300;
    const map = new T.CanvasTexture(c); map.colorSpace = T.SRGBColorSpace; map.anisotropy = 8; const top = new T.MeshStandardMaterial({ map, roughness: .55, side: T.DoubleSide });
    box(.44, .022, .31, carrier, 0, .013, 0, g); box(.4, .012, .2857, edge, 0, .03, 0, g);
    const face = new T.Mesh(new T.PlaneGeometry(.4, .2857), top); face.rotation.x = -Math.PI / 2; face.position.y = .0365; face.receiveShadow = true; g.add(face);
    const caps = new T.Mesh(new T.BufferGeometry(), top), walls = new T.Mesh(new T.BufferGeometry(), sides); for (const m of [caps, walls]) { m.position.y = .0366; m.castShadow = m.receiveShadow = true; g.add(m); }
    const mark = new T.Mesh(new T.PlaneGeometry(.47, .34), new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0 })); mark.rotation.x = -Math.PI / 2; mark.position.y = .003; g.add(mark);
    g.userData = { k, c, map, caps, walls, mark }; g.position.set(-.2 - .5 * k, Y, 0); scene.add(g); return g;
  });
  function setBoard(k, pixels, spec) {
    const u = boards[k].userData; u.c.getContext('2d').putImageData(new ImageData(pixels, 420, 300), 0, 0); u.map.needsUpdate = true;
    const cp = [], cu = [], wp = [], wc = [], col = new T.Color();
    for (const p of spec.parts) {
      if (p.state === 'missing') continue;
      const h = HIGH[p.kind] * S, co = Math.cos(p.a), si = Math.sin(p.a), n = p.kind === 'ele' ? 22 : 4, pts = [];
      for (let i = 0; i < n; i++) { const a = 2 * Math.PI * i / n, x = n === 4 ? (i === 0 || i === 3 ? .5 : -.5) * p.w : Math.cos(a) * (p.w / 2 - 2), y = n === 4 ? (i < 2 ? .5 : -.5) * p.h : Math.sin(a) * (p.w / 2 - 2); pts.push([p.x + x * co - y * si, p.y + x * si + y * co]); }
      const v = (q, y, a) => a.push((q[0] - 210) * S, y, (q[1] - 150) * S), uv = q => cu.push(q[0] / 420, 1 - q[1] / 300);
      col.set(TINT[p.kind] || 0x1c1e21);
      for (let i = 0; i < n; i++) { const a = pts[i], b = pts[(i + 1) % n], o = [p.x, p.y]; for (const q of [o, b, a]) { v(q, h, cp); uv(q); } v(a, 0, wp); v(a, h, wp); v(b, h, wp); v(a, 0, wp); v(b, h, wp); v(b, 0, wp); for (let j = 0; j < 6; j++) wc.push(col.r, col.g, col.b); }
    }
    const fill = (m, pos, extra, name, size) => { m.geometry.dispose(); const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(pos), 3)); g.setAttribute(name, new T.BufferAttribute(new Float32Array(extra), size)); g.computeVertexNormals(); m.geometry = g; };
    fill(u.caps, cp, cu, 'uv', 2); fill(u.walls, wp, wc, 'color', 3);
  }

  let wide = 0, tall = 0, flash = 0, move = 0, spin = 0, blink = 0;
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h || (w === wide && h === tall)) return; wide = w; tall = h;
    renderer.setSize(w, h, false); cam.aspect = w / h; const near = Math.max(1, 1.62 / cam.aspect);
    const up = small ? .62 : .78; orbit.target.set(2.62, up, .35); cam.position.set(2.62 - 1.7 * near, up + 2.75 * near, .35 + 4.75 * near); 
    // On wide screens the view runs on to the left edge of the window. Keep the gate clear of the title there.
    const extra = Math.max(0, -parseFloat(getComputedStyle(canvas.parentNode).marginLeft) - 24) / 2; if (extra && w > 900) cam.setViewOffset(w, h, -extra, 0, w, h); else cam.clearViewOffset();
    cam.updateProjectionMatrix(); orbit.update();
  }
  const ray = new T.Raycaster(), down = [0, 0];
  const at = e => { const r = canvas.getBoundingClientRect(); ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), cam); const hit = ray.intersectObjects(boards, true)[0]; if (!hit) return null; let g = hit.object; while (g.userData.k === undefined) g = g.parent; const p = g.worldToLocal(hit.point.clone()); return { k: g.userData.k, x: p.x / S + 210, y: p.z / S + 150 }; };
  canvas.addEventListener('pointerdown', e => { down[0] = e.clientX; down[1] = e.clientY; });
  canvas.addEventListener('pointerup', e => { if (Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6) { const p = at(e); if (p) onPick(p); } });
  canvas.addEventListener('pointermove', e => { if (e.pointerType === 'mouse' && !e.buttons) canvas.style.cursor = at(e) ? 'pointer' : 'grab'; });

  /* s: {cell, order, selected, lamp, dt, moving} */
  function draw(s) {
    resize(); const { cell, dt } = s, plc = cell.plc;
    if (s.moving) { move += cell.belt * dt; spin += cell.sorter * dt; } belt.offset.x = -move / .5 % 1; for (const r of rollers) r.rotation.x = spin / .021;
    const place = new Map(), count = { pass: 0, review: 0, removed: 0 };
    for (const b of cell.bodies) place.set(s.order[b.slot], [b.x, Y, b.z]);
    for (const b of cell.done) { const n = count[b.route]++, k = s.order[b.slot]; if (b.route === 'removed') place.set(k, null); else { const d = b.route === 'pass' ? 1 : -1; place.set(k, [GX, Y + .075 * n, d * (2.2 - .11 * n)]); } }
    for (let i = cell.next; i < 4; i++) place.set(s.order[i], [-.2 - .5 * (i - cell.next), Y, 0]);
    const ease = still ? 1 : 1 - Math.exp(-dt * 16);
    for (const g of boards) {
      const k = g.userData.k, to = place.get(k); g.visible = !!to; if (!to) { g.position.set(-2.6, Y, 0); continue; }
      const far = Math.abs(to[0] - g.position.x) > .8 || (g.position.x > 3 && to[0] < 3); if (far) g.position.set(to[0] - .25, to[1], to[2]);
      g.position.x += (to[0] - g.position.x) * ease; g.position.y += (to[1] - g.position.y) * ease; g.position.z += (to[2] - g.position.z) * ease; g.userData.mark.material.opacity = k === s.selected ? .85 : 0;
    }
    flash = Math.max(0, flash - dt * 2.6); blink += dt;
    glow.emissiveIntensity = .12 + 2.4 * s.lamp + 5 * flash * s.lamp; lamp.intensity = 9 * s.lamp + 26 * flash * s.lamp; beam.material.opacity = .1 * s.lamp + .22 * flash * s.lamp;
    const st = plc.State, red = st === 5 && (plc.Acked || still || blink % 1 < .55), amber = st === 0 || (st === 3 && plc.ToReview), green = (st >= 1 && st <= 3) || st === 6;
    [green, amber, red].forEach((on, i) => { lights[i].emissiveIntensity = on ? 1.25 : .02; }); halo.intensity = red ? .5 : 0;
    orbit.update(); renderer.render(scene, cam); if (soft) { const gl = renderer.getContext(); sync = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); gl.flush(); }
  }
  // True while the last software frame is still being drawn.
  let sync = null;
  const busy = () => { if (!sync) return false; const gl = renderer.getContext(); if (gl.getSyncParameter(sync, gl.SYNC_STATUS) !== gl.SIGNALED) return true; gl.deleteSync(sync); sync = null; return false; };
  return { soft, busy, draw, setBoard, flash: () => { flash = 1; } };
};
