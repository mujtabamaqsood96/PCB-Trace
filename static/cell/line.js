/* Conveyor, sorter and I/O exchange for the demo. No DOM, no drawing, no verdicts of its own.
   Distances are metres and match the OIP scene closely enough for the PLC timers to be exercised.
   The controller (plc.js) makes every routing decision. */
var Line = (function () {
  'use strict';
  const DT = Plc.SCAN / 1000, GATE = 3.86, BIN = 1.5, SPACING = 1.2;
  const EVENTS = { 2: 'Batch started', 7: 'Batch complete', 11: 'Message discarded', 20: 'Alarm 20: ID or sequence', 21: 'Alarm 21: motion or exit', 22: 'Alarm 22: input stale', 24: 'Alarm 24: stop request', 25: 'Reset denied' };
  const REASONS = { 1: 'inspection passed', 2: 'inspection failed', 10: 'no result within 500 ms', 11: 'inspection uncertain', 12: 'label unreadable' };

  class Cell {
    /* tray: [{key, serial}] in physical order. ask(body, pocket) is called once per pocket;
       answer later with deliver(pocket, {observed, code}) or deliver(pocket, null) for no usable image. */
    constructor(tray, ask, note) {
      this.plc = new Plc.Controller(); this.ask = ask || (() => {}); this.note = note || (() => {});
      this.now = 0; this.frame = 0; this.job = 0; this.frozen = false; this.jam = false; this.keys = {}; this.load(tray);
    }
    load(tray) { this.tray = tray.slice(); this.next = 0; this.bodies = []; this.done = []; this.belt = this.sorter = 0; this.since = 9; this.captured = 0; this.reply = null; this.message = null; }
    press(name) { this.keys[name] = 3; if (name === 'Start') { const s = this.plc.State; if (s === 0 || s === 6) this.job = this.job % 65535 + 1; } }
    deliver(pocket, r) { if (pocket === this.captured) this.reply = { pocket, r }; }
    remove() { const b = this.bodies; this.bodies = []; this.done.push(...b.map(x => Object.assign(x, { route: 'removed' }))); return b; }
    get waiting() { return this.plc.State === 2 && this.captured === this.plc.Pocket && !this.reply; }
    sensors() {
      const hit = f => this.bodies.some(f);
      return { EntryEye: hit(b => Math.abs(b.z) < .01 && Math.abs(b.x - .72) <= .22), GateEye: hit(b => b.x >= GATE && Math.abs(b.z) < .2), PassEye: hit(b => Math.abs(b.z - .67) <= .155), ReviewEye: hit(b => Math.abs(b.z + .67) <= .155) };
    }
    scan() {
      const p = this.plc;
      this.now += Plc.SCAN;
      // Motion follows the previous PLC outputs.
      const ramp = (v, to, a) => v + Math.max(-a, Math.min(a, to - v));
      this.belt = ramp(this.belt, p.Convey ? .9 : 0, .9 * DT / .1);
      this.sorter = ramp(this.sorter, p.SortRun ? (p.ToReview ? -1.85 : 1.85) : 0, 1.85 * DT / .1);
      this.since += DT;
      if (p.Feed && this.next < this.tray.length && this.since >= SPACING) { this.bodies.push(Object.assign({ x: .35, z: 0, body: this.next + 1 }, this.tray[this.next++])); this.since = 0; }
      for (const b of this.bodies) { if (b.x < 3.95 && Math.abs(b.z) < .01) b.x = Math.min(3.95, b.x + this.belt * DT); if (b.x >= GATE - .02) b.z += this.sorter * DT; }
      for (const b of this.bodies.filter(b => Math.abs(b.z) >= BIN)) { b.route = b.z > 0 ? 'pass' : 'review'; this.done.push(b); }
      this.bodies = this.bodies.filter(b => Math.abs(b.z) < BIN);
      // The vision station owns the frame counter. When it freezes, frames and sensor updates stop together.
      if (!this.frozen) {
        this.frame = this.frame % 65535 + 1; this.eyes = this.sensors();
        this.packet = { MsgNo: 0, MsgJob: 0, MsgPocket: 0, MsgRead: 0, MsgResult: 0, MsgCode: 0, MsgSource: 0 };
        if (this.reply && this.reply.r && p.State === 2) { const r = this.reply.r; this.packet = { MsgNo: p.Pocket, MsgJob: this.job, MsgPocket: p.Pocket, MsgRead: r.observed, MsgResult: p.GateID, MsgCode: r.code, MsgSource: this.job }; }
      }
      const io = Object.assign({ RawReady: true, FrameID: this.frame, JobTag: this.job, CmdJam: this.jam }, this.eyes, this.packet);
      for (const k of ['Start', 'Ack', 'Confirm', 'Reset', 'Stop']) if (this.keys[k]) { io['Cmd' + k] = true; this.keys[k]--; }
      const before = p.State; p.scan(io, this.now);
      if (before !== 1 && p.State === 1 && p.Pocket === 0) { this.captured = 0; this.reply = null; }
      if (p.State === 2 && this.captured !== p.Pocket && !this.frozen) {
        const at = this.bodies.filter(b => b.x >= GATE - .3 && Math.abs(b.z) < .2);
        this.captured = p.Pocket; this.reply = null;
        if (at.length === 1) this.ask(at[0], p.Pocket); else this.reply = { pocket: p.Pocket, r: null };
      }
      if (p.Mark) this.log(p.Mark);
      return p;
    }
    log(mark) {
      const p = this.plc; let text = EVENTS[mark];
      if (mark === 2 && p.Pocket) return;               // Belt restarts between boards
      if (mark === 10) text = `Board at gate, expecting 0${p.GateID}`;
      if (mark === 12) text = `0${p.GateID} released to PASS`;
      if (mark === 13) text = `0${p.GateID} to REVIEW: ${REASONS[p.Reason] || p.Reason}`;
      if (mark === 14) text = `Exit beam confirmed ${p.ToReview ? 'REVIEW' : 'PASS'}`;
      if (mark === 20 && p.Observed && p.Observed !== p.GateID) text = `Alarm 20: label says 0${p.Observed}, expected 0${p.GateID}`;
      if (text) this.note({ t: this.now, mark, text });
    }
  }

  /* Run one batch to the end with known inspection results. rule 'label' sends what the camera read.
     rule 'order' assumes board k is 040+k and applies the verdict filed under that serial. */
  function replay(tray, results, rule) {
    const byKey = k => results[k], filed = {}; tray.forEach(b => { filed[b.serial] = byKey(b.key); });
    const cell = new Cell(tray, (body, pocket) => {
      const id = 40 + pocket, r = rule === 'label' ? byKey(body.key) : filed[id];
      cell.deliver(pocket, !r || r.code === null ? null : { observed: rule === 'label' ? r.observed : id, code: r.code });
    });
    for (let i = 0; i < 3; i++) cell.scan();
    cell.press('Start');
    for (let i = 0; i < 2000 && !(i > 5 && cell.plc.State > 4); i++) cell.scan();
    const out = {}; cell.done.forEach(b => { out[b.key] = b.route; }); tray.forEach(b => { if (!out[b.key]) out[b.key] = 'held'; });
    return { routes: out, state: cell.plc.State, alarm: cell.plc.Alarm, passed: cell.plc.Passed, reviewed: cell.plc.Reviewed, ms: cell.now };
  }
  return { Cell, replay, REASONS, GATE };
})();
