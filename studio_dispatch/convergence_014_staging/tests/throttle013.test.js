import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { createRyanGestureController, RYAN_GESTURE_CATALOG } from '../src/ryanGesturePolish.js';
import { createActivityWorkstationUI } from '../src/activityWorkstationUI.js';
import { createNeuralNexus } from '../src/neuralNexus.js';

describe('FULL-THROTTLE-013 Ryan gestures', () => {
  it('catalog has idle and welcome', () => {
    assert.ok(RYAN_GESTURE_CATALOG.RYAN_IDLE_CALM_01);
    assert.ok(RYAN_GESTURE_CATALOG.RYAN_GEST_WELCOME_01);
  });
  it('play known clip', () => {
    const c = createRyanGestureController(null);
    const r = c.play('RYAN_GEST_LISTEN_01');
    assert.ok(r.ok);
  });
  it('unknown clip fails', () => {
    const c = createRyanGestureController(null);
    assert.equal(c.play('NOPE').ok, false);
  });
});

describe('Activity + workstation UI', () => {
  const nexus = createNeuralNexus();
  const ui = createActivityWorkstationUI(nexus);
  it('snapshot has employees and workstations', () => {
    const s = ui.snapshot();
    assert.ok(s.employees.length >= 5);
    assert.ok(s.workstations.length >= 20);
  });
  it('assignToWorkstation queues task', () => {
    const r = ui.assignToWorkstation('emp_oompa', 'ws_lobby_ops', 'patrol');
    assert.ok(r.ok);
  });
});
