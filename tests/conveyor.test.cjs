// Runs the exact Haiwell task script text in Node. `$Conveyor` is a valid
// JavaScript identifier, so the script needs no translation for this test.
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const SCRIPT = fs.readFileSync(
  path.join(__dirname, "..", "examples", "haiwell", "Haiwell_Conveyor_Test", "conveyor.task.js"),
  "utf8",
);
const scan = new Function("$Conveyor", SCRIPT);

// Initial values from the approved spec (section 7).
function fresh(overrides = {}) {
  return {
    StartCmd: 0, StopCmd: 0, ResetCmd: 0, ProductPulse: 0, EStopActive: 0,
    State: 0, HornOn: 0, MotorOn: 0, InputLock: 0,
    ProductCount: 0, BatchTarget: 10, TargetAccepted: 10, PrestartElapsed: 0,
    ...overrides,
  };
}

function press(t, tag) {
  t[tag] = 1;
  scan(t);
}

function scans(t, n) {
  for (let i = 0; i < n; i++) scan(t);
}

function toRunning(t) {
  press(t, "StartCmd");
  scans(t, 30);
  assert.equal(t.State, 2, "precondition: Running");
}

test("start enters prestart with horn only, then runs after 3000 ms", () => {
  const t = fresh();
  press(t, "StartCmd");
  assert.deepEqual([t.State, t.HornOn, t.MotorOn], [1, 1, 0]);
  scans(t, 29); // prestart entered at t=0; 29 more scans of 100 ms = 2900 ms
  assert.deepEqual([t.State, t.HornOn, t.MotorOn], [1, 1, 0]);
  scan(t); // t=3000 ms
  assert.deepEqual([t.State, t.HornOn, t.MotorOn], [2, 0, 1]);
});

test("stop wins over a simultaneous start", () => {
  const t = fresh({ StartCmd: 1, StopCmd: 1 });
  scan(t);
  assert.deepEqual([t.State, t.HornOn, t.MotorOn], [0, 0, 0]);
  assert.equal(t.StartCmd, 0, "start must not stay latched");
});

test("stop during prestart and during running returns to idle, keeping count", () => {
  const pre = fresh();
  press(pre, "StartCmd");
  press(pre, "StopCmd");
  assert.deepEqual([pre.State, pre.HornOn, pre.MotorOn, pre.PrestartElapsed], [0, 0, 0, 0]);

  const run = fresh();
  toRunning(run);
  press(run, "ProductPulse");
  press(run, "StopCmd");
  assert.deepEqual([run.State, run.MotorOn, run.ProductCount], [0, 0, 1]);
});

test("e-stop beats start and releasing it does not restart", () => {
  const t = fresh();
  toRunning(t);
  t.EStopActive = 1;
  t.StartCmd = 1;
  scan(t);
  assert.deepEqual([t.State, t.HornOn, t.MotorOn], [4, 0, 0]);
  t.EStopActive = 0;
  scan(t);
  assert.deepEqual([t.State, t.HornOn, t.MotorOn], [0, 0, 0]);
  scans(t, 40);
  assert.equal(t.State, 0, "no auto-restart after release");
});

test("each product event adds exactly one, only while running", () => {
  const t = fresh();
  press(t, "ProductPulse");
  assert.equal(t.ProductCount, 0, "idle ignores product");
  toRunning(t);
  t.ProductPulse = 1;
  scans(t, 5); // a held button is consumed once, not counted per scan
  assert.equal(t.ProductCount, 1);
});

test("reaching the target completes the batch and blocks restart until reset", () => {
  const t = fresh({ BatchTarget: 2, TargetAccepted: 2 });
  toRunning(t);
  press(t, "ProductPulse");
  press(t, "ProductPulse");
  assert.deepEqual([t.State, t.MotorOn, t.ProductCount], [3, 0, 2]);
  press(t, "StartCmd");
  assert.equal(t.State, 3, "start ignored when complete");
  press(t, "ResetCmd");
  assert.deepEqual([t.State, t.ProductCount, t.MotorOn, t.HornOn], [0, 0, 0, 0]);
});

test("reset is ignored while running and does not start the motor from idle", () => {
  const t = fresh();
  toRunning(t);
  press(t, "ProductPulse");
  press(t, "ResetCmd");
  assert.deepEqual([t.State, t.ProductCount], [2, 1]);

  const idle = fresh({ ProductCount: 4, StartCmd: 1, ResetCmd: 1 });
  scan(idle);
  assert.deepEqual([idle.State, idle.MotorOn, idle.HornOn, idle.ProductCount], [0, 0, 0, 0]);
});

test("batch target accepts integers 1-1000 only while idle", () => {
  for (const bad of [0, 1001, 2.5, -3]) {
    const t = fresh({ BatchTarget: bad });
    scan(t);
    assert.equal(t.BatchTarget, 10, `rejects ${bad}`);
    assert.equal(t.TargetAccepted, 10);
  }
  for (const good of [1, 1000]) {
    const t = fresh({ BatchTarget: good });
    scan(t);
    assert.equal(t.TargetAccepted, good, `accepts ${good}`);
  }
  const run = fresh();
  toRunning(run);
  run.BatchTarget = 5;
  scan(run);
  assert.deepEqual([run.BatchTarget, run.TargetAccepted], [10, 10]);
  assert.equal(run.InputLock, 1, "target input locked outside idle");
});

test("start is ignored when the count already meets the target", () => {
  const t = fresh({ ProductCount: 10 });
  press(t, "StartCmd");
  assert.equal(t.State, 0);
});
