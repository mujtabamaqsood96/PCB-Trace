/* Tested JavaScript port of the decision logic in plc/hmi/Trace.st and plc/ReleasePermission.st.
   It is not the PLC. Statement order follows the Structured Text so the two can be read side by side.
   HMI strings, telemetry packing and the event ring are left out. Call scan() once per 20 ms task. */
var Plc = (function () {
  'use strict';
  const SCAN = 20;
  class TON {
    constructor(pt) { this.PT = pt; this.t0 = null; this.ET = 0; this.Q = false; }
    run(IN, now) { if (!IN) { this.t0 = null; this.ET = 0; this.Q = false; } else { if (this.t0 === null) this.t0 = now; this.ET = Math.min(this.PT, now - this.t0); this.Q = this.ET >= this.PT; } return this.Q; }
  }

  class ReleasePermission {                  // FB_ReleasePermission
    constructor() { this.Hold = this.Release = this.Review = this.Fault = this.Consumed = false; }
    run(i) {
      this.Hold = this.Release = this.Review = false;
      if (!i.Occupied) this.Consumed = false;
      if (i.ResetAccepted && !i.Occupied && !i.Enabled && i.ActuatorReady && i.LinkHealthy) this.Fault = false;
      if (i.Enabled) {
        if (!i.LinkHealthy || !i.ActuatorReady || !i.Occupied || i.ExpectedID <= 0 || i.RunID <= 0 || (i.ReadValid && i.ActualID !== i.ExpectedID)) this.Fault = true;
        if (!this.Fault && !this.Consumed) {
          const candidate = i.ResultValid && i.ResultID === i.ExpectedID && i.SourceRun === i.RunID;
          if (!i.ReadValid || i.Disputed) this.Review = true;
          else if (candidate) { this.Release = i.ResultCode === 1; this.Review = !this.Release; }
          else if (i.TimedOut) this.Review = true;
          else this.Hold = true;
          this.Consumed = this.Release || this.Review;
        }
      }
    }
  }

  const INPUTS = { GateEye: false, EntryEye: false, PassEye: false, ReviewEye: false, RawReady: false, CmdStart: false, CmdAck: false, CmdConfirm: false, CmdReset: false, CmdJam: false, CmdStop: false,
    FrameID: 0, MsgNo: 0, MsgJob: 0, MsgPocket: 0, MsgRead: 0, MsgResult: 0, MsgCode: 0, MsgSource: 0, JobTag: 0 };

  class Controller {
    constructor() {
      Object.assign(this, { State: 0, Alarm: 0, Entries: 0, Pocket: 0, GateID: 0, Reason: 0, WaitMs: 0, Decisions: 0, Passed: 0, Reviewed: 0, Epoch: 0, Denials: 0, Removed: 0,
        OldEntry: false, OldGate: false, LastStart: false, LastAck: false, LastConfirm: false, LastReset: false, WaitingForExit: false, SawExit: false, ToReview: false, Acked: false, Checked: false, ResetDenied: false,
        MatchCode: 0, SelectedID: 0, LastResult: 0, LastVerdict: 0, Observed: 0, HasRead: false, Conflict: false, CandidateID: 0, CandidateRun: 0, AckMsg: 0, LastMsg: 0, LastFrame: 0, Job: 0, Discards: 0, FaultAge: 0, StaleMs: 0,
        RepeatCount: 0, StrokeCount: 0, RepeatDone: false, WasSortRun: false, LastStrokeToken: 0, LastStrokeEpoch: 0, LastStep: 0, LastTotal: 0, Mark: 0,
        Convey: false, Feed: false, SortRun: false, ReadyBeam: false });
      this.FreshTimer = new TON(400); this.HoldLimit = new TON(500); this.RepeatTimer = new TON(60); this.StrokeLimit = new TON(750); this.ClearLimit = new TON(1400); this.Tail = new TON(550); this.Travel = new TON(7000);
      this.Permit = new ReleasePermission();
    }
    scan(io, now) {
      const i = Object.assign({}, INPUTS, io), eyes = i.GateEye || i.EntryEye || i.PassEye || i.ReviewEye;
      const Fresh = i.RawReady && i.FrameID !== 0 && (i.FrameID > this.LastFrame || (this.LastFrame > 65000 && i.FrameID < 500));
      if (Fresh) this.LastFrame = i.FrameID;
      this.FreshTimer.run(!Fresh, now);
      const ReadyBeam = this.ReadyBeam = i.RawReady && this.LastFrame !== 0 && !this.FreshTimer.Q;
      this.StaleMs = this.FreshTimer.ET;
      let NewPocket = false, Rejected = false; this.Mark = 0;

      const StartNow = i.CmdStart && !this.LastStart, AckNow = i.CmdAck && !this.LastAck, ConfirmNow = i.CmdConfirm && !this.LastConfirm, ResetNow = i.CmdReset && !this.LastReset;
      this.LastStart = i.CmdStart; this.LastAck = i.CmdAck; this.LastConfirm = i.CmdConfirm; this.LastReset = i.CmdReset;
      const EntryRise = i.EntryEye && !this.OldEntry, GateRise = i.GateEye && !this.OldGate;
      this.OldEntry = i.EntryEye; this.OldGate = i.GateEye;
      this.Convey = this.Feed = this.SortRun = this.ResetDenied = false;

      if (this.State >= 1 && this.State <= 3) {
        if (!ReadyBeam || i.JobTag !== this.Job) { this.Alarm = 22; this.FaultAge = this.StaleMs; }
        else if (i.CmdStop) this.Alarm = 24;
        else if ((i.PassEye && i.ReviewEye) || ((i.PassEye || i.ReviewEye) && this.State !== 3)) this.Alarm = 21;
        if (this.Alarm !== 0) this.State = 5;
      }
      if (this.State === 5) {
        const blocked = !ReadyBeam || eyes || i.CmdJam || i.CmdStop;
        if (AckNow) this.Acked = true;
        if (ConfirmNow && this.Acked && !blocked) { this.Checked = true; this.Removed = this.Entries - this.Passed - this.Reviewed; }
        if (blocked) this.Checked = false;
        if (ResetNow) {
          if (this.Acked && this.Checked) { this.Alarm = 0; this.State = 0; this.Acked = this.Checked = false; }
          else { this.ResetDenied = true; this.Denials++; }
        }
      } else if ((this.State === 0 || this.State === 6) && StartNow && ReadyBeam && Fresh && i.JobTag !== 0 && i.JobTag !== this.Job && !(i.CmdJam || i.CmdStop || eyes)) {
        this.State = 1; this.Epoch++; this.Job = i.JobTag;
        this.AckMsg = this.LastMsg = this.Discards = this.Observed = this.FaultAge = 0; this.HasRead = this.Conflict = false;
        this.Entries = this.Pocket = this.Passed = this.Reviewed = this.Decisions = this.RepeatCount = this.StrokeCount = 0;
        this.RepeatDone = false; this.LastStrokeToken = 0; this.LastStrokeEpoch = this.Epoch;
        this.WaitingForExit = this.SawExit = this.ToReview = false;
        this.SelectedID = this.GateID = this.Reason = this.WaitMs = this.LastResult = this.LastVerdict = this.MatchCode = 0;
      }

      if (this.State === 1) {
        if (EntryRise) { this.Entries++; if (this.Entries > 4 || this.Entries > this.Pocket + 2) { this.Alarm = 20; this.State = 5; } }
        if (GateRise && this.State === 1) {
          if (this.Entries <= this.Pocket) { this.Alarm = 20; this.State = 5; }
          else {
            this.Pocket++; this.RepeatDone = false; this.GateID = 40 + this.Pocket;
            this.Observed = 0; this.HasRead = this.Conflict = false; NewPocket = true; this.CandidateID = this.CandidateRun = 0;
            this.State = 2; this.Reason = 3; this.SelectedID = this.MatchCode = this.WaitMs = 0; this.ToReview = false;
          }
        }
      }

      this.HoldLimit.run(this.State === 2, now);
      if (Fresh && i.MsgNo !== 0 && i.MsgNo > this.LastMsg) {
        this.LastMsg = this.AckMsg = i.MsgNo;
        if (this.State === 2 && !NewPocket && i.MsgJob === this.Job && i.MsgPocket === this.Pocket && i.MsgSource === this.Job && i.MsgResult === this.GateID && i.MsgCode <= 3) {
          this.Observed = i.MsgRead; this.HasRead = true; this.CandidateID = i.MsgResult; this.CandidateRun = i.MsgSource;
          this.Conflict = i.MsgCode === 3; this.MatchCode = i.MsgCode; this.LastResult = this.CandidateID; this.LastVerdict = this.MatchCode;
        } else { this.Discards++; Rejected = true; }
      }
      this.Permit.run({ Enabled: this.State === 2 && (this.HasRead || this.HoldLimit.Q), Occupied: i.GateEye, ReadValid: this.HasRead && this.Observed > 0, ExpectedID: this.GateID, ActualID: this.Observed,
        ResultValid: this.MatchCode === 1 || this.MatchCode === 2, ResultID: this.CandidateID, ResultCode: this.MatchCode, RunID: this.Job, SourceRun: this.CandidateRun, TimedOut: this.HoldLimit.Q, Disputed: this.Conflict,
        ActuatorReady: !i.CmdJam, LinkHealthy: ReadyBeam, ResetAccepted: this.State === 0 && ResetNow });
      let RequestNow = false; const RequestToken = this.Pocket;
      if (this.State === 2) {
        this.WaitMs = this.HoldLimit.ET;
        if (this.Permit.Fault || !i.GateEye) { this.Alarm = i.CmdJam ? 21 : 20; this.State = 5; }
        else if (this.Permit.Release || this.Permit.Review) RequestNow = true;
      }
      this.RepeatTimer.run(this.State === 3 && i.GateEye && !this.RepeatDone, now);
      if (this.RepeatTimer.Q && this.SelectedID === this.GateID && this.GateID !== 0) { RequestNow = true; this.RepeatDone = true; }
      if (RequestNow && ReadyBeam && i.GateEye && this.Alarm === 0) {
        if (RequestToken === this.LastStrokeToken && this.Epoch === this.LastStrokeEpoch) this.RepeatCount++;
        else if (this.State === 2 && RequestToken > 0 && RequestToken === this.Decisions + 1) {
          this.LastStrokeToken = RequestToken; this.LastStrokeEpoch = this.Epoch;
          if (!this.HasRead || this.Observed === 0 || this.Conflict || this.MatchCode === 0) { this.ToReview = true; this.Reason = this.Conflict ? 11 : this.HasRead && this.Observed === 0 ? 12 : 10; }
          else { this.SelectedID = this.GateID; this.ToReview = this.Permit.Review; this.Reason = this.MatchCode; }
          this.Decisions++; this.State = 3; this.SawExit = false; this.WaitingForExit = true;
        }
      }
      if (this.State === 3) {
        if ((this.ToReview && i.PassEye) || (!this.ToReview && i.ReviewEye)) { this.Alarm = 21; this.State = 5; }
        else if (this.WaitingForExit && ((this.ToReview && i.ReviewEye) || (!this.ToReview && i.PassEye))) { this.WaitingForExit = false; this.SawExit = true; if (this.ToReview) this.Reviewed++; else this.Passed++; }
      }
      this.StrokeLimit.run(this.State === 3 && this.WaitingForExit, now);
      this.ClearLimit.run(this.State === 3 && this.SawExit, now);
      this.Tail.run(this.State === 3 && this.SawExit && !i.PassEye && !i.ReviewEye, now);
      if (this.StrokeLimit.Q || this.ClearLimit.Q) { this.Alarm = 21; this.State = 5; }
      else if (this.Tail.Q) { if (i.GateEye) { this.Alarm = 20; this.State = 5; } else this.State = this.Pocket === 4 ? 6 : 1; }
      this.Travel.run(this.State === 1, now);
      if (this.Travel.Q) { this.Alarm = 21; this.State = 5; }
      if (this.State === 1) { this.Convey = true; this.Feed = (this.Entries < 2 || (this.Pocket >= 2 && this.Entries < 4)) && !i.EntryEye; }
      else if (this.State === 3) this.SortRun = !i.CmdJam;

      if (this.SortRun && !this.WasSortRun) this.StrokeCount++;
      this.WasSortRun = this.SortRun;
      if (this.State !== this.LastStep) this.Mark = this.State + 1;
      if (NewPocket) this.Mark = 10;
      if (Rejected) this.Mark = 11;
      if (RequestNow && this.State === 3 && this.LastStep === 2) this.Mark = this.ToReview ? 13 : 12;
      if (this.Passed + this.Reviewed > this.LastTotal) this.Mark = 14;
      if (this.State === 5 && this.LastStep !== 5) this.Mark = this.Alarm;
      if (this.ResetDenied) this.Mark = 25;
      this.LastStep = this.State; this.LastTotal = this.Passed + this.Reviewed;
      this.LockCheck = this.State !== 5 || !this.Acked || this.Checked || eyes || i.CmdJam || i.CmdStop || !ReadyBeam;
      return this;
    }
  }

  /* The 70-trial stimulus from tools/trace_vectors.py, stage by stage, on one controller instance.
     inputs: [{observed, code}] for trials 0-59. */
  function vectors(inputs) {
    const c = new Controller(), out = []; let trial = 0, stage = 0, frame = 0, now = 0;
    for (let guard = 0; trial < 70; guard++) {
      if (guard > 5000) throw Error('Vector run did not finish');
      if (stage < 4 || trial !== 60 || stage >= 100) frame++;
      const job = trial + 1, hot = stage >= 4 && stage < 100;
      const i = { RawReady: true, CmdStart: stage === 1, EntryEye: stage === 2, GateEye: stage >= 3 && stage < 100, CmdStop: stage === 100, CmdAck: stage === 101, CmdConfirm: stage === 102, CmdReset: stage === 103,
        FrameID: frame, JobTag: job, MsgNo: hot ? 1 : 0, MsgJob: job, MsgSource: job, MsgPocket: 1, MsgResult: 41, MsgRead: 41, MsgCode: 1 };
      if (hot) {
        if (trial < 60) { i.MsgRead = inputs[trial].observed; i.MsgCode = inputs[trial].code; }
        switch (trial) {
          case 60: i.MsgNo = 0; break;
          case 61: i.MsgSource = job - 1; break;
          case 62: i.MsgPocket = 2; break;
          case 63: i.MsgResult = 42; break;
          case 64: i.MsgCode = 3; break;
          case 65: i.MsgCode = 2; break;
          case 66: if (stage === 4) i.MsgJob = job - 1; else i.MsgNo = 2; break;
          case 67: if (stage === 4) i.MsgJob = job - 1; break;
          case 68: i.GateEye = false; break;
          case 69: i.CmdJam = true; break;
        }
      }
      c.scan(i, now); now += SCAN;
      if (hot && (c.State === 3 || c.State === 5)) {
        out.push({ trial, state: c.State, alarm: c.Alarm, reason: c.Reason, pass_cmd: +(c.SortRun && !c.ToReview), review_cmd: +(c.SortRun && c.ToReview), discarded: c.Discards, observed: c.Observed, gate: c.GateID, strokes: c.StrokeCount });
        stage = 100;
      } else if (stage === 104) { trial++; stage = 0; } else stage++;
    }
    return out;
  }
  return { SCAN, Controller, ReleasePermission, vectors };
})();
